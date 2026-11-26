/** Visual Intelligence Lab: per-asset metrics, human ratings, consistency charts and ranking agreement. */
import { api } from "../api.js";
import {
    $, $$, emptyState, escapeHtml, fillSelect, formatDateTime, formatScore, handleError, icon, loadBrands,
    placeholderBadge, statusBadge, toast, withLoading,
} from "../common.js";
import { applyPermissions } from "../auth.js";
import { animateScoreRing, canAnimate, progressTo, stagger } from "../animations.js";
import { barChart, CHART_COLOURS, scatterChart } from "../charts.js";
import { initShell } from "../navigation.js";

const user = await initShell("visual-lab", "Visual Intelligence Lab");
applyPermissions(user);

const state = { brands: [], assets: [], current: null };

async function init() {
    state.brands = await loadBrands();
    if (!state.brands.length) {
        $("#detail-empty").innerHTML = emptyState("No brands yet", "Create a brand and generate assets to evaluate them.", "", "activity");
        return;
    }
    fillSelect($("#lab-brand"), state.brands, "id", (b) => b.name);
    renderStars();
    const assetParam = Number(new URLSearchParams(location.search).get("asset"));
    if (assetParam) {
        try {
            const asset = (await api.get(`/api/assets/${assetParam}`)).data;
            $("#lab-brand").value = asset.brand_id;
        } catch { /* ignore: asset may be gone */ }
    }
    await loadBrand(assetParam);
}

async function loadBrand(selectAssetId) {
    const brandId = Number($("#lab-brand").value);
    const [assets] = await Promise.all([api.get(`/api/assets?brand_id=${brandId}&per_page=60&sort=newest`)]);
    state.assets = assets.data;
    $("#asset-picker").innerHTML = state.assets.length ? state.assets.map((a) => `
        <button class="asset-pick" data-id="${a.id}" aria-pressed="false" aria-label="Asset ${a.id}, ${escapeHtml(a.event_label)}, TVS ${formatScore(a.tvs_score)}">
            <img src="${a.image_url}" alt="" loading="lazy"><span>${formatScore(a.tvs_score)}</span>
        </button>`).join("") : `<p class="text-sm text-muted">No assets for this brand yet.</p>`;
    $$(".asset-pick").forEach((b) => b.addEventListener("click", () => selectAsset(Number(b.dataset.id))));
    fillSelect($("#compare-select"), state.assets, "id", (a) => `#${a.id} ${a.event_label}`);
    const first = state.assets.find((a) => a.id === selectAssetId) || state.assets[0];
    if (first) await selectAsset(first.id);
    else {
        $("#detail").classList.add("hidden");
        $("#detail-empty").classList.remove("hidden");
        $("#detail-empty").innerHTML = emptyState("Nothing to evaluate", "Generate candidates in the Generation Studio first.", '<a class="btn btn--primary" href="/pages/generation-studio.html">Open Generation Studio</a>', "activity");
    }
    loadCharts(brandId);
}

async function selectAsset(id) {
    $$(".asset-pick").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.id) === id)));
    try {
        const asset = (await api.get(`/api/assets/${id}`)).data;
        state.current = asset;
        history.replaceState(null, "", `?asset=${id}`);
        $("#detail-empty").classList.add("hidden");
        $("#detail").classList.remove("hidden");
        renderAsset(asset, asset.evaluation);
    } catch (error) { handleError(error); }
}

