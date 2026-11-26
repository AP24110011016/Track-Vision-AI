"""Settings (brand defaults, integration toggle), stale-job recovery, dashboard counts, experiment summaries."""
from datetime import timedelta

from backend.extensions import db
from backend.models import ExperimentRun, GenerationJob
from backend.models.base import utc_now
from backend.tests.conftest import create_brand, generate, register


def test_default_brand_applies_to_new_shipments(admin, brand):
    assert admin.put("/api/settings", json={"default_brand_id": brand["id"]}).status_code == 200
    shipment = admin.post("/api/shipments", json={"origin": "A", "destination": "B"}).get_json()["data"]
    assert shipment["brand_id"] == brand["id"]
    # explicitly choosing "no brand" is respected
    shipment = admin.post("/api/shipments", json={"origin": "A", "destination": "B", "brand_id": None}).get_json()["data"]
    assert shipment["brand_id"] is None
    # clearing the default
    assert admin.put("/api/settings", json={"default_brand_id": None}).status_code == 200
    assert admin.get("/api/settings").get_json()["data"]["settings"]["default_brand_id"] is None


def test_default_brand_must_belong_to_company(admin, new_client):
    other = new_client()
    register(other, email="x@rival.test", company="Rival")
    foreign = create_brand(other, name="Foreign")
    assert admin.put("/api/settings", json={"default_brand_id": foreign["id"]}).status_code == 404


def test_settings_lists_brand_summary(admin, brand):
    brands = admin.get("/api/settings").get_json()["data"]["brands"]
    assert brands[0]["name"] == brand["name"] and brands[0]["palette"]["primary"] == "#2F5D46"


def test_integration_toggle_controls_simulated_webhook(admin, editor, brand):
    shipment = admin.post("/api/shipments", json={"origin": "A", "destination": "B"}).get_json()["data"]
    assert editor.put("/api/integrations/simulated_webhook", json={"is_enabled": False}).status_code == 403
    assert admin.put("/api/integrations/simulated_webhook", json={"is_enabled": False}).status_code == 200
    response = admin.post("/api/integrations/webhook-test", json={"tracking_id": shipment["tracking_id"],
                                                                  "event_code": "package_processing"})
    assert response.status_code == 409 and response.get_json()["error"]["code"] == "integration_disabled"
    admin.put("/api/integrations/simulated_webhook", json={"is_enabled": True})
    response = admin.post("/api/integrations/webhook-test", json={"tracking_id": shipment["tracking_id"],
                                                                  "event_code": "package_processing"})
    assert response.status_code == 201
    assert admin.put("/api/integrations/real_carrier", json={"is_enabled": True}).status_code == 404


def test_interrupted_running_job_is_marked_failed(admin, brand, app):
    job = generate(admin, brand["id"], manual_import=True).get_json()["data"]
    with app.app_context():
        row = db.session.get(GenerationJob, job["id"])
        row.status = "running"
        row.started_at = utc_now() - timedelta(hours=2)
        db.session.commit()
    data = admin.get(f"/api/generation/jobs/{job['id']}").get_json()["data"]
    assert data["status"] == "failed" and "interrupted" in data["error_message"]


def test_recent_running_job_is_not_touched(admin, brand, app):
    job = generate(admin, brand["id"], manual_import=True).get_json()["data"]
    with app.app_context():
        row = db.session.get(GenerationJob, job["id"])
        row.status = "running"
        row.started_at = utc_now()
        db.session.commit()
    assert admin.get(f"/api/generation/jobs/{job['id']}").get_json()["data"]["status"] == "running"


def test_dashboard_counts_evaluated_assets(admin, brand):
    generate(admin, brand["id"], num_candidates=2)
    assert admin.get("/api/dashboard/summary").get_json()["data"]["evaluated_assets"] == 2
    admin.put("/api/settings", json={"auto_evaluate": False})
    generate(admin, brand["id"], num_candidates=1)
    summary = admin.get("/api/dashboard/summary").get_json()["data"]
    assert summary["total_assets"] == 3 and summary["evaluated_assets"] == 2


def test_experiment_summary_includes_human_ratings(admin, reviewer, brand, app):
    job = generate(admin, brand["id"], num_candidates=1).get_json()["data"]
    asset_id = admin.get(f"/api/generation/jobs/{job['id']}/candidates").get_json()["data"]["candidates"][0]["id"]
    with app.app_context():
        from backend.models import GeneratedAsset
        asset = db.session.get(GeneratedAsset, asset_id)
        db.session.add(ExperimentRun(company_id=asset.company_id, experiment_key="EXP-test", variant="brand_aware",
                                     brand_id=asset.brand_id, event_code="in_transit", prompt_version="v1.2",
                                     prompt="p", seed=1, settings={}, asset_id=asset_id,
                                     metrics={"brand_colour_score": 80.0}, is_placeholder=True))
        db.session.commit()
    row = admin.get("/api/experiments").get_json()["data"]["summary"][0]
    assert row["n_human_rated"] == 0 and row["brand_colour"] == 80.0
    reviewer.post(f"/api/assets/{asset_id}/ratings", json={"brand_rating": 4, "event_rating": 2})
    row = admin.get("/api/experiments").get_json()["data"]["summary"][0]
    assert row["n_human_rated"] == 1 and row["human_brand"] == 4 and row["human_event"] == 2


def test_summarizer_reads_multiple_raters(tmp_path):
    from experiments.summarize_experiment import load_csv_annotations, stats
    sheet = tmp_path / "ratings.csv"
    sheet.write_text("experiment_id,asset_id,brand_slug,event_code,variant,rater_id,brand_consistency_1_to_5,"
                     "event_suitability_1_to_5,preferred_in_pair,comment\n"
                     "EXP1,7,x,in_transit,generic,r1,2,3,,\nEXP1,7,x,in_transit,generic,r2,4,5,,\n")
    ratings = load_csv_annotations(sheet)
    assert ratings[7] == {"brand": [2, 4], "event": [3, 5]}
    assert stats([2, 4]) == {"n": 2, "mean": 3, "std": 1.0, "min": 2, "max": 4}
