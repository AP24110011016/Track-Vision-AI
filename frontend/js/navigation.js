/**
 * Renders the shared app shell (sidebar + topbar) so the ten app pages do
 * not repeat the same HTML. Call initShell("dashboard") at the top of a page.
 */
import { api } from "./api.js";
import { $, escapeHtml, formatDateTime, icon, timeAgo } from "./common.js";
import { logout, requireUser } from "./auth.js";
import { canAnimate, pageEnter } from "./animations.js";

const NAV_ITEMS = [
    { section: "Overview" },
    { id: "dashboard", label: "Dashboard", icon: "dashboard", href: "/pages/dashboard.html" },
    // The public landing story; reachable any time, logged in or not.
    { id: "product-journey", label: "Product journey", icon: "compass", href: "/" },
    { section: "Create" },
    { id: "brand-studio", label: "Brand Studio", icon: "palette", href: "/pages/brand-studio.html" },
    { id: "event-translator", label: "Event Translator", icon: "translate", href: "/pages/event-translator.html" },
    { id: "generation-studio", label: "Generation Studio", icon: "sparkle", href: "/pages/generation-studio.html" },
    { section: "Evaluate" },
    { id: "visual-lab", label: "Visual Intelligence Lab", icon: "activity", href: "/pages/visual-lab.html" },
    { id: "asset-library", label: "Asset Library", icon: "grid", href: "/pages/asset-library.html" },
    { id: "approval-center", label: "Approval Center", icon: "approve", href: "/pages/approval-center.html" },
    { section: "Deliver" },
    { id: "journey-builder", label: "Journey Builder", icon: "route", href: "/pages/journey-builder.html" },
    { id: "tracking-composer", label: "Tracking Composer", icon: "package", href: "/pages/tracking-composer.html" },
    { id: "settings", label: "Settings", icon: "settings", href: "/pages/settings.html" },
];

const LOGO_SVG = `<svg class="sidebar__logo" viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="10" fill="#657E6C"/><path d="M20 8l11 6-11 6-11-6z" fill="#FAF7EF"/><path d="M9 14v12l11 6V20z" fill="#B3C4B4"/><path d="M31 14v12l-11 6V20z" fill="#E5DDF0"/></svg>`;

function renderSidebar(activeId, user) {
    const sidebar = $("#sidebar");
    sidebar.setAttribute("aria-label", "Main navigation");
    sidebar.innerHTML = `
        <a class="sidebar__brand" href="/pages/dashboard.html">${LOGO_SVG}<span>TrackVision AI</span></a>
        <nav class="sidebar__nav" aria-label="Application">
            <span class="nav-indicator" aria-hidden="true"></span>
            ${NAV_ITEMS.map((item) => item.section
                ? `<span class="sidebar__section">${item.section}</span>`
                : `<a class="nav-link" href="${item.href}" ${item.id === activeId ? 'aria-current="page"' : ""}>${icon(item.icon)}<span>${item.label}</span></a>`).join("")}
        </nav>
        <div class="sidebar__footer">
            <div>${escapeHtml(user.company.name)}</div>
            <div>Role: <strong>${escapeHtml(user.role)}</strong></div>
        </div>`;
    positionIndicator(sidebar, false);
}

/** Slide the ivory highlight behind the active link. */
function positionIndicator(sidebar, animate = true) {
    const active = $(".nav-link[aria-current=page]", sidebar);
    const indicator = $(".nav-indicator", sidebar);
    if (!active) { indicator.style.display = "none"; return; }
    const set = () => {
        indicator.style.top = active.offsetTop + "px";
        indicator.style.height = active.offsetHeight + "px";
    };
    if (!animate) indicator.style.transition = "none";
    set();
    requestAnimationFrame(() => { indicator.style.transition = ""; });
}