function renderAsset(asset, evaluation) {
    $("#d-image").src = asset.image_url;
    $("#d-image").alt = `${asset.event_label} illustration${asset.is_placeholder ? " (development placeholder)" : ""}`;
    $("#d-badges").innerHTML = statusBadge(asset.status) + placeholderBadge(asset.is_placeholder);
    $("#d-meta").innerHTML = `
        <dt>Event</dt><dd>${escapeHtml(asset.event_label)}</dd>
        <dt>Model</dt><dd class="mono text-xs">${escapeHtml(asset.job?.model_id || "—")}</dd>
        <dt>Seed</dt><dd class="mono">${asset.seed ?? "—"}</dd>
        <dt>Size</dt><dd>${asset.width} × ${asset.height}</dd>
        <dt>Evaluated</dt><dd>${formatDateTime(evaluation?.created_at)}</dd>`;
    if (!evaluation) {
        $("#rules").innerHTML = "<li>Not evaluated yet.</li>";
        return;
    }
    animatePipeline();
    animateScoreRing($("#score-ring"), evaluation.tvs_score);
    $$("[data-meter]").forEach((bar) => progressTo(bar, evaluation[bar.dataset.meter] ?? 0));
    $$("[data-out]").forEach((out) => { out.textContent = formatScore(evaluation[out.dataset.out]); });
    $("#tvs-note").innerHTML = evaluation.tvs_is_provisional
        ? "<strong>Provisional:</strong> missing human ratings, so weights are re-normalised over the available components. TVS = 0.35B + 0.25Q + 0.20E + 0.20H."
        : "TVS = 0.35B + 0.25Q + 0.20E + 0.20H (initial hypothesis weights, not proven optimal).";

    const details = evaluation.details || {};
    const brand = details.brand_colour;
    $("#colour-compare").innerHTML = brand ? `
        ${brand.per_colour.map((c) => `
            <div class="colour-pair">
                <span class="colour-pair__chip"><i style="background:${c.brand_hex}"></i><span><b>${c.brand_hex}</b><small>brand</small></span></span>
                <span aria-hidden="true">→</span>
                <span class="colour-pair__chip"><i style="background:${c.nearest_image_hex}"></i><span><b>${c.nearest_image_hex}</b><small>in image</small></span></span>
                <span class="colour-pair__de mono text-xs" title="Lab colour distance: lower is closer">ΔE ${c.delta_e}</span>
            </div>`).join("")}
        <p class="text-xs text-muted">Palette closeness ${formatScore(brand.palette_closeness)} · coverage ${(brand.coverage_fraction * 100).toFixed(1)}% of pixels within ΔE 25 · histogram similarity to references ${formatScore(evaluation.histogram_similarity)} · consistency with other assets ${formatScore(evaluation.colour_consistency)}</p>
        <p class="label mt-4">Image palette (k-means, 6 colours)</p>
        <div class="image-palette">${brand.image_palette.map((c) => `<span style="background:${c.hex};flex:${c.percentage}" title="${c.hex} ${c.percentage}%"></span>`).join("")}</div>`
        : '<p class="text-sm text-muted">The brand has no palette, so colour similarity was not computed.</p>';
    stagger($$("#colour-compare .colour-pair"), { y: 6 });

    const quality = details.quality || {};
    const rules = [
        { ok: evaluation.file_valid, text: "File is a valid, decodable image", value: evaluation.file_valid ? "valid" : "invalid" },
        { ok: (quality.resolution_score ?? 0) >= 100, text: "Resolution: shorter side ≥ 512 px", value: `${evaluation.width}×${evaluation.height}` },
        { ok: (quality.aspect?.score ?? 0) >= 100, text: `Aspect ratio close to ${quality.aspect?.closest_standard || "a standard ratio"}`, value: evaluation.aspect_ratio },
        { ok: (quality.sharpness?.score ?? 0) >= 60, text: "Sharpness (variance of Laplacian)", value: evaluation.sharpness_variance },
        ...(details.event_rules || []).map((r) => ({ ok: r.passed, text: r.description, value: r.value })),
    ];
    $("#rules").innerHTML = rules.map((r) => `<li>${icon(r.ok ? "check" : "alert", r.ok ? "ok" : "fail")}<span>${escapeHtml(r.text)}</span><span class="mono text-xs">${escapeHtml(String(r.value ?? "—"))}</span></li>`).join("");
    stagger($$("#rules li"), { y: 6, each: 0.04 });

    setStars("brand", evaluation.human_brand_rating);
    setStars("event", evaluation.human_event_rating);
    const other = state.assets.find((a) => a.id !== asset.id);
    if (other) $("#compare-select").value = other.id;
    updateBeforeAfter();
}

/** Visual Evaluation Pipeline: step highlight + a dot travelling along the line. */
function animatePipeline() {
    const steps = $$("#pipeline li");
    $("#pipeline-state").textContent = "evaluated";
    if (!canAnimate()) { steps.forEach((s) => s.classList.add("is-done")); return; }
    steps.forEach((s) => s.classList.remove("is-done", "is-active"));
    const tl = window.gsap.timeline();
    steps.forEach((step, i) => {
        tl.call(() => { step.classList.add("is-active"); }, null, i * 0.18)
          .call(() => { step.classList.remove("is-active"); step.classList.add("is-done"); }, null, i * 0.18 + 0.16);
    });
    tl.fromTo("#flow-dot", { attr: { cx: 0 } }, { attr: { cx: 1000 }, duration: steps.length * 0.18, ease: "none" }, 0);
}

function renderStars() {
    ["brand", "event"].forEach((kind) => {
        const fieldset = $(`#${kind}-stars`);
        fieldset.insertAdjacentHTML("beforeend", [1, 2, 3, 4, 5].map((n) => `<input type="radio" id="${kind}-${n}" name="${kind}_rating" value="${n}"><label for="${kind}-${n}">${n}</label>`).join(""));
    });
}

function setStars(kind, value) {
    $$(`input[name="${kind}_rating"]`).forEach((input) => { input.checked = Number(input.value) === value; });
}

