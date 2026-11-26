"""Approval Center: approve, reject, invalid transitions, permissions and history."""
from backend.tests.conftest import generate


def _asset_id(client, brand_id, event_code="in_transit"):
    job = generate(client, brand_id, event_code=event_code, num_candidates=1).get_json()["data"]
    return client.get(f"/api/generation/jobs/{job['id']}/candidates").get_json()["data"]["candidates"][0]["id"]


def test_reviewer_approves_asset(admin, reviewer, brand):
    asset_id = _asset_id(admin, brand["id"])
    response = reviewer.post(f"/api/assets/{asset_id}/approve", json={"reason": "Matches brand"})
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["asset"]["status"] == "approved"
    assert data["approval"]["reviewer"] == "Reviewer User"
    assert data["approval"]["previous_status"] == "pending_review"
    assert data["approval"]["new_status"] == "approved"


def test_reject_requires_reason(admin, reviewer, brand):
    asset_id = _asset_id(admin, brand["id"])
    assert reviewer.post(f"/api/assets/{asset_id}/reject", json={}).status_code == 422
    response = reviewer.post(f"/api/assets/{asset_id}/reject", json={"reason": "Colours too dark"})
    assert response.status_code == 200
    assert response.get_json()["data"]["approval"]["reason"] == "Colours too dark"


def test_invalid_transitions(admin, reviewer, brand):
    asset_id = _asset_id(admin, brand["id"])
    reviewer.post(f"/api/assets/{asset_id}/approve")
    assert reviewer.post(f"/api/assets/{asset_id}/approve").status_code == 409  # already approved
    assert reviewer.post(f"/api/assets/{asset_id}/reject", json={"reason": "Revoked"}).status_code == 200
    assert reviewer.post(f"/api/assets/{asset_id}/approve").status_code == 409  # rejected is final


def test_reviewer_permission_required(editor, admin, brand):
    asset_id = _asset_id(admin, brand["id"])
    assert editor.post(f"/api/assets/{asset_id}/approve").status_code == 403
    assert editor.post(f"/api/assets/{asset_id}/reject", json={"reason": "x"}).status_code == 403
    assert admin.post(f"/api/assets/{asset_id}/approve").status_code == 200  # admins may review


def test_approval_history_and_versions(admin, reviewer, brand):
    asset_id = _asset_id(admin, brand["id"])
    reviewer.post(f"/api/assets/{asset_id}/approve")
    reviewer.post(f"/api/assets/{asset_id}/reject", json={"reason": "Changed our mind"})
    history = admin.get("/api/approvals").get_json()
    assert history["meta"]["total"] == 2
    assert [h["decision"] for h in history["data"]] == ["rejected", "approved"]
    versions = admin.get(f"/api/assets/{asset_id}/versions").get_json()["data"]
    change_types = [v["change_type"] for v in versions]
    assert change_types[0] == "created" and "approved" in change_types and change_types[-1] == "rejected"
    assert [v["version_number"] for v in versions] == list(range(1, len(versions) + 1))


def test_approved_asset_cannot_be_deleted(admin, reviewer, brand):
    asset_id = _asset_id(admin, brand["id"])
    reviewer.post(f"/api/assets/{asset_id}/approve")
    assert admin.delete(f"/api/assets/{asset_id}").status_code == 409
    reviewer.post(f"/api/assets/{asset_id}/reject", json={"reason": "retire"})
    assert admin.delete(f"/api/assets/{asset_id}").status_code == 200


def test_asset_library_filters(admin, reviewer, brand):
    first = _asset_id(admin, brand["id"], "in_transit")
    _asset_id(admin, brand["id"], "delivered")
    reviewer.post(f"/api/assets/{first}/approve")
    assert admin.get("/api/assets?status=approved").get_json()["meta"]["total"] == 1
    assert admin.get("/api/assets?event_code=delivered").get_json()["meta"]["total"] == 1
    assert admin.get("/api/assets?q=doorstep").get_json()["meta"]["total"] == 1
    assert admin.get("/api/assets?sort=score").status_code == 200
