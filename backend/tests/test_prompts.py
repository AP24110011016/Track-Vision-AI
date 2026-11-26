"""Shipment Event Translator / prompt builder."""
import pytest

from ml_engine.prompt_engine.event_templates import EVENT_CODES, SHIPMENT_EVENTS
from ml_engine.prompt_engine.prompt_builder import PromptValidationError, build_prompt, check_art_direction

DNA = {"name": "Evergreen", "tone": "calm, friendly", "illustration_style": "flat vector illustration",
       "primary_hex": "#2F5D46", "secondary_hex": "#F2EBDD", "accent_hex": "#C8893E"}


def test_exactly_ten_events():
    assert len(SHIPMENT_EVENTS) == 10
    assert len(set(EVENT_CODES)) == 10


def test_valid_event_prompt_construction():
    result = build_prompt("out_for_delivery", DNA)
    prompt = result["prompt"]
    assert "delivery van" in prompt
    assert "flat vector illustration" in prompt
    assert "green" in prompt and "orange" in prompt or "brown" in prompt  # colours described in words
    assert "#2F5D46" not in prompt  # hex codes are not useful to the text encoder
    assert "text" in result["negative_prompt"]
    assert [s["key"] for s in result["sections"]] == ["subject", "style", "colours", "background", "lighting",
                                                      "mood", "composition"]


def test_generic_variant_has_no_brand_information():
    result = build_prompt("in_transit", DNA, variant="generic")
    assert "flat vector illustration" not in result["prompt"]
    assert "green" not in result["prompt"]
    assert result["colour_hexes"] == []


def test_invalid_event_rejected():
    with pytest.raises(PromptValidationError) as error:
        build_prompt("teleported", DNA)
    assert "event_code" in error.value.errors


def test_missing_required_brand_information():
    with pytest.raises(PromptValidationError) as error:
        build_prompt("in_transit", {"name": "X"})
    assert {"primary_hex", "illustration_style"} <= set(error.value.errors)


@pytest.mark.parametrize("text", ["tracking number TV12345", "arrives on 12/05", "ETA tomorrow at 10:30",
                                  "write the word DELIVERED", "visit www.example.com"])
def test_art_direction_cannot_inject_shipment_facts(text):
    assert check_art_direction(text)


def test_safe_art_direction_allowed():
    assert check_art_direction("morning light, soft shadows, a small dog watching") == []


def test_prompt_api_build(admin, brand):
    response = admin.post("/api/prompts/build", json={"brand_id": brand["id"], "event_code": "delivered",
                                                      "art_direction": "warm evening light"})
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert "doorstep" in data["prompt"] and "warm evening light" in data["prompt"]
    assert data["prompt_version"]


def test_prompt_api_invalid_event(admin, brand):
    response = admin.post("/api/prompts/build", json={"brand_id": brand["id"], "event_code": "lost_forever"})
    assert response.status_code == 422


def test_prompt_api_missing_brand(admin):
    response = admin.post("/api/prompts/build", json={"event_code": "delivered"})
    assert response.status_code == 422
    response = admin.post("/api/prompts/build", json={"brand_id": 9999, "event_code": "delivered"})
    assert response.status_code == 404


def test_prompt_validate_reports_missing_brand_dna(admin):
    brand = admin.post("/api/brands", json={"name": "Bare Brand"}).get_json()["data"]
    response = admin.post("/api/prompts/validate", json={"brand_id": brand["id"], "event_code": "delivered"})
    data = response.get_json()["data"]
    assert data["valid"] is False
    assert {"primary_hex", "illustration_style"} <= set(data["errors"])


def test_events_endpoint(admin):
    data = admin.get("/api/events").get_json()["data"]
    assert len(data["events"]) == 10
    assert data["initial"] == ["order_confirmed"]


# ---------- Prompt Architect ----------

def test_architect_reorders_and_removes_blocks():
    result = build_prompt("in_transit", DNA, options={"order": ["style", "subject", "colours"], "exclude": ["mood"]})
    keys = [s["key"] for s in result["sections"]]
    assert keys[:3] == ["style", "subject", "colours"]
    assert "mood" not in keys
    assert result["prompt"].startswith("flat vector illustration")


