/**
 * Dashboard — "Miniature Logistics World".
 * Every number and package on this page comes from /api/dashboard/* (real database counts).
 */
import { api } from "../api.js";
import { $, $$, emptyState, escapeHtml, formatDateTime, handleError, icon, placeholderBadge, skeletonRows, statusBadge, timeAgo } from "../common.js";
import { canAnimate, countUp, drawPath, progressTo, stagger } from "../animations.js";
import { lineChart } from "../charts.js";
import { animateIdle, packageShape } from "../components/package-character.js";
import { consumeJustLoggedIn, renderWelcome } from "../components/welcome.js";
import { initShell } from "../navigation.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const user = await initShell("dashboard", "Dashboard");
const justLoggedIn = consumeJustLoggedIn();   // the full welcome animation plays once per login
$("#recent-jobs").innerHTML = skeletonRows(4);
if (user.role === "reviewer") {
    $("#quick-actions").innerHTML = '<a class="btn btn--primary" href="/pages/approval-center.html">Review pending assets</a>';
}

try {
    const [summaryBody, activityBody] = await Promise.all([api.get("/api/dashboard/summary"), api.get("/api/dashboard/activity?limit=8")]);
    // Welcome scene first (animated only right after login), then the rest of the dashboard cascades in.
    const welcomeDone = renderWelcome($("#welcome-scene"), user, summaryBody.data, { animate: justLoggedIn });
    if (justLoggedIn && canAnimate()) {
        window.gsap.set(".ledger, .dashboard-grid > .card, .page > section:not(.ledger) > .card", { opacity: 0, y: 24 });
        await welcomeDone;
        window.gsap.to(".ledger, .dashboard-grid > .card, .page > section:not(.ledger) > .card",
            { opacity: 1, y: 0, stagger: 0.08, duration: 0.5, ease: "power2.out", clearProps: "transform,opacity" });
    }
    render(summaryBody.data, activityBody.data);
} catch (error) {
    handleError(error);
    $("#recent-jobs").innerHTML = '<div class="alert alert--error">Could not load dashboard data.</div>';
}

function render(summary, activity) {
    if (summary.generation_mode === "placeholder") {
        $("#mode-banner").innerHTML = `<div class="alert alert--warning mode-banner">${icon("info")}<span><strong>DEMO MODE.</strong> Generated images are labelled samples drawn by Pillow, not diffusion output. Connect the Colab GPU service for real inference (docs/generation-setup.md).</span></div>`;
    }
    $$("[data-stat]").forEach((el) => countUp(el, summary[el.dataset.stat]));
    stagger($$("#stats > div"), { y: 8, each: 0.05 });

    renderWorld(summary.shipment_status_counts, summary.shipment_count);
    renderBrandPerformance(summary.brand_performance);

    const bar = $("#approval-progress .progress__bar");
    if (summary.total_assets) {
        $("#approval-text").textContent = `${summary.approved_assets} of ${summary.total_assets} generated assets approved (${summary.approval_rate}%). ${summary.rejected_assets} rejected.`;
        $("#approval-progress").setAttribute("aria-valuenow", summary.approval_rate);
        progressTo(bar, summary.approval_rate);
    } else {
        $("#approval-text").textContent = "No assets generated yet.";
    }

    const days = summary.assets_per_day;
    if (days.some((d) => d.count > 0)) {
        lineChart($("#assets-chart"), days.map((d) => d.date.slice(5)), days.map((d) => d.count), "Assets");
    } else {
        $("#assets-chart").parentElement.innerHTML = emptyState("No assets in the last 14 days", "Generate candidates in the Generation Studio.", "", "image");
    }

    const steps = [
        ["Brand Studio", "/pages/brand-studio.html", `${summary.total_brands} brands`],
        ["Event Translator", "/pages/event-translator.html", "10 stages"],
        ["Generation Studio", "/pages/generation-studio.html", `${summary.job_status_counts.completed || 0} jobs done`],
        ["Visual Intelligence Lab", "/pages/visual-lab.html", `${summary.evaluated_assets} evaluated`],
        ["Approval Center", "/pages/approval-center.html", `${summary.pending_approvals} waiting`],
        ["Tracking Composer", "/pages/tracking-composer.html", `${summary.approved_assets} approved`],
    ];
    $("#workflow-steps").innerHTML = steps.map(([label, href, meta]) => `<li><a href="${href}">${label}</a><span class="mono text-xs">${escapeHtml(meta)}</span></li>`).join("");

    const jobs = summary.recent_jobs;
    $("#recent-jobs").innerHTML = jobs.length ? jobs.map((job) => `
        <div class="job-row">
            <div><strong>#${job.id} · ${escapeHtml(job.event_label)}</strong><br><small>${escapeHtml(job.brand_name || "")} · ${formatDateTime(job.created_at)}</small></div>
            <div class="row">${placeholderBadge(job.is_placeholder)}${statusBadge(job.status)}</div>
        </div>`).join("") : emptyState("No generation jobs yet", "Your first job will appear here.", "", "sparkle");

    $("#activity").innerHTML = activity.length
        ? activity.map((a) => `<li>${escapeHtml(a.message)}<time datetime="${a.created_at}" title="${formatDateTime(a.created_at)}">${timeAgo(a.created_at)}${a.user ? " · " + escapeHtml(a.user) : ""}</time></li>`).join("")
        : "<li>No activity recorded yet.</li>";
}

