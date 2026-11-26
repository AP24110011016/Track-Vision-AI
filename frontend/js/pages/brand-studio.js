/** Brand Studio: brand CRUD, uploads, OpenCV palette extraction and Brand DNA editing. */
import { api } from "../api.js";
import {
    $, $$, confirmDialog, debounce, emptyState, escapeHtml, formData, handleError, icon, openModal, toast, withLoading,
} from "../common.js";
import { applyPermissions, can } from "../auth.js";
import { canAnimate, progressTo, revealSwatches, stagger, startScanner } from "../animations.js";
import { barChart, CHART_COLOURS } from "../charts.js";
import { initShell } from "../navigation.js";

const user = await initShell("brand-studio", "Brand Studio");
applyPermissions(user);
$$("[data-icon]").forEach((el) => { el.innerHTML = icon(el.dataset.icon); });

const state = { brands: [], current: null, selectedSwatch: null, selectedReference: null };
const HEX = /^#[0-9A-Fa-f]{6}$/;
const ROLES = ["primary", "secondary", "accent"];

/* ---------- brand list ---------- */
async function loadBrandList(selectId) {
    const body = await api.get("/api/brands?per_page=100");
    state.brands = body.data;
    renderBrandList();
    const requested = selectId || Number(new URLSearchParams(location.search).get("brand"));
    const toSelect = state.brands.find((b) => b.id === requested) || state.brands[0];
    if (toSelect) await selectBrand(toSelect.id); else showEmpty();
}

function renderBrandList() {
    const filter = $("#brand-search").value.trim().toLowerCase();
    const items = state.brands.filter((b) => b.name.toLowerCase().includes(filter));
    $("#brand-list").innerHTML = items.length ? items.map((b) => `
        <li><button class="brand-item" data-id="${b.id}" aria-current="${state.current?.id === b.id}">
            <span class="brand-item__dots">${[b.palette?.primary, b.palette?.secondary, b.palette?.accent].filter(Boolean).map((c) => `<i style="background:${c}"></i>`).join("") || '<i style="background:var(--border)"></i>'}</span>
            <span>${escapeHtml(b.name)}<small>${b.reference_count} refs${b.is_sample ? " · sample" : ""}</small></span>
        </button></li>`).join("") : `<li class="text-sm text-muted">No brands found.</li>`;
    $$(".brand-item").forEach((button) => button.addEventListener("click", () => selectBrand(Number(button.dataset.id))));
}

function showEmpty() {
    $("#editor").classList.add("hidden");
    const empty = $("#editor-empty");
    empty.classList.remove("hidden");
    empty.innerHTML = emptyState("No brand yet", "Create a brand to start building its Brand DNA.",
        can(user, "manage_brands") ? '<button class="btn btn--primary" id="empty-new">Create a brand</button>' : "", "palette");
    $("#empty-new")?.addEventListener("click", newBrandDialog);
}

async function selectBrand(id) {
    try {
        const body = await api.get(`/api/brands/${id}`);
        state.current = body.data;
        state.selectedReference = null;
        renderBrandList();
        renderEditor();
        history.replaceState(null, "", `?brand=${id}`);
    } catch (error) { handleError(error); }
}

/* ---------- editor ---------- */
function renderEditor() {
    const brand = state.current;
    $("#editor-empty").classList.add("hidden");
    $("#editor").classList.remove("hidden");
    $("#editor-title").textContent = brand.name;
    $("#sample-badge").innerHTML = brand.is_sample ? '<span class="badge badge--neutral">Fictional sample</span>' : "";
    const form = $("#details-form");
    ["name", "tone", "illustration_style", "description", "composition_notes"].forEach((key) => { form.elements[key].value = brand[key] || ""; });

    // Logo + palette
    const logo = $("#logo-preview");
    if (brand.logo_url) {
        logo.src = `${brand.logo_url}?v=${encodeURIComponent(brand.updated_at)}`;
        logo.classList.remove("hidden");
        $("#logo-empty").classList.add("hidden");
        if (window.gsap) window.gsap.from(logo, { scale: 0.85, opacity: 0, duration: 0.5, ease: "back.out(1.5)" });
    } else {
        logo.classList.add("hidden");
        $("#logo-empty").classList.remove("hidden");
    }
    const palette = brand.palette || {};
    ROLES.forEach((role) => setRoleColour(role, palette[role] || ""));
    $("#palette-source").textContent = palette.source || "manual";
    renderExtracted(palette.extracted_colours || [], palette.hue_histogram || [], false);
    renderReferences();
    renderGuidelines();
    updatePreview();
    loadPromptPreview();
    renderGalaxy();
}

