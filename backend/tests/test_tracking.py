"""Public tracking page API, shipment transitions and the simulated webhook."""
from backend.tests.conftest import generate


def _shipment(client, brand_id, tracking_id="TVTEST000001"):
    response = client.post("/api/shipments", json={
        "tracking_id": tracking_id, "origin": "Pune", "destination": "Mumbai", "brand_id": brand_id,
        "estimated_delivery": "2030-01-15", "recipient_name": "Private Person",
        "recipient_email": "private@example.test"})
    assert response.status_code == 201, response.get_json()
    return response.get_json()["data"]


def _advance(client, shipment_id, *events):
    for code in events:
        response = client.post(f"/api/shipments/{shipment_id}/events", json={"event_code": code, "location": "Hub"})
        assert response.status_code == 201, response.get_json()


def test_valid_tracking_id(admin, brand, new_client):
    _shipment(admin, brand["id"])
    response = new_client().get("/api/tracking/TVTEST000001")  # no login
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["status"] == "order_confirmed"
    assert data["estimated_delivery"] == "2030-01-15"
    assert data["brand"]["primary"] == "#2F5D46"


def test_tracking_id_is_case_insensitive(admin, brand, new_client):
    _shipment(admin, brand["id"])
    assert new_client().get("/api/tracking/tvtest000001").status_code == 200


def test_unknown_tracking_id(new_client):
    assert new_client().get("/api/tracking/TVNOPE000000").status_code == 404
    assert new_client().get("/api/tracking/../../etc").status_code == 404


def test_shipment_history_is_accurate(admin, brand, new_client):
    shipment = _shipment(admin, brand["id"])
    _advance(admin, shipment["id"], "package_processing", "picked_up", "in_transit")
    data = new_client().get("/api/tracking/TVTEST000001").get_json()["data"]
    assert data["status"] == "in_transit"
    assert [h["event_code"] for h in data["history"]] == ["in_transit", "picked_up", "package_processing",
                                                         "order_confirmed"]


def test_invalid_shipment_transition_rejected(admin, brand):
    shipment = _shipment(admin, brand["id"])
    response = admin.post(f"/api/shipments/{shipment['id']}/events", json={"event_code": "delivered"})
    assert response.status_code == 409
    response = admin.put(f"/api/shipments/{shipment['id']}", json={"status": "delivered"})
    assert response.status_code == 422


def test_private_data_not_exposed(admin, brand, new_client):
    _shipment(admin, brand["id"])
    body = new_client().get("/api/tracking/TVTEST000001").get_data(as_text=True)
    for private in ("Private Person", "private@example.test", "recipient", "company_id", "prompt", "reviewer",
                    "tvs", "approval"):
        assert private not in body, private


def test_only_approved_artwork_is_shown(admin, reviewer, brand, new_client):
    shipment = _shipment(admin, brand["id"])
    public = new_client()
    # No artwork yet -> fallback
    data = public.get("/api/tracking/TVTEST000001").get_json()["data"]
    assert data["illustration"]["is_fallback"] is True
    assert public.get("/api/tracking/TVTEST000001/illustration").status_code == 404

    job = generate(admin, brand["id"], event_code="order_confirmed", num_candidates=1).get_json()["data"]
    asset_id = admin.get(f"/api/generation/jobs/{job['id']}/candidates").get_json()["data"]["candidates"][0]["id"]
    # Generated but pending -> still fallback
    assert public.get("/api/tracking/TVTEST000001").get_json()["data"]["illustration"]["is_fallback"] is True

    reviewer.post(f"/api/assets/{asset_id}/approve")
    data = public.get("/api/tracking/TVTEST000001").get_json()["data"]
    assert data["illustration"]["is_fallback"] is False
    assert data["illustration"]["is_placeholder"] is True  # honestly labelled
    image = public.get("/api/tracking/TVTEST000001/illustration")
    assert image.status_code == 200 and image.mimetype == "image/png"

    # A different status has no approved art -> fallback again
    _advance(admin, shipment["id"], "package_processing")
    assert public.get("/api/tracking/TVTEST000001").get_json()["data"]["illustration"]["is_fallback"] is True


def test_rejected_artwork_is_removed_from_tracking(admin, reviewer, brand, new_client):
    _shipment(admin, brand["id"])
    job = generate(admin, brand["id"], event_code="order_confirmed", num_candidates=1).get_json()["data"]
    asset_id = admin.get(f"/api/generation/jobs/{job['id']}/candidates").get_json()["data"]["candidates"][0]["id"]
    reviewer.post(f"/api/assets/{asset_id}/approve")
    reviewer.post(f"/api/assets/{asset_id}/reject", json={"reason": "Revoked"})
    assert new_client().get("/api/tracking/TVTEST000001/illustration").status_code == 404


def test_simulated_webhook_is_labelled(admin, brand):
    shipment = _shipment(admin, brand["id"])
    response = admin.post("/api/integrations/webhook-test", json={"tracking_id": shipment["tracking_id"],
                                                                  "event_code": "package_processing",
                                                                  "location": "Pune Hub"})
    assert response.status_code == 201
    events = response.get_json()["data"]["shipment"]["events"]
    assert events[-1]["source"] == "simulated_webhook"
    status = admin.get("/api/integrations/status").get_json()["data"]
    assert status["integrations"][0]["is_simulated"] is True
    assert status["real_logistics_integrations"] == []


def test_dashboard_uses_real_counts(admin, brand):
    empty = admin.get("/api/dashboard/summary").get_json()["data"]
    assert empty["total_assets"] == 0 and empty["total_brands"] == 1
    generate(admin, brand["id"], num_candidates=2)
    _shipment(admin, brand["id"])
    data = admin.get("/api/dashboard/summary").get_json()["data"]
    assert data["total_assets"] == 2 and data["pending_approvals"] == 2 and data["shipment_count"] == 1
    assert len(data["assets_per_day"]) == 14 and data["assets_per_day"][-1]["count"] == 2
    assert admin.get("/api/dashboard/activity").get_json()["data"]
