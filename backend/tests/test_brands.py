"""Brand Studio: CRUD, uploads, palette extraction and Brand DNA."""
import io

from backend.tests.conftest import create_brand, make_png


def _upload(client, url, content, filename="logo.png", field="file", extra=None):
    data = {field: (io.BytesIO(content), filename)}
    data.update(extra or {})
    return client.post(url, data=data)


def test_brand_creation(admin):
    brand = create_brand(admin)
    assert brand["name"] == "Evergreen"
    assert brand["palette"]["primary"] == "#2F5D46"
    listing = admin.get("/api/brands").get_json()
    assert listing["meta"]["total"] == 1


def test_brand_validation(admin):
    response = admin.post("/api/brands", json={"name": "A", "primary": "green"})
    assert response.status_code == 422
    assert {"name", "primary"} <= set(response.get_json()["error"]["fields"])


def test_duplicate_brand_name(admin, brand):
    response = admin.post("/api/brands", json={"name": brand["name"]})
    assert response.status_code == 409


def test_brand_update(admin, brand):
    response = admin.put(f"/api/brands/{brand['id']}", json={"tone": "bold, energetic"})
    assert response.status_code == 200
    assert response.get_json()["data"]["tone"] == "bold, energetic"
    assert response.get_json()["data"]["name"] == "Evergreen"


def test_valid_image_upload(admin, brand):
    response = _upload(admin, f"/api/brands/{brand['id']}/logo", make_png(256, 256))
    assert response.status_code == 201
    data = response.get_json()["data"]
    assert data["has_logo"]
    logo = admin.get(data["logo_url"])
    assert logo.status_code == 200 and logo.mimetype == "image/png"


def test_invalid_image_upload_rejected(admin, brand):
    # Wrong content with an image extension
    response = _upload(admin, f"/api/brands/{brand['id']}/logo", b"this is not an image", "fake.png")
    assert response.status_code == 422
    # Disallowed extension
    response = _upload(admin, f"/api/brands/{brand['id']}/logo", make_png(), "logo.gif")
    assert response.status_code == 422
    # Truncated / corrupted PNG
    response = _upload(admin, f"/api/brands/{brand['id']}/logo", make_png()[:200], "broken.png")
    assert response.status_code == 422
    # Too small
    response = _upload(admin, f"/api/brands/{brand['id']}/logo", make_png(16, 16), "tiny.png")
    assert response.status_code == 422


def test_uploaded_filename_is_not_used_on_disk(admin, brand, app):
    response = _upload(admin, f"/api/brands/{brand['id']}/references", make_png(), "../../etc/passwd.png",
                       field="files")
    assert response.status_code == 201
    reference = response.get_json()["data"][0]
    assert ".." not in reference["display_name"] and "/" not in reference["display_name"]
    with app.app_context():
        from backend.models import BrandReferenceImage
        from backend.extensions import db
        stored = db.session.get(BrandReferenceImage, reference["id"])
        assert "passwd" not in stored.file_path


def test_palette_extraction_from_logo(admin, brand):
    _upload(admin, f"/api/brands/{brand['id']}/logo", make_png(300, 300))
    response = admin.post(f"/api/brands/{brand['id']}/extract-palette", json={"source": "logo", "k": 4})
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert 1 <= len(data["colours"]) <= 4
    assert abs(sum(c["percentage"] for c in data["colours"]) - 100) < 0.5
    hexes = [c["hex"] for c in data["colours"]]
    # The test image is mostly dark green with an orange square
    assert any(h.startswith("#2F5D4") or h.startswith("#2E5D4") or h.startswith("#2F5C4") for h in hexes)
    assert data["suggested"]["primary"] is not None
    assert len(data["hue_histogram"]) == 18


def test_palette_extraction_without_logo(admin, brand):
    response = admin.post(f"/api/brands/{brand['id']}/extract-palette", json={"source": "logo"})
    assert response.status_code == 422


def test_brand_dna_update_persists(admin, brand):
    response = admin.put(f"/api/brands/{brand['id']}/brand-dna", json={
        "primary": "#112233", "secondary": "#AABBCC", "accent": "#ffcc00",
        "illustration_style": "isometric flat illustration", "tone": "precise"})
    assert response.status_code == 200
    stored = admin.get(f"/api/brands/{brand['id']}").get_json()["data"]
    assert stored["palette"]["primary"] == "#112233"
    assert stored["palette"]["accent"] == "#FFCC00"
    assert stored["illustration_style"] == "isometric flat illustration"


def test_brand_dna_requires_valid_primary(admin, brand):
    response = admin.put(f"/api/brands/{brand['id']}/brand-dna", json={"primary": "#12"})
    assert response.status_code == 422


def test_guideline_upload_checks_content(admin, brand):
    good = _upload(admin, f"/api/brands/{brand['id']}/guidelines", b"%PDF-1.4 minimal", "guide.pdf")
    assert good.status_code == 201
    bad = _upload(admin, f"/api/brands/{brand['id']}/guidelines", b"not a pdf", "guide.pdf")
    assert bad.status_code == 422


def test_brand_delete(admin, brand):
    assert admin.delete(f"/api/brands/{brand['id']}").status_code == 200
    assert admin.get(f"/api/brands/{brand['id']}").status_code == 404


def test_missing_stored_file_returns_404_not_500(admin, brand, app):
    response = _upload(admin, f"/api/brands/{brand['id']}/logo", make_png(256, 256))
    logo_url = response.get_json()["data"]["logo_url"]
    with app.app_context():
        from backend.extensions import db
        from backend.models import Brand
        from backend.services.file_storage import resolve_storage_path
        resolve_storage_path(db.session.get(Brand, brand["id"]).logo_path).unlink()
    assert admin.get(logo_url).status_code == 404
