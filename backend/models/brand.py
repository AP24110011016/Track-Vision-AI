"""Brands and their Brand DNA (palette, references, guidelines)."""
from backend.extensions import db
from backend.models.base import TimestampMixin, iso


class Brand(TimestampMixin, db.Model):
    __tablename__ = "brands"
    __table_args__ = (db.UniqueConstraint("company_id", "name", name="uq_brand_company_name"),)

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    tone = db.Column(db.String(255), nullable=True)               # e.g. "calm, reliable, friendly"
    illustration_style = db.Column(db.String(255), nullable=True)  # e.g. "flat vector, rounded shapes"
    composition_notes = db.Column(db.String(500), nullable=True)   # default art direction
    logo_path = db.Column(db.String(255), nullable=True)           # relative to STORAGE_ROOT
    logo_mime = db.Column(db.String(50), nullable=True)
    is_sample = db.Column(db.Boolean, nullable=False, default=False)

    company = db.relationship("Company")
    palette = db.relationship("BrandPalette", back_populates="brand", uselist=False, cascade="all, delete-orphan")
    references = db.relationship("BrandReferenceImage", back_populates="brand", cascade="all, delete-orphan",
                                 order_by="BrandReferenceImage.id")
    guidelines = db.relationship("BrandGuideline", back_populates="brand", cascade="all, delete-orphan",
                                 order_by="BrandGuideline.id")

    def to_dict(self, include_details=False):
        data = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "tone": self.tone,
            "illustration_style": self.illustration_style,
            "composition_notes": self.composition_notes,
            "has_logo": bool(self.logo_path),
            "logo_url": f"/api/brands/{self.id}/logo" if self.logo_path else None,
            "is_sample": self.is_sample,
            "palette": self.palette.to_dict() if self.palette else None,
            "reference_count": len(self.references),
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }
        if include_details:
            data["references"] = [r.to_dict() for r in self.references]
            data["guidelines"] = [g.to_dict() for g in self.guidelines]
        return data


class BrandPalette(TimestampMixin, db.Model):
    """The editable colour part of Brand DNA. One current palette per brand."""
    __tablename__ = "brand_palettes"

    id = db.Column(db.Integer, primary_key=True)
    brand_id = db.Column(db.Integer, db.ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, unique=True)
    primary_hex = db.Column(db.String(7), nullable=True)
    secondary_hex = db.Column(db.String(7), nullable=True)
    accent_hex = db.Column(db.String(7), nullable=True)
    # [{"hex": "#253B35", "percentage": 41.2, "name": "dark green"}, ...] from OpenCV k-means
    extracted_colours = db.Column(db.JSON, nullable=True)
    # Hue histogram (normalised) used for the palette chart in Brand Studio
    hue_histogram = db.Column(db.JSON, nullable=True)
    source = db.Column(db.String(20), nullable=False, default="manual")  # manual | extracted | edited

    brand = db.relationship("Brand", back_populates="palette")

    def brand_hexes(self):
        return [h for h in (self.primary_hex, self.secondary_hex, self.accent_hex) if h]

    def to_dict(self):
        return {
            "primary": self.primary_hex,
            "secondary": self.secondary_hex,
            "accent": self.accent_hex,
            "extracted_colours": self.extracted_colours or [],
            "hue_histogram": self.hue_histogram or [],
            "source": self.source,
            "updated_at": iso(self.updated_at),
        }


class BrandReferenceImage(TimestampMixin, db.Model):
    __tablename__ = "brand_reference_images"

    id = db.Column(db.Integer, primary_key=True)
    brand_id = db.Column(db.Integer, db.ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, index=True)
    file_path = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(120), nullable=False)  # sanitised, for display only
    mime_type = db.Column(db.String(50), nullable=False)
    width = db.Column(db.Integer, nullable=False)
    height = db.Column(db.Integer, nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    source = db.Column(db.String(255), nullable=True)   # where the image came from
    licence = db.Column(db.String(120), nullable=True)  # licence / permission note

    brand = db.relationship("Brand", back_populates="references")

    def to_dict(self):
        return {
            "id": self.id,
            "display_name": self.display_name,
            "url": f"/api/brands/{self.brand_id}/references/{self.id}/image",
            "width": self.width,
            "height": self.height,
            "file_size": self.file_size,
            "source": self.source,
            "licence": self.licence,
            "created_at": iso(self.created_at),
        }


class BrandGuideline(TimestampMixin, db.Model):
    __tablename__ = "brand_guidelines"

    id = db.Column(db.Integer, primary_key=True)
    brand_id = db.Column(db.Integer, db.ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, index=True)
    file_path = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(120), nullable=False)
    mime_type = db.Column(db.String(50), nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    notes = db.Column(db.Text, nullable=True)

    brand = db.relationship("Brand", back_populates="guidelines")

    def to_dict(self):
        return {
            "id": self.id,
            "display_name": self.display_name,
            "url": f"/api/brands/{self.brand_id}/guidelines/{self.id}/file",
            "mime_type": self.mime_type,
            "file_size": self.file_size,
            "notes": self.notes,
            "created_at": iso(self.created_at),
        }


class TrackingPageConfig(TimestampMixin, db.Model):
    """
    Customer tracking page design for one brand (Tracking Page Composer).
    Only presentation choices live here - shipment facts always come from shipments/events.
    """
    __tablename__ = "tracking_pages"
    __table_args__ = (
        db.CheckConstraint("layout IN ('illustration_left', 'illustration_top')", name="ck_tracking_page_layout"),
    )

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    brand_id = db.Column(db.Integer, db.ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, unique=True)
    headline = db.Column(db.String(80), nullable=False, default="Track your parcel")
    support_message = db.Column(db.String(200), nullable=True)   # e.g. "Questions? Call our support team."
    layout = db.Column(db.String(30), nullable=False, default="illustration_left")
    show_timeline = db.Column(db.Boolean, nullable=False, default=True)
    show_history = db.Column(db.Boolean, nullable=False, default=True)
    use_brand_colours = db.Column(db.Boolean, nullable=False, default=True)
    updated_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    DEFAULTS = {"headline": "Track your parcel", "support_message": None, "layout": "illustration_left",
                "show_timeline": True, "show_history": True, "use_brand_colours": True}

    def to_dict(self):
        return {
            "brand_id": self.brand_id,
            "headline": self.headline,
            "support_message": self.support_message,
            "layout": self.layout,
            "show_timeline": self.show_timeline,
            "show_history": self.show_history,
            "use_brand_colours": self.use_brand_colours,
            "updated_at": iso(self.updated_at),
        }
