/**
 * Landing page — scroll story in ten parts.
 *   0 intro (package opens)       5 ten-stage storyline (pinned horizontal scroll)
 *   1 Package Universe hero        6 visual consistency demo (recolour per brand)
 *   2 workflow rail (scroll draw)  7-9 promise, module index, demo links
 *   3 Brand DNA demo               10 CTA with the idle package
 *   4 prompt assembly
 * Every animation has a reduced-motion / no-GSAP fallback that shows the final state.
 */
import { canAnimate, drawPath, moveAlongPath, scrollReveal } from "../animations.js";
import { animateIdle, createPackageNode, hop, packageShape } from "../components/package-character.js";
import { stageIllustration } from "../components/stage-illustrations.js";
import { SAMPLE_PALETTES, STAGES } from "../components/stages.js";

const gsap = window.gsap;
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const SVG_NS = "http://www.w3.org/2000/svg";

/* ---------- 0. intro ---------- */
function playIntro() {
    const intro = $("#intro");
    const seen = sessionStorage.getItem("tv-intro-seen");
    if (!canAnimate() || seen) { intro.remove(); return Promise.resolve(); }
    sessionStorage.setItem("tv-intro-seen", "1");
    return new Promise((resolve) => {
        const finish = () => { window.removeEventListener("keydown", onKey); intro.remove(); resolve(); };
        // Skip: click anywhere on the intro or press Escape.
        const onKey = (event) => { if (event.key === "Escape") timeline.progress(1); };
        window.addEventListener("keydown", onKey);
        intro.addEventListener("click", () => timeline.progress(1), { once: true });
        const timeline = gsap.timeline({ onComplete: finish })
            .from(".intro__package", { scale: 0.6, opacity: 0, duration: 0.35, ease: "back.out(2)" })
            .to(".intro__lid-left", { rotation: -35, transformOrigin: "20px 50px", duration: 0.3 }, "+=0.05")
            .to(".intro__lid-right", { rotation: 35, transformOrigin: "100px 50px", duration: 0.3 }, "<")
            .from(".intro__word", { y: 14, opacity: 0, duration: 0.3 }, "<")
            .to(intro, { yPercent: -100, duration: 0.55, ease: "power3.inOut" }, "+=0.35");
    });
}

/* ---------- 1. Package Universe ---------- */
function buildUniverse() {
    const svg = $("#universe-map");
    const route = $("#universe-route");
    const nodesGroup = $("#universe-nodes");
    const length = route.getTotalLength();
    const points = STAGES.map((stage, i) => {
        const p = route.getPointAtLength((length * i) / (STAGES.length - 1));
        const node = document.createElementNS(SVG_NS, "g");
        node.setAttribute("class", `universe__node${stage.is_problem ? " is-problem" : ""}`);
        node.setAttribute("transform", `translate(${p.x} ${p.y})`);
        node.innerHTML = `<circle r="13"/><text y="4">${stage.order}</text>`;
        nodesGroup.appendChild(node);
        return { ...p, fraction: i / (STAGES.length - 1), node };
    });
    const traveller = createPackageNode(svg, {}, 0.75);
    const showStage = (index) => {
        const stage = STAGES[index];
        $("#universe-step").textContent = `${String(stage.order).padStart(2, "0")} / 10`;
        $("#universe-label").textContent = stage.label;
        const art = $("#universe-art");
        art.innerHTML = stageIllustration(stage.code, {}, { title: `${stage.label} illustration` });
        points.forEach((pt, i) => pt.node.classList.toggle("is-active", i === index));
        if (canAnimate()) gsap.fromTo(art.firstElementChild, { opacity: 0, scale: 0.94 }, { opacity: 1, scale: 1, duration: 0.45, ease: "power2.out" });
    };

    drawPath(route, 1.6);
    if (!canAnimate()) {
        moveAlongPath(traveller, route, { toProgress: points[3].fraction });
        showStage(3);
        return;
    }
    // Travel node to node, pausing at each stage; the card "becomes" that stage's illustration.
    const state = { p: 0 };
    const place = () => {
        const pt = route.getPointAtLength(length * state.p);
        traveller.setAttribute("transform", `translate(${pt.x} ${pt.y})`);
    };
    const loop = gsap.timeline({ repeat: -1, delay: 1.2 });
    points.forEach((pt, i) => {
        if (i > 0) loop.to(state, { p: pt.fraction, duration: 0.9, ease: "power1.inOut", onUpdate: place });
        loop.call(() => { showStage(i); hop(traveller); });
        loop.to({}, { duration: STAGES[i].is_problem ? 1.6 : 1.1 });
    });
    loop.to(state, { p: 0, duration: 0.01, onUpdate: place });
    showStage(0);
    place();
    // Pause the loop while the hero is off-screen (saves battery).
    if (window.ScrollTrigger) {
        window.ScrollTrigger.create({ trigger: ".hero", start: "top bottom", end: "bottom top",
            onToggle: (self) => (self.isActive ? loop.play() : loop.pause()) });
    }
    gsap.from(".hero__line", { yPercent: 60, opacity: 0, duration: 0.8, stagger: 0.12, ease: "power3.out" });
    gsap.from(".hero__lead, .hero__actions, .hero__track", { y: 16, opacity: 0, duration: 0.6, stagger: 0.1, delay: 0.4 });
    gsap.from(".universe__card", { y: 24, opacity: 0, duration: 0.6, delay: 0.7 });
}

