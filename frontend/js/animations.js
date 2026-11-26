/**
 * Reusable animation helpers built on GSAP + ScrollTrigger.
 *
 * Every helper:
 *   - checks prefers-reduced-motion and simply shows the final state if set
 *   - works without GSAP (if the CDN is unreachable, content is still shown)
 *   - only animates transform/opacity/stroke properties (cheap for the browser)
 */
import { prefersReducedMotion } from "./common.js";

const gsapReady = () => typeof window.gsap !== "undefined";
export const canAnimate = () => gsapReady() && !prefersReducedMotion();

if (gsapReady() && window.ScrollTrigger) {
    window.gsap.registerPlugin(window.ScrollTrigger);
}

/** Page entrance: fade the main content up. */
export function pageEnter(root = document.querySelector("main")) {
    if (!root || !canAnimate()) return;
    window.gsap.from(root, { opacity: 0, y: 12, duration: 0.45, ease: "power2.out" });
}

/** Stagger a list of elements in (cards, rows, grid items). */
export function stagger(elements, options = {}) {
    const items = Array.from(elements || []);
    if (!items.length || !canAnimate()) return;
    window.gsap.from(items, { opacity: 0, y: options.y ?? 16, duration: 0.45, stagger: options.each ?? 0.06,
        ease: "power2.out", delay: options.delay ?? 0, clearProps: "transform,opacity" });
}

/** Elements with [data-reveal] fade up when scrolled into view. */
export function scrollReveal(selector = "[data-reveal]") {
    const items = document.querySelectorAll(selector);
    if (!items.length || !canAnimate() || !window.ScrollTrigger) return;
    items.forEach((element) => {
        const children = element.hasAttribute("data-reveal-stagger") ? element.children : [element];
        window.gsap.from(children, {
            opacity: 0, y: 28, duration: 0.6, stagger: 0.08, ease: "power2.out",
            scrollTrigger: { trigger: element, start: "top 85%", once: true },
        });
    });
}

/** Count a number up from 0. Uses the REAL value passed in; nothing is invented. */
export function countUp(element, value, decimals = 0, suffix = "") {
    if (value === null || value === undefined || Number.isNaN(Number(value))) {
        element.textContent = "—";
        return;
    }
    const target = Number(value);
    if (!canAnimate()) {
        element.textContent = target.toFixed(decimals) + suffix;
        return;
    }
    const state = { n: 0 };
    window.gsap.to(state, {
        n: target, duration: 1.1, ease: "power2.out",
        onUpdate: () => { element.textContent = state.n.toFixed(decimals) + suffix; },
    });
}

/** Animate a progress bar to a real percentage. */
export function progressTo(bar, percent) {
    const safe = Math.max(0, Math.min(100, Number(percent) || 0));
    if (!canAnimate()) { bar.style.width = safe + "%"; return; }
    window.gsap.to(bar, { width: safe + "%", duration: 1, ease: "power2.out" });
}

/** Draw an SVG path/line like a pen stroke. */
export function drawPath(path, duration = 1.4, delay = 0) {
    if (!path) return null;
    const length = path.getTotalLength ? path.getTotalLength() : 1000;
    path.style.strokeDasharray = `${length}`;
    if (!canAnimate()) { path.style.strokeDashoffset = "0"; return null; }
    path.style.strokeDashoffset = `${length}`;
    return window.gsap.to(path, { strokeDashoffset: 0, duration, delay, ease: "power1.inOut" });
}

/** Move an element along an SVG path (used by the truck, package and journey animations). */
export function moveAlongPath(element, path, { duration = 4, repeat = 0, toProgress = 1, onComplete } = {}) {
    if (!element || !path) return null;
    const length = path.getTotalLength();
    const place = (progress) => {
        const point = path.getPointAtLength(length * progress);
        const ahead = path.getPointAtLength(Math.min(length, length * progress + 1));
        const angle = Math.atan2(ahead.y - point.y, ahead.x - point.x) * 180 / Math.PI;
        element.setAttribute("transform", `translate(${point.x} ${point.y}) rotate(${element.dataset.rotate === "false" ? 0 : angle})`);
    };
    if (!canAnimate()) { place(toProgress); onComplete?.(); return null; }
    const state = { p: 0 };
    return window.gsap.to(state, { p: toProgress, duration, repeat, ease: repeat ? "none" : "power2.inOut",
        onUpdate: () => place(state.p), onComplete });
}

