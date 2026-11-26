/** Settings and Integrations. Secrets (service URL/token) are env variables and never shown here. */
import { api } from "../api.js";
import {
    $, $$, escapeHtml, fillSelect, formData, formatDateTime, handleError, icon, loadEvents, openModal, setupTabs,
    toast, withLoading,
} from "../common.js";
import { applyPermissions, can } from "../auth.js";
import { canAnimate, successCheck } from "../animations.js";
import { initShell } from "../navigation.js";

const user = await initShell("settings", "Settings");
applyPermissions(user);
$$("[data-icon]").forEach((el) => { el.innerHTML = icon(el.dataset.icon); });

setupTabs($(".tabs"), (panelId) => {
    if (panelId === "p-generation" || panelId === "p-integrations") loadStatus();
});

let settingsData = null;

async function loadSettings() {
    settingsData = (await api.get("/api/settings")).data;
    const { company, settings, generation } = settingsData;
    const form = $("#workspace-form");
    form.elements.company_name.value = company.name;
    form.elements.contact_email.value = company.contact_email || "";
    [["default_guidance_scale", settings.default_guidance_scale], ["default_inference_steps", settings.default_inference_steps],
        ["default_num_candidates", settings.default_num_candidates]].forEach(([name, value]) => {
        const input = form.elements[name];
        input.value = value;
        input.nextElementSibling.textContent = value;
        input.addEventListener("input", () => { input.nextElementSibling.textContent = input.value; });
    });
    form.elements.auto_evaluate.checked = settings.auto_evaluate;
    if (!can(user, "manage_settings")) {
        $$("input, select", form).forEach((el) => { el.disabled = true; });
        $("#workspace-note").textContent = "Only administrators can change workspace settings.";
    }

    $("#pr-name").value = user.full_name;
    $("#pr-email").value = user.email;

    $("#gen-config").innerHTML = `
        <dt>Mode</dt><dd>${generation.mode === "placeholder" ? "Development placeholder" : "Real GPU service (remote)"}</dd>
        <dt>Service host</dt><dd class="mono">${escapeHtml(generation.service_host || "not configured")}</dd>
        <dt>Access token</dt><dd>${generation.token_configured ? "configured (hidden)" : "not configured"}</dd>
        <dt>Configured model</dt><dd class="mono">${escapeHtml(generation.model_id || "reported by the service")}</dd>`;
    $("#gen-note").textContent = generation.note;
    renderUsers();
    renderBrandSettings();
    const events = await loadEvents();
    fillSelect($("#wh-event"), events.events, "code", (e) => e.label);
}

