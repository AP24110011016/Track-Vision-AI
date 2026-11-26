/**
 * Generation Studio.
 * Job status is polled from GET /api/generation/jobs/{id} - the UI only shows
 * states the backend actually reports (queued / running / completed / failed).
 * There is no fake percentage progress.
 */
import { api } from "../api.js";
import {
    $, $$, emptyState, escapeHtml, fillSelect, formatDateTime, formatScore, handleError, icon, loadBrands, loadEvents,
    placeholderBadge, statusBadge, toast, withLoading,
} from "../common.js";
import { applyPermissions, can } from "../auth.js";
import { canAnimate, generativeReveal, stagger } from "../animations.js";
import { openViewer } from "../components/image-viewer.js";
import { initShell } from "../navigation.js";

const user = await initShell("generation-studio", "Generation Studio");
applyPermissions(user);
$$("[data-icon]").forEach((el) => { el.innerHTML = icon(el.dataset.icon); });

const POLL_MS = 1500;
const state = { config: null, currentJob: null, pollTimer: null, promptEdited: false, compare: [], startedAt: null, promptOptions: null, candidates: [], brandPalette: [] };

/* ---------- setup ---------- */
async function init() {
    const [config, brands, events, settings] = await Promise.all([
        api.get("/api/generation/config"), loadBrands(), loadEvents(), api.get("/api/settings"),
    ]);
    state.config = config.data;
    renderModeBanner();
    if (!can(user, "create_generation")) $("#role-note").textContent = "Your role can view jobs but not create them.";

    if (!brands.length) {
        $("#job-card").innerHTML = emptyState("No brands yet", "Create a brand first.", '<a class="btn btn--primary" href="/pages/brand-studio.html">Open Brand Studio</a>', "palette");
    }
    fillSelect($("#g-brand"), brands, "id", (b) => b.name);
    fillSelect($("#g-event"), events.events, "code", (e) => `${e.order}. ${e.label}`);

    const defaults = settings.data.settings;
    setRange("#g-guidance", defaults.default_guidance_scale);
    setRange("#g-steps", defaults.default_inference_steps);
    setRange("#g-count", defaults.default_num_candidates);

    // Deep links such as ?brand=2&event=delivered (used by the dashboard's "next steps").
    const params = new URLSearchParams(location.search);
    if (brands.some((b) => String(b.id) === params.get("brand"))) $("#g-brand").value = params.get("brand");
    if (events.events.some((e) => e.code === params.get("event"))) $("#g-event").value = params.get("event");

    // Prefill from the Event Translator, if the user came from there.
    const pending = JSON.parse(sessionStorage.getItem("trackvision.pendingPrompt") || "null");
    if (pending) {
        $("#g-brand").value = pending.brand_id;
        $("#g-event").value = pending.event_code;
        $("#g-art").value = pending.art_direction || "";
        state.promptOptions = pending.prompt_options || null;   // Prompt Architect blocks; cleared if brand or stage changes here
        sessionStorage.removeItem("trackvision.pendingPrompt");
    }
    await onBrandChange();
    if (pending?.prompt) { $("#g-prompt").value = pending.prompt; state.promptEdited = true; markPromptEdited(); }
    await loadHistory();
    const jobParam = Number(params.get("job"));
    if (jobParam) openJob(jobParam);
}

function renderModeBanner() {
    const c = state.config;
    $("#mode-banner").innerHTML = c.mode === "placeholder"
        ? `<div class="alert alert--warning" style="margin-bottom:1.5rem">${icon("info")}<span><strong>DEMO MODE — simulated images.</strong> No GPU service is connected, so images are simple labelled drawings made with Pillow to test the workflow. They are <strong>not</strong> AI-generated. Connect the Colab notebook for real inference (docs/generation-setup.md).</span></div>`
        : `<div class="alert alert--info" style="margin-bottom:1.5rem">${icon("sparkle")}<span><strong>Real inference mode.</strong> Requests go to the configured GPU diffusion service${c.configured_model_id ? ` (configured model: <code>${escapeHtml(c.configured_model_id)}</code>)` : ""}. The model ID stored on each job is the one the service reports.</span></div>`;
}

