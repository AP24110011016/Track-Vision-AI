"""Company data isolation and role restrictions."""
from backend.tests.conftest import create_brand, generate, register


def _other_company(new_client):
    other = new_client()
    assert register(other, email="boss@rival.test", company="Rival Freight").status_code == 201
    return other


def test_company_cannot_see_other_company_brands(admin, brand, new_client):
    other = _other_company(new_client)
    assert other.get("/api/brands").get_json()["data"] == []
    assert other.get(f"/api/brands/{brand['id']}").status_code == 404
    assert other.put(f"/api/brands/{brand['id']}", json={"name": "Hijack"}).status_code == 404
    assert other.delete(f"/api/brands/{brand['id']}").status_code == 404


def test_unauthorized_asset_access(admin, brand, new_client):
    job = generate(admin, brand["id"]).get_json()["data"]
    asset_id = admin.get(f"/api/generation/jobs/{job['id']}/candidates").get_json()["data"]["candidates"][0]["id"]
    other = _other_company(new_client)
    assert other.get(f"/api/assets/{asset_id}").status_code == 404
    assert other.get(f"/api/assets/{asset_id}/image").status_code == 404
    assert other.get(f"/api/generation/jobs/{job['id']}").status_code == 404
    assert other.get("/api/assets").get_json()["meta"]["total"] == 0


def test_unauthorized_approval_from_other_company(admin, brand, new_client):
    job = generate(admin, brand["id"]).get_json()["data"]
    asset_id = admin.get(f"/api/generation/jobs/{job['id']}/candidates").get_json()["data"]["candidates"][0]["id"]
    other = _other_company(new_client)  # an admin, but of another company
    assert other.post(f"/api/assets/{asset_id}/approve").status_code == 404


def test_cannot_attach_other_company_brand_to_shipment(admin, new_client):
    other = _other_company(new_client)
    foreign_brand = create_brand(other, name="Foreign")
    response = admin.post("/api/shipments", json={"origin": "A", "destination": "B", "brand_id": foreign_brand["id"]})
    assert response.status_code == 404


def test_reviewer_cannot_manage_brands(reviewer, brand):
    assert reviewer.post("/api/brands", json={"name": "Nope", "primary": "#000000"}).status_code == 403
    assert reviewer.put(f"/api/brands/{brand['id']}", json={"name": "x"}).status_code == 403
    assert reviewer.get("/api/brands").status_code == 200  # read access is allowed


def test_reviewer_cannot_create_generation_jobs(reviewer, brand):
    assert generate(reviewer, brand["id"]).status_code == 403


def test_editor_cannot_approve(editor, admin, brand):
    job = generate(editor, brand["id"]).get_json()["data"]
    asset_id = editor.get(f"/api/generation/jobs/{job['id']}/candidates").get_json()["data"]["candidates"][0]["id"]
    assert editor.post(f"/api/assets/{asset_id}/approve").status_code == 403


def test_editor_cannot_manage_users_or_settings(editor):
    assert editor.post("/api/settings/users", json={"full_name": "X Y", "email": "x@y.test",
                                                    "role": "admin"}).status_code == 403
    assert editor.put("/api/settings", json={"company_name": "Renamed"}).status_code == 403


def test_admin_cannot_demote_self(admin):
    me = admin.get("/api/auth/me").get_json()["data"]["user"]
    response = admin.put(f"/api/settings/users/{me['id']}", json={"role": "editor"})
    assert response.status_code == 409


def test_admin_can_change_member_role(admin, editor):
    users = admin.get("/api/settings").get_json()["data"]["users"]
    editor_id = next(u["id"] for u in users if u["email"] == "editor@acme.test")
    response = admin.put(f"/api/settings/users/{editor_id}", json={"role": "reviewer"})
    assert response.status_code == 200
    assert response.get_json()["data"]["role"] == "reviewer"
    # the role comes from the database on every request, so it applies immediately
    assert editor.post("/api/brands", json={"name": "Later", "primary": "#000000"}).status_code == 403
