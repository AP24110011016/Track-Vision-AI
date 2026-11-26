/**
 * Shipment Event Translator + Prompt Architect.
 *
 * 1. Pick a brand and one of the ten stages; required inputs are checked by the server.
 * 2. The Prompt Architect shows the prompt as ordered blocks. Users can reorder (drag or
 *    buttons), switch blocks off and edit the free-text blocks (background, lighting).
 * 3. Every change is sent to POST /api/prompts/build with `prompt_options`; the server builds
 *    and validates the prompt (the browser never invents prompt text itself).
 */
import { api } from "../api.js";
import { $, $$, copyToClipboard, debounce, emptyState, escapeHtml, fillSelect, handleError, icon, loadBrands, loadEvents, toast, withLoading } from "../common.js";
import { applyPermissions } from "../auth.js";
import { canAnimate, stagger } from "../animations.js";
import { stageIllustration } from "../components/stage-illustrations.js";
import { initShell } from "../navigation.js";

const user = await initShell("event-translator", "Event Translator");
applyPermissions(user);

const TOKEN_LIMIT = 77;
const ALL_BLOCKS = ["subject", "style", "colours", "background", "lighting", "mood", "composition"];
const BLOCK_HINTS = {
    subject: "From the shipment event template — always required.",
    style: "Brand Studio → illustration style.",
    colours: "Brand DNA colours written as words.",
    background: "Editable: describe the setting (visual only).",
    lighting: "Editable: describe the light (visual only).",
    mood: "Brand tone + the stage's mood hint.",
    composition: "Layout rules + brand notes + art direction.",
};
const state = { brands: [], events: [], eventCode: null, validation: null, built: null,
    options: { order: [...ALL_BLOCKS], exclude: [], background: "", lighting: "" }, known: {} };

async function init() {
    const [brands, eventsData] = await Promise.all([loadBrands(), loadEvents()]);
    state.brands = brands;
    state.events = eventsData.events;
    if (!brands.length) {
        $(".translator-layout").innerHTML = `<div class="card">${emptyState("No brands yet", "Create a brand with a primary colour and illustration style first.", '<a class="btn btn--primary" href="/pages/brand-studio.html">Open Brand Studio</a>', "palette")}</div>`;
        return;
    }
    fillSelect($("#brand-select"), brands, "id", (b) => b.name);
    const params = new URLSearchParams(location.search);
    if (params.get("brand")) $("#brand-select").value = params.get("brand");
    renderEvents();
    if (params.get("event")) selectEvent(params.get("event"));
    validate();
}

function renderEvents() {
    $("#event-grid").innerHTML = state.events.map((event) => `
        <button class="event-card ${event.is_problem ? "is-problem" : ""}" role="radio" aria-checked="false" data-code="${event.code}">
            <span class="event-card__num">${String(event.order).padStart(2, "0")}</span>
            <strong>${escapeHtml(event.label)}</strong>
            <span class="event-card__more">${escapeHtml(event.description)}</span>
        </button>`).join("");
    $$(".event-card").forEach((card) => card.addEventListener("click", () => selectEvent(card.dataset.code)));
    stagger($$(".event-card"), { y: 8, each: 0.03 });
}

function selectEvent(code) {
    const event = state.events.find((e) => e.code === code);
    if (!event) return;
    state.eventCode = code;
    state.known = {};
    $$(".event-card").forEach((card) => card.setAttribute("aria-checked", String(card.dataset.code === code)));
    const brand = state.brands.find((b) => b.id === Number($("#brand-select").value));
    const palette = brand?.palette || {};
    // Event-to-illustration transformation: show this stage's scene in the brand's colours.
    $("#event-detail").innerHTML = `
        <div class="event-preview">${stageIllustration(code, { primary: palette.primary, secondary: palette.secondary, accent: palette.accent }, { title: `${event.label} concept sketch` })}</div>
        <p><strong>${escapeHtml(event.label)}</strong> — ${escapeHtml(event.description)}</p>
        <dl class="kv"><dt>Scene to draw</dt><dd>${escapeHtml(event.visual_scene)}</dd><dt>Mood hint</dt><dd>${escapeHtml(event.tone_hint)}</dd></dl>
        <p class="text-xs mt-4">The sketch is TrackVision's hand-drawn stage concept in your brand colours, not AI output. Shipment facts never enter the prompt.</p>`;
    if (canAnimate()) window.gsap.from("#event-detail > *", { opacity: 0, y: 8, stagger: 0.06, duration: 0.3 });
    validate();
    if (state.built) rebuild();
}

