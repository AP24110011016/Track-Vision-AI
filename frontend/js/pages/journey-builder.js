/** Journey Builder: shipment list, journey timeline, hub animation and event recording. */
import { api } from "../api.js";
import {
    $, $$, debounce, emptyState, escapeHtml, fillSelect, formData, formatDate, formatDateTime, handleError, icon,
    loadBrands, loadEvents, openModal, toast, withLoading,
} from "../common.js";
import { applyPermissions } from "../auth.js";
import { canAnimate, stagger, successCheck } from "../animations.js";
import { computeMilestones, milestoneListHtml, renderJourneySvg, stateLabel } from "../timeline.js";
import { initShell } from "../navigation.js";

const user = await initShell("journey-builder", "Journey Builder");
applyPermissions(user);

const state = { events: [], transitions: {}, shipments: [], current: null, hubTimeline: null, brands: [] };

async function init() {
    const [data, brands] = await Promise.all([loadEvents(), loadBrands()]);
    state.brands = brands;
    state.events = data.events;
    state.transitions = data.transitions;
    $("#ship-status").insertAdjacentHTML("beforeend", state.events.map((e) => `<option value="${e.code}">${escapeHtml(e.label)}</option>`).join(""));
    const statusParam = new URLSearchParams(location.search).get("status");   // from the dashboard world map
    if (statusParam) $("#ship-status").value = statusParam;
    await loadShipments();
}

async function loadShipments(selectId) {
    const params = new URLSearchParams({ per_page: 100 });
    if ($("#ship-search").value.trim()) params.set("q", $("#ship-search").value.trim());
    if ($("#ship-status").value) params.set("status", $("#ship-status").value);
    const body = await api.get(`/api/shipments?${params}`);
    state.shipments = body.data;
    $("#shipment-list").innerHTML = state.shipments.length ? state.shipments.map((s) => `
        <li><button class="shipment-item" data-id="${s.id}" aria-current="${state.current?.id === s.id}">
            <span class="mono">${escapeHtml(s.tracking_id)}</span>
            <small>${escapeHtml(s.status_label)} · ${escapeHtml(s.brand_name || "no brand")}${s.is_sample ? " · sample" : ""}</small>
        </button></li>`).join("") : '<li class="text-sm text-muted">No shipments found.</li>';
    $$(".shipment-item").forEach((b) => b.addEventListener("click", () => selectShipment(Number(b.dataset.id))));
    const target = selectId || Number(new URLSearchParams(location.search).get("shipment")) || state.current?.id || state.shipments[0]?.id;
    if (target) await selectShipment(target);
    else {
        $("#journey-main").innerHTML = `<div class="card">${emptyState("No shipments yet", "Create a shipment to build its journey.", "", "package")}</div>`;
    }
}

async function selectShipment(id) {
    try {
        const shipment = (await api.get(`/api/shipments/${id}`)).data;
        state.current = shipment;
        $$(".shipment-item").forEach((b) => b.setAttribute("aria-current", String(Number(b.dataset.id) === id)));
        history.replaceState(null, "", `?shipment=${id}`);
        let art = {};
        if (shipment.brand_id) {
            const assets = (await api.get(`/api/assets?brand_id=${shipment.brand_id}&status=approved&per_page=100`)).data;
            assets.forEach((a) => { if (!art[a.event_code]) art[a.event_code] = a; });
        }
        renderShipment(shipment, art);
    } catch (error) { handleError(error); }
}

