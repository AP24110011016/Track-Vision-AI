/**
 * Shared journey timeline used by the Journey Builder and the customer
 * tracking page. Milestone states are computed ONLY from recorded events.
 */
import { escapeHtml } from "./common.js";
import { canAnimate, drawPath, moveAlongPath } from "./animations.js";
import { stageIllustration } from "./components/stage-illustrations.js";
import { hop } from "./components/package-character.js";

const SVG_NS = "http://www.w3.org/2000/svg";

/**
 * events: the ten event definitions (ordered); historyCodes: event codes that occurred;
 * status: current shipment status.
 * Returns [{code, label, state}] where state is done | current | upcoming | skipped | problem | not_occurred.
 */
export function computeMilestones(events, historyCodes, status) {
    const occurred = new Set(historyCodes);
    const currentEvent = events.find((e) => e.code === status);
    // highest "main path" order reached so far (problem states do not move the parcel forward)
    const reachedOrder = Math.max(0, ...events.filter((e) => occurred.has(e.code) && !e.is_problem).map((e) => e.order));
    return events.map((event) => {
        let state;
        if (event.code === status) state = event.is_problem ? "problem" : "current";
        else if (event.is_problem) state = occurred.has(event.code) ? "problem-past" : "not_occurred";
        else if (occurred.has(event.code)) state = "done";
        else if (event.order < reachedOrder) state = "skipped";
        else state = "upcoming";
        return { ...event, state, isCurrent: event.code === status, currentIsProblem: !!currentEvent?.is_problem };
    });
}

function el(name, attrs = {}) {
    const node = document.createElementNS(SVG_NS, name);
    Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
    return node;
}

/** Draw the winding timeline, nodes, progress line, ripple pin and moving package. */
/** Short names for the long stages. Case-insensitive: some pages use Title Case labels. */
const SHORT_LABELS = { "arrived at sorting facility": "At facility", "successfully delivered": "Delivered", "customs clearance": "Customs" };
export function shortLabel(label) {
    const short = SHORT_LABELS[label.toLowerCase()];
    if (!short) return label;
    const titleCase = label.split(" ").every((word) => /^[A-Z]/.test(word) || ["at", "for"].includes(word));
    return titleCase ? short.replace(/\b\w/g, (c) => c.toUpperCase()) : short;
}