/** The ten stages as a winding road; a package for every shipment currently at that stage. */
function renderWorld(stages, total) {
    $("#shipment-total").textContent = `${total} shipment${total === 1 ? "" : "s"}`;
    const svg = $("#world-svg");
    if (!total) {
        $("#world").innerHTML = emptyState("No shipments yet", "Create one in the Journey Builder and it will appear here.", '<a class="btn btn--secondary btn--sm" href="/pages/journey-builder.html">Open Journey Builder</a>', "package");
        return;
    }
    // two rows of five, like a road that turns back
    const pos = stages.map((_, i) => (i < 5 ? { x: 80 + i * 150, y: 90 } : { x: 680 - (i - 5) * 150, y: 230 }));
    const road = document.createElementNS(SVG_NS, "path");
    road.setAttribute("d", "M80 90 H680 C740 90 740 230 680 230 H80");
    road.setAttribute("class", "world__road");
    svg.appendChild(road);
    drawPath(road, 1.2);

    stages.forEach((stage, i) => {
        const { x, y } = pos[i];
        const problem = ["delivery_delayed", "delivery_exception"].includes(stage.event_code);
        const node = document.createElementNS(SVG_NS, "a");
        node.setAttribute("href", `/pages/journey-builder.html?status=${stage.event_code}`);
        node.setAttribute("class", `world__node${stage.count ? " is-busy" : ""}${problem ? " is-problem" : ""}`);
        node.setAttribute("aria-label", `${stage.label}: ${stage.count} shipment${stage.count === 1 ? "" : "s"}`);
        const shown = Math.min(stage.count, 3);
        const packages = Array.from({ length: shown }, (_, k) => packageShape(x - 16 + k * 16, y - 26 - (k % 2) * 4, 0.5, {}, 0, problem ? "waiting" : "default")).join("");
        node.innerHTML = `
            <circle cx="${x}" cy="${y}" r="16" class="world__dot"/>
            <text x="${x}" y="${y + 5}" class="world__count">${stage.count}</text>
            ${packages}
            ${stage.count > 3 ? `<text x="${x + 34}" y="${y - 30}" class="world__more">+${stage.count - 3}</text>` : ""}
            <text x="${x}" y="${y + 38}" class="world__label">${escapeHtml(stage.label.replace("Arrived at sorting facility", "Sorting facility"))}</text>`;
        svg.appendChild(node);
    });
    if (canAnimate()) {
        window.gsap.from("#world-svg .world__node", { opacity: 0, y: 10, stagger: 0.06, duration: 0.35, delay: 0.4 });
        $$("#world-svg .world__node.is-busy").forEach((node) => animateIdle(node));
    }
}

function renderBrandPerformance(rows) {
    const target = $("#brand-performance");
    if (!rows.length) {
        target.innerHTML = emptyState("No brands yet", "Create a brand in Brand Studio.", "", "palette");
        return;
    }
    target.innerHTML = `<ul class="brand-perf">${rows.map((b) => {
        const total = b.assets || 1;
        return `<li>
            <a href="/pages/brand-studio.html?brand=${b.brand_id}" class="brand-perf__name"><i style="background:${b.primary || "var(--sage)"}"></i>${escapeHtml(b.name)}</a>
            <div class="brand-perf__bar" role="img" aria-label="${b.approved} approved, ${b.pending} pending, ${b.rejected} rejected of ${b.assets} assets">
                ${b.assets ? `<span class="is-approved" style="flex:${b.approved / total}"></span><span class="is-pending" style="flex:${b.pending / total}"></span><span class="is-rejected" style="flex:${b.rejected / total}"></span>` : '<span class="is-empty" style="flex:1"></span>'}
            </div>
            <span class="mono text-xs">${b.assets ? `${b.approved}/${b.pending}/${b.rejected}` : "no assets"}</span>
            <div class="brand-perf__coverage" role="img" aria-label="${b.stages_with_approved_art} of 10 stages have approved art">
                ${Array.from({ length: 10 }, (_, i) => `<b class="${i < b.stages_with_approved_art ? "is-on" : ""}"></b>`).join("")}
            </div>
            <span class="text-xs text-muted" title="${b.tvs_provisional ? "Provisional: no human rating yet. " : ""}${b.tvs_includes_demo ? "Includes demo images (not AI output)." : ""}">TVS ${b.mean_tvs ?? "—"}${b.mean_tvs != null && (b.tvs_provisional || b.tvs_includes_demo) ? ` <em class="perf-flag">${[b.tvs_provisional ? "provisional" : "", b.tvs_includes_demo ? "demo" : ""].filter(Boolean).join(" · ")}</em>` : ""}</span>
        </li>`;
    }).join("")}</ul>`;
    stagger($$(".brand-perf li"), { y: 8, each: 0.06 });
}
