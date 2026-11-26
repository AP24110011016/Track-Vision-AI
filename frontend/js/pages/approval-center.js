/** Approval Center: review queue, approve / reject with reasons, revoke approvals, decision history. */
import { api } from "../api.js";
import {
    $, $$, emptyState, escapeHtml, formatDateTime, formatScore, handleError, icon, placeholderBadge, setupTabs,
    statusBadge, toast, withLoading,
} from "../common.js";
import { can } from "../auth.js";
import { canAnimate, stagger, stamp } from "../animations.js";
import { openViewer } from "../components/image-viewer.js";
import { initShell } from "../navigation.js";

const user = await initShell("approval-center", "Approval Center");
const canReview = can(user, "review_assets");
if (!canReview) {
    $("#role-alert").innerHTML = `<div class="alert alert--info" style="margin-bottom:1rem">${icon("info")}<span>Your role (${escapeHtml(user.role)}) can view the queue but cannot approve or reject. Ask a reviewer or administrator.</span></div>`;
}

setupTabs($(".tabs"), (panelId) => {
    if (panelId === "panel-history") loadHistory();
    if (panelId === "panel-approved") loadQueue("approved");
});

async function loadQueue(status = "pending_review") {
    const listEl = status === "approved" ? $("#approved-queue") : $("#queue");
    const panel = status === "approved" ? $("#approved-panel") : $("#reviewer-panel");
    try {
        const body = await api.get(`/api/assets?status=${status}&per_page=100&sort=score`);
        if (status === "pending_review") $("#queue-count").textContent = body.meta.total;
        listEl.innerHTML = body.data.length ? body.data.map((a) => `
            <li><button class="queue-item" data-id="${a.id}">
                <img src="${a.image_url}" alt="">
                <span><strong>${escapeHtml(a.event_label)}</strong><small>${escapeHtml(a.brand_name)} · TVS ${formatScore(a.tvs_score)}</small><small>${a.is_placeholder ? "placeholder · " : ""}#${a.id}</small></span>
            </button></li>`).join("") : "";
        if (!body.data.length) {
            panel.innerHTML = emptyState(status === "approved" ? "No approved assets" : "Queue is empty", status === "approved" ? "Approved assets appear here." : "No assets are waiting for review.", "", "approve");
            listEl.innerHTML = '<li class="text-sm text-muted">Nothing here.</li>';
            return;
        }
        stagger($$(".queue-item", listEl), { y: 8, each: 0.03 });
        $$(".queue-item", listEl).forEach((b) => b.addEventListener("click", () => openForReview(Number(b.dataset.id), listEl, panel)));
        const requested = Number(new URLSearchParams(location.search).get("asset"));
        const first = body.data.find((a) => a.id === requested) || body.data[0];
        openForReview(first.id, listEl, panel);
    } catch (error) { handleError(error); }
}