function setRange(selector, value) {
    const input = $(selector);
    input.value = value;
    input.nextElementSibling.textContent = value;
    input.addEventListener("input", () => { input.nextElementSibling.textContent = input.value; });
}

async function onBrandChange() {
    const brandId = Number($("#g-brand").value);
    if (!brandId) return;
    try {
        const body = await api.get(`/api/generation/brand-preview/${brandId}`);
        const brand = body.data.brand;
        $("#ref-strip").innerHTML = brand.references.length
            ? brand.references.slice(0, 6).map((r) => `<img src="${r.url}" alt="Reference ${escapeHtml(r.display_name)}" loading="lazy">`).join("")
            : '<p class="gen-muted text-sm">No reference images.</p>';
        const p = brand.palette || {};
        state.brandPalette = [p.primary, p.secondary, p.accent].filter(Boolean);
        $("#palette-strip").innerHTML = [p.primary, p.secondary, p.accent].filter(Boolean).map((c) => `<span style="background:${c}" title="${c}"></span>`).join("");
        if (canAnimate()) window.gsap.from("#ref-strip img", { opacity: 0, scale: 0.9, stagger: 0.05, duration: 0.3 });
    } catch (error) { handleError(error); }
    if (!state.promptEdited) await rebuildPrompt();
    loadRevisions();
}

async function rebuildPrompt() {
    const payload = { brand_id: Number($("#g-brand").value), event_code: $("#g-event").value, art_direction: $("#g-art").value };
    if (state.promptOptions) payload.prompt_options = state.promptOptions;
    try {
        const body = await api.post("/api/prompts/build", payload);
        $("#g-prompt").value = body.data.prompt;
        state.promptEdited = false;
        $("#prompt-hint").textContent = `Built from Brand DNA (prompt ${body.data.prompt_version}, ~${body.data.token_estimate} tokens).`;
        clearPromptError();
    } catch (error) {
        $("#g-prompt").value = "";
        showPromptError(error.fields ? Object.values(error.fields).join(" ") : error.message);
    }
}

function markPromptEdited() { $("#prompt-hint").textContent = "Edited prompt: it will be re-checked by the server (visual wording only)."; }
function showPromptError(message) { const f = $("#g-prompt").closest(".field"); f.classList.add("field--invalid"); f.querySelector(".field-error").textContent = message; }
function clearPromptError() { const f = $("#g-prompt").closest(".field"); f.classList.remove("field--invalid"); f.querySelector(".field-error").textContent = ""; }

$("#g-brand").addEventListener("change", () => { state.promptEdited = false; state.promptOptions = null; onBrandChange(); });
$("#g-event").addEventListener("change", () => { state.promptEdited = false; state.promptOptions = null; rebuildPrompt(); loadRevisions(); });
$("#g-art").addEventListener("change", () => { if (!state.promptEdited) rebuildPrompt(); });
$("#g-prompt").addEventListener("input", () => { state.promptEdited = true; markPromptEdited(); });
$("#rebuild-prompt").addEventListener("click", rebuildPrompt);
$("#random-seed").addEventListener("click", () => { $("#g-seed").value = Math.floor(Math.random() * 4294967295); });

/* ---------- submit ---------- */
$("#gen-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.target;
    const [width, height] = $("#g-size").value.split("x").map(Number);
    const payload = {
        brand_id: Number($("#g-brand").value),
        event_code: $("#g-event").value,
        art_direction: $("#g-art").value,
        guidance_scale: Number($("#g-guidance").value),
        inference_steps: Number($("#g-steps").value),
        num_candidates: Number($("#g-count").value),
        width, height,
        manual_import: $("#g-manual").checked,
    };
    if ($("#g-seed").value.trim()) payload.seed = Number($("#g-seed").value.trim());
    if (state.promptEdited) payload.prompt = $("#g-prompt").value;
    else if (state.promptOptions) payload.prompt_options = state.promptOptions;
    const button = $("#generate-btn");
    button.classList.add("is-busy");
    try {
        const body = await withLoading(button, () => api.post("/api/generation/jobs", payload), "Submitting…");
        $("#candidates").innerHTML = "";
        state.startedAt = Date.now();
        showJob(body.data);
        loadHistory();
        loadRevisions();
    } catch (error) {
        handleError(error, form);
        if (error.fields?.prompt) showPromptError(error.fields.prompt);
    } finally {
        button.classList.remove("is-busy");
    }
});