export function renderJourneySvg(svg, milestones, { colour } = {}) {
    while (svg.lastChild && svg.lastChild.nodeName !== "title") svg.removeChild(svg.lastChild);
    const points = milestones.map((m, i) => ({ x: 55 + i * 99, y: i % 2 === 0 ? 70 : 110 }));
    const d = points.map((p, i) => {
        if (i === 0) return `M ${p.x} ${p.y}`;
        const prev = points[i - 1];
        const mid = (prev.x + p.x) / 2;
        return `C ${mid} ${prev.y}, ${mid} ${p.y}, ${p.x} ${p.y}`;
    }).join(" ");
    svg.appendChild(el("path", { d, class: "j-track" }));

    // progress = up to the current node (or the last reached main node)
    let currentIndex = milestones.findIndex((m) => m.isCurrent);
    if (currentIndex < 0) currentIndex = 0;
    const progressD = d.split(" C ").slice(0, currentIndex + 1).join(" C ");
    const progress = el("path", { d: progressD, class: "j-progress" });
    if (colour) progress.style.stroke = colour;
    svg.appendChild(progress);

    milestones.forEach((m, i) => {
        const p = points[i];
        const classes = ["j-node", `is-${m.state.replace("problem-past", "problem")}`];
        if (m.state === "problem" || m.state === "problem-past") classes.push("is-problem");
        if (m.code === "delivery_exception") classes.push("is-exception");
        if (m.isCurrent) classes.push("is-current");
        const g = el("g", { class: classes.join(" "), transform: `translate(${p.x} ${p.y})` });
        if (m.isCurrent) g.appendChild(el("circle", { r: 18, class: "j-ripple" }));
        g.appendChild(el("circle", { r: 11, class: "j-dot" }));
        if (m.state === "done" || (m.isCurrent && m.code === "delivered")) {
            g.appendChild(el("path", { d: "M-5 0 l3.5 3.5 L5 -4", class: "j-check" }));
        }
        // First and last labels are anchored to their outer edge so they stay inside the drawing.
        // (classes, not attributes: the stylesheet's text-anchor would override an attribute)
        const edge = i === 0 ? { x: -14, class: "j-label--start" } : i === milestones.length - 1 ? { x: 14, class: "j-label--end" } : {};
        const label = el("text", { y: i % 2 === 0 ? -22 : 32, ...edge });
        label.textContent = shortLabel(m.label);
        g.appendChild(label);
        const title = el("title");
        title.textContent = `${m.label}: ${stateLabel(m.state)}`;
        g.appendChild(title);
        svg.appendChild(g);
    });

    // package marker that travels to the current node
    const parcel = el("g", { "data-rotate": "false" });
    // parcel marker: Muted Lavender box with charcoal outline (theme colours, read from CSS variables)
    const css = getComputedStyle(document.documentElement);
    const lavender = css.getPropertyValue("--lavender").trim() || "#E5DDF0";
    const charcoal = css.getPropertyValue("--text").trim() || "#343A40";
    // The outer <g> is positioned along the path; the inner one is the Living Package (it can hop
    // without fighting the outer transform).
    const body = el("g", { class: "living-package" });
    body.appendChild(el("rect", { x: -9, y: -8, width: 18, height: 16, rx: 3, fill: lavender, stroke: charcoal, "stroke-width": 1.5 }));
    body.appendChild(el("path", { d: "M-9 -2 h18", stroke: charcoal, "stroke-width": 1.5 }));
    body.appendChild(el("circle", { cx: -3.5, cy: 2.5, r: 1.4, fill: charcoal }));
    body.appendChild(el("circle", { cx: 3.5, cy: 2.5, r: 1.4, fill: charcoal }));
    parcel.appendChild(body);
    svg.appendChild(parcel);

    drawPath(svg.querySelector(".j-track"), 0.9);
    const tween = drawPath(progress, 1.4, 0.4);
    const length = progress.getTotalLength();
    const total = svg.querySelector(".j-track").getTotalLength();
    // the package hops once when it arrives at the current stage
    moveAlongPath(parcel, svg.querySelector(".j-track"), { duration: 1.8, toProgress: total ? length / total : 0, onComplete: () => hop(parcel) });
    if (canAnimate()) {
        window.gsap.from(svg.querySelectorAll(".j-node"), { scale: 0, transformOrigin: "center", opacity: 0, stagger: 0.07, duration: 0.35, delay: 0.3, ease: "back.out(2)" });
    }
    return tween;
}

export function stateLabel(state) {
    return {
        done: "completed", current: "current stage", upcoming: "upcoming", skipped: "not required",
        problem: "current issue", "problem-past": "occurred earlier", not_occurred: "did not occur",
    }[state] || state;
}

/**
 * Milestone cards. Approved AI art is shown when it exists; otherwise the hand-built stage
 * illustration in the brand's colours (clearly labelled "standard art").
 */
export function milestoneListHtml(milestones, artByEvent, palette = {}) {
    return milestones.map((m) => {
        const art = artByEvent[m.code];
        let cls = m.isCurrent ? "is-current" : m.state === "upcoming" ? "is-upcoming" : m.state === "done" ? "is-done" : "";
        if (m.state.startsWith("problem")) cls += m.code === "delivery_exception" ? " is-problem is-exception" : " is-problem";
        return `<li class="milestone ${cls}">
            <button class="milestone__button" data-code="${m.code}" aria-expanded="false" aria-label="${escapeHtml(m.label)}: ${stateLabel(m.state)}. Show details">
                ${art ? `<img src="${art.image_url}" alt="" loading="lazy">`
                      : `<div class="milestone__fallback">${stageIllustration(m.code, palette, { title: "" })}</div>`}
                <strong>${m.order}. ${escapeHtml(m.label)}</strong>
                <span class="text-muted">${stateLabel(m.state)} · ${art ? (art.is_placeholder ? "approved demo art" : "approved AI art") : "standard art"}</span>
            </button>
        </li>`;
    }).join("");
}