function renderUsers() {
    if (!can(user, "manage_users")) {
        $("#users-table").innerHTML = '<p class="text-sm text-muted">Only administrators can manage members and roles.</p>';
        return;
    }
    const users = settingsData.users || [];
    $("#users-table").innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Active</th></tr></thead><tbody>
        ${users.map((u) => `<tr data-id="${u.id}">
            <td>${escapeHtml(u.full_name)}${u.id === user.id ? ' <span class="badge badge--neutral badge--plain">you</span>' : ""}</td>
            <td>${escapeHtml(u.email)}</td>
            <td><label class="visually-hidden" for="role-${u.id}">Role for ${escapeHtml(u.full_name)}</label>
                <select class="select" id="role-${u.id}" data-role ${u.id === user.id ? "disabled" : ""}>${["admin", "editor", "reviewer"].map((r) => `<option value="${r}" ${u.role === r ? "selected" : ""}>${r}</option>`).join("")}</select></td>
            <td><label class="toggle"><input type="checkbox" data-active ${u.is_active ? "checked" : ""} ${u.id === user.id ? "disabled" : ""}><span class="toggle__track"></span><span class="visually-hidden">Active</span></label></td>
        </tr>`).join("")}</tbody></table></div>`;
    $$("#users-table tr[data-id]").forEach((row) => {
        const id = row.dataset.id;
        row.querySelector("[data-role]").addEventListener("change", (e) => updateUser(id, { role: e.target.value }));
        row.querySelector("[data-active]").addEventListener("change", (e) => updateUser(id, { is_active: e.target.checked }));
    });
}

function renderBrandSettings() {
    const { brands, settings } = settingsData;
    const select = $("#default-brand");
    select.innerHTML = '<option value="">No default</option>' + brands.map((b) => `<option value="${b.id}">${escapeHtml(b.name)}</option>`).join("");
    select.value = settings.default_brand_id || "";
    select.disabled = !can(user, "manage_settings");
    $("#brand-summary").innerHTML = brands.length ? brands.map((b) => `
        <a class="brand-summary__item" href="/pages/brand-studio.html?brand=${b.id}">
            <strong>${escapeHtml(b.name)}</strong>
            <span class="brand-summary__dots">${[b.palette?.primary, b.palette?.secondary, b.palette?.accent].filter(Boolean).map((c) => `<i style="background:${c}" title="${c}"></i>`).join("") || '<span class="text-muted">no palette yet</span>'}</span>
            <span class="text-xs text-muted">${b.has_logo ? "logo ✓" : "no logo"} · ${b.reference_count} reference(s)${b.id === settings.default_brand_id ? " · default" : ""}</span>
        </a>`).join("") : '<p class="text-sm text-muted">No brands yet.</p>';
}

$("#brand-settings-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const value = $("#default-brand").value;
    try {
        await withLoading(event.submitter, () => api.put("/api/settings", { default_brand_id: value ? Number(value) : null }), "Saving…");
        await loadSettings();
        toast("Brand settings saved.", "success");
    } catch (error) { handleError(error, event.target); }
});

async function updateUser(id, payload) {
    try {
        await api.put(`/api/settings/users/${id}`, payload);
        toast("Member updated.", "success");
    } catch (error) {
        handleError(error);
        await loadSettings();
    }
}

$("#add-user-btn").addEventListener("click", () => {
    const form = document.createElement("form");
    form.className = "stack";
    form.noValidate = true;
    form.innerHTML = `
        <div class="field"><label for="nu-name">Full name</label><input class="input" id="nu-name" name="full_name" required><span class="field-error"></span></div>
        <div class="field"><label for="nu-email">Email</label><input class="input" type="email" id="nu-email" name="email" required><span class="field-error"></span></div>
        <div class="field"><label for="nu-role">Role</label><select class="select" id="nu-role" name="role"><option value="editor">Editor</option><option value="reviewer">Reviewer</option><option value="admin">Administrator</option></select><span class="field-error"></span></div>`;
    openModal({
        title: "Add workspace member", body: form,
        actions: [
            { label: "Cancel", onClick: (close) => close() },
            { label: "Add member", className: "btn--primary", onClick: async (close, button) => {
                try {
                    const body = await withLoading(button, () => api.post("/api/settings/users", formData(form)), "Adding…");
                    close();
                    openModal({
                        title: "Member added",
                        body: `<p>Share this one-time password with <strong>${escapeHtml(body.data.user.email)}</strong> through a secure channel. It is shown only once and is stored only as a hash.</p><p class="temp-password">${escapeHtml(body.data.temporary_password)}</p><p class="text-sm text-muted">They should change it under Settings → Profile after logging in.</p>`,
                    });
                    await loadSettings();
                } catch (error) { handleError(error, form); }
            } },
        ],
    });
});

$("#workspace-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.target;
    const payload = {
        company_name: form.elements.company_name.value.trim(),
        contact_email: form.elements.contact_email.value.trim() || null,
        default_guidance_scale: Number(form.elements.default_guidance_scale.value),
        default_inference_steps: Number(form.elements.default_inference_steps.value),
        default_num_candidates: Number(form.elements.default_num_candidates.value),
        auto_evaluate: form.elements.auto_evaluate.checked,
    };
    if (!payload.contact_email) delete payload.contact_email;
    try {
        await withLoading(event.submitter, () => api.put("/api/settings", payload), "Saving…");
        successCheck($("#workspace-saved"));
        setTimeout(() => { $("#workspace-saved").innerHTML = ""; }, 2000);
        toast("Settings saved.", "success");
    } catch (error) { handleError(error, form); }
});

$("#profile-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = formData(event.target);
    if (!data.new_password) { delete data.new_password; delete data.current_password; }
    try {
        await withLoading(event.submitter, () => api.put("/api/settings/profile", data), "Saving…");
        event.target.elements.current_password.value = "";
        event.target.elements.new_password.value = "";
        toast("Profile saved.", "success");
    } catch (error) { handleError(error, event.target); }
});

/**
 * Control room diagram: the Flask app in the middle, linked to MySQL, the generation service and
 * the simulated webhook. Link state comes straight from /api/integrations/status:
 * ok = solid line with travelling pulses, demo = dashed lavender, broken = red line with a gap.
 */
let pulseTweens = [];
function renderControlRoom(status) {
    pulseTweens.forEach((t) => t.kill());
    pulseTweens = [];
    const svg = $("#control-svg");
    if (!svg) return;
    const gen = status.generation_service;
    const hook = status.integrations[0];
    const nodes = [
        { id: "db", x: 110, y: 60, label: "MySQL", sub: status.database.engine, state: status.database.status === "connected" ? "ok" : "broken" },
        { id: "gen", x: 530, y: 60, label: "Generation", sub: gen.status === "development_mode" ? "demo placeholders" : gen.status === "connected" ? (gen.device || "connected") : "unreachable",
            state: gen.status === "connected" ? "ok" : gen.status === "development_mode" ? "demo" : "broken" },
        { id: "hook", x: 530, y: 175, label: "Webhook", sub: hook ? (hook.is_enabled ? "simulated · on" : "simulated · off") : "none", state: hook?.is_enabled ? "demo" : "off" },
        { id: "carrier", x: 110, y: 175, label: "Carriers", sub: "not connected", state: "off" },
    ];
    const app = { x: 320, y: 118 };
    const stateText = { ok: "connected", demo: "demo mode", broken: "broken", off: "not connected" };
    svg.querySelector("desc").textContent = nodes.map((n) => `${n.label}: ${stateText[n.state]}`).join("; ");
    const links = nodes.map((n) => {
        const d = `M${app.x} ${app.y} L${n.x} ${n.y}`;
        const mx = (app.x + n.x) / 2, my = (app.y + n.y) / 2;
        return `<path id="link-${n.id}" class="cr-link cr-link--${n.state}" d="${d}"/>
            ${n.state === "broken" ? `<g class="cr-break" transform="translate(${mx} ${my})"><circle r="11"/><path d="M-4 -4 L4 4 M4 -4 L-4 4"/></g>` : ""}`;
    }).join("");
    const boxes = nodes.map((n) => `
        <g class="cr-node cr-node--${n.state}" transform="translate(${n.x} ${n.y})">
            <rect x="-62" y="-24" width="124" height="48" rx="12"/>
            <text y="-3" text-anchor="middle" class="cr-label">${escapeHtml(n.label)}</text>
            <text y="13" text-anchor="middle" class="cr-sub">${escapeHtml(n.sub)}</text>
        </g>`).join("");
    svg.innerHTML = svg.querySelector("title").outerHTML + svg.querySelector("desc").outerHTML + links + `
        <g class="cr-node cr-node--app" transform="translate(${app.x} ${app.y})">
            <rect x="-70" y="-30" width="140" height="60" rx="14"/>
            <text y="-4" text-anchor="middle" class="cr-label">TrackVision app</text>
            <text y="14" text-anchor="middle" class="cr-sub">Flask API</text>
        </g>` + boxes;
    if (!canAnimate()) return;
    // pulses travel only along working links, so movement always means "data can flow here"
    nodes.filter((n) => n.state === "ok" || n.state === "demo").forEach((n, i) => {
        const path = svg.querySelector(`#link-${n.id}`);
        const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        dot.setAttribute("r", "4");
        dot.setAttribute("class", `cr-pulse cr-pulse--${n.state}`);
        svg.insertBefore(dot, svg.querySelector(".cr-node--app"));
        const length = path.getTotalLength();
        const tracker = { t: 0 };
        pulseTweens.push(window.gsap.to(tracker, { t: 1, duration: 1.8, repeat: -1, delay: i * 0.4, ease: "none", onUpdate: () => {
            if (!document.body.contains(dot)) return;
            const p = path.getPointAtLength(tracker.t * length);
            dot.setAttribute("cx", p.x); dot.setAttribute("cy", p.y);
        } }));
    });
    window.gsap.from("#control-svg .cr-node", { opacity: 0, scale: 0.9, transformOrigin: "50% 50%", stagger: 0.06, duration: 0.3 });
}