$("#rating-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const brandRating = $('input[name="brand_rating"]:checked')?.value;
    const eventRating = $('input[name="event_rating"]:checked')?.value;
    if (!brandRating || !eventRating) { toast("Choose both ratings.", "error"); return; }
    try {
        const evaluation = (await withLoading(event.submitter, () => api.post(`/api/assets/${state.current.id}/ratings`,
            { brand_rating: Number(brandRating), event_rating: Number(eventRating) }), "Saving…")).data;
        toast("Human rating saved. TVS updated.", "success");
        renderAsset(state.current, evaluation);
        loadCharts(Number($("#lab-brand").value));
    } catch (error) { handleError(error); }
});

$("#reevaluate-btn").addEventListener("click", async (event) => {
    $("#pipeline-state").textContent = "running";
    try {
        const evaluation = (await withLoading(event.currentTarget, () => api.post(`/api/assets/${state.current.id}/evaluate`), "Evaluating…")).data;
        renderAsset(state.current, evaluation);
        toast("Evaluation complete.", "success");
    } catch (error) { handleError(error); }
});

function updateBeforeAfter() {
    const otherId = Number($("#compare-select").value);
    const other = state.assets.find((a) => a.id === otherId);
    $("#ba-left").src = state.current.image_url;
    $("#ba-right").src = other ? other.image_url : state.current.image_url;
    setSlider($("#ba-range").value);
}
function setSlider(value) { $("#ba-top").style.clipPath = `inset(0 0 0 ${value}%)`; $("#ba-handle").style.left = `${value}%`; }
$("#ba-range").addEventListener("input", (e) => setSlider(e.target.value));
$("#compare-select").addEventListener("change", updateBeforeAfter);
$("#lab-brand").addEventListener("change", () => loadBrand());

async function loadCharts(brandId) {
    try {
        const [consistency, agreement, experiments] = await Promise.all([
            api.get(`/api/evaluation/brands/${brandId}/consistency`),
            api.get(`/api/evaluation/ranking-agreement?brand_id=${brandId}`),
            api.get("/api/experiments"),
        ]);
        const rows = consistency.data.events;
        if (rows.some((r) => r.asset_count)) {
            barChart($("#consistency-chart"), rows.map((r) => r.event_label.replace("Arrived at sorting facility", "At facility").replace("Successfully delivered", "Delivered")), [
                { label: "Mean TVS", data: rows.map((r) => r.mean_tvs), color: CHART_COLOURS.sageDark },
                { label: "Colour consistency", data: rows.map((r) => r.mean_consistency), color: CHART_COLOURS.lavender },
            ], { scales: { y: { min: 0, max: 100, grid: { color: CHART_COLOURS.grid } }, x: { ticks: { maxRotation: 50, minRotation: 30, font: { size: 10 } }, grid: { display: false } } } });
        }
        const a = agreement.data;
        $("#rho").textContent = a.spearman_rho === null ? "ρ pending" : `ρ = ${a.spearman_rho}`;
        $("#agreement-note").textContent = `${a.n} human-rated asset(s). ${a.note}`;
        if (a.pairs.length) scatterChart($("#agreement-chart"), a.pairs.map((p) => ({ x: p.automatic, y: p.human })), "Automatic score (B, Q, rules)", "Human score");
        renderExperiments(experiments.data);
    } catch (error) { handleError(error); }
}

function renderExperiments(data) {
    if (!data.summary.length) {
        $("#experiments").innerHTML = `<div class="alert alert--info">${icon("info")}<span>No experiments recorded yet. Results are <strong>pending</strong>. Run <code>python experiments/run_experiment.py --help</code> and follow docs/experiments.md. No results are shown until they exist.</span></div>`;
        return;
    }
    $("#experiments").innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Experiment</th><th>Variant</th><th>n</th><th>Mean brand colour</th><th>Mean consistency</th><th>Mean quality</th><th>Human brand / event (1-5)</th><th>Data</th></tr></thead><tbody>
        ${data.summary.map((r) => `<tr><td class="mono">${escapeHtml(r.experiment_key)}</td><td>${escapeHtml(r.variant)}</td><td>${r.n}</td><td>${formatScore(r.brand_colour)}</td><td>${formatScore(r.consistency)}</td><td>${formatScore(r.quality)}</td><td>${r.n_human_rated ? `${formatScore(r.human_brand)} / ${formatScore(r.human_event)} (n=${r.n_human_rated})` : "pending"}</td><td>${r.is_placeholder ? '<span class="badge badge--placeholder badge--plain">pipeline check only</span>' : '<span class="badge badge--success">diffusion output</span>'}</td></tr>`).join("")}
        </tbody></table></div>`;
}

try { await init(); } catch (error) { handleError(error); }