/** Ask the backend which required inputs are missing (it is the source of truth). */
const validate = debounce(async () => {
    const brandId = Number($("#brand-select").value);
    const artDirection = $("#art-direction").value;
    $("#art-count").textContent = `${artDirection.length} / 300`;
    if (!brandId) return;
    try {
        const body = await api.post("/api/prompts/validate", { brand_id: brandId, event_code: state.eventCode || "", art_direction: artDirection });
        state.validation = body.data;
    } catch (error) {
        state.validation = { valid: false, errors: error.fields || { request: error.message } };
    }
    renderChecklist();
}, 300);

function renderChecklist() {
    const errors = state.validation?.errors || {};
    const brandId = $("#brand-select").value;
    const items = [
        ["Brand selected", !errors.brand && !!brandId, null],
        ["Shipment stage selected", !!state.eventCode && !errors.event_code, null],
        ["Brand DNA: primary colour", !errors.primary_hex, `/pages/brand-studio.html?brand=${brandId}`],
        ["Brand DNA: illustration style", !errors.illustration_style, `/pages/brand-studio.html?brand=${brandId}`],
        ["Art direction is visual only", !errors.art_direction, null],
    ];
    $("#checklist").innerHTML = items.map(([label, ok, fixUrl]) => `
        <li class="${ok ? "is-ok" : "is-missing"}">${icon(ok ? "check" : "alert")}<span>${label}</span>${!ok && fixUrl ? `<a href="${fixUrl}">Fix in Brand Studio</a>` : ""}</li>`).join("");
    $("#art-error").textContent = errors.art_direction || "";
    $("#art-direction").closest(".field").classList.toggle("field--invalid", !!errors.art_direction);
    $("#build-btn").disabled = !(state.validation?.valid && state.eventCode);
}

/* ---------- Prompt Architect ---------- */
function requestBody() {
    const options = { order: state.options.order, exclude: state.options.exclude };
    if (state.options.background.trim()) options.background = state.options.background.trim();
    if (state.options.lighting.trim()) options.lighting = state.options.lighting.trim();
    return { brand_id: Number($("#brand-select").value), event_code: state.eventCode,
        art_direction: $("#art-direction").value, prompt_options: options };
}

async function rebuild() {
    try {
        const body = await api.post("/api/prompts/build", requestBody());
        state.built = body.data;
        renderArchitect();
    } catch (error) {
        handleError(error);
        if (error.fields?.background || error.fields?.lighting) {
            Object.entries(error.fields).forEach(([key, message]) => {
                const input = $(`[data-edit="${key}"]`);
                if (input) { input.closest(".block").classList.add("is-invalid"); input.setAttribute("aria-invalid", "true"); input.title = message; }
            });
        }
    }
}
const rebuildSoon = debounce(rebuild, 350);

/** Same rough estimate as prompt_builder.estimate_token_count (CLIP splits rare words further). */
function estimateTokens(text) {
    return (text.match(/[A-Za-z]+|[0-9]|[^\sA-Za-z0-9]/g) || []).length;
}

