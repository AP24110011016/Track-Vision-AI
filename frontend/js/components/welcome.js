/**
 * Post-login welcome scene for the dashboard.
 *
 * A greeting with the user's first name, a small road on which the Living Package rides a delivery
 * truck past three stops (brands, shipments, waiting for review), and up to three "next steps"
 * worked out from the real dashboard summary. Every number shown comes from that summary.
 *
 * The full animation plays only right after logging in (auth.js sets sessionStorage "tv-welcome").
 * Later visits, and anyone with reduced motion, see the same scene without movement.
 * Click "Skip" or press Escape to jump to the end.
 */
import { escapeHtml } from "../common.js";
import { canAnimate } from "../animations.js";
import { animateIdle, packageShape } from "./package-character.js";

const WELCOME_FLAG = "tv-welcome";
const STOPS_X = [110, 270, 430];
const ROAD_END = 520;   // where the truck parks

/** Set by auth.js just before it opens the dashboard after a successful login/registration. */
export function markJustLoggedIn() {
    sessionStorage.setItem(WELCOME_FLAG, "1");
}

/** True once per login: reading the flag also clears it. */
export function consumeJustLoggedIn() {
    const value = sessionStorage.getItem(WELCOME_FLAG) === "1";
    sessionStorage.removeItem(WELCOME_FLAG);
    return value;
}

function greeting(date = new Date()) {
    const hour = date.getHours();
    if (hour < 5) return "Working late";
    if (hour < 12) return "Good morning";
    if (hour < 17) return "Good afternoon";
    return "Good evening";
}

function firstName(fullName = "") {
    return fullName.trim().split(/\s+/)[0] || "there";
}

const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

/** Up to three useful next steps, derived only from real numbers in the summary. */
export function nextSteps(summary) {
    const steps = [];
    if (!summary.total_brands) {
        steps.push({ text: "Create your first brand", href: "/pages/brand-studio.html" });
    }
    if (summary.pending_approvals) {
        steps.push({ text: `Review ${plural(summary.pending_approvals, "illustration")} waiting for approval`, href: "/pages/approval-center.html" });
    }
    // The brand with the fewest stages covered by approved art.
    const brands = [...(summary.brand_performance || [])].sort((a, b) => a.stages_with_approved_art - b.stages_with_approved_art);
    const weakest = brands[0];
    if (weakest && weakest.stages_with_approved_art < 10) {
        const missing = 10 - weakest.stages_with_approved_art;
        const howMany = missing === 10 ? "All 10 stages" : `${missing} of 10 stages`;
        steps.push({ text: `${howMany} for ${weakest.name} still use standard art`,
            href: `/pages/generation-studio.html?brand=${weakest.brand_id}` });
    }
    if (!summary.shipment_count) {
        steps.push({ text: "Add your first shipment", href: "/pages/journey-builder.html" });
    }
    if (summary.generation_mode === "placeholder") {
        steps.push({ text: "Connect the Colab GPU service for real AI images", href: "/pages/settings.html" });
    }
    return steps.slice(0, 3);
}

function truckSvg() {
    // Truck body drawn around (0, 0) = middle of the rear wheel line; the Living Package rides in the bed.
    return `<g class="welcome-truck">
        <rect class="welcome-truck__bed" x="-46" y="-30" width="58" height="24" rx="4"/>
        <path class="welcome-truck__cab" d="M12 -26 h18 l12 12 v8 h-30 z"/>
        <path class="welcome-truck__window" d="M16 -22 h11 l8 8 h-19 z"/>
        <circle class="welcome-truck__wheel" cx="-30" cy="-4" r="7"/><circle class="welcome-truck__wheel" cx="28" cy="-4" r="7"/>
        <g class="welcome-truck__cargo">${packageShape(-17, -30, 0.62)}</g>
    </g>`;
}

