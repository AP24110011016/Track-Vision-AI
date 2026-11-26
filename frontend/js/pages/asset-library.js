/** Asset Library: filters, grid, details with metadata, evaluation, version and approval history. */
import { api } from "../api.js";
import {
    $, $$, confirmDialog, debounce, emptyState, escapeHtml, formatDateTime, formatScore, handleError, icon,
    loadBrands, loadEvents, openModal, placeholderBadge, statusBadge, toast,
} from "../common.js";
import { can } from "../auth.js";
import { canAnimate, stagger } from "../animations.js";
import { openViewer } from "../components/image-viewer.js";
import { initShell } from "../navigation.js";

const user = await initShell("asset-library", "Asset Library");
const state = { page: 1, view: "grid", events: [], assets: [] };

async function init() {
    const [brands, events] = await Promise.all([loadBrands(), loadEvents()]);
    $("#f-brand").insertAdjacentHTML("beforeend", brands.map((b) => `<option value="${b.id}">${escapeHtml(b.name)}</option>`).join(""));
    state.events = events.events;
    $("#f-event").insertAdjacentHTML("beforeend", events.events.map((e) => `<option value="${e.code}">${escapeHtml(e.label)}</option>`).join(""));
    const status = new URLSearchParams(location.search).get("status");
    if (status) $("#f-status").value = status;
    await load();
}

function query() {
    // "By stage" view loads up to 100 assets at once so each stage row can be filled.
    const params = new URLSearchParams({ page: state.view === "stages" ? 1 : state.page, per_page: state.view === "stages" ? 100 : 24 });
    new FormData($("#filters")).forEach((value, key) => { if (value) params.set(key, value); });
    return params;
}

async function load() {
    const grid = $("#asset-grid");
    grid.innerHTML = Array.from({ length: 8 }, () => '<div class="skeleton" style="aspect-ratio:1;border-radius:16px"></div>').join("");
    try {
        const body = await api.get(`/api/assets?${query()}`);
        $("#asset-total").textContent = `${body.meta.total} asset(s)`;
        if (!body.data.length) {
            grid.innerHTML = `<div style="grid-column:1/-1">${emptyState("No assets match", "Change the filters or generate new candidates.", '<a class="btn btn--primary" href="/pages/generation-studio.html">Generation Studio</a>', "grid")}</div>`;
            $("#pagination").innerHTML = "";
            return;
        }
        state.assets = body.data;
        if (canAnimate()) await window.gsap.to(grid, { opacity: 0, duration: 0.12 });
        if (state.view === "stages") {
            renderStages(grid, body.data);
            $("#pagination").innerHTML = "";
            return;
        }
        grid.classList.remove("is-stages");
        grid.innerHTML = body.data.map((a) => tileHtml(a)).join("");
        if (canAnimate()) window.gsap.to(grid, { opacity: 1, duration: 0.2 });
        stagger($$(".asset-tile"), { y: 14, each: 0.03 });
        $$(".asset-tile").forEach((tile) => tile.addEventListener("click", () => openAsset(Number(tile.dataset.id))));
        renderPagination(body.meta);
    } catch (error) {
        grid.innerHTML = '<div class="alert alert--error">Could not load assets.</div>';
        handleError(error);
    }
}

function renderPagination(meta) {
    if (meta.pages <= 1) { $("#pagination").innerHTML = ""; return; }
    $("#pagination").innerHTML = `
        <button class="btn btn--secondary btn--sm" data-page="${meta.page - 1}" ${meta.page <= 1 ? "disabled" : ""}>Previous</button>
        <span>Page ${meta.page} of ${meta.pages}</span>
        <button class="btn btn--secondary btn--sm" data-page="${meta.page + 1}" ${meta.page >= meta.pages ? "disabled" : ""}>Next</button>`;
    $$("#pagination button").forEach((b) => b.addEventListener("click", () => { state.page = Number(b.dataset.page); load(); }));
}