function renderArchitect() {
    const built = state.built;
    // Re-rendering replaces the inputs, so remember which one the user is typing in.
    const active = document.activeElement?.dataset?.edit
        ? { key: document.activeElement.dataset.edit, start: document.activeElement.selectionStart, end: document.activeElement.selectionEnd }
        : null;
    $("#architect").classList.remove("hidden");
    $("#prompt-version").textContent = `prompt ${built.prompt_version}`;
    // Remember each section so a switched-off block still shows what it would add.
    built.sections.forEach((section) => { state.known[section.key] = section; });
    const sections = state.known;
    // cumulative token estimate tells us which blocks fall past the 77-token limit
    let running = 0;
    const order = [...state.options.order];
    const list = $("#block-list");
    list.innerHTML = order.map((key, index) => {
        const section = sections[key];
        const excluded = state.options.exclude.includes(key);
        let overflow = false;
        if (section && !excluded) {
            running += estimateTokens(section.text) + (running ? 1 : 0);
            overflow = running > TOKEN_LIMIT;
        }
        const editable = key === "background" || key === "lighting";
        return `<li class="block ${excluded ? "is-off" : ""} ${overflow ? "is-overflow" : ""} ${key === "subject" ? "is-required" : ""}" data-key="${key}" draggable="true">
            <span class="block__grip" aria-hidden="true">⋮⋮</span>
            <div class="block__body">
                <div class="block__top"><strong>${section?.label || key}</strong>${excluded ? '<span class="badge badge--neutral badge--plain">off</span>' : ""}${overflow ? '<span class="badge badge--warning badge--plain">past 77 tokens</span>' : ""}</div>
                ${editable
                    ? `<input class="input block__input" data-edit="${key}" maxlength="120" value="${escapeHtml(state.options[key] || section?.text || "")}" aria-label="${key} description">`
                    : `<p class="block__text">${escapeHtml(section?.text || "(removed)")}</p>`}
                <small>${BLOCK_HINTS[key]}</small>
            </div>
            <div class="block__controls">
                <button class="btn btn--ghost btn--sm" data-move="-1" aria-label="Move ${key} up" ${index === 0 ? "disabled" : ""}>↑</button>
                <button class="btn btn--ghost btn--sm" data-move="1" aria-label="Move ${key} down" ${index === order.length - 1 ? "disabled" : ""}>↓</button>
                ${key === "subject" ? '<span class="block__lock" title="Required">req.</span>'
                    : `<label class="toggle toggle--sm"><input type="checkbox" data-include ${excluded ? "" : "checked"}><span class="toggle__track"></span><span class="visually-hidden">Include ${key}</span></label>`}
            </div>
        </li>`;
    }).join("");

    $("#prompt-text").value = built.prompt;
    const tokens = built.token_estimate;
    $("#token-fill").style.width = `${Math.min(100, (tokens / (TOKEN_LIMIT * 1.4)) * 100)}%`;
    $("#token-fill").classList.toggle("is-over", tokens > TOKEN_LIMIT);
    $("#token-text").textContent = `About ${tokens} tokens · Stable Diffusion v1.x reads the first ${TOKEN_LIMIT}.`;
    $("#prompt-warnings").innerHTML = built.warnings.map((w) => `<div class="alert alert--warning mt-4">${icon("alert")}<span>${escapeHtml(w)}</span></div>`).join("");
    $("#constraint-chips").innerHTML = built.constraints.map((c) => `<span>${escapeHtml(c)}</span>`).join("");
    bindBlocks();
    if (active) {
        const input = $(`[data-edit="${active.key}"]`);
        input?.focus();
        input?.setSelectionRange(active.start, active.end);
    }
    requestAnimationFrame(drawWires);
}

function moveBlock(key, delta) {
    const order = state.options.order;
    const from = order.indexOf(key);
    const to = Math.max(0, Math.min(order.length - 1, from + delta));
    if (from === to) return;
    order.splice(to, 0, order.splice(from, 1)[0]);
    rebuild().then(() => $(`.block[data-key="${key}"] [data-move="${delta}"]`)?.focus());
}