async function openForReview(id, listEl, panel) {
    $$(".queue-item", listEl).forEach((b) => b.setAttribute("aria-current", String(Number(b.dataset.id) === id)));
    try {
        const a = (await api.get(`/api/assets/${id}`)).data;
        const e = a.evaluation;
        const isApproved = a.status === "approved";
        panel.innerHTML = `
            <div class="drawer-grid">
                <div class="review-image-wrap" id="stamp-target">
                    <img src="${a.image_url}" alt="${escapeHtml(a.event_label)} illustration for review${a.is_placeholder ? " (development placeholder)" : ""}">
                    ${a.is_placeholder ? '<p class="placeholder-note mt-4">This is a development placeholder, not AI output. Approving it is allowed for demos; the tracking page will label it.</p>' : ""}
                    <div class="row mt-4">
                        <button class="btn btn--secondary btn--sm" id="inspect-btn">${icon("zoom")} Fullscreen inspect</button>
                        <button class="btn btn--ghost btn--sm" id="compare-btn">${icon("grid")} Compare with other candidates</button>
                    </div>
                    <div id="compare-area"></div>
                </div>
                <div class="stack">
                    <div class="row">${statusBadge(a.status)}${placeholderBadge(a.is_placeholder)}</div>
                    <h3 style="margin:0">${escapeHtml(a.event_label)} · ${escapeHtml(a.brand_name)}</h3>
                    <div><h4>Prompt</h4><div class="prompt-box">${escapeHtml(a.job?.prompt)}</div></div>
                    <div><h4>Evaluation metrics</h4>${e ? `<dl class="kv">
                        <dt>TVS</dt><dd><strong>${formatScore(e.tvs_score)}</strong>${e.tvs_is_provisional ? " (provisional)" : ""}</dd>
                        <dt>Brand colour</dt><dd>${formatScore(e.brand_colour_score)}</dd>
                        <dt>Quality</dt><dd>${formatScore(e.quality_score)} (${e.width}×${e.height}, sharpness ${e.sharpness_variance})</dd>
                        <dt>Event rules</dt><dd>${formatScore(e.event_rule_score)}</dd>
                        <dt>Human ratings</dt><dd>${e.human_brand_rating ? `brand ${e.human_brand_rating}/5, event ${e.human_event_rating}/5` : `none yet — <a href="/pages/visual-lab.html?asset=${a.id}">rate in Visual Lab</a>`}</dd>
                    </dl>` : "<p>Not evaluated.</p>"}</div>
                    ${canReview ? `
                    <form id="decision-form" novalidate>
                        <div class="field"><label for="reason">${isApproved ? "Reason for revoking (required)" : "Reason (required when rejecting)"}</label><textarea class="textarea" id="reason" name="reason" maxlength="500" placeholder="${isApproved ? "Why should this no longer be shown to customers?" : "e.g. colours too dark for a delivered state"}"></textarea><span class="field-error"></span></div>
                        <div class="decision-row">
                            ${isApproved ? "" : '<button type="button" class="btn btn--success" id="approve-btn">Approve</button>'}
                            <button type="button" class="btn btn--danger" id="reject-btn">${isApproved ? "Revoke approval" : "Reject"}</button>
                        </div>
                    </form>` : ""}
                    <div><h4>Approval history</h4>${a.approvals.length ? `<ul class="timeline-list" id="approval-history">${a.approvals.map((r) => `<li><strong>${escapeHtml(r.decision)}</strong> by ${escapeHtml(r.reviewer)}${r.reason ? ` — “${escapeHtml(r.reason)}”` : ""}<time>${formatDateTime(r.created_at)}</time></li>`).join("")}</ul>` : '<p class="text-sm text-muted">No decisions yet.</p>'}</div>
                </div>
            </div>`;
        if (canAnimate()) window.gsap.from(panel.firstElementChild, { opacity: 0, x: 16, duration: 0.3 });
        $("#inspect-btn", panel).addEventListener("click", () => openViewer([{ src: a.image_url,
            title: `${a.event_label} · ${a.brand_name}${a.is_placeholder ? " · DEMO (not AI)" : ""}`, caption: a.job?.prompt || "",
            palette: e?.details?.brand_colour?.image_palette || [] }]));
        $("#compare-btn", panel).addEventListener("click", (ev) => showComparison(a, ev.currentTarget, panel));
        $("#approve-btn", panel)?.addEventListener("click", (ev) => decide(a, "approve", ev.currentTarget, panel, listEl));
        $("#reject-btn", panel)?.addEventListener("click", (ev) => decide(a, "reject", ev.currentTarget, panel, listEl));
    } catch (error) { handleError(error); }
}

/**
 * Side-by-side comparison: other candidates for the same brand and stage (same job first),
 * so the reviewer judges this image against its real alternatives.
 */
