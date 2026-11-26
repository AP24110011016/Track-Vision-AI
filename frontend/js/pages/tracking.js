/**
 * Customer tracking page renderer, used by:
 *   - /track/<id>                    (public, no login)       data-tracking-mode="public"
 *   - /pages/tracking-composer.html  (internal live preview)  data-tracking-mode="composer"
 * All shipment facts come from GET /api/tracking/<id>; the illustration is decorative.
 * Presentation (headline, layout, which sections show) comes from `data.page`, saved in the
 * composer. When no approved art exists, the hand-drawn stage scene is shown in brand colours.
 */
import { api } from "../api.js";
import { $, $$, copyToClipboard, emptyState, escapeHtml, formatDate, formatDateTime, handleError, icon, toast, withLoading } from "../common.js";
import { canAnimate, successCheck } from "../animations.js";
import { computeMilestones, renderJourneySvg } from "../timeline.js";
import { STAGES } from "../components/stages.js";
import { stageIllustration } from "../components/stage-illustrations.js";

const FALLBACK_ART = "/assets/illustrations/fallback-parcel.svg";
const mode = document.body.dataset.trackingMode;
let events = null;

async function eventDefinitions() {
    // The public page cannot call the authenticated /api/events, so it uses the shared static
    // list of the ten stages (components/stages.js), which mirrors backend/constants.py.
    if (!events) events = STAGES.map((s) => ({ code: s.code, label: s.label, is_problem: s.is_problem, order: s.order }));
    return events;
}

const DEFAULT_PAGE = { headline: "Track your parcel", support_message: null, layout: "illustration_left",
    show_timeline: true, show_history: true, use_brand_colours: true };

/**
 * Render the page. `designOverride` lets the composer preview unsaved settings;
 * `prefetched` avoids a second API call when only the design changed.
 */
export async function renderTracking(root, trackingId, designOverride = null, prefetched = null) {
    if (prefetched) return paint(root, prefetched, designOverride);
    root.innerHTML = '<div class="tracking-page"><div class="skeleton skeleton--block" style="height:320px;border-radius:16px"></div></div>';
    let data;
    try {
        data = (await api.get(`/api/tracking/${encodeURIComponent(trackingId)}`)).data;
    } catch (error) {
        root.innerHTML = `<div class="tracking-page">${emptyState(error.status === 404 ? "Tracking ID not found" : "Could not load tracking information",
            error.status === 404 ? "Please check the tracking ID and try again." : error.message, "", "package")}</div>`;
        return null;
    }
    return paint(root, data, designOverride);
}