/* ---------- job status ---------- */
/**
 * Job progress: queued → running → <final>. The final step shows the real outcome
 * (completed / failed / cancelled) instead of listing "completed" next to a failure.
 */
function stepsHtml(job) {
    const ended = ["completed", "failed", "cancelled"].includes(job.status);
    const final = ended ? job.status : "completed";
    // A cancelled job never started running.
    const ranRunning = job.status === "completed" || job.status === "failed";
    const steps = [
        { label: "queued", cls: job.status === "queued" ? "is-active" : "is-done" },
        { label: "running", cls: job.status === "running" ? "is-active" : ranRunning ? "is-done" : (job.status === "cancelled" ? "is-skipped" : "") },
        { label: final, cls: !ended ? "" : job.status === "completed" ? "is-done" : "is-failed" },
    ];
    return `<ol class="job-steps" aria-label="Job progress">${steps.map((step) =>
        `<li class="${step.cls}">${step.cls === "is-done" ? "✓ " : step.cls === "is-failed" ? "✕ " : ""}${step.label}</li>`).join('<li class="job-steps__arrow" aria-hidden="true">→</li>')}</ol>`;
}

function showJob(job) {
    state.currentJob = job;
    clearTimeout(state.pollTimer);
    const elapsed = state.startedAt && ["queued", "running"].includes(job.status) ? ` · ${Math.round((Date.now() - state.startedAt) / 1000)} s since submit` : "";
    const waitingImport = job.mode === "manual_import" && job.status === "queued";
    $("#job-card").innerHTML = `
        <div class="job-status">
            <h3 style="margin:0">Job #${job.id} · ${escapeHtml(job.event_label)}</h3>
            ${statusBadge(job.status)} ${placeholderBadge(job.is_placeholder)}
            ${["queued", "running"].includes(job.status) && !waitingImport ? '<span class="spinner" aria-hidden="true"></span>' : ""}
        </div>
        ${stepsHtml(job)}
        <p class="gen-muted text-sm" role="status">${statusMessage(job)}${elapsed}</p>
        ${job.error_message ? `<div class="alert alert--error">${icon("alert")}<span>${escapeHtml(job.error_message)}</span></div>` : ""}
        <div class="job-meta">model: ${escapeHtml(job.model_id || "(reported after generation)")}${job.model_version ? " @ " + escapeHtml(job.model_version) : ""}
            · seed ${job.seed} · steps ${job.inference_steps} · guidance ${job.guidance_scale} · ${job.width}×${job.height}
            ${job.generation_time_ms ? ` · ${(job.generation_time_ms / 1000).toFixed(2)} s generation` : ""} · prompt ${escapeHtml(job.prompt_version)}</div>
        <div class="row" data-requires="create_generation">
            ${job.status === "failed" ? '<button class="btn btn--ai btn--sm" id="retry-btn">Retry (same seed)</button>' : ""}
            ${job.status === "completed" ? '<button class="btn btn--ai btn--sm" id="regen-btn">Regenerate (new seed)</button>' : ""}
            ${job.status === "queued" ? '<button class="btn btn--ghost btn--sm" id="cancel-btn">Cancel</button>' : ""}
        </div>`;
    applyPermissions(user, $("#job-card"));
    $("#retry-btn")?.addEventListener("click", (e) => retry(job, false, e.currentTarget));
    $("#regen-btn")?.addEventListener("click", (e) => retry(job, true, e.currentTarget));
    $("#cancel-btn")?.addEventListener("click", async () => { try { showJob((await api.post(`/api/generation/jobs/${job.id}/cancel`)).data); loadHistory(); } catch (e) { handleError(e); } });

    renderManualImport(job);
    if (["queued", "running"].includes(job.status) && !waitingImport) {
        state.pollTimer = setTimeout(() => poll(job.id), POLL_MS);
    } else if (job.status === "completed") {
        loadCandidates(job.id);
    } else if (job.status === "failed" && canAnimate()) {
        window.gsap.fromTo("#job-card", { x: -6 }, { x: 0, duration: 0.5, ease: "elastic.out(1, 0.3)" });
    }
}