/** Brand DNA Scanner: sweep a beam over an image while real extraction runs. Returns stop(). */
export function startScanner(container) {
    container.classList.add("is-scanning");
    let tween = null;
    const beam = container.querySelector(".scanner-beam");
    if (beam && canAnimate()) {
        tween = window.gsap.fromTo(beam, { top: "-8%" }, { top: "100%", duration: 1.1, repeat: -1, ease: "sine.inOut", yoyo: true });
    }
    return () => { tween?.kill(); container.classList.remove("is-scanning"); };
}

/** Reveal palette swatches one by one, expanding from zero width. */
export function revealSwatches(swatches) {
    if (!canAnimate()) return;
    window.gsap.from(swatches, { scale: 0.4, opacity: 0, duration: 0.45, stagger: 0.09, ease: "back.out(1.6)" });
}

/**
 * Generative Reveal - a PRESENTATION effect shown only after a real image has
 * arrived. Random noise on a canvas dissolves to reveal the image. It does not
 * show the model's real denoising steps.
 */
export function generativeReveal(canvas, imageUrl, duration = 1.2) {
    return new Promise((resolve) => {
        const image = new Image();
        image.onload = () => {
            const width = canvas.width = 256;
            const height = canvas.height = 256;
            const ctx = canvas.getContext("2d");
            ctx.drawImage(image, 0, 0, width, height);
            if (!canAnimate()) { resolve(); return; }
            const target = ctx.getImageData(0, 0, width, height);
            const frame = ctx.createImageData(width, height);
            const noise = new Uint8ClampedArray(target.data.length);
            for (let i = 0; i < noise.length; i++) noise[i] = Math.random() * 255;
            const start = performance.now();
            function step(now) {
                const t = Math.min(1, (now - start) / (duration * 1000));
                const eased = 1 - Math.pow(1 - t, 3);
                for (let i = 0; i < target.data.length; i += 4) {
                    frame.data[i] = noise[i] + (target.data[i] - noise[i]) * eased;
                    frame.data[i + 1] = noise[i + 1] + (target.data[i + 1] - noise[i + 1]) * eased;
                    frame.data[i + 2] = noise[i + 2] + (target.data[i + 2] - noise[i + 2]) * eased;
                    frame.data[i + 3] = 255;
                }
                ctx.putImageData(frame, 0, 0);
                if (t < 1) requestAnimationFrame(step); else resolve();
            }
            requestAnimationFrame(step);
        };
        image.onerror = () => resolve();
        image.src = imageUrl;
    });
}

/** Score ring: animate the SVG circle to a real 0-100 value. */
export function animateScoreRing(ring, score) {
    const circle = ring.querySelector(".score-ring__value");
    const label = ring.querySelector("strong");
    const radius = Number(circle.getAttribute("r"));
    const circumference = 2 * Math.PI * radius;
    circle.style.strokeDasharray = `${circumference}`;
    const value = score === null || score === undefined ? 0 : Math.max(0, Math.min(100, score));
    const offset = circumference * (1 - value / 100);
    if (!canAnimate()) {
        circle.style.strokeDashoffset = `${offset}`;
    } else {
        circle.style.strokeDashoffset = `${circumference}`;
        window.gsap.to(circle, { strokeDashoffset: offset, duration: 1.2, ease: "power2.out" });
    }
    countUp(label, score, 1);
}

/** Approval stamp animation (pure CSS keyframes, so it also works without GSAP). */
export function stamp(container, text, variant = "approved") {
    const el = document.createElement("div");
    el.className = `approval-stamp approval-stamp--${variant}`;
    el.textContent = text;
    el.setAttribute("aria-hidden", "true");
    container.appendChild(el);
    setTimeout(() => el.remove(), 2200);
}

/** Small success checkmark that draws itself. */
export function successCheck(target) {
    target.innerHTML = '<svg class="check-draw" viewBox="0 0 52 52" width="52" height="52" aria-hidden="true"><circle cx="26" cy="26" r="24" fill="#657E6C"/><path d="M15 27l7 7 15-15" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    if (canAnimate()) window.gsap.from(target.firstElementChild, { scale: 0.4, opacity: 0, duration: 0.35, ease: "back.out(2)" });
}