async function showComparison(asset, button, panel) {
    const area = $("#compare-area", panel);
    if (area.childElementCount) { area.innerHTML = ""; button.setAttribute("aria-expanded", "false"); return; }
    const body = await api.get(`/api/assets?brand_id=${asset.brand_id}&event_code=${asset.event_code}&per_page=12&sort=score`);
    const others = body.data.filter((x) => x.id !== asset.id)
        .sort((x, y) => (y.job_id === asset.job_id) - (x.job_id === asset.job_id));
    button.setAttribute("aria-expanded", "true");
    if (!others.length) { area.innerHTML = '<p class="text-sm text-muted mt-4">No other candidates exist for this brand and stage.</p>'; return; }
    const pick = (other) => {
        area.querySelector(".compare-pair").innerHTML = [asset, other].map((x, i) => `
            <figure><img src="${x.image_url}" alt="${i ? "Comparison" : "Current"} candidate #${x.id}">
            <figcaption><strong>${i ? "Other" : "This one"}</strong> · #${x.id} · TVS ${formatScore(x.tvs_score)} ${statusBadge(x.status)}${x.job_id === asset.job_id && i ? ' <span class="badge badge--neutral badge--plain">same job</span>' : ""}</figcaption></figure>`).join("");
        area.querySelectorAll(".compare-thumbs button").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.id) === other.id)));
        if (canAnimate()) window.gsap.from(".compare-pair figure:last-child", { opacity: 0, x: 12, duration: 0.25 });
    };
    area.innerHTML = `<div class="compare-pair mt-4"></div>
        <div class="compare-thumbs" role="group" aria-label="Choose a candidate to compare">${others.map((o) => `<button data-id="${o.id}" aria-pressed="false"><img src="${o.image_url}" alt="Candidate #${o.id}"></button>`).join("")}</div>`;
    area.querySelectorAll(".compare-thumbs button").forEach((b) => b.addEventListener("click", () => pick(others.find((o) => o.id === Number(b.dataset.id)))));
    pick(others[0]);
}

async function decide(asset, decision, button, panel, listEl) {
    const form = $("#decision-form", panel);
    const reason = form.elements.reason.value.trim();
    if (decision === "reject" && !reason) {
        const field = form.elements.reason.closest(".field");
        field.classList.add("field--invalid");
        field.querySelector(".field-error").textContent = "Please explain why.";
        form.elements.reason.focus();
        return;
    }
    try {
        await withLoading(button, () => api.post(`/api/assets/${asset.id}/${decision}`, { reason }), decision === "approve" ? "Approving…" : "Saving…");
        stamp($("#stamp-target", panel), decision === "approve" ? "Approved" : "Rejected", decision === "approve" ? "approved" : "rejected");
        toast(decision === "approve" ? "Approved. It can now appear on tracking pages." : "Decision recorded.", "success");
        setTimeout(() => {
            const current = $(`.queue-item[data-id="${asset.id}"]`, listEl)?.closest("li");
            if (current && canAnimate()) {
                window.gsap.to(current, { height: 0, opacity: 0, x: decision === "approve" ? 30 : -30, duration: 0.35, onComplete: () => loadQueue(listEl.id === "approved-queue" ? "approved" : "pending_review") });
            } else {
                loadQueue(listEl.id === "approved-queue" ? "approved" : "pending_review");
            }
        }, 900);
    } catch (error) { handleError(error, form); }
}

async function loadHistory() {
    const filter = $("#history-filter").value;
    try {
        const body = await api.get(`/api/approvals?per_page=100${filter ? `&decision=${filter}` : ""}`);
        $("#history-body").innerHTML = body.data.length ? body.data.map((r) => `
            <tr>
                <td><div class="row" style="flex-wrap:nowrap"><img src="${r.asset.image_url}" alt="" width="40" height="40" style="border-radius:6px;object-fit:cover"> #${r.asset.id} ${escapeHtml(r.asset.event_label)}<br><small class="text-muted">${escapeHtml(r.asset.brand_name)}</small></div></td>
                <td>${statusBadge(r.decision)}</td>
                <td class="mono text-xs">${escapeHtml(r.previous_status)} → ${escapeHtml(r.new_status)}</td>
                <td>${escapeHtml(r.reviewer)}</td>
                <td>${escapeHtml(r.reason || "—")}</td>
                <td>${formatDateTime(r.created_at)}</td>
            </tr>`).join("") : '<tr><td colspan="6">No decisions recorded yet.</td></tr>';
        stagger($$("#history-body tr"), { y: 6, each: 0.02 });
    } catch (error) { handleError(error); }
}
$("#history-filter").addEventListener("change", loadHistory);

loadQueue();