function statusMessage(job) {
    if (job.mode === "manual_import" && job.status === "queued") return "Waiting for images exported from Colab (manual import below).";
    return {
        queued: "Queued — waiting for the worker to start.",
        running: job.mode === "placeholder" ? "Running — drawing placeholder images." : "Running — the GPU service is generating images.",
        completed: `Completed — ${job.candidate_count} candidate(s) stored and evaluated.`,
        failed: "Failed — nothing was stored. You can retry.",
        cancelled: "Cancelled.",
    }[job.status] || job.status;
}

async function poll(jobId) {
    try {
        const body = await api.get(`/api/generation/jobs/${jobId}`);
        if (state.currentJob?.id !== jobId) return;
        const changed = body.data.status !== state.currentJob.status;
        showJob(body.data);
        if (changed && body.data.status !== "running") { loadHistory(); loadRevisions(); }
    } catch (error) {
        handleError(error);
    }
}

async function retry(job, newSeed, button) {
    try {
        const body = await withLoading(button, () => api.post(`/api/generation/jobs/${job.id}/retry`, { new_seed: newSeed }), "Submitting…");
        $("#candidates").innerHTML = "";
        state.startedAt = Date.now();
        showJob(body.data);
        loadHistory();
    } catch (error) { handleError(error); }
}

async function openJob(jobId) {
    try {
        state.startedAt = null;
        $("#candidates").innerHTML = "";
        showJob((await api.get(`/api/generation/jobs/${jobId}`)).data);
        $$(".history-item").forEach((b) => b.setAttribute("aria-current", String(Number(b.dataset.id) === jobId)));
    } catch (error) { handleError(error); }
}

