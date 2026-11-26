/**
 * The ten-stage illustration family (hand-built SVG, not AI output).
 *
 * Every stage shares the same grammar so the set reads as one family:
 *   - 240 x 180 canvas, cream sky, one soft ground band
 *   - the Living Package (our recurring character) is always in the scene
 *   - three colour roles: primary (structures), secondary (surfaces), accent (highlight)
 *
 * Uses:
 *   - fallback visuals on the customer tracking page when no approved AI image exists
 *   - landing-page stage preview and "visual consistency" demo (recoloured per brand)
 *   - Journey Builder storyline cards
 *
 * The "delivered" scene shows a parcel at a door but no tick/confirmation symbol:
 * an illustration must never look like proof of delivery.
 */
import { packageShape } from "./package-character.js";

export const THEME_COLOURS = { primary: "#657E6C", secondary: "#B3C4B4", accent: "#E5DDF0", ink: "#343A40", sky: "#FAF7EF", ground: "#E8EFE8" };

const SCENES = {
    order_confirmed: (c) => `
        <rect x="58" y="42" width="66" height="88" rx="8" fill="#FFFFFF" stroke="${c.ink}" stroke-width="2"/>
        <rect x="78" y="34" width="26" height="14" rx="4" fill="${c.primary}"/>
        ${[62, 80, 98].map((y) => `<rect x="70" y="${y}" width="10" height="10" rx="3" fill="${c.accent}" stroke="${c.ink}" stroke-width="1.5"/><rect x="86" y="${y + 3}" width="28" height="4" rx="2" fill="${c.secondary}"/>`).join("")}
        ${packageShape(158, 140, 1.1, c)}`,
    package_processing: (c) => `
        <rect x="40" y="112" width="160" height="10" rx="4" fill="${c.primary}"/>
        <rect x="52" y="122" width="8" height="26" fill="${c.primary}"/><rect x="180" y="122" width="8" height="26" fill="${c.primary}"/>
        <circle cx="168" cy="98" r="12" fill="${c.accent}" stroke="${c.ink}" stroke-width="2"/><circle cx="168" cy="98" r="4" fill="#FFFFFF" stroke="${c.ink}" stroke-width="1.5"/>
        <rect x="132" y="70" width="10" height="34" rx="2" fill="${c.secondary}" opacity=".7"/>
        ${packageShape(100, 112, 1.15, c)}`,
    picked_up: (c) => `
        <rect x="104" y="66" width="104" height="62" rx="8" fill="${c.primary}"/>
        <rect x="104" y="66" width="44" height="62" rx="6" fill="${c.secondary}" stroke="${c.ink}" stroke-width="2"/>
        <circle cx="128" cy="134" r="10" fill="${c.ink}"/><circle cx="190" cy="134" r="10" fill="${c.ink}"/>
        <path d="M60 128 C66 104 78 96 92 96" stroke="${c.ink}" stroke-width="3" fill="none" stroke-linecap="round"/>
        ${packageShape(74, 78, 0.95, c, -8)}`,
    in_transit: (c) => `
        <path d="M0 142 C60 120 120 150 240 126" stroke="${c.ink}" stroke-width="10" fill="none" opacity=".75"/>
        <path d="M0 142 C60 120 120 150 240 126" stroke="#FFFFFF" stroke-width="2" stroke-dasharray="10 10" fill="none"/>
        <rect x="70" y="80" width="78" height="44" rx="6" fill="${c.primary}"/>
        <rect x="148" y="94" width="34" height="30" rx="6" fill="${c.secondary}" stroke="${c.ink}" stroke-width="2"/>
        <circle cx="92" cy="128" r="9" fill="${c.ink}"/><circle cx="164" cy="128" r="9" fill="${c.ink}"/>
        ${packageShape(108, 80, 0.85, c)}
        <path d="M40 90 h18 M30 102 h22 M44 114 h12" stroke="${c.primary}" stroke-width="3" stroke-linecap="round" opacity=".5"/>`,
    arrived_at_facility: (c) => `
        <path d="M30 104 L120 58 L210 104 Z" fill="${c.secondary}"/>
        <rect x="42" y="104" width="156" height="34" fill="#FFFFFF" stroke="${c.ink}" stroke-width="2"/>
        <rect x="30" y="132" width="180" height="10" rx="5" fill="${c.ink}"/>
        ${[48, 72, 96, 120, 144, 168, 192].map((x) => `<circle cx="${x}" cy="137" r="2" fill="#FFFFFF"/>`).join("")}
        <rect x="140" y="112" width="20" height="18" rx="3" fill="${c.accent}" stroke="${c.ink}" stroke-width="1.5"/>
        ${packageShape(90, 132, 0.8, c)}`,
    customs_clearance: (c) => `
        <rect x="36" y="110" width="168" height="12" rx="4" fill="${c.primary}"/>
        <rect x="132" y="80" width="52" height="30" rx="4" fill="#FFFFFF" stroke="${c.ink}" stroke-width="2"/>
        <path d="M140 90 h34 M140 98 h24" stroke="${c.secondary}" stroke-width="4" stroke-linecap="round"/>
        <rect x="186" y="66" width="12" height="20" rx="3" fill="${c.ink}"/><rect x="180" y="86" width="24" height="8" rx="3" fill="${c.accent}" stroke="${c.ink}" stroke-width="1.5"/>
        ${packageShape(88, 110, 1, c)}`,
    out_for_delivery: (c) => `
        ${[24, 72, 168].map((x, i) => `<rect x="${x}" y="${64 + i * 6}" width="40" height="${62 - i * 6}" fill="${i === 1 ? c.secondary : "#FFFFFF"}" stroke="${c.ink}" stroke-width="2"/><path d="M${x - 4} ${64 + i * 6} L${x + 20} ${46 + i * 6} L${x + 44} ${64 + i * 6} Z" fill="${c.primary}"/>`).join("")}
        <rect x="100" y="96" width="62" height="34" rx="6" fill="${c.primary}"/><rect x="162" y="106" width="22" height="24" rx="5" fill="${c.secondary}" stroke="${c.ink}" stroke-width="2"/>
        <circle cx="118" cy="132" r="8" fill="${c.ink}"/><circle cx="170" cy="132" r="8" fill="${c.ink}"/>
        ${packageShape(130, 96, 0.65, c)}`,
    delivery_delayed: (c) => `
        <path d="M150 56 a16 16 0 0 1 30 -6 a14 14 0 0 1 22 14 a10 10 0 0 1 -4 20 h-48 a14 14 0 0 1 0 -28 z" fill="#FFFFFF" stroke="${c.ink}" stroke-width="2"/>
        <circle cx="70" cy="62" r="20" fill="#FFFFFF" stroke="${c.ink}" stroke-width="2.5"/>
        <path d="M70 50 V62 L79 68" stroke="${c.ink}" stroke-width="3" fill="none" stroke-linecap="round"/>
        <rect x="88" y="96" width="70" height="36" rx="6" fill="${c.primary}" opacity=".85"/><rect x="158" y="106" width="26" height="26" rx="5" fill="${c.secondary}" stroke="${c.ink}" stroke-width="2"/>
        <circle cx="108" cy="134" r="8" fill="${c.ink}"/><circle cx="170" cy="134" r="8" fill="${c.ink}"/>
        ${packageShape(120, 96, 0.7, c, 0, "waiting")}`,
    delivery_exception: (c) => `
        <path d="M170 52 L196 98 H144 Z" fill="${c.accent}" stroke="${c.ink}" stroke-width="2.5" stroke-linejoin="round"/>
        <path d="M170 68 V84 M170 90 v1" stroke="${c.ink}" stroke-width="4" stroke-linecap="round"/>
        <path d="M44 92 a22 22 0 0 1 44 0" stroke="${c.primary}" stroke-width="6" fill="none"/>
        <rect x="38" y="90" width="12" height="20" rx="5" fill="${c.primary}"/><rect x="82" y="90" width="12" height="20" rx="5" fill="${c.primary}"/>
        ${packageShape(118, 140, 1.05, c, 0, "concerned")}`,
    delivered: (c) => `
        <rect x="120" y="36" width="76" height="104" rx="4" fill="${c.secondary}" stroke="${c.ink}" stroke-width="2"/>
        <rect x="132" y="48" width="52" height="92" rx="3" fill="${c.primary}"/>
        <circle cx="174" cy="96" r="3" fill="${c.accent}"/>
        <rect x="100" y="138" width="116" height="8" rx="3" fill="${c.ink}" opacity=".7"/>
        <path d="M206 138 v-22 M206 120 c-10 -2 -12 -12 -6 -16 M206 124 c10 -2 12 -12 6 -16" stroke="${c.primary}" stroke-width="3" fill="none" stroke-linecap="round"/>
        <rect x="198" y="128" width="16" height="12" rx="2" fill="${c.accent}" stroke="${c.ink}" stroke-width="1.5"/>
        ${packageShape(100, 138, 0.95, c)}`,
};

const HEX = /^#[0-9a-f]{3}([0-9a-f]{3})?$/i;
const escapeAttr = (text) => String(text).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/**
 * Return an <svg> string for one stage. `colours` may be a brand palette {primary, secondary, accent};
 * only valid hex colours are used (anything else falls back to the theme colour).
 * Pass `title: ""` for a purely decorative image (hidden from screen readers).
 */
export function stageIllustration(eventCode, colours = {}, { title } = {}) {
    const safe = Object.entries(colours || {}).filter(([, v]) => typeof v === "string" && HEX.test(v));
    const c = { ...THEME_COLOURS, ...Object.fromEntries(safe) };
    const scene = SCENES[eventCode];
    if (!scene) return "";
    const a11y = title === "" ? 'aria-hidden="true" focusable="false"' : `role="img" aria-label="${escapeAttr(title || "Standard illustration")}"`;
    return `<svg class="stage-art" viewBox="0 0 240 180" ${a11y} xmlns="http://www.w3.org/2000/svg">
        <rect width="240" height="180" fill="${c.sky}"/>
        <circle cx="206" cy="34" r="16" fill="${c.accent}" opacity=".8"/>
        <path d="M0 140 C60 128 140 150 240 134 V180 H0 Z" fill="${c.ground}"/>
        ${scene(c)}
    </svg>`;
}

/** Data URL version (for <img src>, e.g. when an approved image is missing). */
export function stageIllustrationDataUrl(eventCode, colours) {
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(stageIllustration(eventCode, colours))}`;
}
