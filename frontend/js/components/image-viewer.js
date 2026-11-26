/**
 * Fullscreen image inspector used by the Generation Playground, Asset Library and Approval Center.
 *
 *   openViewer([{ src, title, caption, palette }], startIndex)
 *
 * Features: zoom (buttons, +/- keys, mouse wheel), drag to pan, arrow keys between images,
 * Esc to close, optional browser Fullscreen API, and a colour strip when a palette is given.
 * Focus is trapped inside the dialog and returned to the opener on close.
 */
import { escapeHtml, icon } from "../common.js";
import { canAnimate } from "../animations.js";

export function openViewer(images, startIndex = 0) {
    if (!images.length) return;
    let index = startIndex;
    let zoom = 1;
    let pan = { x: 0, y: 0 };
    const opener = document.activeElement;

    const root = document.createElement("div");
    root.className = "viewer";
    root.setAttribute("role", "dialog");
    root.setAttribute("aria-modal", "true");
    root.setAttribute("aria-label", "Image inspector");
    root.innerHTML = `
        <div class="viewer__bar">
            <strong class="viewer__title"></strong>
            <span class="viewer__count mono"></span>
            <div class="viewer__tools">
                <button class="btn btn--ghost btn--sm" data-act="out" aria-label="Zoom out">−</button>
                <span class="viewer__zoom mono" aria-live="polite">100%</span>
                <button class="btn btn--ghost btn--sm" data-act="in" aria-label="Zoom in">+</button>
                <button class="btn btn--ghost btn--sm" data-act="reset">Fit</button>
                <button class="btn btn--ghost btn--sm" data-act="full">Fullscreen</button>
                <button class="btn btn--ghost btn--icon" data-act="close" aria-label="Close inspector">${icon("close")}</button>
            </div>
        </div>
        <div class="viewer__stage">
            <button class="viewer__nav viewer__nav--prev" data-act="prev" aria-label="Previous image">‹</button>
            <img class="viewer__img" alt="" draggable="false">
            <button class="viewer__nav viewer__nav--next" data-act="next" aria-label="Next image">›</button>
        </div>
        <div class="viewer__foot"><p class="viewer__caption"></p><div class="viewer__palette"></div></div>`;
    document.body.appendChild(root);
    const img = root.querySelector(".viewer__img");

    function applyTransform() {
        img.style.transform = `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`;
        root.querySelector(".viewer__zoom").textContent = `${Math.round(zoom * 100)}%`;
        img.style.cursor = zoom > 1 ? "grab" : "zoom-in";
    }
    function show(i) {
        index = (i + images.length) % images.length;
        const item = images[index];
        zoom = 1; pan = { x: 0, y: 0 };
        img.src = item.src;
        img.alt = item.title || "Generated image";
        root.querySelector(".viewer__title").textContent = item.title || "";
        root.querySelector(".viewer__count").textContent = images.length > 1 ? `${index + 1} / ${images.length}` : "";
        root.querySelector(".viewer__caption").textContent = item.caption || "";
        root.querySelector(".viewer__palette").innerHTML = (item.palette || [])
            .map((c) => `<span style="background:${c.hex};flex:${c.percentage || 1}" title="${escapeHtml(c.hex)}${c.percentage ? " " + c.percentage + "%" : ""}"></span>`).join("");
        root.querySelectorAll(".viewer__nav").forEach((b) => { b.hidden = images.length < 2; });
        applyTransform();
        if (canAnimate()) window.gsap.fromTo(img, { opacity: 0, scale: 0.96 }, { opacity: 1, scale: 1, duration: 0.3, clearProps: "scale" });
    }
    const setZoom = (value) => { zoom = Math.min(6, Math.max(1, value)); if (zoom === 1) pan = { x: 0, y: 0 }; applyTransform(); };

    function close() {
        document.removeEventListener("keydown", onKey);
        if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
        const done = () => { root.remove(); opener?.focus?.(); };
        if (canAnimate()) window.gsap.to(root, { opacity: 0, duration: 0.18, onComplete: done }); else done();
    }
    function onKey(event) {
        if (event.key === "Escape") close();
        else if (event.key === "ArrowRight") show(index + 1);
        else if (event.key === "ArrowLeft") show(index - 1);
        else if (event.key === "+" || event.key === "=") setZoom(zoom + 0.5);
        else if (event.key === "-") setZoom(zoom - 0.5);
        else if (event.key === "Tab") {
            const focusable = Array.from(root.querySelectorAll("button:not([hidden])"));
            const first = focusable[0], last = focusable[focusable.length - 1];
            if (event.shiftKey && document.activeElement === first) { last.focus(); event.preventDefault(); }
            else if (!event.shiftKey && document.activeElement === last) { first.focus(); event.preventDefault(); }
        }
    }

    root.addEventListener("click", (event) => {
        const act = event.target.closest("[data-act]")?.dataset.act;
        if (act === "close" || event.target === root) close();
        if (act === "in") setZoom(zoom + 0.5);
        if (act === "out") setZoom(zoom - 0.5);
        if (act === "reset") setZoom(1);
        if (act === "prev") show(index - 1);
        if (act === "next") show(index + 1);
        if (act === "full") {
            if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
            else root.requestFullscreen?.().catch(() => {});
        }
    });
    img.addEventListener("click", () => { if (zoom === 1) setZoom(2); });
    root.querySelector(".viewer__stage").addEventListener("wheel", (event) => { event.preventDefault(); setZoom(zoom + (event.deltaY < 0 ? 0.25 : -0.25)); }, { passive: false });

    // Drag to pan when zoomed in (pointer events work for mouse, pen and touch).
    let drag = null;
    img.addEventListener("pointerdown", (event) => { if (zoom <= 1) return; drag = { x: event.clientX - pan.x, y: event.clientY - pan.y }; img.setPointerCapture(event.pointerId); img.style.cursor = "grabbing"; });
    img.addEventListener("pointermove", (event) => { if (!drag) return; pan = { x: event.clientX - drag.x, y: event.clientY - drag.y }; applyTransform(); });
    img.addEventListener("pointerup", () => { drag = null; applyTransform(); });

    document.addEventListener("keydown", onKey);
    show(index);
    if (canAnimate()) window.gsap.from(root, { opacity: 0, duration: 0.2 });
    root.querySelector('[data-act="close"]').focus();
    return { close };
}
