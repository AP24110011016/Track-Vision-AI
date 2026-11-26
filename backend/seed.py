"""
`flask --app run seed` - create FICTIONAL sample data for demos.

Everything created here is marked is_sample=True and named "(Sample)".
None of it is real logistics-company data.

Sample logins (local development only - change or delete them before any deployment):
    admin@northwind-sample.test     / SampleAdmin123
    editor@northwind-sample.test    / SampleEditor123
    reviewer@northwind-sample.test  / SampleReviewer123
    admin@bluepeak-sample.test      / SampleAdmin123   (second company, shows data isolation)
"""
import io
import json
from datetime import date, timedelta
from pathlib import Path

import click
from flask.cli import with_appcontext
from werkzeug.datastructures import FileStorage

from backend.config import PROJECT_ROOT
from backend.extensions import db
from backend.models import (
    Brand,
    BrandPalette,
    BrandReferenceImage,
    Company,
    CompanyMembership,
    Shipment,
    User,
)
from backend.models.base import utc_now
from backend.services.file_storage import save_uploaded_image
from backend.services.shipment_service import add_event

DATASET_DIR = PROJECT_ROOT / "dataset" / "brands"

SAMPLE_USERS = [
    ("admin@northwind-sample.test", "Asha Admin (Sample)", "admin", "SampleAdmin123"),
    ("editor@northwind-sample.test", "Ravi Editor (Sample)", "editor", "SampleEditor123"),
    ("reviewer@northwind-sample.test", "Meera Reviewer (Sample)", "reviewer", "SampleReviewer123"),
]

# (brand slug, tracking id, origin, destination, list of (event, location))
SAMPLE_SHIPMENTS = [
    ("evergreen-express", "TVSAMPLE0001", "Pune", "Bengaluru",
     [("order_confirmed", "Pune"), ("package_processing", "Pune Warehouse"), ("picked_up", "Pune"),
      ("in_transit", "Satara Highway")]),
    ("evergreen-express", "TVSAMPLE0002", "Hyderabad", "Chennai",
     [("order_confirmed", "Hyderabad"), ("package_processing", "Hyderabad Hub"), ("picked_up", "Hyderabad"),
      ("in_transit", "Kurnool"), ("arrived_at_facility", "Chennai Sorting Centre"),
      ("out_for_delivery", "Chennai"), ("delivered", "Chennai")]),
    ("harbor-line", "TVSAMPLE0003", "Mumbai Port", "Rotterdam",
     [("order_confirmed", "Mumbai"), ("package_processing", "Mumbai Port"), ("picked_up", "Mumbai Port"),
      ("in_transit", "Arabian Sea"), ("customs_clearance", "Rotterdam Customs")]),
    ("harbor-line", "TVSAMPLE0004", "Kochi", "Dubai",
     [("order_confirmed", "Kochi"), ("package_processing", "Kochi"), ("picked_up", "Kochi"),
      ("in_transit", "Kochi Port"), ("delivery_delayed", "Kochi Port")]),
    ("saffron-swift", "TVSAMPLE0005", "Jaipur", "Jaipur",
     [("order_confirmed", "Jaipur"), ("package_processing", "Jaipur Hub"), ("picked_up", "Jaipur"),
      ("in_transit", "Jaipur"), ("out_for_delivery", "Jaipur"), ("delivery_exception", "Jaipur")]),
    ("saffron-swift", "TVSAMPLE0006", "Indore", "Bhopal",
     [("order_confirmed", "Indore")]),
]


class _DatasetFile(FileStorage):
    """Wrap a dataset file so it goes through the same validation as a browser upload."""

    def __init__(self, path):
        super().__init__(stream=io.BytesIO(Path(path).read_bytes()), filename=Path(path).name)