function setRoleColour(role, hex) {
    $(`#c-${role}`).value = hex || "";
    $(`#c-${role}-picker`).value = HEX.test(hex) ? hex : "#FFFFFF";
}

function renderExtracted(colours, histogram, animate = true) {
    const wrap = $("#extracted-wrap");
    if (!colours.length) { wrap.classList.add("hidden"); return; }
    wrap.classList.remove("hidden");
    $("#extracted-swatches").innerHTML = colours.map((c) => `
        <button class="swatch" type="button" data-hex="${c.hex}" aria-pressed="false" aria-label="${c.hex}, ${c.name}, ${c.percentage}% of image">
            <span class="swatch__chip" style="background:${c.hex}"></span>
            <span class="swatch__label">${c.hex}</span>
            <span class="swatch__meta">${c.percentage}% · ${escapeHtml(c.name)}</span>
        </button>`).join("");
    $$("#extracted-swatches .swatch").forEach((swatch) => swatch.addEventListener("click", () => {
        $$("#extracted-swatches .swatch").forEach((s) => s.setAttribute("aria-pressed", "false"));
        swatch.setAttribute("aria-pressed", "true");
        state.selectedSwatch = swatch.dataset.hex;
    }));
    if (animate) revealSwatches($$("#extracted-swatches .swatch"));
    if (histogram.length) {
        // 18 bins of 20 degrees each. Bars are coloured by their hue so the chart is self-explanatory.
        const labels = histogram.map((_, i) => `${i * 20}°`);
        barChart($("#hue-chart"), labels, [{ label: "Share of coloured pixels", data: histogram.map((v) => +(v * 100).toFixed(1)),
            backgroundColor: histogram.map((_, i) => `hsl(${i * 20 + 10}, 45%, 55%)`) }],
        { plugins: { legend: { display: false } }, scales: { x: { ticks: { maxRotation: 0, autoSkip: true, color: CHART_COLOURS.text } }, y: { ticks: { callback: (v) => v + "%" } } } });
    }
}

function currentColours() {
    return Object.fromEntries(ROLES.map((role) => [role, $(`#c-${role}`).value.trim().toUpperCase()]));
}

function updatePreview() {
    const colours = currentColours();
    const preview = $("#live-preview");
    if (HEX.test(colours.primary)) preview.style.setProperty("--lp-primary", colours.primary);
    if (HEX.test(colours.secondary)) preview.style.setProperty("--lp-secondary", colours.secondary);
    if (HEX.test(colours.accent)) preview.style.setProperty("--lp-accent", colours.accent);
    $("#lp-name").textContent = $("#f-name").value || state.current?.name || "Brand";
}

async function loadPromptPreview() {
    const target = $("#prompt-preview");
    try {
        const body = await api.post("/api/prompts/build", { brand_id: state.current.id, event_code: "in_transit" });
        target.textContent = body.data.prompt;
    } catch (error) {
        target.textContent = error.fields ? `Missing for prompts: ${Object.values(error.fields).join(" ")}` : error.message;
    }
}


/* ---------- Brand DNA Galaxy ---------- */
const SVG_NS = "http://www.w3.org/2000/svg";
let orbitTween = null;

