/**
 * Shared helpers: icons, escaping, formatting, toasts, modals, form errors,
 * badges and empty states. Imported by every page script.
 */
import { api } from "./api.js";

const ICON_PATHS = {
    compass: '<circle cx="12" cy="12" r="10"/><path d="M16.2 7.8l-2.1 6.3-6.3 2.1 2.1-6.3z"/>',
    dashboard: '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    palette: '<path d="M12 3a9 9 0 1 0 0 18c1.1 0 1.7-.9 1.4-1.9-.3-1 .4-2.1 1.5-2.1H17a4 4 0 0 0 4-4c0-5.5-4-10-9-10z"/><circle cx="7.5" cy="11" r="1.2"/><circle cx="10" cy="7" r="1.2"/><circle cx="15" cy="7.5" r="1.2"/>',
    translate: '<path d="M4 7h11M4 7l3-3M4 7l3 3M20 17H9m11 0-3-3m3 3-3 3"/>',
    sparkle: '<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/><path d="M19 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/>',
    route: '<circle cx="6" cy="19" r="2"/><circle cx="18" cy="5" r="2"/><path d="M8 19h8a3.5 3.5 0 0 0 0-7H8a3.5 3.5 0 0 1 0-7h8"/>',
    activity: '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
    grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    approve: '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 12.5l2.5 2.5L16 9.5"/>',
    package: '<path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/><path d="M12 13v8"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5M21 12H9"/>',
    bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>',
    menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
    close: '<path d="M18 6L6 18M6 6l12 12"/>',
    upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M17 8l-5-5-5 5M12 3v12"/>',
    check: '<path d="M20 6L9 17l-5-5"/>',
    alert: '<circle cx="12" cy="12" r="9"/><path d="M12 8v4M12 16h.01"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 16v-4M12 8h.01"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
    zoom: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3M11 8v6M8 11h6"/>',
    refresh: '<path d="M21 12a9 9 0 1 1-2.6-6.4L21 8"/><path d="M21 3v5h-5"/>',
    download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5M12 15V3"/>',
    copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"/>',
    trash: '<path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/>',
    eye: '<path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/>',
    eyeOff: '<path d="M17.9 17.9A10 10 0 0 1 12 19c-7 0-11-7-11-7a18 18 0 0 1 5.1-5.9M9.9 5.2A9 9 0 0 1 12 5c7 0 11 7 11 7a18 18 0 0 1-2.2 3.2M1 1l22 22"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    chevronDown: '<path d="M6 9l6 6 6-6"/>',
    truck: '<rect x="1" y="6" width="14" height="10" rx="1"/><path d="M15 9h4l3 3v4h-7z"/><circle cx="6" cy="18" r="2"/><circle cx="18" cy="18" r="2"/>',
    star: '<path d="M12 3l2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.3 6.4 20.2l1.1-6.2L3 9.6l6.2-.9z"/>',
    image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    pin: '<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    compare: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16"/>',
    link: '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
};

export function icon(name, extraClass = "") {
    return `<svg class="${extraClass}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${ICON_PATHS[name] || ""}</svg>`;
}

/** Escape text before putting it into innerHTML (prevents XSS from user data). */
export function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