/* ---------- candidates ---------- */
async function loadCandidates(jobId) {
    const body = await api.get(`/api/generation/jobs/${jobId}/candidates`);
    const { candidates } = body.data;
    state.candidates = candidates;
    state.compare = [];
    $("#compare").classList.add("hidden");
    if (!candidates.length) { $("#candidates").innerHTML = ""; $("#spotlight").classList.add("hidden"); return; }
    showSpotlight(candidates[0]);
    $("#candidates").innerHTML = candidates.map((c) => `
        <article class="candidate" data-id="${c.id}">
            <div class="candidate__media">
                <canvas aria-hidden="true"></canvas>
                <img src="${c.image_url}" alt="Candidate ${c.rank} for ${escapeHtml(c.event_label)}${c.is_placeholder ? " (development placeholder, not AI-generated)" : ""}" style="opacity:0">
                <span class="candidate__rank">#${c.rank}</span>
                <span class="candidate__flags">${placeholderBadge(c.is_placeholder)}</span>
            </div>
            <p class="reveal-caption">Reveal effect is decorative; it does not show the model's real denoising.</p>
            <div class="candidate__body">
                <div class="candidate__score"><span>TVS${c.tvs_is_provisional ? " (provisional)" : ""}</span><strong>${formatScore(c.tvs_score)}</strong></div>
                <div class="text-xs gen-muted">Brand colour ${formatScore(c.brand_colour_score)} · Quality ${formatScore(c.quality_score)} · seed ${c.seed}</div>
                <div class="candidate__actions">
                    <button class="btn btn--ghost btn--sm" data-action="spotlight">${icon("eye")} Spotlight</button>
                    <button class="btn btn--ghost btn--sm" data-action="zoom">${icon("zoom")} Inspect</button>
                    <button class="btn btn--ghost btn--sm" data-action="compare" aria-pressed="false">${icon("compare")} Compare</button>
                    <button class="btn btn--ghost btn--sm" data-action="save" data-requires="create_generation" aria-pressed="${c.is_saved}">${icon("star")} ${c.is_saved ? "Saved" : "Save"}</button>
                    <a class="btn btn--ghost btn--sm" href="/pages/visual-lab.html?asset=${c.id}">${icon("activity")} Evaluate</a>
                </div>
            </div>
        </article>`).join("");
    applyPermissions(user, $("#candidates"));
    stagger($$(".candidate"), { y: 20, each: 0.1 });

    // Generative reveal: only now that the real image exists.
    $$(".candidate").forEach((card, index) => {
        const img = card.querySelector("img");
        const canvas = card.querySelector("canvas");
        setTimeout(async () => {
            await generativeReveal(canvas, img.src);
            img.style.transition = "opacity .3s";
            img.style.opacity = "1";
        }, index * 150);
        const candidate = candidates[index];
        card.querySelector('[data-action="zoom"]').addEventListener("click", () => inspect(index));
        card.querySelector('[data-action="spotlight"]').addEventListener("click", () => showSpotlight(candidate));
        card.querySelector('[data-action="compare"]').addEventListener("click", (e) => toggleCompare(candidate, card, e.currentTarget));
        card.querySelector('[data-action="save"]')?.addEventListener("click", async (e) => {
            try {
                const saved = (await api.post(`/api/assets/${candidate.id}/save`)).data;
                e.currentTarget.innerHTML = `${icon("star")} ${saved.is_saved ? "Saved" : "Save"}`;
                e.currentTarget.setAttribute("aria-pressed", String(saved.is_saved));
                toast(saved.is_saved ? "Candidate saved." : "Removed from saved.", "success");
                if (canAnimate()) window.gsap.fromTo(e.currentTarget, { scale: 1.2 }, { scale: 1, duration: 0.3 });
            } catch (error) { handleError(error); }
        });
    });
}

function toggleCompare(candidate, card, button) {
    const exists = state.compare.find((c) => c.id === candidate.id);
    if (exists) state.compare = state.compare.filter((c) => c.id !== candidate.id);
    else state.compare = [...state.compare, candidate].slice(-2);
    $$(".candidate").forEach((el) => {
        const selected = state.compare.some((c) => c.id === Number(el.dataset.id));
        el.classList.toggle("is-selected", selected);
        el.querySelector('[data-action="compare"]').setAttribute("aria-pressed", String(selected));
    });
    if (state.compare.length === 2) {
        const [a, b] = state.compare;
        $("#compare-a").src = a.image_url;
        $("#compare-b").src = b.image_url;
        $("#compare-caption").textContent = `Left: #${a.rank} (TVS ${formatScore(a.tvs_score)}) · Right: #${b.rank} (TVS ${formatScore(b.tvs_score)})`;
        $("#compare").classList.remove("hidden");
        setCompare(50);
        if (canAnimate()) window.gsap.from("#compare", { opacity: 0, y: 16, duration: 0.35 });
    } else {
        $("#compare").classList.add("hidden");
    }
}

function setCompare(value) {
    $("#compare-top").style.clipPath = `inset(0 0 0 ${value}%)`;
    $("#compare-handle").style.left = `${value}%`;
}
$("#compare-range").addEventListener("input", (e) => setCompare(e.target.value));
$("#close-compare").addEventListener("click", () => { $("#compare").classList.add("hidden"); });

