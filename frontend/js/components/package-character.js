/**
 * The Living Package - TrackVision's recurring character.
 *
 * One simple, recognisable shape (box + tape + two dot eyes) that appears in the
 * landing hero, the dashboard logistics world, the Journey Builder storyline, the
 * stage illustrations and the customer tracking timeline. Its motion always means
 * the same thing: "this is where the shipment is in the workflow".
 *
 * Moods change the eyes only (kept minimal so it stays professional):
 *   default - two dots      waiting - half-closed      concerned - tilted brows
 */
import { canAnimate } from "../animations.js";

const SVG_NS = "http://www.w3.org/2000/svg";

/** SVG markup for the package at (x, y) - centre-bottom anchor - with scale and rotation. */
export function packageShape(x, y, scale = 1, colours = {}, rotate = 0, mood = "default") {
    const box = colours.accent || "#E5DDF0";
    const tape = colours.primary || "#657E6C";
    const ink = colours.ink || "#343A40";
    const eyes = {
        default: `<circle cx="-7" cy="-14" r="2.4" fill="${ink}"/><circle cx="7" cy="-14" r="2.4" fill="${ink}"/>`,
        waiting: `<path d="M-10 -14 h6 M4 -14 h6" stroke="${ink}" stroke-width="2.4" stroke-linecap="round"/>`,
        concerned: `<circle cx="-7" cy="-13" r="2.2" fill="${ink}"/><circle cx="7" cy="-13" r="2.2" fill="${ink}"/><path d="M-11 -19 l7 2 M11 -19 l-7 2" stroke="${ink}" stroke-width="1.8" stroke-linecap="round"/>`,
    }[mood] || "";
    return `<g class="living-package" transform="translate(${x} ${y}) rotate(${rotate}) scale(${scale})">
        <ellipse cx="0" cy="2" rx="22" ry="4" fill="${ink}" opacity=".12"/>
        <rect x="-20" y="-34" width="40" height="34" rx="5" fill="${box}" stroke="${ink}" stroke-width="2"/>
        <rect x="-4" y="-34" width="8" height="34" fill="${tape}"/>
        <path d="M-20 -26 h40" stroke="${ink}" stroke-width="1.2" opacity=".35"/>
        <g class="living-package__eyes">${eyes}</g>
    </g>`;
}

/** Create a package <g> element that can be moved along a path (for SVG scenes). */
export function createPackageNode(svg, colours = {}, scale = 0.8) {
    const group = document.createElementNS(SVG_NS, "g");
    group.setAttribute("class", "package-traveller");
    group.dataset.rotate = "false";
    group.innerHTML = packageShape(0, 12, scale, colours);
    svg.appendChild(group);
    return group;
}

/** Small idle "breathing" bounce + occasional blink. Respects reduced motion. */
export function animateIdle(root) {
    if (!canAnimate() || !root) return null;
    const gsap = window.gsap;
    const body = root.querySelector(".living-package");
    const eyes = root.querySelector(".living-package__eyes");
    const tl = gsap.timeline({ repeat: -1, repeatDelay: 2.4 });
    if (eyes) tl.to(eyes, { scaleY: 0.1, transformOrigin: "50% 50%", duration: 0.08, yoyo: true, repeat: 1 });
    if (body) gsap.to(body, { y: "-=2", duration: 1.4, yoyo: true, repeat: -1, ease: "sine.inOut" });
    return tl;
}

/** A small hop - used when the package arrives at a new milestone. */
export function hop(node) {
    if (!canAnimate() || !node) return;
    const inner = node.querySelector(".living-package") || node;
    window.gsap.fromTo(inner, { y: 0 }, { y: -10, duration: 0.22, yoyo: true, repeat: 1, ease: "power2.out" });
}