function renderShipment(shipment, art) {
    const delivered = shipment.status === "delivered";
    $("#journey-header").innerHTML = `
        <div class="journey-head">
            <div>
                <div class="journey-head__id">${escapeHtml(shipment.tracking_id)}</div>
                <div class="row mt-4"><span class="badge ${delivered ? "badge--success" : shipment.status === "delivery_exception" ? "badge--error" : shipment.status === "delivery_delayed" ? "badge--warning" : "badge--neutral"}">${escapeHtml(shipment.status_label)}</span>
                ${shipment.is_sample ? '<span class="badge badge--neutral">Fictional sample</span>' : ""}</div>
            </div>
            <dl>
                <div><dt>Route</dt><dd>${escapeHtml(shipment.origin)} → ${escapeHtml(shipment.destination)}</dd></div>
                <div><dt>Current location</dt><dd>${icon("pin")} ${escapeHtml(shipment.current_location || "—")}</dd></div>
                <div><dt>ETA</dt><dd>${formatDate(shipment.estimated_delivery)}</dd></div>
                <div><dt>Brand</dt><dd>${escapeHtml(shipment.brand_name || "—")}</dd></div>
            </dl>
            <a class="btn btn--secondary btn--sm" href="/pages/tracking-composer.html?tracking=${encodeURIComponent(shipment.tracking_id)}">${icon("package")} Customer view</a>
        </div>
        <div id="delivered-banner"></div>`;
    $("#journey-header dd svg")?.setAttribute("style", "width:14px;height:14px;display:inline;vertical-align:-2px");

    const milestones = computeMilestones(state.events, shipment.events.map((e) => e.event_code), shipment.status);
    renderJourneySvg($("#journey-svg"), milestones);
    const brand = shipment.brand_id ? state.brands.find((b) => b.id === shipment.brand_id) : null;
    const palette = brand?.palette ? { primary: brand.palette.primary, secondary: brand.palette.secondary, accent: brand.palette.accent } : {};
    $("#milestones").innerHTML = milestoneListHtml(milestones, art, palette);
    bindMilestones(shipment, milestones, art);
    revealMilestones();

    if (delivered) {
        $("#delivered-banner").innerHTML = '<div class="delivered-banner mt-4"><span id="delivered-check"></span> Delivery confirmed by a recorded "delivered" event.</div>';
        successCheck($("#delivered-check"));
    }
    if (["delivery_delayed", "delivery_exception"].includes(shipment.status) && canAnimate()) {
        window.gsap.fromTo("#journey-header", { x: -5 }, { x: 0, duration: 0.6, ease: "elastic.out(1, 0.3)" });
    }

    updateHub(shipment.status === "arrived_at_facility");

    $("#history").innerHTML = [...shipment.events].reverse().map((e) => `
        <li><strong>${escapeHtml(e.label)}</strong>${e.location ? " — " + escapeHtml(e.location) : ""}
        ${e.source === "simulated_webhook" ? ' <span class="badge badge--neutral">simulated webhook</span>' : ""}${e.source === "seed" ? ' <span class="badge badge--neutral">sample</span>' : ""}
        <time datetime="${e.occurred_at}">${formatDateTime(e.occurred_at)}</time>${e.note ? `<small>${escapeHtml(e.note)}</small>` : ""}</li>`).join("");

    const allowed = state.transitions[shipment.status] || [];
    const select = $("#ev-code");
    if (allowed.length) {
        fillSelect(select, state.events.filter((e) => allowed.includes(e.code)), "code", (e) => e.label);
        select.disabled = false;
        $("#event-form button[type=submit]").disabled = false;
        $("#ev-hint").textContent = "Only transitions allowed from the current status are listed.";
    } else {
        select.innerHTML = "<option>No further events</option>";
        select.disabled = true;
        $("#event-form button[type=submit]").disabled = true;
        $("#ev-hint").textContent = "This shipment is delivered; its journey is complete.";
    }
}