/* ---------- manual Colab import ---------- */
function renderManualImport(job) {
    const panel = $("#manual-import");
    if (!(job.mode === "manual_import" && ["queued", "failed"].includes(job.status)) || !can(user, "create_generation")) {
        panel.classList.add("hidden");
        return;
    }
    panel.classList.remove("hidden");
    panel.innerHTML = `
        <h3>Manual Colab import</h3>
        <ol class="text-sm gen-muted">
            <li>Download the manifest and upload it to the Colab notebook (batch mode cell).</li>
            <li>Run the notebook; it writes PNG files and <code>results.json</code>.</li>
            <li>Upload the PNGs here with the model ID / revision printed by the notebook.</li>
        </ol>
        <button class="btn btn--secondary btn--sm" id="manifest-btn">${icon("download")} Download manifest</button>
        <form id="import-form" class="stack mt-4" novalidate>
            <div class="field"><label for="imp-files">PNG images (max 4)</label><input class="input" type="file" id="imp-files" accept="image/png" multiple required></div>
            <div class="field"><label for="imp-model">Model ID</label><input class="input mono" id="imp-model" name="model_id" required placeholder="as printed by the notebook"><span class="field-error"></span></div>
            <div class="row">
                <div class="field" style="flex:1"><label for="imp-version">Model revision</label><input class="input mono" id="imp-version" name="model_version"></div>
                <div class="field" style="flex:1"><label for="imp-time">Generation time (ms)</label><input class="input mono" id="imp-time" name="generation_time_ms" inputmode="numeric"></div>
            </div>
            <button class="btn btn--primary" type="submit">Import images</button>
        </form>`;
    $("#manifest-btn").addEventListener("click", async () => {
        const body = await api.get(`/api/generation/jobs/${job.id}/manifest`);
        const blob = new Blob([JSON.stringify(body.data, null, 2)], { type: "application/json" });
        const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: `trackvision_job${job.id}_manifest.json` });
        link.click();
        URL.revokeObjectURL(link.href);
    });
    $("#import-form").addEventListener("submit", async (event) => {
        event.preventDefault();
        const files = $("#imp-files").files;
        if (!files.length) { toast("Choose at least one PNG file.", "error"); return; }
        const data = new FormData();
        Array.from(files).forEach((f) => data.append("files", f));
        ["model_id", "model_version", "generation_time_ms"].forEach((k) => data.append(k, event.target.elements[k].value));
        try {
            const body = await withLoading(event.submitter, () => api.upload(`/api/generation/jobs/${job.id}/import`, data), "Importing…");
            toast("Images imported and evaluated.", "success");
            showJob(body.data);
            loadHistory();
        } catch (error) { handleError(error, event.target); }
    });
}


/* ---------- spotlight canvas, colour evaluation and fullscreen inspection ---------- */
function candidateImages() {
    return state.candidates.map((c) => ({
        src: c.image_url,
        title: `Candidate #${c.rank} · seed ${c.seed}${c.is_placeholder ? " · DEMO (not AI)" : ""}`,
        caption: `TVS ${formatScore(c.tvs_score)}${c.tvs_is_provisional ? " (provisional)" : ""} · brand colour ${formatScore(c.brand_colour_score)} · quality ${formatScore(c.quality_score)}`,
        palette: c.evaluation?.details?.brand_colour?.image_palette || [],
    }));
}

function inspect(index) { openViewer(candidateImages(), index); }