function renderGalaxy() {
    const svg = $("#galaxy-svg");
    if (!svg || !state.current) return;
    const brand = state.current;
    const palette = brand.palette || {};
    const extracted = palette.extracted_colours || [];
    const extractedHexes = new Set(extracted.map((c) => c.hex.toUpperCase()));
    const roles = currentColours();
    svg.innerHTML = `
        <circle r="96" class="galaxy__orbit"/><circle r="160" class="galaxy__orbit galaxy__orbit--outer"/>
        <circle r="46" class="galaxy__core"/>
        ${brand.logo_url ? `<clipPath id="core-clip"><circle r="40"/></clipPath><image href="${brand.logo_url}?v=${encodeURIComponent(brand.updated_at)}" x="-40" y="-40" width="80" height="80" clip-path="url(#core-clip)" preserveAspectRatio="xMidYMid meet"/>`
            : `<text class="galaxy__initials" y="8">${escapeHtml(brand.name.slice(0, 2).toUpperCase())}</text>`}
        <g id="galaxy-inner"></g><g id="galaxy-outer"></g>`;
    const inner = $("#galaxy-inner", svg);
    if (!extracted.length) {
        inner.innerHTML = '<text class="galaxy__hint" y="-110">Extract colours to fill the inner orbit</text>';
    }
    extracted.forEach((colour, i) => {
        const angle = (i / extracted.length) * Math.PI * 2 - Math.PI / 2;
        const radius = 9 + Math.sqrt(colour.percentage) * 2.6;   // area roughly follows the share of the image
        const planet = document.createElementNS(SVG_NS, "g");
        planet.setAttribute("class", "galaxy__planet");
        planet.setAttribute("tabindex", "0");
        planet.setAttribute("role", "button");
        planet.setAttribute("aria-label", `Extracted colour ${colour.hex}, ${colour.percentage}% of the image, ${colour.name}. Select to assign a role.`);
        planet.setAttribute("transform", `translate(${Math.cos(angle) * 96} ${Math.sin(angle) * 96})`);
        planet.innerHTML = `<circle r="${radius}" fill="${colour.hex}"/><title>${colour.hex} · ${colour.percentage}% · ${escapeHtml(colour.name)}</title>`;
        const select = () => {
            state.selectedSwatch = colour.hex;
            $$("#extracted-swatches .swatch").forEach((s) => s.setAttribute("aria-pressed", String(s.dataset.hex === colour.hex)));
            $$(".galaxy__planet", svg).forEach((p) => p.classList.toggle("is-selected", p === planet));
            toast(`${colour.hex} selected — now choose Primary, Secondary or Accent.`);
        };
        planet.addEventListener("click", select);
        planet.addEventListener("keydown", (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); select(); } });
        inner.appendChild(planet);
    });
    const outer = $("#galaxy-outer", svg);
    ["primary", "secondary", "accent"].forEach((role, i) => {
        const hex = roles[role];
        const angle = (-90 + i * 120) * (Math.PI / 180);
        const x = Math.cos(angle) * 160, y = Math.sin(angle) * 160;
        const valid = /^#[0-9A-F]{6}$/.test(hex);
        const origin = !valid ? "unset" : extractedHexes.has(hex) ? "extracted" : "manual";
        const moon = document.createElementNS(SVG_NS, "g");
        moon.setAttribute("class", `galaxy__role galaxy__role--${origin}`);
        moon.setAttribute("transform", `translate(${x} ${y})`);
        moon.innerHTML = `<circle r="20" fill="${valid ? hex : "none"}"/>
            <text y="${y < 0 ? -46 : 38}" class="galaxy__role-label">${role.toUpperCase()}</text>
            <text y="${y < 0 ? -32 : 51}" class="galaxy__role-origin">${origin}</text>`;   // clear of the r=20 moon
        outer.appendChild(moon);
    });
    $("#galaxy-facts").innerHTML = `
        <dt>Palette source</dt><dd>${escapeHtml(palette.source || "manual")}</dd>
        <dt>Colours measured</dt><dd>${extracted.length || "none yet"}</dd>
        <dt>Tone (manual)</dt><dd>${escapeHtml(brand.tone || "—")}</dd>
        <dt>Style (manual)</dt><dd>${escapeHtml(brand.illustration_style || "—")}</dd>`;
    startOrbit();
}