/** One gallery tile; metadata is revealed on hover or keyboard focus. */
function tileHtml(a) {
    return `
        <button class="asset-tile" data-id="${a.id}" aria-label="Open asset ${a.id}: ${escapeHtml(a.event_label)}, ${escapeHtml(a.brand_name)}, ${a.status.replace("_", " ")}">
            <div class="asset-tile__media">
                <img src="${a.image_url}" alt="" loading="lazy">
                <div class="asset-tile__flags">${statusBadge(a.status)}${placeholderBadge(a.is_placeholder)}</div>
                <div class="asset-tile__meta" aria-hidden="true">
                    <span>TVS <b>${formatScore(a.tvs_score)}</b>${a.tvs_is_provisional ? " prov." : ""}</span>
                    <span>seed ${a.seed ?? "—"}</span><span>${a.width}×${a.height}</span><span>v${a.current_version}${a.is_saved ? " · ★" : ""}</span>
                </div>
            </div>
            <div class="asset-tile__body">
                <strong>${escapeHtml(a.event_label)}</strong>
                <small>${escapeHtml(a.brand_name)} · ${formatDateTime(a.created_at)}</small>
            </div>
        </button>`;
}

/** Visual Universe "by stage": ten rows in journey order, showing coverage at a glance. */
function renderStages(grid, assets) {
    grid.classList.add("is-stages");
    grid.innerHTML = state.events.map((event) => {
        const rowAssets = assets.filter((a) => a.event_code === event.code);
        const approved = rowAssets.filter((a) => a.status === "approved").length;
        return `<section class="stage-row" aria-label="${escapeHtml(event.label)}">
            <header><span class="mono">${String(event.order).padStart(2, "0")}</span><strong>${escapeHtml(event.label)}</strong>
                <small>${rowAssets.length} asset${rowAssets.length === 1 ? "" : "s"} · ${approved} approved</small></header>
            <div class="stage-row__strip">${rowAssets.length ? rowAssets.map((a) => tileHtml(a)).join("")
                : `<p class="stage-row__empty">No assets for this stage yet. <a href="/pages/generation-studio.html">Generate one</a>.</p>`}</div>
        </section>`;
    }).join("");
    if (canAnimate()) {
        window.gsap.to(grid, { opacity: 1, duration: 0.2 });
        window.gsap.from(".stage-row", { opacity: 0, x: -16, stagger: 0.05, duration: 0.35 });
    }
    $$(".asset-tile").forEach((tile) => tile.addEventListener("click", () => openAsset(Number(tile.dataset.id))));
}

