"""
Summarise an experiment AFTER human evaluation.

run_experiment.py stores automatic metrics at generation time. Human ratings come
later (Visual Lab, or several raters filling dataset/annotations/human_ratings_template.csv).
This script joins both and reports, per variant:

  * n, mean and standard deviation of every automatic metric
  * mean human brand-consistency and event-suitability ratings (1-5)
  * within-variant colour consistency
  * Spearman rho between the automatic score (B, Q, rules) and the human score

Usage:
    python experiments/summarize_experiment.py --experiment EXP1-generic-vs-brand
    python experiments/summarize_experiment.py --experiment EXP1-generic-vs-brand \
        --annotations dataset/annotations/my_ratings.csv

With --annotations, ratings from the CSV (any number of raters per asset_id) are
averaged and used instead of the single in-app rating. Inter-rater spread is reported.
"""
import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean, pstdev

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from backend.app import create_app  # noqa: E402
from backend.extensions import db  # noqa: E402
from backend.models import ExperimentRun, GeneratedAsset  # noqa: E402
from experiments.run_experiment import within_variant_consistency  # noqa: E402
from ml_engine.evaluation.candidate_ranking import spearman_rank_correlation  # noqa: E402
from ml_engine.evaluation.trackvision_score import compute_tvs, rating_to_score  # noqa: E402

AUTOMATIC_METRICS = ["brand_colour_score", "histogram_similarity_to_references", "quality_score",
                     "event_rule_score", "generation_time_ms"]


def stats(values):
    values = [v for v in values if v is not None]
    if not values:
        return {"n": 0, "mean": None, "std": None, "min": None, "max": None}
    return {"n": len(values), "mean": round(mean(values), 2), "std": round(pstdev(values), 2),
            "min": round(min(values), 2), "max": round(max(values), 2)}


def load_csv_annotations(path):
    """Return {asset_id: {"brand": [ratings], "event": [ratings]}} from the annotation sheet."""
    ratings = defaultdict(lambda: {"brand": [], "event": []})
    with open(path, newline="") as handle:
        for row in csv.DictReader(handle):
            if not row.get("asset_id"):
                continue
            asset_id = int(row["asset_id"])
            if row.get("brand_consistency_1_to_5"):
                ratings[asset_id]["brand"].append(int(row["brand_consistency_1_to_5"]))
            if row.get("event_suitability_1_to_5"):
                ratings[asset_id]["event"].append(int(row["event_suitability_1_to_5"]))
    return ratings


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--experiment", required=True, help="experiment_key, e.g. EXP1-generic-vs-brand")
    parser.add_argument("--annotations", help="CSV with human ratings (several raters allowed)")
    args = parser.parse_args()

    csv_ratings = load_csv_annotations(args.annotations) if args.annotations else None
    app = create_app(os.environ.get("FLASK_ENV_NAME", "development"))
    with app.app_context():
        runs = ExperimentRun.query.filter_by(experiment_key=args.experiment).order_by(ExperimentRun.id).all()
        if not runs:
            sys.exit(f"No runs stored for {args.experiment}. Run experiments/run_experiment.py first.")

        rows = []
        for run in runs:
            asset = db.session.get(GeneratedAsset, run.asset_id) if run.asset_id else None
            evaluation = asset.latest_evaluation if asset else None
            if csv_ratings is not None:
                rated = csv_ratings.get(run.asset_id, {"brand": [], "event": []})
                brand_rating = mean(rated["brand"]) if rated["brand"] else None
                event_rating = mean(rated["event"]) if rated["event"] else None
                rater_spread = pstdev(rated["brand"]) if len(rated["brand"]) > 1 else None
            else:
                brand_rating = evaluation.human_brand_rating if evaluation else None
                event_rating = evaluation.human_event_rating if evaluation else None
                rater_spread = None
            metrics = run.metrics or {}
            automatic, _ = compute_tvs(metrics.get("brand_colour_score"), metrics.get("quality_score"),
                                       metrics.get("event_rule_score"), None)
            human = None
            if brand_rating is not None and event_rating is not None:
                human = (rating_to_score(brand_rating) + rating_to_score(event_rating)) / 2
            rows.append({"run_id": run.id, "variant": run.variant, "event_code": run.event_code, "seed": run.seed,
                         "asset_id": run.asset_id, "file_path": asset.file_path if asset else None,
                         "model_id": run.model_id, "is_placeholder": run.is_placeholder, **metrics,
                         "automatic_score": automatic, "human_brand_rating": brand_rating,
                         "human_event_rating": event_rating, "human_score": human, "rater_spread": rater_spread})

        variants = {}
        for variant in sorted({r["variant"] for r in rows}):
            group = [r for r in rows if r["variant"] == variant]
            rated = [r for r in group if r["human_score"] is not None]
            variants[variant] = {
                "n_images": len(group),
                "n_human_rated": len(rated),
                **{metric: stats([r.get(metric) for r in group]) for metric in AUTOMATIC_METRICS},
                "human_brand_rating": stats([r["human_brand_rating"] for r in group]),
                "human_event_rating": stats([r["human_event_rating"] for r in group]),
                "within_variant_consistency": within_variant_consistency([r["file_path"] for r in group if r["file_path"]]),
                "spearman_automatic_vs_human": spearman_rank_correlation(
                    [r["automatic_score"] for r in rated], [r["human_score"] for r in rated]),
            }

        placeholder = any(r["is_placeholder"] for r in rows)
        summary = {"experiment_key": args.experiment, "created_at": datetime.utcnow().isoformat() + "Z",
                   "human_ratings_source": args.annotations or "in-app ratings (Visual Lab)",
                   "contains_placeholder_images": placeholder,
                   "model_ids": sorted({r["model_id"] for r in rows if r["model_id"]}), "variants": variants}

        prefix = "PIPELINE-CHECK_" if placeholder else ""
        out_dir = ROOT / "experiments" / "results" / f"{prefix}{args.experiment}_summary_{datetime.now():%Y%m%d_%H%M%S}"
        out_dir.mkdir(parents=True, exist_ok=True)
        with (out_dir / "annotated_runs.csv").open("w", newline="") as handle:
            fieldnames = sorted({key for row in rows for key in row})
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
        print(json.dumps(variants, indent=2))
        if placeholder:
            print("\nWARNING: contains placeholder images - pipeline check only, not research results.")
        print(f"Written to {out_dir}")


if __name__ == "__main__":
    main()