async function paint(root, data, designOverride) {
    const brand = data.brand || {};
    const page = { ...DEFAULT_PAGE, ...(data.page || {}), ...(designOverride || {}) };
    const colours = page.use_brand_colours ? { primary: brand.primary, secondary: brand.secondary, accent: brand.accent } : {};
    const art = data.illustration;
    const artHtml = art.is_fallback
        ? `<div class="tp-art__scene">${stageIllustration(data.status, colours, { title: `Standard illustration for ${data.status_label}` })}</div>`
        : `<img id="tp-art-img" src="${art.url}?s=${encodeURIComponent(data.status)}" alt="${escapeHtml(art.alt)}">`;
    if (mode === "public") document.title = `${data.status_label} · ${data.tracking_id}`;

    root.innerHTML = `
        <article class="tracking-page" id="tracking-page">
            ${data.is_sample ? '<div class="alert alert--info tp-sample">Fictional sample shipment for demonstration.</div>' : ""}
            <header class="tp-header">
                ${brand.logo_url ? `<img src="${brand.logo_url}" alt="${escapeHtml(brand.name)} logo">` : ""}
                <strong>${escapeHtml(brand.name || "Shipment tracking")}</strong>
                <span class="mono">${escapeHtml(data.tracking_id)}</span>
            </header>
            <div class="tp-body">
                <p class="tp-headline">${escapeHtml(page.headline)}</p>
                <section class="tp-hero ${page.layout === "illustration_top" ? "tp-hero--top" : ""}">
                    <figure class="tp-art" style="margin:0">
                        ${artHtml}
                        ${art.is_placeholder ? '<figcaption class="tp-art__label">Development placeholder image</figcaption>' : ""}
                        ${art.is_fallback ? '<figcaption class="tp-art__label">Standard illustration</figcaption>' : ""}
                    </figure>
                    <div>
                        <p class="text-sm text-muted" style="margin:0">Current status</p>
                        <h1 class="tp-status ${data.is_problem ? "is-problem" : ""} ${data.status === "delivery_exception" ? "is-exception" : ""}" id="tp-status">${data.is_delivered ? '<span id="tp-check"></span>' : ""}${escapeHtml(data.status_label)}</h1>
                        <p>${escapeHtml(data.status_description)}</p>
                        <dl class="tp-facts">
                            <div class="tp-fact"><dt>Current location</dt><dd>${escapeHtml(data.current_location || "—")}</dd></div>
                            <div class="tp-fact"><dt>${data.is_delivered ? "Delivered" : "Estimated delivery"}</dt><dd id="tp-eta">${data.is_delivered ? formatDateTime(data.last_updated) : formatDate(data.estimated_delivery)}</dd></div>
                            <div class="tp-fact"><dt>From</dt><dd>${escapeHtml(data.origin)}</dd></div>
                            <div class="tp-fact"><dt>To</dt><dd>${escapeHtml(data.destination)}</dd></div>
                        </dl>
                        ${data.is_problem ? `<div class="alert ${data.status === "delivery_exception" ? "alert--error" : "alert--warning"} tp-problem" role="status">${icon("alert")}<span>${data.status === "delivery_delayed" ? "Your delivery is running late. We will update this page as soon as there is news." : "Your delivery needs attention. Please contact customer support."}</span></div>` : ""}
                    </div>
                </section>
                ${page.support_message ? `<p class="tp-support">${icon("info")}<span>${escapeHtml(page.support_message)}</span></p>` : ""}
                ${page.show_timeline ? `<section class="tp-timeline" aria-label="Shipment progress">
                    <div class="journey-svg-wrap" style="overflow-x:auto"><svg id="tp-svg" viewBox="0 0 1000 190" role="img" aria-label="Shipment progress timeline"><title>Shipment progress</title></svg></div>
                </section>` : ""}
                ${page.show_history ? `<section class="tp-history">
                    <h2>Shipment history</h2>
                    <ul class="timeline-list">${data.history.map((h) => `<li><strong>${escapeHtml(h.label)}</strong>${h.location ? " — " + escapeHtml(h.location) : ""}<time datetime="${h.occurred_at}">${formatDateTime(h.occurred_at)}</time></li>`).join("")}</ul>
                </section>` : ""}
                <p class="tp-disclaimer">${escapeHtml(data.disclaimer)} Last updated ${formatDateTime(data.last_updated)}.</p>
            </div>
        </article>`;

    const pageEl = $("#tracking-page", root);
    if (colours.primary) pageEl.style.setProperty("--brand-primary", colours.primary);
    if (colours.secondary) pageEl.style.setProperty("--brand-secondary", colours.secondary);
    if (colours.accent) pageEl.style.setProperty("--brand-accent", colours.accent);

    // If an approved image fails to load for any reason, fall back safely.
    $("#tp-art-img", root)?.addEventListener("error", (event) => { event.target.src = FALLBACK_ART; }, { once: true });

    if (page.show_timeline) {
        const milestones = computeMilestones(await eventDefinitions(), data.history.map((h) => h.event_code), data.status);
        renderJourneySvg($("#tp-svg", root), milestones);
    }
    if (data.is_delivered) successCheck($("#tp-check", root));

    if (canAnimate() && !designOverride) {
        const gsap = window.gsap;
        gsap.from(pageEl, { opacity: 0, y: 18, duration: 0.5, ease: "power2.out" });
        gsap.from(".tp-art > *", { opacity: 0, scale: 1.04, duration: 0.7, delay: 0.15 });
        gsap.from("#tp-eta", { opacity: 0, y: 8, duration: 0.4, delay: 0.4 });
        if (data.is_problem) gsap.fromTo(".tp-problem", { x: -6 }, { x: 0, duration: 0.6, delay: 0.5, ease: "elastic.out(1, 0.3)" });
        if (page.show_history) gsap.from(".tp-history li", { opacity: 0, x: -10, stagger: 0.06, duration: 0.3, delay: 0.5 });
    }
    return data;
}

/* ---------- public page ---------- */
async function initPublic() {
    const fromPath = decodeURIComponent(location.pathname.replace(/^\/track\/?/, ""));
    const fromQuery = new URLSearchParams(location.search).get("id");
    const trackingId = (fromPath || fromQuery || "").trim().toUpperCase();
    $("#track-input").value = trackingId;
    if (trackingId) renderTracking($("#tracking-root"), trackingId);
    else $("#tracking-root").innerHTML = `<div class="tracking-page">${emptyState("Track your parcel", "Enter your tracking ID above.", "", "package")}</div>`;
    $("#track-search").addEventListener("submit", (event) => {
        event.preventDefault();
        const id = $("#track-input").value.trim().toUpperCase();
        if (id) window.location.href = `/track/${encodeURIComponent(id)}`;
    });
}