function bindBlocks() {
    $$(".block").forEach((block) => {
        const key = block.dataset.key;
        block.querySelectorAll("[data-move]").forEach((btn) => btn.addEventListener("click", () => moveBlock(key, Number(btn.dataset.move))));
        block.querySelector("[data-include]")?.addEventListener("change", (event) => {
            state.options.exclude = event.target.checked ? state.options.exclude.filter((k) => k !== key) : [...state.options.exclude, key];
            rebuild();
        });
        block.querySelector("[data-edit]")?.addEventListener("input", (event) => {
            state.options[key] = event.target.value;
            block.classList.remove("is-invalid");
            rebuildSoon();
        });
        // HTML5 drag and drop (mouse); the arrow buttons give the same result for keyboard users.
        block.addEventListener("dragstart", (event) => { event.dataTransfer.setData("text/plain", key); block.classList.add("is-dragging"); });
        block.addEventListener("dragend", () => block.classList.remove("is-dragging"));
        block.addEventListener("dragover", (event) => { event.preventDefault(); block.classList.add("is-drop-target"); });
        block.addEventListener("dragleave", () => block.classList.remove("is-drop-target"));
        block.addEventListener("drop", (event) => {
            event.preventDefault();
            block.classList.remove("is-drop-target");
            const dragged = event.dataTransfer.getData("text/plain");
            if (!dragged || dragged === key) return;
            const order = state.options.order;
            order.splice(order.indexOf(dragged), 1);
            order.splice(order.indexOf(key), 0, dragged);
            rebuild();
        });
    });
}

/** Curved SVG wires from each active block to the output panel ("components assembling"). */
function drawWires() {
    const board = $("#architect-board");
    const svg = $("#architect-wires");
    const output = $("#architect-output");
    if (!board || !output || window.matchMedia("(max-width: 1000px)").matches) { svg.innerHTML = ""; return; }
    const b = board.getBoundingClientRect();
    const o = output.getBoundingClientRect();
    svg.setAttribute("viewBox", `0 0 ${b.width} ${b.height}`);
    const targetX = o.left - b.left;
    const targetY = o.top - b.top + 70;
    svg.innerHTML = $$(".block:not(.is-off)").map((block, i) => {
        const r = block.getBoundingClientRect();
        const x1 = r.right - b.left, y1 = r.top - b.top + r.height / 2;
        const ty = targetY + i * 6;
        const mid = (x1 + targetX) / 2;
        return `<path class="${block.classList.contains("is-overflow") ? "is-overflow" : ""}" d="M${x1} ${y1} C${mid} ${y1}, ${mid} ${ty}, ${targetX} ${ty}"/>`;
    }).join("");
    if (canAnimate()) {
        svg.querySelectorAll("path").forEach((path, i) => {
            const len = path.getTotalLength();
            window.gsap.fromTo(path, { strokeDasharray: len, strokeDashoffset: len }, { strokeDashoffset: 0, duration: 0.6, delay: i * 0.04, ease: "power2.out" });
        });
    }
}
window.addEventListener("resize", debounce(drawWires, 200));

$("#build-btn").addEventListener("click", async (event) => {
    await withLoading(event.currentTarget, rebuild, "Building…");
    if (state.built) {
        $("#architect").scrollIntoView({ behavior: canAnimate() ? "smooth" : "auto", block: "start" });
        if (canAnimate()) window.gsap.from(".block", { x: -24, opacity: 0, stagger: 0.06, duration: 0.35, ease: "power2.out" });
    }
});

$("#copy-prompt").addEventListener("click", (event) => copyToClipboard($("#prompt-text").value, event.currentTarget));

$("#send-btn").addEventListener("click", async () => {
    const prompt = $("#prompt-text").value.trim();
    const edited = prompt !== state.built.prompt;
    if (edited) {
        const body = await api.post("/api/prompts/validate", { brand_id: Number($("#brand-select").value), event_code: state.eventCode, prompt });
        if (!body.data.valid) { toast(Object.values(body.data.errors).join(" "), "error"); return; }
    }
    const request = requestBody();
    sessionStorage.setItem("trackvision.pendingPrompt", JSON.stringify({
        ...request, prompt: edited ? prompt : null,
    }));
    window.location.href = "/pages/generation-studio.html?from=translator";
});

$("#brand-select").addEventListener("change", () => { validate(); if (state.eventCode) selectEvent(state.eventCode); });
$("#art-direction").addEventListener("input", () => { validate(); if (state.built) rebuildSoon(); });

try { await init(); } catch (error) { handleError(error); }