function startOrbit() {
    orbitTween?.kill();
    if (!canAnimate() || $("#galaxy-pause").getAttribute("aria-pressed") === "true") return;
    // Only spin when there are measured colours: an empty orbit would just rotate the hint text.
    if (!document.querySelector("#galaxy-inner .galaxy__planet")) return;
    orbitTween = window.gsap.to("#galaxy-inner", { rotation: 360, svgOrigin: "0 0", duration: 60, repeat: -1, ease: "none" });
    window.gsap.from("#galaxy-inner .galaxy__planet", { scale: 0, transformOrigin: "50% 50%", stagger: 0.08, duration: 0.5, ease: "back.out(2)" });
}

$("#galaxy-pause").addEventListener("click", (event) => {
    const paused = event.currentTarget.getAttribute("aria-pressed") !== "true";
    event.currentTarget.setAttribute("aria-pressed", String(paused));
    event.currentTarget.textContent = paused ? "Resume orbit" : "Pause orbit";
    if (paused) orbitTween?.pause(); else if (orbitTween) orbitTween.resume(); else startOrbit();
});

/* ---------- uploads ---------- */
function setupDropzone(zone, input, onFiles) {
    zone.addEventListener("click", (event) => { if (!event.target.closest("input")) input.click(); });
    zone.addEventListener("keydown", (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); input.click(); } });
    input.addEventListener("change", () => { if (input.files.length) onFiles(Array.from(input.files)); input.value = ""; });
    ["dragenter", "dragover"].forEach((name) => zone.addEventListener(name, (event) => { event.preventDefault(); zone.classList.add("is-dragover"); }));
    ["dragleave", "drop"].forEach((name) => zone.addEventListener(name, () => zone.classList.remove("is-dragover")));
    zone.addEventListener("drop", (event) => { event.preventDefault(); if (event.dataTransfer.files.length) onFiles(Array.from(event.dataTransfer.files)); });
}

async function uploadWithProgress(url, data, progressEl) {
    progressEl.classList.remove("hidden");
    const bar = progressEl.querySelector(".progress__bar");
    bar.style.width = "0%";
    try {
        return await api.upload(url, data, (percent) => progressTo(bar, percent));
    } finally {
        setTimeout(() => progressEl.classList.add("hidden"), 600);
    }
}

setupDropzone($("#logo-drop"), $("#logo-input"), async ([file]) => {
    const data = new FormData();
    data.append("file", file);
    try {
        const body = await uploadWithProgress(`/api/brands/${state.current.id}/logo`, data, $("#logo-progress"));
        state.current = body.data;
        renderEditor();
        toast("Logo uploaded. Now extract its colours.", "success");
    } catch (error) { handleError(error); }
});

setupDropzone($("#ref-drop"), $("#ref-input"), async (files) => {
    const data = new FormData();
    files.forEach((file) => data.append("files", file));
    data.append("source", $("#ref-source").value);
    data.append("licence", $("#ref-licence").value);
    try {
        await uploadWithProgress(`/api/brands/${state.current.id}/references`, data, $("#ref-progress"));
        await selectBrand(state.current.id);
        toast(`${files.length} reference image(s) added.`, "success");
    } catch (error) { handleError(error); }
});