async function loadStatus() {
    const target = $("#gen-status");
    target.innerHTML = '<span class="spinner" aria-hidden="true"></span> Checking…';
    try {
        const status = (await api.get("/api/integrations/status")).data;
        const g = status.generation_service;
        const dot = g.status === "connected" ? "ok" : g.status === "development_mode" ? "warn" : "error";
        target.innerHTML = `
            <p><span class="status-dot status-dot--${dot}"></span><strong>${escapeHtml(g.status.replace("_", " "))}</strong></p>
            <p class="text-sm">${escapeHtml(g.message || "")}${g.model_id ? `Model <code>${escapeHtml(g.model_id)}</code>${g.model_version ? ` @ <code>${escapeHtml(g.model_version)}</code>` : ""} on ${escapeHtml(g.device || "?")}` : ""}</p>
            <p class="text-sm"><span class="status-dot status-dot--${status.database.status === "connected" ? "ok" : "error"}"></span>Database: ${escapeHtml(status.database.status)} (${escapeHtml(status.database.engine)})</p>`;
        if (canAnimate()) window.gsap.from("#gen-status p", { opacity: 0, y: 6, stagger: 0.08, duration: 0.3 });
        renderControlRoom(status);
        $("#integrations-list").innerHTML = status.integrations.map((i) => `
            <div class="stack" style="gap:.4rem">
                <div class="integration-row">
                    <p><strong>${escapeHtml(i.display_name)}</strong> ${i.is_simulated ? '<span class="badge badge--neutral badge--plain">simulated</span>' : ""}</p>
                    <label class="toggle"><input type="checkbox" data-integration="${escapeHtml(i.provider)}" ${i.is_enabled ? "checked" : ""} ${can(user, "manage_settings") ? "" : "disabled"}><span class="toggle__track"></span><span>${i.is_enabled ? "Enabled" : "Disabled"}</span></label>
                </div>
                <p class="text-sm text-muted">${escapeHtml(i.config.description || "")}</p>
                <p class="text-xs">Last test: ${i.last_tested_at ? formatDateTime(i.last_tested_at) + " — " + escapeHtml(i.last_test_result || "") : "never"}</p>
            </div>`).join("") + `<p class="text-sm mt-4">${escapeHtml(status.note)}</p>`;
        $$("[data-integration]").forEach((toggle) => toggle.addEventListener("change", async () => {
            try {
                await api.put(`/api/integrations/${toggle.dataset.integration}`, { is_enabled: toggle.checked });
                toggle.parentElement.lastElementChild.textContent = toggle.checked ? "Enabled" : "Disabled";
                toast(`Simulated webhook ${toggle.checked ? "enabled" : "disabled"}.`, "success");
            } catch (error) { toggle.checked = !toggle.checked; handleError(error); }
        }));
    } catch (error) {
        target.innerHTML = `<p class="text-sm">Could not check status: ${escapeHtml(error.message)}</p>`;
    }
}
$("#check-status").addEventListener("click", loadStatus);

$("#webhook-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
        const body = await withLoading(event.submitter, () => api.post("/api/integrations/webhook-test", formData(event.target)), "Sending…");
        const s = body.data.shipment;
        $("#webhook-result").innerHTML = `<div class="alert alert--success">${icon("check")}<span>Simulated update accepted. ${escapeHtml(s.tracking_id)} is now “${escapeHtml(s.status_label)}”. <a href="/pages/journey-builder.html?shipment=${s.id}">View journey</a></span></div>`;
        loadStatus();
    } catch (error) {
        $("#webhook-result").innerHTML = `<div class="alert alert--error">${icon("alert")}<span>${escapeHtml(error.message)}</span></div>`;
        handleError(error, event.target);
        loadStatus();
    }
});

/* accordion */
$$(".accordion__trigger").forEach((trigger) => trigger.addEventListener("click", () => {
    const panel = document.getElementById(trigger.getAttribute("aria-controls"));
    const open = trigger.getAttribute("aria-expanded") !== "true";
    trigger.setAttribute("aria-expanded", String(open));
    panel.hidden = !open;
    if (open && canAnimate()) window.gsap.from(panel, { height: 0, opacity: 0, duration: 0.25 });
}));

try { await loadSettings(); } catch (error) { handleError(error); }