function renderTopbar(title, user) {
    const topbar = $("#topbar");
    const initials = user.full_name.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
    topbar.innerHTML = `
        <button class="btn btn--ghost btn--icon topbar__menu-btn" id="menu-toggle" aria-label="Open navigation" aria-expanded="false" aria-controls="sidebar">${icon("menu")}</button>
        <h1 class="topbar__title">${escapeHtml(title)}</h1>
        <div class="topbar__spacer"></div>
        <div class="dropdown" id="notifications">
            <button class="btn btn--ghost btn--icon" aria-label="Recent activity" aria-expanded="false" aria-haspopup="true" data-tooltip="Activity">${icon("bell")}</button>
        </div>
        <div class="dropdown" id="user-menu">
            <button class="user-chip" aria-expanded="false" aria-haspopup="true">
                <span class="avatar" aria-hidden="true">${escapeHtml(initials)}</span>
                <span class="user-chip__name">${escapeHtml(user.full_name)}</span>
            </button>
        </div>`;
    setupDropdown($("#user-menu"), () => `
        <div class="dropdown__menu" role="menu">
            <div class="dropdown__item" role="presentation"><span><strong>${escapeHtml(user.full_name)}</strong><br><small>${escapeHtml(user.email)}</small></span></div>
            <a class="dropdown__item" role="menuitem" href="/pages/settings.html">${icon("settings")} Settings</a>
            <a class="dropdown__item" role="menuitem" href="/">${icon("compass")} Product journey</a>
            <button class="dropdown__item" role="menuitem" id="logout-btn">${icon("logout")} Log out</button>
        </div>`, (menu) => $("#logout-btn", menu).addEventListener("click", logout));
    setupDropdown($("#notifications"), () => `<div class="notification-panel" role="region" aria-label="Recent activity"><h3>Recent activity</h3><ul class="activity-list"><li><span class="spinner" aria-hidden="true"></span> Loading…</li></ul></div>`,
        async (panel) => {
            try {
                const items = (await api.get("/api/dashboard/activity?limit=10")).data;
                $(".activity-list", panel).innerHTML = items.length
                    ? items.map((a) => `<li>${escapeHtml(a.message)}<time datetime="${a.created_at}" title="${formatDateTime(a.created_at)}">${timeAgo(a.created_at)}${a.user ? " · " + escapeHtml(a.user) : ""}</time></li>`).join("")
                    : "<li>No activity yet.</li>";
            } catch {
                $(".activity-list", panel).innerHTML = "<li>Could not load activity.</li>";
            }
        });

    const sidebar = $("#sidebar");
    const backdrop = document.createElement("div");
    backdrop.className = "sidebar-backdrop";
    document.body.appendChild(backdrop);
    const toggle = $("#menu-toggle");
    const setOpen = (open) => {
        sidebar.classList.toggle("is-open", open);
        backdrop.classList.toggle("is-open", open);
        toggle.setAttribute("aria-expanded", String(open));
    };
    toggle.addEventListener("click", () => setOpen(!sidebar.classList.contains("is-open")));
    backdrop.addEventListener("click", () => setOpen(false));
}

/** Generic dropdown: toggles a panel, closes on outside click / Escape. */
function setupDropdown(container, renderPanel, onOpen) {
    const button = container.querySelector("button");
    let panel = null;
    const close = () => { panel?.remove(); panel = null; button.setAttribute("aria-expanded", "false"); };
    button.addEventListener("click", (event) => {
        event.stopPropagation();
        if (panel) { close(); return; }
        container.insertAdjacentHTML("beforeend", renderPanel());
        panel = container.lastElementChild;
        button.setAttribute("aria-expanded", "true");
        if (canAnimate()) window.gsap.from(panel, { y: -6, opacity: 0, duration: 0.2 });
        onOpen?.(panel);
    });
    document.addEventListener("click", (event) => { if (panel && !container.contains(event.target)) close(); });
    document.addEventListener("keydown", (event) => { if (event.key === "Escape" && panel) { close(); button.focus(); } });
}

/** Build the shell and return the logged-in user. */
export async function initShell(activeId, title) {
    const user = await requireUser();
    renderSidebar(activeId, user);
    renderTopbar(title, user);
    if (canAnimate()) {
        window.gsap.from("#sidebar .nav-link", { x: -14, opacity: 0, duration: 0.35, stagger: 0.025, ease: "power2.out", clearProps: "all" });
    }
    pageEnter();
    return user;
}