export function renderWelcome(container, user, summary, { animate = false } = {}) {
    animate = animate && canAnimate();   // reduced motion: same scene, no movement, no Skip button
    const stops = [
        { count: summary.total_brands, label: summary.total_brands === 1 ? "brand" : "brands" },
        { count: summary.shipment_count, label: summary.shipment_count === 1 ? "shipment" : "shipments" },
        { count: summary.pending_approvals, label: "to review" },
    ];
    const steps = nextSteps(summary);
    container.innerHTML = `
        <section class="welcome" aria-labelledby="welcome-title">
            <div class="welcome__text">
                <p class="welcome__eyebrow">${escapeHtml(user.company?.name || "Your workspace")}</p>
                <h2 id="welcome-title">${greeting()}, ${escapeHtml(firstName(user.full_name))}.</h2>
                <p class="welcome__sub">Here is your workspace today. Every number comes straight from your database.</p>
                ${steps.length ? `<ul class="welcome__steps" aria-label="Suggested next steps">${steps.map((step) =>
                    `<li><a href="${step.href}"><span aria-hidden="true">→</span> ${escapeHtml(step.text)}</a></li>`).join("")}</ul>`
                    : '<p class="welcome__done">All ten stages are covered and nothing is waiting for review. Nice work.</p>'}
            </div>
            <div class="welcome__scene">
                <svg viewBox="0 0 560 160" role="img" aria-label="${stops.map((s) => `${s.count} ${s.label}`).join(", ")}">
                    <path class="welcome-road" d="M0 132 H560"/>
                    <path class="welcome-road__dash" d="M0 132 H560"/>
                    ${stops.map((stop, i) => `
                        <g class="welcome-stop" data-stop="${i}" transform="translate(${STOPS_X[i]} 132)">
                            <path class="welcome-stop__pole" d="M0 0 V-62"/>
                            <g class="welcome-stop__bubble">
                                <rect x="-48" y="-112" width="96" height="48" rx="12"/>
                                <text class="welcome-stop__count" y="-86">${stop.count}</text>
                                <text class="welcome-stop__label" y="-71">${escapeHtml(stop.label)}</text>
                            </g>
                        </g>`).join("")}
                    <g id="welcome-truck-pos" transform="translate(${animate ? -70 : ROAD_END} 132)">${truckSvg()}</g>
                </svg>
                ${animate ? '<button class="btn btn--ghost btn--sm welcome__skip" type="button">Skip</button>' : ""}
            </div>
        </section>`;
    animateIdle(container.querySelector(".welcome-truck__cargo"));
    if (animate) return playWelcome(container);
    return Promise.resolve();
}

/** Drive the truck along the road; each stop's bubble pops as the truck passes it. */
function playWelcome(container) {
    const gsap = window.gsap;
    const truck = container.querySelector("#welcome-truck-pos");
    const bubbles = [...container.querySelectorAll(".welcome-stop__bubble")];
    const skip = container.querySelector(".welcome__skip");
    gsap.set(bubbles, { scale: 0, transformOrigin: "50% 100%" });
    return new Promise((resolve) => {
        const position = { x: -70 };
        const timeline = gsap.timeline({
            onComplete: () => { window.removeEventListener("keydown", onKey); skip?.remove(); resolve(); },
        });
        const onKey = (event) => { if (event.key === "Escape") timeline.progress(1); };
        window.addEventListener("keydown", onKey);
        skip?.addEventListener("click", () => timeline.progress(1));

        timeline
            .from(container.querySelectorAll(".welcome__text > *"), { opacity: 0, y: 14, stagger: 0.08, duration: 0.45, ease: "power2.out" })
            .to(position, {
                x: ROAD_END, duration: 2.6, ease: "power1.inOut",
                onUpdate: () => {
                    truck.setAttribute("transform", `translate(${position.x} 132)`);
                    bubbles.forEach((bubble, i) => {
                        if (position.x > STOPS_X[i] - 10 && !bubble.dataset.shown) {
                            bubble.dataset.shown = "1";
                            gsap.to(bubble, { scale: 1, duration: 0.45, ease: "back.out(2.2)" });
                        }
                    });
                },
            }, 0.2)
            // a small settle when the truck parks
            .to(container.querySelector(".welcome-truck"), { rotation: -2, svgOrigin: "0 0", duration: 0.15, yoyo: true, repeat: 1 })
            .add(() => gsap.set(bubbles, { scale: 1 }));   // also correct when skipped mid-way
    });
}