export function formatDateTime(iso) {
    if (!iso) return "—";
    const date = new Date(iso);
    return date.toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function formatDate(iso) {
    if (!iso) return "—";
    return new Date(iso.length === 10 ? iso + "T00:00:00" : iso).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
}

export function timeAgo(iso) {
    if (!iso) return "";
    const seconds = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
    if (seconds < 60) return "just now";
    if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)} h ago`;
    return `${Math.floor(seconds / 86400)} d ago`;
}

export function formatScore(value) {
    return value === null || value === undefined ? "—" : Number(value).toFixed(1);
}

export function debounce(fn, wait = 350) {
    let timer;
    return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), wait); };
}

/* ---------- toasts ---------- */
export function toast(message, type = "info", timeout = 4200) {
    let region = $("#toast-region");
    if (!region) {
        region = document.createElement("div");
        region.id = "toast-region";
        document.body.appendChild(region);
    }
    region.className = "toast-region";
    region.setAttribute("aria-live", "polite");
    const item = document.createElement("div");
    item.className = `toast toast--${type}`;
    item.setAttribute("role", type === "error" ? "alert" : "status");
    item.innerHTML = `${icon(type === "success" ? "check" : type === "error" ? "alert" : "info")}<span>${escapeHtml(message)}</span>`;
    region.appendChild(item);
    if (window.gsap && !prefersReducedMotion()) {
        window.gsap.from(item, { y: 16, opacity: 0, duration: 0.3, ease: "power2.out" });
    }
    setTimeout(() => {
        if (window.gsap && !prefersReducedMotion()) {
            window.gsap.to(item, { opacity: 0, x: 30, duration: 0.25, onComplete: () => item.remove() });
        } else {
            item.remove();
        }
    }, timeout);
}

export function prefersReducedMotion() {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/* ---------- modal with focus trap ---------- */
export function openModal({ title, body, actions = [], wide = false, onClose }) {
    const previousFocus = document.activeElement;
    const backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    const titleId = `modal-title-${Date.now()}`;
    backdrop.innerHTML = `
        <div class="modal ${wide ? "modal--wide" : ""}" role="dialog" aria-modal="true" aria-labelledby="${titleId}">
            <div class="modal__header">
                <h2 id="${titleId}">${escapeHtml(title)}</h2>
                <button class="btn btn--ghost btn--icon" data-close aria-label="Close dialog">${icon("close")}</button>
            </div>
            <div class="modal__body"></div>
            ${actions.length ? '<div class="modal__actions"></div>' : ""}
        </div>`;
    const bodyEl = $(".modal__body", backdrop);
    if (typeof body === "string") bodyEl.innerHTML = body; else if (body) bodyEl.appendChild(body);
    const actionsEl = $(".modal__actions", backdrop);
    actions.forEach((action) => {
        const button = document.createElement("button");
        button.className = `btn ${action.className || "btn--secondary"}`;
        button.textContent = action.label;
        button.addEventListener("click", () => action.onClick?.(close, button));
        actionsEl.appendChild(button);
    });

    function close() {
        document.removeEventListener("keydown", onKey);
        const finish = () => { backdrop.remove(); previousFocus?.focus?.(); onClose?.(); };
        if (window.gsap && !prefersReducedMotion()) {
            window.gsap.to($(".modal", backdrop), { scale: 0.96, opacity: 0, duration: 0.18 });
            window.gsap.to(backdrop, { opacity: 0, duration: 0.2, onComplete: finish });
        } else {
            finish();
        }
    }
    function onKey(event) {
        if (event.key === "Escape") close();
        if (event.key === "Tab") {
            const focusable = $$("button, [href], input, select, textarea, [tabindex]:not([tabindex='-1'])", backdrop)
                .filter((el) => !el.disabled && el.offsetParent !== null);
            if (!focusable.length) return;
            const first = focusable[0];
            const last = focusable[focusable.length - 1];
            if (event.shiftKey && document.activeElement === first) { last.focus(); event.preventDefault(); }
            else if (!event.shiftKey && document.activeElement === last) { first.focus(); event.preventDefault(); }
        }
    }
    backdrop.addEventListener("click", (event) => { if (event.target === backdrop || event.target.closest("[data-close]")) close(); });
    document.addEventListener("keydown", onKey);
    document.body.appendChild(backdrop);
    if (window.gsap && !prefersReducedMotion()) {
        window.gsap.from(backdrop, { opacity: 0, duration: 0.2 });
        window.gsap.from($(".modal", backdrop), { y: 20, scale: 0.97, opacity: 0, duration: 0.28, ease: "power2.out" });
    }
    const firstInput = $("input, select, textarea", bodyEl) || $("[data-close]", backdrop);
    firstInput?.focus();
    return { close, element: backdrop, body: bodyEl };
}

export function confirmDialog(title, message, confirmLabel = "Confirm", danger = false) {
    return new Promise((resolve) => {
        let answered = false;
        openModal({
            title,
            body: `<p>${escapeHtml(message)}</p>`,
            actions: [
                { label: "Cancel", onClick: (close) => { answered = true; resolve(false); close(); } },
                { label: confirmLabel, className: danger ? "btn--danger" : "btn--primary", onClick: (close) => { answered = true; resolve(true); close(); } },
            ],
            onClose: () => { if (!answered) resolve(false); },
        });
    });
}

/* ---------- forms ---------- */
export function clearFieldErrors(form) {
    $$(".field--invalid", form).forEach((f) => f.classList.remove("field--invalid"));
    $$(".field-error", form).forEach((e) => { e.textContent = ""; });
}

/** Show server-side validation messages next to the matching inputs (by name). */
export function showFieldErrors(form, fields = {}) {
    clearFieldErrors(form);
    let first = null;
    Object.entries(fields).forEach(([name, message]) => {
        const input = form.querySelector(`[name="${name}"]`);
        if (!input) return;
        const field = input.closest(".field");
        field?.classList.add("field--invalid");
        input.setAttribute("aria-invalid", "true");
        const errorEl = field?.querySelector(".field-error");
        if (errorEl) errorEl.textContent = message;
        first = first || input;
    });
    first?.focus();
    if (first && window.gsap && !prefersReducedMotion()) {
        window.gsap.fromTo(first.closest(".field"), { x: -4 }, { x: 0, duration: 0.4, ease: "elastic.out(1, 0.3)" });
    }
}

export function formData(form) {
    const data = {};
    new FormData(form).forEach((value, key) => { data[key] = typeof value === "string" ? value.trim() : value; });
    return data;
}

/** Disable a button and show a spinner while an async action runs. */
export async function withLoading(button, action, busyText) {
    const original = button.innerHTML;
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    button.innerHTML = `<span class="spinner" aria-hidden="true"></span> ${escapeHtml(busyText || "Working…")}`;
    try {
        return await action();
    } finally {
        button.disabled = false;
        button.removeAttribute("aria-busy");
        button.innerHTML = original;
    }
}

export function handleError(error, form) {
    if (form && error.fields && Object.keys(error.fields).length) showFieldErrors(form, error.fields);
    toast(error.message || "Something went wrong.", "error");
}

/* ---------- badges & states ---------- */
const STATUS_BADGES = {
    pending_review: ["warning", "Pending review"],
    approved: ["success", "Approved"],
    rejected: ["error", "Rejected"],
    queued: ["neutral", "Queued"],
    running: ["info", "Running"],
    completed: ["success", "Completed"],
    failed: ["error", "Failed"],
    cancelled: ["neutral", "Cancelled"],
};

export function statusBadge(status) {
    const [variant, label] = STATUS_BADGES[status] || ["neutral", status];
    return `<span class="badge badge--${variant}">${escapeHtml(label)}</span>`;
}

export function placeholderBadge(isPlaceholder) {
    return isPlaceholder ? '<span class="badge badge--placeholder badge--plain" title="Drawn by the development placeholder generator, not by a diffusion model">Placeholder · not AI</span>' : "";
}

export function emptyState(title, message, actionHtml = "", iconName = "image") {
    return `<div class="empty-state">${icon(iconName)}<h3>${escapeHtml(title)}</h3><p>${escapeHtml(message)}</p>${actionHtml}</div>`;
}

export function skeletonRows(count = 3) {
    return Array.from({ length: count }, () => '<div class="skeleton skeleton--text" style="width:' + (60 + Math.random() * 35) + '%"></div>').join("");
}

export async function copyToClipboard(text, button) {
    try {
        await navigator.clipboard.writeText(text);
        if (button) {
            const original = button.innerHTML;
            button.innerHTML = `${icon("check")} Copied`;
            setTimeout(() => { button.innerHTML = original; }, 1600);
        }
        toast("Copied to clipboard", "success", 1800);
    } catch {
        toast("Could not copy. Please copy manually.", "error");
    }
}

/* ---------- shared data ---------- */
let eventsCache = null;
export async function loadEvents() {
    if (!eventsCache) {
        eventsCache = (await api.get("/api/events")).data;
    }
    return eventsCache;
}

export async function loadBrands() {
    return (await api.get("/api/brands?per_page=100")).data;
}

export function fillSelect(select, items, valueKey, labelFn, placeholder) {
    select.innerHTML = (placeholder ? `<option value="">${escapeHtml(placeholder)}</option>` : "") +
        items.map((item) => `<option value="${escapeHtml(item[valueKey])}">${escapeHtml(labelFn(item))}</option>`).join("");
}

/** Accessible tabs: buttons [role=tab][aria-controls] inside a [role=tablist]. */
export function setupTabs(tablist, onChange) {
    const tabs = $$("[role=tab]", tablist);
    function activate(tab) {
        tabs.forEach((t) => {
            const selected = t === tab;
            t.setAttribute("aria-selected", String(selected));
            t.tabIndex = selected ? 0 : -1;
            const panel = document.getElementById(t.getAttribute("aria-controls"));
            if (panel) panel.hidden = !selected;
            if (selected && panel && window.gsap && !prefersReducedMotion()) {
                window.gsap.from(panel, { opacity: 0, y: 8, duration: 0.25 });
            }
        });
        onChange?.(tab.getAttribute("aria-controls"));
    }
    tabs.forEach((tab, index) => {
        tab.addEventListener("click", () => activate(tab));
        tab.addEventListener("keydown", (event) => {
            if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
                const next = tabs[(index + (event.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
                next.focus();
                activate(next);
            }
        });
    });
    return activate;
}
