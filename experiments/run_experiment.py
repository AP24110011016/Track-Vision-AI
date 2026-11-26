"""
Reproducible experiment runner for the TrackVision research question.

    Can brand information in text-conditioned diffusion prompts improve visual
    consistency of logistics tracking illustrations compared with generic prompts?

Usage (from the project root, with the virtual environment active):

    python experiments/run_experiment.py --config experiments/baseline/exp1_generic_vs_brand.json
    python experiments/run_experiment.py --config ... --brand "Evergreen Express (Sample)" --seeds 1001 1002 1003

What it does:
  1. Loads the experiment config (variants, events, settings).
  2. For every variant x event x seed it creates a normal generation job through
     the same adapter as the web app (so metadata is stored in MySQL) and runs it.
  3. Evaluates every output and stores one ExperimentRun row per image.
  4. Computes per-variant summary metrics, including WITHIN-variant colour
     consistency (mean pairwise histogram similarity of that variant's images).
  5. Writes experiments/results/<experiment>_<timestamp>/{runs.csv, summary.json}.

IMPORTANT: in GENERATION_MODE=placeholder the images are Pillow drawings in the
brand colours, so brand-colour metrics are trivially high. Such runs only check
that the pipeline works; they are flagged "pipeline_check_only" and must NOT be
reported as research results.
"""
import argparse
import csv
import itertools
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from backend.app import create_app  # noqa: E402
from backend.extensions import db  # noqa: E402
from backend.models import Brand, Company, CompanyMembership, ExperimentRun  # noqa: E402
from backend.services.brand_service import brand_dna  # noqa: E402
from backend.services.file_storage import resolve_storage_path  # noqa: E402
from backend.services.generation_service import create_job, run_job  # noqa: E402
from ml_engine.brand_intelligence.histogram_comparison import compare_histograms, hs_histogram  # noqa: E402
from ml_engine.brand_intelligence.palette_extractor import load_rgb_array  # noqa: E402
from ml_engine.prompt_engine.event_templates import EVENT_CODES  # noqa: E402
from ml_engine.prompt_engine.prompt_builder import build_prompt  # noqa: E402


def hex_colour_prompt(event_code, dna, art_direction):
    """Variant for experiment 2: same prompt but colours written as raw hex codes."""
    built = build_prompt(event_code, dna, art_direction, "brand_aware")
    hexes = [h for h in (dna.get("primary_hex"), dna.get("secondary_hex"), dna.get("accent_hex")) if h]
    parts = []
    for section in built["sections"]:
        if section["key"] == "colours":
            parts.append("colour palette " + ", ".join(hexes))
        else:
            parts.append(section["text"])
    return ", ".join(parts)


def within_variant_consistency(paths):
    """Mean pairwise Hue-Saturation histogram similarity (0-100) within one variant."""
    histograms = [hs_histogram(load_rgb_array(resolve_storage_path(p))[0]) for p in paths]
    pairs = list(itertools.combinations(histograms, 2))
    if not pairs:
        return None
    return round(sum(compare_histograms(a, b)["similarity"] for a, b in pairs) / len(pairs), 2)


def mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 2) if values else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", required=True, help="Experiment JSON config")
    parser.add_argument("--company-slug", default="northwind-parcel-sample")
    parser.add_argument("--brand", help="Brand name (default: value in config)")
    parser.add_argument("--seeds", type=int, nargs="*", help="Override seeds from the config")
    args = parser.parse_args()

    config = json.loads(Path(args.config).read_text())
    events = EVENT_CODES if config.get("events") == "all" else config["events"]
    seeds = args.seeds or config["seeds"]
    app = create_app(os.environ.get("FLASK_ENV_NAME", "development"))

    with app.app_context():
        company = Company.query.filter_by(slug=args.company_slug).first()
        if company is None:
            sys.exit(f"Company '{args.company_slug}' not found. Run `flask --app run seed` first.")
        brand = Brand.query.filter_by(company_id=company.id, name=args.brand or config["brand"]).first()
        if brand is None:
            sys.exit("Brand not found in that company.")
        user = CompanyMembership.query.filter_by(company_id=company.id, role="admin").first().user
        dna = brand_dna(brand)
        mode = app.config["GENERATION_MODE"]

        rows = []
        for variant in config["variants"]:
            settings_base = {**config["settings"], **variant.get("settings", {})}
            for event_code in events:
                for seed in seeds:
                    settings = {**settings_base, "seed": seed, "num_candidates": 1}
                    art = variant.get("art_direction", "")
                    override = hex_colour_prompt(event_code, dna, art) if variant.get("colour_format") == "hex" else None
                    job = create_job(brand, user, event_code, settings, art, override, mode=mode,
                                     variant=variant.get("prompt_variant", "brand_aware"), trusted_prompt=bool(override))
                    job = run_job(job.id)
                    if job.status != "completed":
                        print(f"  ! {variant['name']} {event_code} seed {seed}: {job.status} {job.error_message}")
                        continue
                    asset = job.assets[0]
                    evaluation = asset.latest_evaluation
                    metrics = {
                        "brand_colour_score": evaluation.brand_colour_score,
                        "histogram_similarity_to_references": evaluation.histogram_similarity,
                        "colour_consistency": evaluation.colour_consistency,
                        "quality_score": evaluation.quality_score,
                        "event_rule_score": evaluation.event_rule_score,
                        "sharpness_variance": evaluation.sharpness_variance,
                        "generation_time_ms": job.generation_time_ms,
                    }
                    db.session.add(ExperimentRun(
                        company_id=company.id, experiment_key=config["experiment_key"], variant=variant["name"],
                        brand_id=brand.id, event_code=event_code, prompt_version=job.prompt_version, prompt=job.prompt,
                        model_id=job.model_id, seed=seed, settings=settings, asset_id=asset.id, metrics=metrics,
                        is_placeholder=asset.is_placeholder))
                    db.session.commit()
                    rows.append({"variant": variant["name"], "event_code": event_code, "seed": seed, "job_id": job.id,
                                 "asset_id": asset.id, "file_path": asset.file_path, "model_id": job.model_id,
                                 "model_version": job.model_version, "prompt": job.prompt, **metrics})
                    print(f"  {variant['name']:<14} {event_code:<22} seed {seed}: B={metrics['brand_colour_score']}")

        summary = {"experiment_key": config["experiment_key"], "description": config.get("description"),
                   "generation_mode": mode, "pipeline_check_only": mode == "placeholder",
                   "brand": brand.name, "events": list(events), "seeds": seeds, "settings": config["settings"],
                   "created_at": datetime.utcnow().isoformat() + "Z", "variants": {}}
        for variant in config["variants"]:
            variant_rows = [r for r in rows if r["variant"] == variant["name"]]
            summary["variants"][variant["name"]] = {
                "n": len(variant_rows),
                "mean_brand_colour_score": mean([r["brand_colour_score"] for r in variant_rows]),
                "mean_histogram_similarity_to_references": mean([r["histogram_similarity_to_references"] for r in variant_rows]),
                "within_variant_consistency": within_variant_consistency([r["file_path"] for r in variant_rows]),
                "mean_quality_score": mean([r["quality_score"] for r in variant_rows]),
            }

        prefix = "PIPELINE-CHECK_" if mode == "placeholder" else ""
        out_dir = ROOT / "experiments" / "results" / f"{prefix}{config['experiment_key']}_{datetime.now():%Y%m%d_%H%M%S}"
        out_dir.mkdir(parents=True, exist_ok=True)
        if rows:
            with (out_dir / "runs.csv").open("w", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary["variants"], indent=2))
        if summary["pipeline_check_only"]:
            print("\nWARNING: placeholder mode. These numbers only prove the pipeline runs; they are NOT research results.")
        print(f"Results written to {out_dir}")


if __name__ == "__main__":
    main()
