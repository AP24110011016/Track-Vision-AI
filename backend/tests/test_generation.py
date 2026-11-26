"""Generation jobs: states, metadata, failure handling, invalid output and retry."""
import base64
import io

import pytest

from backend.extensions import db
from backend.models import GenerationJob, User
from backend.services import generation_service
from backend.tests.conftest import generate, make_png
from ml_engine.diffusion import generation_client
from ml_engine.diffusion.generation_client import GenerationError, GenerationResult


def test_job_creation_and_completion_placeholder(admin, brand):
    response = generate(admin, brand["id"], num_candidates=3, seed=42)
    assert response.status_code == 202
    job = response.get_json()["data"]
    assert job["status"] == "completed"
    assert job["mode"] == "placeholder" and job["is_placeholder"] is True
    assert job["seed"] == 42 and job["inference_steps"] == 20 and job["guidance_scale"] == 7.5
    assert job["width"] == 512 and job["height"] == 512
    assert "not a diffusion model" in job["model_id"]
    assert job["generation_time_ms"] is not None
    assert job["prompt"] and job["negative_prompt"]

    candidates = admin.get(f"/api/generation/jobs/{job['id']}/candidates").get_json()["data"]["candidates"]
    assert len(candidates) == 3
    assert all(c["is_placeholder"] for c in candidates)
    assert [c["rank"] for c in candidates] == [1, 2, 3]
    assert sorted({c["seed"] for c in candidates}) == [42, 43, 44]
    assert all(c["evaluation"]["file_valid"] for c in candidates)


def test_queued_then_running_states(admin, brand, app):
    """Create a job without dispatching it, check 'queued', then observe 'running' during execution."""
    observed = {}
    with app.app_context():
        from backend.models import Brand
        brand_row = db.session.get(Brand, brand["id"])
        user = db.session.query(User).first()
        job = generation_service.create_job(brand_row, user, "picked_up",
                                            {"seed": 7, "guidance_scale": 7.0, "inference_steps": 20,
                                             "width": 512, "height": 512, "num_candidates": 1})
        assert job.status == "queued"
        job_id = job.id

        original = generation_client.PlaceholderGenerator.generate

        def spy(self, request):
            observed["status_during_generation"] = db.session.get(GenerationJob, job_id).status
            return original(self, request)

        generation_client.PlaceholderGenerator.generate = spy
        try:
            generation_service.run_job(job_id)
        finally:
            generation_client.PlaceholderGenerator.generate = original
        assert observed["status_during_generation"] == "running"
        assert db.session.get(GenerationJob, job_id).status == "completed"


def test_invalid_settings_rejected(admin, brand):
    response = generate(admin, brand["id"], width=500, inference_steps=500, num_candidates=9)
    assert response.status_code == 422
    assert {"width", "inference_steps", "num_candidates"} <= set(response.get_json()["error"]["fields"])


def test_failed_inference_is_recorded(admin, brand, monkeypatch):
    def broken(self, request):
        raise GenerationError("Could not reach the generation service. Is the Colab notebook running?")
    monkeypatch.setattr(generation_client.PlaceholderGenerator, "generate", broken)
    job = generate(admin, brand["id"]).get_json()["data"]
    assert job["status"] == "failed"
    assert "Colab" in job["error_message"]
    assert job["candidate_count"] == 0


def test_unexpected_error_does_not_leak_details(admin, brand, monkeypatch):
    def crash(self, request):
        raise RuntimeError("secret internal path /home/x")
    monkeypatch.setattr(generation_client.PlaceholderGenerator, "generate", crash)
    job = generate(admin, brand["id"]).get_json()["data"]
    assert job["status"] == "failed"
    assert "secret" not in job["error_message"]


def test_invalid_generated_image_fails_job(admin, brand, monkeypatch):
    def garbage(self, request):
        return GenerationResult("fake-model", None, 10, [(1, b"not-a-png")])
    monkeypatch.setattr(generation_client.PlaceholderGenerator, "generate", garbage)
    job = generate(admin, brand["id"]).get_json()["data"]
    assert job["status"] == "failed"
    assert admin.get("/api/assets").get_json()["meta"]["total"] == 0


def test_retry_failed_job_with_same_seed(admin, brand, monkeypatch):
    def broken(self, request):
        raise GenerationError("Service unavailable")
    monkeypatch.setattr(generation_client.PlaceholderGenerator, "generate", broken)
    failed = generate(admin, brand["id"], seed=99).get_json()["data"]
    monkeypatch.undo()
    response = admin.post(f"/api/generation/jobs/{failed['id']}/retry")
    assert response.status_code == 202
    retried = response.get_json()["data"]
    assert retried["status"] == "completed"
    assert retried["seed"] == 99
    assert retried["retry_of_id"] == failed["id"]


