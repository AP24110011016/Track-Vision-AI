/**
 * Chart.js helpers using the design palette. All charts are fed with real
 * values from the API; when there is no data the caller shows an empty state.
 */
import { prefersReducedMotion } from "./common.js";

/* Sage shades are the primary series, Muted Lavender the secondary series,
   Charcoal for labels. Values mirror css/variables.css. */
export const CHART_COLOURS = {
    sageDark: "#657E6C",   // primary series
    sage: "#B3C4B4",       // tertiary series / fills
    lavender: "#E5DDF0",   // secondary series (Muted Lavender); drawn with a grey outline so it stays visible on white
    warning: "#D8B47C",
    error: "#C98787",
    grid: "#E5E0E8",
    text: "#343A40",       // charcoal labels
    textSecondary: "#73777D",
};

const instances = new Map();

function baseOptions(extra = {}) {
    return {
        responsive: true,
        maintainAspectRatio: false,
        animation: prefersReducedMotion() ? false : { duration: 900, easing: "easeOutQuart" },
        plugins: {
            legend: { labels: { color: CHART_COLOURS.text, font: { family: "Inter", size: 12 }, boxWidth: 12 } },
            tooltip: { backgroundColor: CHART_COLOURS.text, titleFont: { family: "Manrope" }, bodyFont: { family: "Inter" }, padding: 10 },
        },
        scales: {
            x: { grid: { display: false }, ticks: { color: CHART_COLOURS.text, font: { size: 11 } } },
            y: { grid: { color: CHART_COLOURS.grid }, ticks: { color: CHART_COLOURS.text, font: { size: 11 }, precision: 0 }, beginAtZero: true },
        },
        ...extra,
    };
}

/** Create or replace a chart on a canvas. Returns null if Chart.js failed to load. */
export function renderChart(canvas, config) {
    if (typeof window.Chart === "undefined") {
        canvas.replaceWith(Object.assign(document.createElement("p"), {
            className: "text-muted text-sm",
            textContent: "Chart.js could not be loaded (offline?). The numbers are still listed on this page.",
        }));
        return null;
    }
    instances.get(canvas)?.destroy();
    const chart = new window.Chart(canvas, config);
    instances.set(canvas, chart);
    return chart;
}

export function lineChart(canvas, labels, values, label) {
    return renderChart(canvas, {
        type: "line",
        data: { labels, datasets: [{ label, data: values, borderColor: CHART_COLOURS.sageDark, backgroundColor: "rgba(179,196,180,0.35)", pointBackgroundColor: CHART_COLOURS.sageDark, fill: true, tension: 0.35, pointRadius: 3 }] },
        options: baseOptions({ plugins: { legend: { display: false } } }),
    });
}

export function barChart(canvas, labels, datasets, options = {}) {
    const palette = [CHART_COLOURS.sageDark, CHART_COLOURS.lavender, CHART_COLOURS.sage, CHART_COLOURS.warning];
    return renderChart(canvas, {
        type: "bar",
        data: { labels, datasets: datasets.map((d, i) => {
            const fill = d.color || palette[i % palette.length];
            const outlined = fill === CHART_COLOURS.lavender || fill === CHART_COLOURS.sage;
            return { borderRadius: 6, maxBarThickness: 36, backgroundColor: fill,
                borderColor: outlined ? CHART_COLOURS.textSecondary : fill, borderWidth: outlined ? 1.5 : 0, ...d };
        }) },
        options: baseOptions(options),
    });
}

export function doughnutChart(canvas, labels, values, colours) {
    return renderChart(canvas, {
        type: "doughnut",
        data: { labels, datasets: [{ data: values, backgroundColor: colours, borderWidth: 0 }] },
        options: { ...baseOptions(), scales: {}, cutout: "68%" },
    });
}

export function scatterChart(canvas, points, xLabel, yLabel) {
    return renderChart(canvas, {
        type: "scatter",
        data: { datasets: [{ label: "Assets", data: points, backgroundColor: CHART_COLOURS.sageDark, borderColor: CHART_COLOURS.sageDark, pointRadius: 5 }] },
        options: baseOptions({
            plugins: { legend: { display: false } },
            scales: {
                x: { min: 0, max: 100, title: { display: true, text: xLabel, color: CHART_COLOURS.text }, grid: { color: CHART_COLOURS.grid } },
                y: { min: 0, max: 100, title: { display: true, text: yLabel, color: CHART_COLOURS.text }, grid: { color: CHART_COLOURS.grid } },
            },
        }),
    });
}