/* ---------- composer (logged-in preview) ---------- */
async function initComposer() {
    const { initShell } = await import("../navigation.js");
    const { can } = await import("../auth.js");
    const user = await initShell("tracking-composer", "Tracking Composer");
    const canEdit = can(user, "manage_brands");
    const select = $("#composer-shipment");
    const form = $("#design-form");
    let shipments = [];
    let current = null;   // last public API response for the selected shipment

    const readForm = () => ({
        headline: form.elements.headline.value.trim() || DEFAULT_PAGE.headline,
        support_message: form.elements.support_message.value.trim() || null,
        layout: form.elements.layout.value,
        show_timeline: form.elements.show_timeline.checked,
        show_history: form.elements.show_history.checked,
        use_brand_colours: form.elements.use_brand_colours.checked,
    });
    const fillForm = (page) => {
        form.elements.headline.value = page.headline || "";
        form.elements.support_message.value = page.support_message || "";
        form.elements.layout.value = page.layout;
        ["show_timeline", "show_history", "use_brand_colours"].forEach((k) => { form.elements[k].checked = !!page[k]; });
        $("#design-counter").textContent = `${form.elements.headline.value.length} / 80`;
    };
    const preview = () => { if (current) renderTracking($("#tracking-root"), current.tracking_id, readForm(), current); };
    form.addEventListener("input", () => {
        $("#design-counter").textContent = `${form.elements.headline.value.length} / 80`;
        $$(".field--invalid", form).forEach((f) => f.classList.remove("field--invalid"));
        preview();
    });
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const shipment = shipments.find((s) => s.tracking_id === select.value);
        if (!canEdit || !shipment?.brand_id) return;
        try {
            await withLoading($("#design-save"), () => api.put(`/api/tracking-pages/${shipment.brand_id}`, readForm()), "Saving…");
            toast(`Saved. Every ${shipment.brand_name} tracking page now uses this design.`, "success");
            current = null;
            await refresh();
        } catch (error) { handleError(error, form); }
    });
    $("#design-reset").addEventListener("click", () => { fillForm(DEFAULT_PAGE); preview(); });
    if (!canEdit) $("#design-note").textContent = "Your role can preview but not change the page design.";

    async function refresh() {
        const id = select.value;
        const shipment = shipments.find((s) => s.tracking_id === id);
        $("#open-public").href = `/track/${encodeURIComponent(id)}`;
        history.replaceState(null, "", `?tracking=${encodeURIComponent(id)}`);
        const data = await renderTracking($("#tracking-root"), id);
        current = data;
        // Real `disabled` (not just CSS) so keyboard users cannot submit a design without a brand.
        const editable = canEdit && !!shipment?.brand_id;
        [...form.elements].forEach((el) => { el.disabled = !editable; });
        form.classList.toggle("is-disabled", !shipment?.brand_id);
        $("#design-brand").textContent = shipment?.brand_name ? `Design for every ${shipment.brand_name} tracking page.` : "This shipment has no brand, so there is no page design to edit.";
        if (data) {
            fillForm({ ...DEFAULT_PAGE, ...data.page });
            $("#composer-art-status").innerHTML = data.illustration.is_fallback
                ? `<div class="alert alert--warning">${icon("info")}<span>No approved illustration for “${escapeHtml(data.status_label)}”. Customers see the standard stage illustration in brand colours. <a href="/pages/approval-center.html">Review assets</a></span></div>`
                : `<div class="alert alert--success">${icon("check")}<span>Showing the latest approved illustration for “${escapeHtml(data.status_label)}”.${data.illustration.is_placeholder ? " (It is a development placeholder.)" : ""}</span></div>`;
        }
    }

    try {
        shipments = (await api.get("/api/shipments?per_page=100")).data;
        if (!shipments.length) {
            $("#tracking-root").innerHTML = emptyState("No shipments", "Create a shipment in the Journey Builder first.", '<a class="btn btn--primary" href="/pages/journey-builder.html">Journey Builder</a>', "package");
            return;
        }
        select.innerHTML = shipments.map((s) => `<option value="${escapeHtml(s.tracking_id)}">${escapeHtml(s.tracking_id)} — ${escapeHtml(s.status_label)} (${escapeHtml(s.brand_name || "no brand")})</option>`).join("");
        const requested = new URLSearchParams(location.search).get("tracking");
        if (requested && shipments.some((s) => s.tracking_id === requested)) select.value = requested;
        select.addEventListener("change", refresh);
        $$("[data-device]").forEach((chip) => chip.addEventListener("click", () => {
            $$("[data-device]").forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
            $("#device-frame").classList.toggle("is-mobile", chip.dataset.device === "mobile");
        }));
        $("#copy-link").addEventListener("click", (event) => copyToClipboard(`${location.origin}/track/${select.value}`, event.currentTarget));
        await refresh();
    } catch (error) { handleError(error); }
}

if (mode === "public") initPublic(); else initComposer();
