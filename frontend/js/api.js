/**
 * Small fetch wrapper for the TrackVision API.
 *
 * - Sends cookies (the JWT lives in an HttpOnly cookie JavaScript cannot read).
 * - Adds the X-CSRF-TOKEN header for unsafe methods (double-submit cookie pattern).
 * - Turns error responses into ApiRequestError with field messages.
 */

export class ApiRequestError extends Error {
    constructor(message, status, code, fields) {
        super(message);
        this.status = status;
        this.code = code;
        this.fields = fields || {};
    }
}

function readCookie(name) {
    const match = document.cookie.split("; ").find((part) => part.startsWith(name + "="));
    return match ? decodeURIComponent(match.split("=")[1]) : null;
}

function csrfHeaders() {
    const token = readCookie("csrf_access_token");
    return token ? { "X-CSRF-TOKEN": token } : {};
}

const AUTH_PAGES = ["/login.html", "/register.html", "/", "/index.html"];

function handleUnauthorised(status, url) {
    const onPublicPage = AUTH_PAGES.includes(window.location.pathname) || window.location.pathname.startsWith("/track");
    if (status === 401 && !onPublicPage && !url.startsWith("/api/auth/login")) {
        const next = encodeURIComponent(window.location.pathname + window.location.search);
        window.location.href = `/login.html?next=${next}`;
    }
}

async function parseResponse(response, url) {
    let body = null;
    const isJson = (response.headers.get("Content-Type") || "").includes("application/json");
    if (isJson) {
        body = await response.json().catch(() => null);
    }
    if (!response.ok || (body && body.ok === false)) {
        handleUnauthorised(response.status, url);
        const error = body && body.error ? body.error : {};
        throw new ApiRequestError(error.message || `Request failed (${response.status})`, response.status,
            error.code || "request_failed", error.fields);
    }
    return body;
}

export async function request(method, url, data) {
    const options = { method, credentials: "same-origin", headers: { Accept: "application/json" } };
    if (method !== "GET") {
        Object.assign(options.headers, csrfHeaders());
    }
    if (data !== undefined) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(data);
    }
    let response;
    try {
        response = await fetch(url, options);
    } catch (networkError) {
        throw new ApiRequestError("Cannot reach the server. Is Flask running?", 0, "network_error");
    }
    return parseResponse(response, url);
}

export const api = {
    get: (url) => request("GET", url),
    post: (url, data) => request("POST", url, data ?? {}),
    put: (url, data) => request("PUT", url, data ?? {}),
    del: (url) => request("DELETE", url),

    /** Multipart upload with real progress events (XMLHttpRequest exposes upload progress). */
    upload(url, formData, onProgress) {
        return new Promise((resolve, reject) => {
            const xhr = new XMLHttpRequest();
            xhr.open("POST", url);
            xhr.withCredentials = true;
            Object.entries(csrfHeaders()).forEach(([k, v]) => xhr.setRequestHeader(k, v));
            xhr.upload.addEventListener("progress", (event) => {
                if (event.lengthComputable && onProgress) onProgress(Math.round((event.loaded / event.total) * 100));
            });
            xhr.onload = () => {
                let body = null;
                try { body = JSON.parse(xhr.responseText); } catch { /* not JSON */ }
                if (xhr.status >= 200 && xhr.status < 300 && body && body.ok) {
                    resolve(body);
                } else {
                    handleUnauthorised(xhr.status, url);
                    const error = (body && body.error) || {};
                    reject(new ApiRequestError(error.message || "Upload failed.", xhr.status, error.code, error.fields));
                }
            };
            xhr.onerror = () => reject(new ApiRequestError("Upload failed: network error.", 0, "network_error"));
            xhr.send(formData);
        });
    },
};