function renderReferences() {
    const refs = state.current.references || [];
    $("#ref-count").textContent = `${refs.length} / 12`;
    $("#ref-grid").innerHTML = refs.length ? refs.map((r) => `
        <figure class="ref-card" data-id="${r.id}" aria-selected="${state.selectedReference === r.id}">
            <img src="${r.url}" alt="Reference illustration ${escapeHtml(r.display_name)}" loading="lazy">
            <figcaption class="ref-card__actions">
                <button class="btn btn--ghost btn--sm" data-action="select" title="Use for colour extraction" data-requires="manage_brands">Use</button>
                <button class="btn btn--ghost btn--sm" data-action="delete" aria-label="Delete reference" data-requires="manage_brands">${icon("trash")}</button>
            </figcaption>
        </figure>`).join("") : '<p class="text-sm text-muted">No references yet. Five per brand is a good starting set.</p>';
    applyPermissions(user, $("#ref-grid"));
    stagger($$("#ref-grid .ref-card"), { y: 10 });
    $$("#ref-grid .ref-card").forEach((card) => {
        const id = Number(card.dataset.id);
        card.querySelector('[data-action="select"]').addEventListener("click", () => {
            state.selectedReference = state.selectedReference === id ? null : id;
            $$("#ref-grid .ref-card").forEach((c) => c.setAttribute("aria-selected", String(Number(c.dataset.id) === state.selectedReference)));
            toast(state.selectedReference ? "Next extraction will use this reference image." : "Next extraction will use the logo.");
        });
        card.querySelector('[data-action="delete"]').addEventListener("click", async () => {
            if (!(await confirmDialog("Delete reference?", "The image file will be removed.", "Delete", true))) return;
            try { await api.del(`/api/brands/${state.current.id}/references/${id}`); await selectBrand(state.current.id); }
            catch (error) { handleError(error); }
        });
    });
}

function renderGuidelines() {
    const items = state.current.guidelines || [];
    $("#guide-list").innerHTML = items.length ? items.map((g) => `
        <li><span><a href="${g.url}">${escapeHtml(g.display_name)}</a> <small class="text-muted">${(g.file_size / 1024).toFixed(1)} KB${g.notes ? " · " + escapeHtml(g.notes) : ""}</small></span>
        <button class="btn btn--ghost btn--sm" data-id="${g.id}" aria-label="Delete guideline" data-requires="manage_brands">${icon("trash")}</button></li>`).join("")
        : '<li class="text-muted">No guideline documents uploaded.</li>';
    applyPermissions(user, $("#guide-list"));
    $$("#guide-list button").forEach((button) => button.addEventListener("click", async () => {
        try { await api.del(`/api/brands/${state.current.id}/guidelines/${button.dataset.id}`); await selectBrand(state.current.id); }
        catch (error) { handleError(error); }
    }));
}

$("#guide-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const file = $("#guide-input").files[0];
    if (!file) { toast("Choose a PDF, TXT or MD file.", "error"); return; }
    const data = new FormData();
    data.append("file", file);
    data.append("notes", $("#guide-notes").value);
    try {
        await api.upload(`/api/brands/${state.current.id}/guidelines`, data);
        event.target.reset();
        await selectBrand(state.current.id);
        toast("Guideline uploaded.", "success");
    } catch (error) { handleError(error); }
});

/* ---------- palette extraction (Brand DNA Scanner) ---------- */
$("#extract-btn").addEventListener("click", async (event) => {
    const payload = { k: Number($("#k-select").value), source: state.selectedReference ? "reference" : "logo" };
    if (state.selectedReference) payload.reference_id = state.selectedReference;
    const stopScanner = startScanner($("#scanner"));
    try {
        const body = await withLoading(event.currentTarget, () => api.post(`/api/brands/${state.current.id}/extract-palette`, payload), "Extracting…");
        const { colours, suggested, hue_histogram: histogram } = body.data;
        renderExtracted(colours, histogram, true);
        // Fill only empty roles with the heuristic suggestion; the user decides.
        ROLES.forEach((role) => { if (!$(`#c-${role}`).value && suggested[role]) setRoleColour(role, suggested[role]); });
        $("#palette-source").textContent = "extracted (unsaved roles)";
        state.current.palette = { ...(state.current.palette || {}), extracted_colours: colours, source: "extracted" };
        updatePreview();
        renderGalaxy();
        toast(`Found ${colours.length} dominant colours. Review roles, then save Brand DNA.`, "success");
    } catch (error) {
        handleError(error);
    } finally {
        stopScanner();
    }
});

$$("[data-assign]").forEach((chip) => chip.addEventListener("click", () => {
    if (!state.selectedSwatch) { toast("Select an extracted colour first."); return; }
    setRoleColour(chip.dataset.assign, state.selectedSwatch);
    updatePreview();
    renderGalaxy();
    const input = $(`#c-${chip.dataset.assign}`);
    if (window.gsap) window.gsap.fromTo(input, { backgroundColor: "#E8EFE8" }, { backgroundColor: "#FFFFFF", duration: 0.8 });
}));