def _create_brand(company, slug):
    folder = DATASET_DIR / slug
    meta = json.loads((folder / "brand.json").read_text())
    brand = Brand(company_id=company.id, name=meta["name"], description=meta["description"], tone=meta["tone"],
                  illustration_style=meta["illustration_style"], composition_notes=meta["composition_notes"],
                  is_sample=True)
    brand.palette = BrandPalette(primary_hex=meta["colours"]["primary"], secondary_hex=meta["colours"]["secondary"],
                                 accent_hex=meta["colours"]["accent"], source="manual")
    db.session.add(brand)
    db.session.flush()
    stored = save_uploaded_image(_DatasetFile(folder / meta["logo"]["file"]),
                                 f"uploads/company_{company.id}/brand_{brand.id}")
    brand.logo_path, brand.logo_mime = stored["relative_path"], stored["mime_type"]
    for reference in meta["references"]:
        stored = save_uploaded_image(_DatasetFile(folder / reference["file"]),
                                     f"uploads/company_{company.id}/brand_{brand.id}/references")
        db.session.add(BrandReferenceImage(
            brand=brand, file_path=stored["relative_path"], display_name=stored["display_name"],
            mime_type=stored["mime_type"], width=stored["width"], height=stored["height"],
            file_size=stored["file_size"], source=reference["source"], licence=reference["licence"]))
    return brand


def _create_user(company, email, name, role, password):
    user = User(email=email, full_name=name)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    db.session.add(CompanyMembership(user_id=user.id, company_id=company.id, role=role))
    return user


@click.command("seed")
@with_appcontext
def seed_command():
    """Create the fictional sample workspace (safe to run once; skips if it exists)."""
    if Company.query.filter_by(slug="northwind-parcel-sample").first():
        click.echo("Sample data already exists - nothing to do.")
        return

    northwind = Company(name="Northwind Parcel Co. (Sample)", slug="northwind-parcel-sample",
                        contact_email="hello@northwind-sample.test", is_sample=True)
    bluepeak = Company(name="Bluepeak Freight (Sample)", slug="bluepeak-freight-sample",
                       contact_email="hello@bluepeak-sample.test", is_sample=True)
    db.session.add_all([northwind, bluepeak])
    db.session.flush()

    users = [_create_user(northwind, *row) for row in SAMPLE_USERS]
    _create_user(bluepeak, "admin@bluepeak-sample.test", "Bluepeak Admin (Sample)", "admin", "SampleAdmin123")

    brands = {slug: _create_brand(northwind, slug) for slug in ("evergreen-express", "harbor-line", "saffron-swift")}
    other_brand = _create_brand(bluepeak, "harbor-line")
    other_brand.name = "Bluepeak Marine (Sample)"
    db.session.flush()

    editor = users[1]
    now = utc_now()
    for slug, tracking_id, origin, destination, events in SAMPLE_SHIPMENTS:
        shipment = Shipment(company_id=northwind.id, brand_id=brands[slug].id, tracking_id=tracking_id,
                            origin=origin, destination=destination, current_location=origin,
                            estimated_delivery=date.today() + timedelta(days=3),
                            recipient_name="Sample Recipient", recipient_email="recipient@example.test",
                            is_sample=True)
        db.session.add(shipment)
        db.session.flush()
        start = now - timedelta(hours=6 * len(events))
        for index, (event_code, location) in enumerate(events):
            add_event(shipment, event_code, location, None, start + timedelta(hours=6 * index), "seed",
                      editor.id, northwind.id)

    blue_shipment = Shipment(company_id=bluepeak.id, brand_id=other_brand.id, tracking_id="TVBLUEPEAK01",
                             origin="Chennai", destination="Singapore", current_location="Chennai",
                             recipient_name="Private Person", recipient_email="private@example.test",
                             is_sample=True)
    db.session.add(blue_shipment)
    db.session.flush()
    add_event(blue_shipment, "order_confirmed", "Chennai", None, now - timedelta(hours=2), "seed", None, bluepeak.id)

    db.session.commit()
    click.echo("Sample data created (fictional companies, brands and shipments).")
    click.echo("Log in as admin@northwind-sample.test / SampleAdmin123")
