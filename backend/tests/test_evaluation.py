"""Evaluation: histograms, dimensions, aspect ratio, sharpness, invalid files, ranking, TVS."""
import io

import cv2
import numpy as np
from PIL import Image

from backend.tests.conftest import generate, make_png
from ml_engine.brand_intelligence.histogram_comparison import compare_histograms, hs_histogram
from ml_engine.evaluation.candidate_ranking import rank_candidates, spearman_rank_correlation
from ml_engine.evaluation.image_quality import aspect_ratio_info, check_file_validity, quality_report, sharpness
from ml_engine.evaluation.similarity import brand_colour_similarity
from ml_engine.evaluation.trackvision_score import compute_tvs, rating_to_score


def _rgb(png_bytes):
    return np.array(Image.open(io.BytesIO(png_bytes)).convert("RGB"))


def test_histogram_comparison_identical_and_different():
    green = _rgb(make_png(colour=(47, 93, 70), pattern=False))
    blue = _rgb(make_png(colour=(30, 60, 160), pattern=False))
    same = compare_histograms(hs_histogram(green), hs_histogram(green))
    different = compare_histograms(hs_histogram(green), hs_histogram(blue))
    assert same["similarity"] > 99
    assert different["similarity"] < 10
    assert same["bhattacharyya_distance"] < different["bhattacharyya_distance"]


def test_image_dimensions_and_aspect_ratio():
    report = quality_report(io.BytesIO(make_png(640, 480)))
    assert report["width"] == 640 and report["height"] == 480
    assert report["aspect"]["closest_standard"] == "4:3"
    assert report["aspect"]["score"] == 100
    odd = aspect_ratio_info(1000, 300)
    assert odd["score"] < 50


def test_resolution_affects_quality():
    big = quality_report(io.BytesIO(make_png(512, 512)))
    small = quality_report(io.BytesIO(make_png(160, 160)))
    assert big["resolution_score"] == 100
    assert small["resolution_score"] < 20
    assert big["quality_score"] > small["quality_score"]


def test_sharpness_detects_blur():
    rgb = _rgb(make_png(512, 512))
    sharp = sharpness(rgb)
    blurred = sharpness(cv2.GaussianBlur(rgb, (31, 31), 10))
    assert sharp["laplacian_variance"] > blurred["laplacian_variance"]
    assert sharp["score"] > blurred["score"]


def test_invalid_file_detected():
    valid, rgb, reason = check_file_validity(b"definitely not an image")
    assert valid is False and rgb is None and reason
    report = quality_report(b"\x89PNG\r\n broken")
    assert report["file_valid"] is False and report["quality_score"] == 0


def test_brand_colour_similarity_prefers_on_brand_image():
    brand = ["#2F5D46", "#C8893E"]
    on_brand = _rgb(make_png(colour=(47, 93, 70)))           # green with orange square
    off_brand = _rgb(make_png(colour=(150, 30, 160), pattern=False))  # purple only
    assert brand_colour_similarity(on_brand, brand)["score"] > brand_colour_similarity(off_brand, brand)["score"] + 30


def test_candidate_ranking_order_and_ties():
    ranked = rank_candidates([
        {"id": 1, "tvs_score": 60, "brand_colour_score": 50},
        {"id": 2, "tvs_score": 80, "brand_colour_score": 40},
        {"id": 3, "tvs_score": 60, "brand_colour_score": 70},
        {"id": 4, "tvs_score": None},
    ])
    assert [c["id"] for c in ranked] == [2, 3, 1, 4]
    assert [c["rank"] for c in ranked] == [1, 2, 3, 4]


def test_spearman_correlation():
    assert spearman_rank_correlation([1, 2, 3, 4], [10, 20, 30, 40]) == 1.0
    assert spearman_rank_correlation([1, 2, 3, 4], [40, 30, 20, 10]) == -1.0
    assert spearman_rank_correlation([1, 2], [1, 2]) is None


def test_tvs_formula_and_provisional_flag():
    score, provisional = compute_tvs(80, 60, 50, 100)
    assert score == round(0.35 * 80 + 0.25 * 60 + 0.20 * 50 + 0.20 * 100, 2)
    assert provisional is False
    partial, provisional = compute_tvs(80, 60, 50, None)
    assert provisional is True
    assert partial == round((0.35 * 80 + 0.25 * 60 + 0.20 * 50) / 0.80, 2)
    assert rating_to_score(1) == 0 and rating_to_score(5) == 100


def test_evaluation_api_and_human_rating(admin, reviewer, brand):
    job = generate(admin, brand["id"], num_candidates=1).get_json()["data"]
    asset_id = admin.get(f"/api/generation/jobs/{job['id']}/candidates").get_json()["data"]["candidates"][0]["id"]
    evaluation = admin.get(f"/api/assets/{asset_id}/evaluation").get_json()["data"]["evaluation"]
    assert evaluation["file_valid"] and evaluation["width"] == 512
    assert evaluation["tvs_is_provisional"] is True
    assert evaluation["brand_colour_score"] is not None
    assert evaluation["details"]["event_rules"]

    rerun = admin.post(f"/api/assets/{asset_id}/evaluate")
    assert rerun.status_code == 201

    rated = reviewer.post(f"/api/assets/{asset_id}/ratings", json={"brand_rating": 5, "event_rating": 4})
    assert rated.status_code == 200
    data = rated.get_json()["data"]
    assert data["human_score"] == 100 and data["tvs_is_provisional"] is False

    bad = reviewer.post(f"/api/assets/{asset_id}/ratings", json={"brand_rating": 9, "event_rating": 0})
    assert bad.status_code == 422


def test_brand_consistency_summary(admin, brand):
    generate(admin, brand["id"], event_code="in_transit")
    generate(admin, brand["id"], event_code="delivered")
    data = admin.get(f"/api/evaluation/brands/{brand['id']}/consistency").get_json()["data"]
    rows = {r["event_code"]: r for r in data["events"]}
    assert len(rows) == 10
    assert rows["in_transit"]["asset_count"] == 2
    assert rows["customs_clearance"]["asset_count"] == 0
    assert rows["delivered"]["mean_consistency"] is not None