function showSpotlight(candidate) {
    const spot = $("#spotlight");
    const brandColour = candidate.evaluation?.details?.brand_colour;
    const index = state.candidates.findIndex((c) => c.id === candidate.id);
    spot.classList.remove("hidden");
    spot.innerHTML = `
        <div class="spotlight__media">
            <img src="${candidate.image_url}" alt="Candidate ${candidate.rank} in the spotlight${candidate.is_placeholder ? " (demo image, not AI-generated)" : ""}">
            <button class="btn btn--secondary btn--sm spotlight__inspect" id="spot-inspect">${icon("zoom")} Fullscreen inspect</button>
        </div>
        <div class="spotlight__info">
            <div class="row">${placeholderBadge(candidate.is_placeholder)}<span class="badge badge--neutral">#${candidate.rank} of ${state.candidates.length}</span></div>
            <h3>TVS ${formatScore(candidate.tvs_score)}<small>${candidate.tvs_is_provisional ? " provisional" : ""}</small></h3>
            <p class="label">Brand palette vs. colours measured in this image</p>
            ${brandColour ? `
                <div class="colour-eval">
                    ${brandColour.per_colour.map((c) => `<div class="colour-eval__row">
                        <i style="background:${c.brand_hex}" title="brand ${c.brand_hex}"></i><span aria-hidden="true">→</span><i style="background:${c.nearest_image_hex}" title="image ${c.nearest_image_hex}"></i>
                        <span class="mono text-xs">ΔE ${c.delta_e}</span>
                        <span class="colour-eval__bar"><b style="width:${c.closeness}%"></b></span>
                    </div>`).join("")}
                </div>
                <div class="colour-eval__palette" aria-label="Image palette">${brandColour.image_palette.map((c) => `<span style="background:${c.hex};flex:${c.percentage}" title="${c.hex} ${c.percentage}%"></span>`).join("")}</div>
                <p class="text-xs gen-muted">ΔE is the Lab colour distance (lower = closer). It measures colour only, not whether the scene is right.</p>`
            : '<p class="text-sm gen-muted">Not evaluated yet (auto-evaluation may be switched off in Settings).</p>'}
            <a class="btn btn--ghost btn--sm" href="/pages/visual-lab.html?asset=${candidate.id}">${icon("activity")} Full evaluation in the Lab</a>
        </div>`;
    $("#spot-inspect").addEventListener("click", () => inspect(index));
    $$(".candidate").forEach((el) => el.classList.toggle("is-spotlit", Number(el.dataset.id) === candidate.id));
    if (canAnimate()) {
        window.gsap.from("#spotlight .spotlight__media img", { opacity: 0, scale: 0.97, duration: 0.4 });
        window.gsap.from(".colour-eval__bar b", { width: 0, duration: 0.8, stagger: 0.1, ease: "power2.out" });
    }
}

/** Revision history: every job for the selected brand + stage (retries and regenerations included). */
async function loadRevisions() {
    const brandId = $("#g-brand").value;
    const eventCode = $("#g-event").value;
    if (!brandId || !eventCode) return;
    try {
        const jobs = (await api.get(`/api/generation/jobs?brand_id=${brandId}&event_code=${eventCode}&per_page=20`)).data;
        $("#revisions").innerHTML = jobs.length ? jobs.map((job, i) => `
            <li><button class="history-item revision" data-id="${job.id}" aria-current="${state.currentJob?.id === job.id}">
                <span><strong>v${jobs.length - i}</strong> · job #${job.id}${job.retry_of_id ? ` <span class="gen-muted">(from #${job.retry_of_id})</span>` : ""}<br>
                <span class="gen-muted">seed ${job.seed} · guidance ${job.guidance_scale} · ${formatDateTime(job.created_at)}</span></span>
                ${statusBadge(job.status)}
            </button></li>`).join("") : '<li class="gen-muted text-sm">No revisions yet for this stage.</li>';
        $$("#revisions .history-item").forEach((b) => b.addEventListener("click", () => openJob(Number(b.dataset.id))));
    } catch (error) { handleError(error); }
}

/* ---------- history ---------- */
async function loadHistory() {
    try {
        const body = await api.get("/api/generation/jobs?per_page=15");
        $("#history").innerHTML = body.data.length ? body.data.map((job) => `
            <li><button class="history-item" data-id="${job.id}" aria-current="${state.currentJob?.id === job.id}">
                <span><strong>#${job.id}</strong> ${escapeHtml(job.event_label)}<br><span class="gen-muted">${escapeHtml(job.brand_name || "")} · ${formatDateTime(job.created_at)}</span></span>
                ${statusBadge(job.status)}
            </button></li>`).join("") : '<li class="gen-muted text-sm">No jobs yet.</li>';
        $$(".history-item").forEach((b) => b.addEventListener("click", () => openJob(Number(b.dataset.id))));
    } catch (error) { handleError(error); }
}
$("#refresh-history").addEventListener("click", loadHistory);

try { await init(); } catch (error) { handleError(error); }