ROLES.forEach((role) => {
    $(`#c-${role}-picker`).addEventListener("input", (event) => { $(`#c-${role}`).value = event.target.value.toUpperCase(); updatePreview(); });
    $(`#c-${role}`).addEventListener("input", (event) => {
        const value = event.target.value.trim();
        if (HEX.test(value)) $(`#c-${role}-picker`).value = value;
        updatePreview();
    });
});
$("#f-name").addEventListener("input", updatePreview);
ROLES.forEach((role) => $(`#c-${role}`).addEventListener("change", renderGalaxy));
ROLES.forEach((role) => $(`#c-${role}-picker`).addEventListener("change", renderGalaxy));

$("#dna-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const colours = currentColours();
    const payload = { primary: colours.primary, secondary: colours.secondary || null, accent: colours.accent || null,
        tone: $("#f-tone").value, illustration_style: $("#f-style").value };
    try {
        const body = await withLoading(event.submitter, () => api.put(`/api/brands/${state.current.id}/brand-dna`, payload), "Saving…");
        state.current = body.data;
        state.brands = state.brands.map((b) => (b.id === body.data.id ? body.data : b));
        renderBrandList();
        $("#palette-source").textContent = body.data.palette.source;
        loadPromptPreview();
        toast("Brand DNA saved to MySQL.", "success");
    } catch (error) { handleError(error, event.target); }
});

$("#details-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
        const body = await withLoading(event.submitter, () => api.put(`/api/brands/${state.current.id}`, formData(event.target)), "Saving…");
        state.current = body.data;
        await loadBrandList(body.data.id);
        toast("Brand details saved.", "success");
    } catch (error) { handleError(error, event.target); }
});

$("#delete-brand-btn").addEventListener("click", async () => {
    const ok = await confirmDialog("Delete brand?", `"${state.current.name}" and all its references, generated assets and files will be permanently deleted.`, "Delete brand", true);
    if (!ok) return;
    try {
        await api.del(`/api/brands/${state.current.id}`);
        state.current = null;
        history.replaceState(null, "", location.pathname);
        toast("Brand deleted.", "success");
        await loadBrandList();
    } catch (error) { handleError(error); }
});

/* ---------- new brand ---------- */
function newBrandDialog() {
    const form = document.createElement("form");
    form.className = "stack";
    form.noValidate = true;
    form.innerHTML = `
        <div class="field"><label for="nb-name">Brand name<span class="required-mark">*</span></label><input class="input" id="nb-name" name="name" required maxlength="120"><span class="field-error"></span></div>
        <div class="field"><label for="nb-style">Illustration style</label><input class="input" id="nb-style" name="illustration_style" placeholder="flat vector illustration, rounded shapes"><span class="field-error"></span></div>
        <div class="field"><label for="nb-tone">Tone</label><input class="input" id="nb-tone" name="tone" placeholder="calm, reliable"><span class="field-error"></span></div>
        <div class="field"><label for="nb-primary">Primary colour (optional)</label><input class="input mono" id="nb-primary" name="primary" placeholder="#657E6C"><span class="field-error"></span></div>`;
    const modal = openModal({
        title: "New brand", body: form,
        actions: [
            { label: "Cancel", onClick: (close) => close() },
            { label: "Create brand", className: "btn--primary", onClick: async (close, button) => {
                const data = formData(form);
                if (!data.primary) delete data.primary;
                try {
                    const body = await withLoading(button, () => api.post("/api/brands", data), "Creating…");
                    close();
                    toast("Brand created.", "success");
                    await loadBrandList(body.data.id);
                } catch (error) { handleError(error, form); }
            } },
        ],
    });
    form.addEventListener("submit", (event) => { event.preventDefault(); modal.element.querySelector(".btn--primary").click(); });
}

$("#new-brand-btn").addEventListener("click", newBrandDialog);
$("#brand-search").addEventListener("input", debounce(renderBrandList, 150));

try { await loadBrandList(); } catch (error) { handleError(error); }