/* ---------- 2. workflow rail ---------- */
function buildRail() {
    const path = $("#rail-path");
    const steps = $$(".rail__steps li");
    if (!canAnimate() || !window.ScrollTrigger) { steps.forEach((s) => s.classList.add("is-lit")); return; }
    const length = path.getTotalLength();
    path.style.strokeDasharray = length;
    path.style.strokeDashoffset = length;
    gsap.to(path, {
        strokeDashoffset: 0, ease: "none",
        scrollTrigger: {
            trigger: "#rail", start: "top 75%", end: "bottom 45%", scrub: true,
            onUpdate: (self) => steps.forEach((s, i) => s.classList.toggle("is-lit", self.progress >= i / steps.length)),
        },
    });
}

/* ---------- 3. Brand DNA demo ---------- */
function buildDna() {
    const art = $("#dna-art");
    let current = "evergreen";
    const render = (key, origin) => {
        const palette = SAMPLE_PALETTES[key];
        const layer = document.createElement("div");
        layer.className = "dna__layer";
        layer.innerHTML = stageIllustration("in_transit", palette, { title: `In transit illustration in ${palette.name} colours` });
        art.appendChild(layer);
        $("#dna-swatches").innerHTML = ["primary", "secondary", "accent"].map((role) =>
            `<div class="dna-swatch"><i style="background:${palette[role]}"></i><span class="mono">${palette[role]}</span><small>${role}</small></div>`).join("");
        $("#dna-style").textContent = palette.style;
        $("#dna-colours").textContent = palette.words;
        $("#dna-mood").textContent = palette.mood;
        if (canAnimate() && origin) {
            // "Brand colours spreading across the illustration": circular reveal from the clicked swatch.
            gsap.fromTo(layer, { clipPath: `circle(0% at ${origin})` }, { clipPath: `circle(150% at ${origin})`, duration: 0.9, ease: "power2.inOut",
                onComplete: () => $$(".dna__layer", art).slice(0, -1).forEach((old) => old.remove()) });
            gsap.fromTo("#dna-colours, #dna-style, #dna-mood", { backgroundColor: "#E5DDF0" }, { backgroundColor: "#FFFFFF", duration: 1.2, stagger: 0.1 });
            gsap.from(".dna-swatch", { scale: 0.5, opacity: 0, stagger: 0.08, duration: 0.4, ease: "back.out(1.7)" });
        } else {
            $$(".dna__layer", art).slice(0, -1).forEach((old) => old.remove());
        }
    };
    render(current);
    $$(".dna-brand").forEach((button, index) => button.addEventListener("click", () => {
        if (button.dataset.brand === current) return;
        current = button.dataset.brand;
        $$(".dna-brand").forEach((b) => b.setAttribute("aria-checked", String(b === button)));
        render(current, `${20 + index * 30}% 100%`);
    }));
}

/* ---------- 4. prompt assembly ---------- */
function buildAssembly() {
    if (!canAnimate() || !window.ScrollTrigger) return;
    const tl = gsap.timeline({ scrollTrigger: { trigger: "#assembly", start: "top 70%", once: true } });
    tl.from("[data-block]", { x: -40, opacity: 0, stagger: 0.08, duration: 0.4, ease: "power2.out" })
      .from(".assembly__arrow path", { strokeDasharray: 140, strokeDashoffset: 140, duration: 0.5, stagger: 0.4 }, "-=0.1")
      .from(".assembly__model", { scale: 0.9, opacity: 0, duration: 0.4 }, "-=0.6")
      .from(".assembly__candidates i", { y: 20, opacity: 0, stagger: 0.12, duration: 0.35 })
      .from(".assembly__outcome li", { opacity: 0, x: 10, stagger: 0.08, duration: 0.3 });
}