async function openAsset(id) {
    try {
        const [assetBody, versionsBody] = await Promise.all([api.get(`/api/assets/${id}`), api.get(`/api/assets/${id}/versions`)]);
        const a = assetBody.data;
        const job = a.job || {};
        const e = a.evaluation;
        const modal = openModal({
            title: `Asset #${a.id} — ${a.event_label}`, wide: true,
            body: `
                <div class="drawer-grid">
                    <div>
                        <img src="${a.image_url}" alt="${escapeHtml(a.event_label)} illustration${a.is_placeholder ? " (development placeholder, not AI-generated)" : ""}">
                        <button class="btn btn--secondary btn--sm mt-4" id="asset-fullscreen">${icon("zoom")} Fullscreen inspect</button>
                        <div class="row mt-4">${statusBadge(a.status)}${placeholderBadge(a.is_placeholder)}${a.is_saved ? '<span class="badge badge--neutral">Saved</span>' : ""}</div>
                        <h4 class="mt-4">Prompt</h4><div class="prompt-box">${escapeHtml(job.prompt)}</div>
                        <details class="mt-4"><summary class="text-sm">Negative prompt</summary><div class="prompt-box mt-4">${escapeHtml(job.negative_prompt || "—")}</div></details>
                    </div>
                    <div class="stack">
                        <div><h4>Generation metadata</h4><dl class="kv">
                            <dt>Brand</dt><dd>${escapeHtml(a.brand_name)}</dd>
                            <dt>Mode</dt><dd>${escapeHtml(job.mode)}</dd>
                            <dt>Model</dt><dd class="mono">${escapeHtml(job.model_id || "—")}</dd>
                            <dt>Model version</dt><dd class="mono">${escapeHtml(job.model_version || "not reported")}</dd>
                            <dt>Seed</dt><dd class="mono">${a.seed}</dd>
                            <dt>Guidance / steps</dt><dd>${job.guidance_scale} / ${job.inference_steps}</dd>
                            <dt>Dimensions</dt><dd>${a.width} × ${a.height}</dd>
                            <dt>Generation time</dt><dd>${job.generation_time_ms ? (job.generation_time_ms / 1000).toFixed(2) + " s (whole job)" : "—"}</dd>
                            <dt>Prompt version</dt><dd>${escapeHtml(job.prompt_version)}</dd>
                            <dt>Created</dt><dd>${formatDateTime(a.created_at)}</dd>
                        </dl></div>
                        <div><h4>Evaluation</h4>${e ? `<dl class="kv">
                            <dt>TVS</dt><dd><strong>${formatScore(e.tvs_score)}</strong>${e.tvs_is_provisional ? " (provisional)" : ""}</dd>
                            <dt>Brand colour (B)</dt><dd>${formatScore(e.brand_colour_score)}</dd>
                            <dt>Quality (Q)</dt><dd>${formatScore(e.quality_score)}</dd>
                            <dt>Event (E)</dt><dd>${formatScore(e.event_score)}</dd>
                            <dt>Human (H)</dt><dd>${formatScore(e.human_score)}</dd></dl>
                            <a class="btn btn--ghost btn--sm mt-4" href="/pages/visual-lab.html?asset=${a.id}">${icon("activity")} Open in Visual Lab</a>` : "<p class='text-muted text-sm'>Not evaluated.</p>"}</div>
                        <div><h4>Version history</h4>
                            <ol class="version-track" aria-label="Version timeline">${versionsBody.data.map((v) => `<li class="version-dot version-dot--${escapeHtml(v.change_type)}" title="v${v.version_number} ${escapeHtml(v.change_type)}"><span>v${v.version_number}</span></li>`).join("")}</ol>
                            <ul class="timeline-list" id="version-list">${versionsBody.data.map((v) => `<li><strong>v${v.version_number} · ${escapeHtml(v.change_type)}</strong> ${escapeHtml(v.note || "")}<time>${formatDateTime(v.created_at)}${v.created_by ? " · " + escapeHtml(v.created_by) : ""}</time></li>`).join("")}</ul></div>
                        <div><h4>Approval history</h4>${a.approvals.length ? `<ul class="timeline-list">${a.approvals.map((r) => `<li><strong>${escapeHtml(r.decision)}</strong> by ${escapeHtml(r.reviewer)} (${escapeHtml(r.previous_status)} → ${escapeHtml(r.new_status)})${r.reason ? `<br>“${escapeHtml(r.reason)}”` : ""}<time>${formatDateTime(r.created_at)}</time></li>`).join("")}</ul>` : '<p class="text-sm text-muted">No decisions yet.</p>'}</div>
                        <div class="row">
                            ${a.status === "pending_review" && can(user, "review_assets") ? `<a class="btn btn--primary btn--sm" href="/pages/approval-center.html?asset=${a.id}">Review in Approval Center</a>` : ""}
                            ${can(user, "delete_assets") && a.status !== "approved" ? '<button class="btn btn--danger btn--sm" id="delete-asset">Delete asset</button>' : ""}
                        </div>
                    </div>
                </div>`,
        });
        stagger($$("#version-list li", modal.element), { y: 8, each: 0.05, delay: 0.2 });
        stagger($$(".version-dot", modal.element), { y: 0, each: 0.08, delay: 0.1 });
        $("#asset-fullscreen", modal.element).addEventListener("click", () => openViewer([{
            src: a.image_url, title: `${a.event_label} · ${a.brand_name}${a.is_placeholder ? " · DEMO (not AI)" : ""}`,
            caption: job.prompt, palette: e?.details?.brand_colour?.image_palette || [] }]));
        $("#delete-asset", modal.element)?.addEventListener("click", async () => {
            if (!(await confirmDialog("Delete asset?", "The image file and its history will be permanently deleted.", "Delete", true))) return;
            try { await api.del(`/api/assets/${a.id}`); modal.close(); toast("Asset deleted.", "success"); load(); }
            catch (error) { handleError(error); }
        });
    } catch (error) { handleError(error); }
}

$("#filters").addEventListener("input", debounce(() => { state.page = 1; load(); }, 300));
$$("[data-view]").forEach((chip) => chip.addEventListener("click", () => {
    state.view = chip.dataset.view;
    $$("[data-view]").forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
    load();
}));
$("#filters").addEventListener("submit", (event) => { event.preventDefault(); state.page = 1; load(); });

try { await init(); } catch (error) { handleError(error); }
