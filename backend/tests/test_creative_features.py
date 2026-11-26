"""Tracking Page Composer designs and dashboard brand performance."""
import pytest

from backend.tests.conftest import create_brand, generate, register


def test_tracking_page_defaults_then_save(admin, brand):
    data = admin.get(f"/api/tracking-pages/{brand['id']}").get_json()["data"]
    assert data["is_default"] is True and data["headline"] == "Track your parcel"
    saved = admin.put(f"/api/tracking-pages/{brand['id']}", json={
        "headline": "Where is my parcel?", "support_message": "Questions? Chat with our support team.",
        "layout": "illustration_top", "show_history": False}).get_json()["data"]
    assert saved["is_default"] is False and saved["layout"] == "illustration_top" and saved["show_history"] is False


@pytest.mark.parametrize("text", ["Guaranteed delivery tomorrow", "Delivery by Friday", "Arriving soon",
                                  "Delivered in 2 days", "Your parcel, on time", "Same-day service"])
def test_tracking_page_rejects_delivery_promises(admin, brand, text):
    response = admin.put(f"/api/tracking-pages/{brand['id']}", json={"headline": "Your parcel", "support_message": text})
    assert response.status_code == 422
    assert "support_message" in response.get_json()["error"]["fields"]


@pytest.mark.parametrize("text", ["Tracking your parcel", "You may contact our support team any time.", "Questions? Reply to your order email."])
def test_tracking_page_allows_plain_text(admin, brand, text):
    response = admin.put(f"/api/tracking-pages/{brand['id']}", json={"headline": "Your parcel", "support_message": text})
    assert response.status_code == 200, response.get_json()


def test_tracking_page_rejects_fact_like_text(admin, brand):
    response = admin.put(f"/api/tracking-pages/{brand['id']}", json={"headline": "Arrives on 12/05 guaranteed"})
    assert response.status_code == 422
    response = admin.put(f"/api/tracking-pages/{brand['id']}", json={"headline": "Ok", "layout": "sideways"})
    assert response.status_code == 422


def test_tracking_page_permissions_and_isolation(admin, reviewer, brand, new_client):
    assert reviewer.put(f"/api/tracking-pages/{brand['id']}", json={"headline": "Hello there"}).status_code == 403
    other = new_client()
    register(other, email="o@rival.test", company="Rival")
    assert other.get(f"/api/tracking-pages/{brand['id']}").status_code == 404


def test_public_tracking_uses_page_design(admin, brand, new_client):
    admin.put(f"/api/tracking-pages/{brand['id']}", json={"headline": "Your Evergreen parcel", "show_timeline": False})
    admin.post("/api/shipments", json={"tracking_id": "TVPAGE000001", "origin": "A", "destination": "B",
                                       "brand_id": brand["id"]})
    page = new_client().get("/api/tracking/TVPAGE000001").get_json()["data"]["page"]
    assert page["headline"] == "Your Evergreen parcel" and page["show_timeline"] is False
    assert "updated_by_id" not in page and "brand_id" not in page


def test_dashboard_brand_performance(admin, reviewer, brand):
    create_brand(admin, name="Second Brand")
    job = generate(admin, brand["id"], num_candidates=2).get_json()["data"]
    asset_id = admin.get(f"/api/generation/jobs/{job['id']}/candidates").get_json()["data"]["candidates"][0]["id"]
    reviewer.post(f"/api/assets/{asset_id}/approve")
    rows = {r["name"]: r for r in admin.get("/api/dashboard/summary").get_json()["data"]["brand_performance"]}
    assert rows["Evergreen"]["assets"] == 2 and rows["Evergreen"]["approved"] == 1 and rows["Evergreen"]["pending"] == 1
    assert rows["Evergreen"]["stages_with_approved_art"] == 1 and rows["Evergreen"]["mean_tvs"] is not None
    assert rows["Second Brand"]["assets"] == 0 and rows["Second Brand"]["mean_tvs"] is None
    # unrated placeholder images: the mean must be flagged as provisional and as demo output
    assert rows["Evergreen"]["tvs_provisional"] is True and rows["Evergreen"]["tvs_includes_demo"] is True


def test_jobs_filter_by_event_for_revision_history(admin, brand):
    generate(admin, brand["id"], event_code="in_transit")
    generate(admin, brand["id"], event_code="delivered")
    jobs = admin.get(f"/api/generation/jobs?brand_id={brand['id']}&event_code=delivered").get_json()["data"]
    assert len(jobs) == 1 and jobs[0]["event_code"] == "delivered"