/* ---------- 5. ten-stage storyline ---------- */
function buildJourney() {
    const track = $("#journey-track");
    track.innerHTML = STAGES.map((stage) => `
        <li class="journey-card${stage.is_problem ? " is-problem" : ""}" tabindex="0">
            <div class="journey-card__art">${stageIllustration(stage.code, {}, { title: `${stage.label} illustration` })}</div>
            <span class="mono">${String(stage.order).padStart(2, "0")}</span>
            <h3>${stage.label}</h3>
            <p>${stage.customer}</p>
        </li>`).join("");
    const viewport = $("#journey-viewport");
    const wide = window.matchMedia("(min-width: 900px)").matches;
    if (!canAnimate() || !window.ScrollTrigger || !wide) {
        viewport.classList.add("is-static");
        return;
    }
    // Draw a gentle wave under the cards and let the package ride it while the section is pinned.
    const svg = $("#journey-path-svg");
    const path = $("#journey-path");
    const setPath = () => {
        const width = track.scrollWidth;
        svg.setAttribute("viewBox", `0 0 ${width} 60`);
        svg.style.width = `${width}px`;
        let d = "M 40 30";
        for (let x = 40; x < width - 40; x += 160) d += ` q 40 -22 80 0 t 80 0`;
        path.setAttribute("d", d);
    };
    setPath();
    const traveller = createPackageNode(svg, {}, 0.7);
    const strip = $("#journey-strip");
    const distance = () => track.scrollWidth - viewport.clientWidth + 48;
    const cards = $$(".journey-card", track);
    gsap.to(strip, {
        x: () => -distance(), ease: "none",
        // Use the tween's own (smoothed) progress so package, cards and highlight move together.
        onUpdate() {
            const progress = this.progress();
            const len = path.getTotalLength();
            const pt = path.getPointAtLength(len * progress);
            traveller.setAttribute("transform", `translate(${pt.x} ${pt.y})`);
            const active = Math.min(STAGES.length - 1, Math.floor(progress * STAGES.length));
            cards.forEach((card, i) => card.classList.toggle("is-current", i === active));
        },
        scrollTrigger: { trigger: "#journey", start: "top top", end: () => `+=${distance()}`, pin: true, scrub: 0.6, invalidateOnRefresh: true },
    });
}

/* ---------- 6. visual consistency ---------- */
function buildConsistency() {
    const grid = $("#consistency-grid");
    const render = (key) => {
        grid.innerHTML = STAGES.map((stage) => `<figure>${stageIllustration(stage.code, SAMPLE_PALETTES[key], { title: `${stage.label} in ${SAMPLE_PALETTES[key].name} colours` })}<figcaption>${stage.order}. ${stage.label}</figcaption></figure>`).join("");
        if (canAnimate()) gsap.from("#consistency-grid figure", { opacity: 0, y: 12, stagger: 0.04, duration: 0.35 });
    };
    render("theme");
    const tabs = $$(".consistency__tabs .tab");
    tabs.forEach((tab, index) => {
        tab.addEventListener("click", () => {
            tabs.forEach((t) => { t.setAttribute("aria-selected", String(t === tab)); t.tabIndex = t === tab ? 0 : -1; });
            render(tab.dataset.palette);
        });
        tab.addEventListener("keydown", (event) => {
            if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
            const next = tabs[(index + (event.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
            next.focus();
            next.click();
        });
    });
}

/* ---------- 10. CTA package ---------- */
function buildCta() {
    const holder = $("#cta-package");
    holder.innerHTML = `<svg viewBox="-40 -60 80 70" width="96" height="84">${packageShape(0, 0, 1.4)}</svg>`;
    animateIdle(holder);
}

$("#landing-track-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const id = $("#landing-track-id").value.trim().toUpperCase();
    if (id) window.location.href = `/track/${encodeURIComponent(id)}`;
});

/* ---------- session awareness ----------
 * The landing story is public and reachable any time (sidebar → "Product journey", user menu,
 * login page, and after logout). If you are logged in, "Log in" becomes "Open dashboard".
 */
async function reflectSession() {
    const params = new URLSearchParams(window.location.search);
    if (params.has("loggedout")) {
        const note = document.createElement("div");
        note.className = "landing-note";
        note.setAttribute("role", "status");
        note.textContent = "You are logged out. The product journey stays open to everyone.";
        document.body.prepend(note);
        history.replaceState(null, "", "/");
        setTimeout(() => note.classList.add("is-hidden"), 5000);
    }
    try {
        // /api/auth/session always answers 200 with logged_in true/false (no failed request for visitors).
        const response = await fetch("/api/auth/session", { credentials: "same-origin" });
        if (!response.ok) return;
        const session = (await response.json()).data;
        if (!session.logged_in) return;
        document.querySelectorAll('a[href="/login.html"]').forEach((link) => {
            link.href = "/pages/dashboard.html";
            link.textContent = "Open dashboard";
        });
        document.querySelectorAll('a[href="/register.html"]').forEach((link) => link.classList.add("hidden"));
        const greeting = document.querySelector(".landing-nav__login");
        if (greeting) greeting.title = `Logged in as ${session.full_name}`;
    } catch {
        /* offline or server down: keep the logged-out links */
    }
}

reflectSession();
if (window.gsap && window.ScrollTrigger) gsap.registerPlugin(window.ScrollTrigger);
playIntro().then(() => {
    buildUniverse();
    buildRail();
    buildDna();
    buildAssembly();
    buildJourney();
    buildConsistency();
    buildCta();
    scrollReveal();
    if (window.ScrollTrigger) window.ScrollTrigger.refresh();
});
