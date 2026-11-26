/**
 * Authentication helpers.
 *  - requireUser(): used by app pages; loads /api/auth/me or redirects to login.
 *  - logout()
 *  - initLoginPage() / initRegisterPage(): form handling on the auth pages.
 */
import { api } from "./api.js";
import { markJustLoggedIn } from "./components/welcome.js";
import { $, clearFieldErrors, formData, handleError, icon, showFieldErrors, withLoading } from "./common.js";
import { canAnimate, successCheck } from "./animations.js";

let currentUser = null;

export async function requireUser() {
    if (currentUser) return currentUser;
    const body = await api.get("/api/auth/me"); // 401 -> api.js redirects to /login.html
    currentUser = body.data.user;
    return currentUser;
}

export function hasRole(user, ...roles) {
    return roles.includes(user?.role);
}

export async function logout() {
    try {
        await api.post("/api/auth/logout");
    } finally {
        // Back to the product journey (landing page); it says you are logged out and offers Log in.
        window.location.href = "/?loggedout=1";
    }
}

function setupPasswordToggles(root) {
    root.querySelectorAll(".password-toggle").forEach((button) => {
        const input = document.getElementById(button.getAttribute("aria-controls"));
        button.innerHTML = icon("eye");
        button.addEventListener("click", () => {
            const show = input.type === "password";
            input.type = show ? "text" : "password";
            button.innerHTML = icon(show ? "eyeOff" : "eye");
            button.setAttribute("aria-label", show ? "Hide password" : "Show password");
            button.setAttribute("aria-pressed", String(show));
        });
    });
}

function setupLiveValidation(form) {
    form.querySelectorAll("input[required]").forEach((input) => {
        input.addEventListener("blur", () => {
            const field = input.closest(".field");
            const valid = input.checkValidity();
            field.classList.toggle("field--invalid", !valid);
            field.classList.toggle("field--valid", valid && input.value !== "");
            field.querySelector(".field-error").textContent = valid ? "" : (input.dataset.message || input.validationMessage);
        });
    });
}

function animatePanel() {
    if (!canAnimate()) return;
    // fromTo + an explicit end (y: 0) instead of from(): buttons have a CSS transition on `transform`,
    // and from() would read a half-finished position as the end point (the button stayed 10px low and
    // covered the text below it). clearProps hands control back to the CSS when the tween ends.
    window.gsap.fromTo(".auth-panel", { y: 30, opacity: 0 }, { y: 0, opacity: 1, duration: 0.6, ease: "power3.out", clearProps: "transform,opacity" });
    window.gsap.fromTo(".auth-panel .field, .auth-panel .btn", { y: 10, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.4, stagger: 0.05, delay: 0.2, clearProps: "transform,opacity" });
}

async function finishAuth(form, nextUrl) {
    const success = $(".auth-success", form.closest(".auth-panel"));
    success.classList.remove("hidden");
    successCheck($(".auth-success__icon", success));
    // The dashboard plays its welcome scene once, but only if login is heading there.
    if (nextUrl.startsWith("/pages/dashboard.html")) markJustLoggedIn();
    const go = () => { window.location.href = nextUrl; };
    if (canAnimate()) {
        window.gsap.to(".auth-panel", { opacity: 0, y: -16, duration: 0.4, delay: 0.6, onComplete: go });
    } else {
        go();
    }
}

function safeNextUrl() {
    const next = new URLSearchParams(window.location.search).get("next");
    // Only allow same-site relative paths (prevents open redirects).
    return next && next.startsWith("/") && !next.startsWith("//") ? next : "/pages/dashboard.html";
}

export function initLoginPage() {
    const form = $("#login-form");
    setupPasswordToggles(form);
    setupLiveValidation(form);
    animatePanel();
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        clearFieldErrors(form);
        if (!form.checkValidity()) { form.reportValidity(); return; }
        const button = $("button[type=submit]", form);
        try {
            await withLoading(button, () => api.post("/api/auth/login", formData(form)), "Signing in…");
            await finishAuth(form, safeNextUrl());
        } catch (error) {
            handleError(error, form);
            if (error.code === "invalid_credentials" || error.code === "too_many_attempts") showFieldErrors(form, { password: error.message });
        }
    });
}

/**
 * Password strength guide. It only counts the simple rules shown on screen; the server
 * enforces the required ones (8+ chars, a letter, a number) again on submit.
 */
function setupStrengthMeter(form) {
    const input = form.elements.password;
    const box = $("#strength");
    if (!input || !box) return;
    const labels = ["", "weak", "okay", "good", "strong"];
    input.addEventListener("input", () => {
        const v = input.value;
        const rules = {
            length: v.length >= 8, letter: /[A-Za-z]/.test(v), number: /\d/.test(v),
            long: v.length >= 12, mixed: (/[a-z]/.test(v) && /[A-Z]/.test(v)) || /[^A-Za-z0-9]/.test(v),
        };
        Object.entries(rules).forEach(([rule, met]) => box.querySelector(`[data-rule="${rule}"]`).classList.toggle("is-met", met));
        const required = rules.length && rules.letter && rules.number;
        const score = !v ? 0 : !required ? 1 : 2 + Number(rules.long) + Number(rules.mixed);
        const level = Math.min(4, score);
        box.dataset.level = labels[level] || "";
        box.querySelectorAll(".strength__bar span").forEach((bar, i) => bar.classList.toggle("is-on", i < level));
    });
}

export function initRegisterPage() {
    const form = $("#register-form");
    setupPasswordToggles(form);
    setupStrengthMeter(form);
    setupLiveValidation(form);
    animatePanel();
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        clearFieldErrors(form);
        const data = formData(form);
        if (data.password !== data.confirm_password) {
            showFieldErrors(form, { confirm_password: "Passwords do not match." });
            return;
        }
        if (!form.checkValidity()) { form.reportValidity(); return; }
        delete data.confirm_password;
        const button = $("button[type=submit]", form);
        try {
            await withLoading(button, () => api.post("/api/auth/register", data), "Creating workspace…");
            await finishAuth(form, "/pages/dashboard.html");
        } catch (error) {
            handleError(error, form);
        }
    });
}

/* Mirrors backend/services/auth_service.py PERMISSIONS. This only hides
   buttons for a cleaner UI - the server still enforces every permission. */
const PERMISSIONS = {
    manage_users: ["admin"],
    manage_settings: ["admin"],
    manage_brands: ["admin", "editor"],
    manage_shipments: ["admin", "editor"],
    create_generation: ["admin", "editor"],
    evaluate_assets: ["admin", "editor", "reviewer"],
    review_assets: ["admin", "reviewer"],
    delete_assets: ["admin"],
};

export function can(user, permission) {
    return (PERMISSIONS[permission] || []).includes(user?.role);
}

/** Hide elements marked data-requires="permission" when the user lacks it. */
export function applyPermissions(user, root = document) {
    root.querySelectorAll("[data-requires]").forEach((element) => {
        if (!can(user, element.dataset.requires)) element.classList.add("hidden");
    });
}