def test_architect_custom_lighting_and_background():
    result = build_prompt("delivered", DNA, options={"lighting": "warm evening light", "background": "pale sky"})
    assert "warm evening light" in result["prompt"] and "pale sky" in result["prompt"]
    assert "text" in result["constraints"]


@pytest.mark.parametrize("options", [
    {"exclude": ["subject"]},                      # the shipment event is required
    {"order": ["subject", "subject"]},             # duplicates
    {"order": ["subject", "teleporter"]},          # unknown block
    {"lighting": "lit by the ETA 12/05"},          # facts smuggled into a free-text block
])
def test_architect_rejects_invalid_options(options):
    with pytest.raises(PromptValidationError):
        build_prompt("in_transit", DNA, options=options)


def test_architect_options_through_api_and_generation(admin, brand):
    body = {"brand_id": brand["id"], "event_code": "picked_up",
            "prompt_options": {"order": ["subject", "lighting"], "lighting": "golden hour light"}}
    built = admin.post("/api/prompts/build", json=body).get_json()["data"]
    assert built["options"]["order"][:2] == ["subject", "lighting"]
    job = admin.post("/api/generation/jobs", json={**body, "seed": 3, "num_candidates": 1}).get_json()["data"]
    assert job["status"] == "completed" and "golden hour light" in job["prompt"]
    retry = admin.post(f"/api/generation/jobs/{job['id']}/retry", json={"new_seed": True}).get_json()["data"]
    assert retry["prompt"] == job["prompt"] and retry["prompt_version"] == job["prompt_version"]
    bad = admin.post("/api/prompts/build", json={**body, "prompt_options": {"exclude": ["subject"]}})
    assert bad.status_code == 422


@pytest.mark.parametrize("options", [{"order": [["subject"]]}, {"order": "subject"}, {"exclude": [{"x": 1}]}, {"order": [1, 2]}])
def test_malformed_prompt_options_are_422_not_500(admin, brand, options):
    response = admin.post("/api/prompts/build", json={"brand_id": brand["id"], "event_code": "picked_up", "prompt_options": options})
    assert response.status_code == 422


def test_validate_options_handles_empty_and_wrong_types():
    from ml_engine.prompt_engine.prompt_builder import validate_options
    assert validate_options(None) == {} and validate_options({}) == {}
    assert "prompt_options" in validate_options("not a dict")


def test_edited_full_prompt_is_accepted(admin, brand):
    """Regression: edited prompts (~350 chars) were checked against the 300-char art-direction limit."""
    built = admin.post("/api/prompts/build", json={"brand_id": brand["id"], "event_code": "delivery_delayed"}).get_json()["data"]
    edited = built["prompt"] + ", gentle rain"
    assert len(edited) > 300
    check = admin.post("/api/prompts/validate", json={"brand_id": brand["id"], "event_code": "delivery_delayed", "prompt": edited}).get_json()["data"]
    assert check["valid"], check["errors"]
    job = admin.post("/api/generation/jobs", json={"brand_id": brand["id"], "event_code": "delivery_delayed", "prompt": edited,
                                                   "num_candidates": 1}).get_json()["data"]
    assert job["prompt"] == edited and job["status"] == "completed", job.get("error_message")


def test_edited_prompt_limits_still_apply(admin, brand):
    too_long = "soft clouds, " * 90
    errors = admin.post("/api/prompts/validate", json={"brand_id": brand["id"], "event_code": "picked_up", "prompt": too_long}).get_json()["data"]["errors"]
    assert "1000 characters" in errors["prompt"]
    errors = admin.post("/api/prompts/validate", json={"brand_id": brand["id"], "event_code": "picked_up",
                                                       "prompt": "parcel on a doorstep, delivered by 5pm tomorrow"}).get_json()["data"]["errors"]
    assert "visuals" in errors["prompt"]