/** Interactive milestone cards: open one to see its verified event data and art source. */
function bindMilestones(shipment, milestones, art) {
    $$(".milestone__button").forEach((button) => button.addEventListener("click", () => {
        const code = button.dataset.code;
        const open = button.getAttribute("aria-expanded") === "true";
        $$(".milestone__button").forEach((b) => b.setAttribute("aria-expanded", "false"));
        $("#milestone-detail")?.remove();
        if (open) return;
        button.setAttribute("aria-expanded", "true");
        const m = milestones.find((x) => x.code === code);
        const events = shipment.events.filter((e) => e.event_code === code);
        const a = art[code];
        const detail = document.createElement("li");
        detail.id = "milestone-detail";
        detail.className = "milestone-detail";
        detail.innerHTML = `
            <div><strong>${m.order}. ${escapeHtml(m.label)}</strong> — ${stateLabel(m.state)}</div>
            ${events.length ? `<ul>${events.map((e) => `<li>${formatDateTime(e.occurred_at)}${e.location ? " · " + escapeHtml(e.location) : ""} <span class="badge badge--neutral badge--plain">${escapeHtml(e.source.replace("_", " "))}</span></li>`).join("")}</ul>`
                : '<p class="text-sm text-muted">No recorded event for this stage on this shipment.</p>'}
            <p class="text-sm">Illustration: ${a ? `approved asset #${a.id}${a.is_placeholder ? " (demo image, not AI)" : ""} — <a href="/pages/asset-library.html">view in library</a>`
                : `standard stage art — <a href="/pages/generation-studio.html">generate one</a> and get it approved to replace it.`}</p>`;
        button.closest(".milestone").after(detail);
        if (canAnimate()) window.gsap.from(detail, { opacity: 0, y: -8, duration: 0.25 });
    }));
}

/** Scroll-based progression: milestone cards appear in journey order as they enter the viewport. */
function revealMilestones() {
    const cards = $$("#milestones .milestone");
    if (!canAnimate() || !window.ScrollTrigger) return;
    window.gsap.from(cards, { opacity: 0, y: 18, stagger: 0.06, duration: 0.4, ease: "power2.out",
        scrollTrigger: { trigger: "#milestones", start: "top 85%", once: true } });
}

/** Conveyor belt + smart sorting animation (decorative). */
function updateHub(active) {
    const scene = $("#hub-scene");
    scene.classList.toggle("is-active", active);
    $("#hub-state").textContent = active ? "parcel at facility" : "idle";
    state.hubTimeline?.kill();
    const boxes = $$(".hub-box", scene);
    if (!active || !canAnimate()) {
        boxes.forEach((b, i) => b.setAttribute("transform", `translate(${40 + i * 70} 0)`));
        return;
    }
    const gsap = window.gsap;
    const tl = gsap.timeline({ repeat: -1 });
    boxes.forEach((box, i) => {
        const laneB = box.dataset.lane === "b";
        tl.fromTo(box, { x: -30, y: 0, opacity: 1 }, { x: 230, duration: 1.6, ease: "none" }, i * 0.9)
          .to(box, laneB ? { x: 360, y: -55, duration: 0.8, ease: "power1.in" } : { x: 420, duration: 0.8, ease: "none" }, ">")
          .set(box, { opacity: 0 });
    });
    tl.to(".sorter-arm", { rotation: 18, transformOrigin: "240px 40px", duration: 0.25, yoyo: true, repeat: 1 }, 1.4);
    state.hubTimeline = tl;
}

$("#event-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = formData(event.target);
    if (!data.occurred_at) delete data.occurred_at;
    try {
        await withLoading(event.submitter, () => api.post(`/api/shipments/${state.current.id}/events`, data), "Saving…");
        event.target.reset();
        toast("Event recorded.", "success");
        await loadShipments(state.current.id);
    } catch (error) { handleError(error, event.target); }
});

$("#new-shipment-btn").addEventListener("click", async () => {
    const [brands, settingsBody] = await Promise.all([loadBrands(), api.get("/api/settings")]);
    const defaultBrand = settingsBody.data.settings.default_brand_id;
    const form = document.createElement("form");
    form.className = "form-grid";
    form.noValidate = true;
    form.innerHTML = `
        <div class="field"><label for="ns-origin">Origin<span class="required-mark">*</span></label><input class="input" id="ns-origin" name="origin" required><span class="field-error"></span></div>
        <div class="field"><label for="ns-dest">Destination<span class="required-mark">*</span></label><input class="input" id="ns-dest" name="destination" required><span class="field-error"></span></div>
        <div class="field"><label for="ns-brand">Brand</label><select class="select" id="ns-brand" name="brand_id"><option value="">No brand</option>${brands.map((b) => `<option value="${b.id}" ${b.id === defaultBrand ? "selected" : ""}>${escapeHtml(b.name)}</option>`).join("")}</select><span class="field-error"></span></div>
        <div class="field"><label for="ns-eta">Estimated delivery</label><input class="input" type="date" id="ns-eta" name="estimated_delivery"><span class="field-error"></span></div>
        <div class="field"><label for="ns-tid">Tracking ID (optional)</label><input class="input mono" id="ns-tid" name="tracking_id" placeholder="auto-generated"><span class="field-error"></span></div>
        <div class="field"><label for="ns-rname">Recipient name (private)</label><input class="input" id="ns-rname" name="recipient_name"><span class="field-error"></span></div>
        <div class="field span-2"><label for="ns-remail">Recipient email (private)</label><input class="input" type="email" id="ns-remail" name="recipient_email"><span class="hint">Never shown on the public tracking page.</span><span class="field-error"></span></div>`;
    openModal({
        title: "New shipment", body: form, wide: true,
        actions: [
            { label: "Cancel", onClick: (close) => close() },
            { label: "Create shipment", className: "btn--primary", onClick: async (close, button) => {
                const data = formData(form);
                const chosenBrand = data.brand_id;
                Object.keys(data).forEach((k) => { if (data[k] === "") delete data[k]; });
                // send null explicitly so "No brand" is respected (otherwise the workspace default applies)
                data.brand_id = chosenBrand ? Number(chosenBrand) : null;
                try {
                    const body = await withLoading(button, () => api.post("/api/shipments", data), "Creating…");
                    close();
                    toast(`Shipment ${body.data.tracking_id} created.`, "success");
                    await loadShipments(body.data.id);
                } catch (error) { handleError(error, form); }
            } },
        ],
    });
});

$("#ship-search").addEventListener("input", debounce(() => loadShipments(), 300));
$("#ship-status").addEventListener("change", () => loadShipments());

try { await init(); } catch (error) { handleError(error); }