def test_completed_job_needs_new_seed_to_regenerate(admin, brand):
    job = generate(admin, brand["id"], seed=5).get_json()["data"]
    assert admin.post(f"/api/generation/jobs/{job['id']}/retry").status_code == 409
    response = admin.post(f"/api/generation/jobs/{job['id']}/retry", json={"new_seed": True})
    assert response.status_code == 202


def test_edited_prompt_cannot_contain_facts(admin, brand):
    response = generate(admin, brand["id"], prompt="parcel with tracking number 123456 written on it")
    assert response.status_code == 422


def test_remote_client_parses_contract(monkeypatch):
    """The HTTP client decodes the documented response format."""
    png = make_png(64, 64)
    payload = {"model_id": "stable-diffusion-v1-5/stable-diffusion-v1-5", "model_version": "abc123",
               "generation_time_ms": 1500, "images": [{"seed": 11, "png_base64": base64.b64encode(png).decode()}]}
    client = generation_client.RemoteDiffusionClient("http://gpu.example", "token")
    monkeypatch.setattr(client, "_request", lambda method, path, body=None, timeout=None: payload)
    request = generation_client.GenerationRequest("p", "n", 11, 7.5, 30, 512, 512, 1)
    result = client.generate(request)
    assert result.model_version == "abc123"
    assert result.images[0] == (11, png)


def test_remote_mode_without_url_fails_cleanly(admin, brand, app):
    app.config["GENERATION_MODE"] = "remote"
    try:
        job = generate(admin, brand["id"]).get_json()["data"]
    finally:
        app.config["GENERATION_MODE"] = "placeholder"
    assert job["status"] == "failed"
    assert "GENERATION_SERVICE_URL" in job["error_message"]


def test_manual_import_workflow(admin, brand):
    job = generate(admin, brand["id"], manual_import=True).get_json()["data"]
    assert job["status"] == "queued" and job["mode"] == "manual_import"
    manifest = admin.get(f"/api/generation/jobs/{job['id']}/manifest").get_json()["data"]
    assert manifest[0]["seed"] == job["seed"]
    response = admin.post(f"/api/generation/jobs/{job['id']}/import", data={
        "files": [(io.BytesIO(make_png()), "a.png"), (io.BytesIO(make_png(colour=(30, 30, 90))), "b.png")],
        "model_id": "stable-diffusion-v1-5/stable-diffusion-v1-5", "model_version": "rev1",
        "generation_time_ms": "4200"})
    assert response.status_code == 200, response.get_json()
    data = response.get_json()["data"]
    assert data["status"] == "completed" and data["candidate_count"] == 2
    assets = admin.get("/api/assets").get_json()["data"]
    assert not any(a["is_placeholder"] for a in assets)


def test_cancel_queued_manual_job(admin, brand):
    job = generate(admin, brand["id"], manual_import=True).get_json()["data"]
    assert admin.post(f"/api/generation/jobs/{job['id']}/cancel").get_json()["data"]["status"] == "cancelled"


ALL_TEN_STAGES = ["order_confirmed", "package_processing", "picked_up", "in_transit", "arrived_at_facility",
                  "customs_clearance", "out_for_delivery", "delivery_delayed", "delivery_exception", "delivered"]


@pytest.mark.parametrize("event_code", ALL_TEN_STAGES)
def test_generation_and_evaluation_succeed_for_every_stage(admin, brand, event_code):
    """
    Regression: Delayed/Exception jobs crashed with "bool is not JSON serializable" because the
    calm-problem rule returned a NumPy bool. Every stage must generate AND store its evaluation.
    """
    response = generate(admin, brand["id"], event_code=event_code, num_candidates=1)
    assert response.status_code == 202
    job = response.get_json()["data"]
    assert job["status"] == "completed", job.get("error_message")
    candidate = admin.get(f"/api/generation/jobs/{job['id']}/candidates").get_json()["data"]["candidates"][0]
    rules = candidate["evaluation"]["details"]["event_rules"]
    assert all(isinstance(rule["passed"], bool) for rule in rules)
    if event_code in ("delivery_delayed", "delivery_exception"):
        assert any(rule["rule"] == "calm_problem_state" for rule in rules)


def test_to_plain_converts_numpy_values():
    import numpy as np
    from backend.services.evaluation_service import to_plain
    converted = to_plain({"a": np.bool_(True), "b": [np.float64(0.5), np.int64(3)], "c": np.array([1, 2])})
    assert converted == {"a": True, "b": [0.5, 3], "c": [1, 2]}
    assert type(converted["a"]) is bool and type(converted["b"][0]) is float
