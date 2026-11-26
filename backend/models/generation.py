"""Generation jobs, generated assets, evaluations, approvals, versions and experiments."""
from backend.extensions import db
from backend.models.base import ASSET_STATUSES, JOB_STATUSES, TimestampMixin, in_list_check, iso
from ml_engine.prompt_engine.event_templates import EVENT_CODES, EVENTS_BY_CODE


class GenerationJob(TimestampMixin, db.Model):
    __tablename__ = "generation_jobs"
    __table_args__ = (
        in_list_check("status", JOB_STATUSES, "ck_job_status"),
        in_list_check("event_code", EVENT_CODES, "ck_job_event_code"),
        in_list_check("mode", ("placeholder", "remote", "manual_import"), "ck_job_mode"),
        db.Index("ix_job_company_created", "company_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    brand_id = db.Column(db.Integer, db.ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    retry_of_id = db.Column(db.Integer, db.ForeignKey("generation_jobs.id", ondelete="SET NULL"), nullable=True)

    event_code = db.Column(db.String(40), nullable=False)
    prompt = db.Column(db.Text, nullable=False)
    negative_prompt = db.Column(db.Text, nullable=True)
    prompt_version = db.Column(db.String(20), nullable=False)
    art_direction = db.Column(db.String(500), nullable=True)

    mode = db.Column(db.String(20), nullable=False)
    model_id = db.Column(db.String(200), nullable=True)       # filled from the service response
    model_version = db.Column(db.String(100), nullable=True)  # e.g. Hugging Face commit hash, if reported
    seed = db.Column(db.BigInteger, nullable=False)
    guidance_scale = db.Column(db.Float, nullable=False)
    inference_steps = db.Column(db.Integer, nullable=False)
    width = db.Column(db.Integer, nullable=False)
    height = db.Column(db.Integer, nullable=False)
    num_candidates = db.Column(db.Integer, nullable=False)

    status = db.Column(db.String(20), nullable=False, default="queued", index=True)
    error_message = db.Column(db.String(500), nullable=True)  # safe, user-facing message only
    generation_time_ms = db.Column(db.Integer, nullable=True)
    started_at = db.Column(db.DateTime, nullable=True)
    finished_at = db.Column(db.DateTime, nullable=True)

    brand = db.relationship("Brand")
    created_by = db.relationship("User")
    assets = db.relationship("GeneratedAsset", back_populates="job", order_by="GeneratedAsset.id")

    def to_dict(self):
        return {
            "id": self.id,
            "brand_id": self.brand_id,
            "brand_name": self.brand.name if self.brand else None,
            "event_code": self.event_code,
            "event_label": EVENTS_BY_CODE[self.event_code]["label"],
            "prompt": self.prompt,
            "negative_prompt": self.negative_prompt,
            "prompt_version": self.prompt_version,
            "art_direction": self.art_direction,
            "mode": self.mode,
            "is_placeholder": self.mode == "placeholder",
            "model_id": self.model_id,
            "model_version": self.model_version,
            "seed": self.seed,
            "guidance_scale": self.guidance_scale,
            "inference_steps": self.inference_steps,
            "width": self.width,
            "height": self.height,
            "num_candidates": self.num_candidates,
            "status": self.status,
            "error_message": self.error_message,
            "generation_time_ms": self.generation_time_ms,
            "retry_of_id": self.retry_of_id,
            "created_by": self.created_by.full_name if self.created_by else None,
            "created_at": iso(self.created_at),
            "started_at": iso(self.started_at),
            "finished_at": iso(self.finished_at),
            "candidate_count": len(self.assets),
        }


class GeneratedAsset(TimestampMixin, db.Model):
    __tablename__ = "generated_assets"
    __table_args__ = (
        in_list_check("status", ASSET_STATUSES, "ck_asset_status"),
        in_list_check("event_code", EVENT_CODES, "ck_asset_event_code"),
        db.Index("ix_asset_company_status", "company_id", "status"),
        db.Index("ix_asset_brand_event", "brand_id", "event_code"),
    )

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    brand_id = db.Column(db.Integer, db.ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey("generation_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    event_code = db.Column(db.String(40), nullable=False)
    file_path = db.Column(db.String(255), nullable=False)  # relative to STORAGE_ROOT
    mime_type = db.Column(db.String(50), nullable=False, default="image/png")
    width = db.Column(db.Integer, nullable=False)
    height = db.Column(db.Integer, nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    seed = db.Column(db.BigInteger, nullable=True)
    candidate_index = db.Column(db.Integer, nullable=False, default=0)
    # True when the image was drawn by the development placeholder generator,
    # NOT by a diffusion model. Shown as a label everywhere in the UI.
    is_placeholder = db.Column(db.Boolean, nullable=False, default=False)
    is_saved = db.Column(db.Boolean, nullable=False, default=False)  # user marked as "keep"
    status = db.Column(db.String(20), nullable=False, default="pending_review")
    current_version = db.Column(db.Integer, nullable=False, default=1)

    brand = db.relationship("Brand")
    job = db.relationship("GenerationJob", back_populates="assets")
    evaluations = db.relationship("AssetEvaluation", back_populates="asset", cascade="all, delete-orphan",
                                  order_by="AssetEvaluation.id")
    approvals = db.relationship("ApprovalRecord", back_populates="asset", cascade="all, delete-orphan",
                                order_by="ApprovalRecord.id")
    versions = db.relationship("AssetVersion", back_populates="asset", cascade="all, delete-orphan",
                               order_by="AssetVersion.version_number")

    @property
    def latest_evaluation(self):
        return self.evaluations[-1] if self.evaluations else None

    def to_dict(self, include_job=False):
        evaluation = self.latest_evaluation
        data = {
            "id": self.id,
            "brand_id": self.brand_id,
            "brand_name": self.brand.name if self.brand else None,
            "job_id": self.job_id,
            "event_code": self.event_code,
            "event_label": EVENTS_BY_CODE[self.event_code]["label"],
            "image_url": f"/api/assets/{self.id}/image",
            "width": self.width,
            "height": self.height,
            "file_size": self.file_size,
            "seed": self.seed,
            "candidate_index": self.candidate_index,
            "is_placeholder": self.is_placeholder,
            "is_saved": self.is_saved,
            "status": self.status,
            "current_version": self.current_version,
            "tvs_score": evaluation.tvs_score if evaluation else None,
            "tvs_is_provisional": evaluation.tvs_is_provisional if evaluation else None,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }
        if include_job and self.job:
            data["job"] = self.job.to_dict()
        return data


class AssetEvaluation(TimestampMixin, db.Model):
    """Automated OpenCV metrics plus optional human ratings for one asset."""
    __tablename__ = "asset_evaluations"

    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey("generated_assets.id", ondelete="CASCADE"), nullable=False, index=True)

    file_valid = db.Column(db.Boolean, nullable=False)
    width = db.Column(db.Integer, nullable=True)
    height = db.Column(db.Integer, nullable=True)
    aspect_ratio = db.Column(db.Float, nullable=True)
    sharpness_variance = db.Column(db.Float, nullable=True)      # raw Laplacian variance
    brand_colour_score = db.Column(db.Float, nullable=True)      # B, 0-100
    histogram_similarity = db.Column(db.Float, nullable=True)    # vs. brand references, 0-100
    colour_consistency = db.Column(db.Float, nullable=True)      # vs. other assets of the brand, 0-100
    quality_score = db.Column(db.Float, nullable=True)           # Q, 0-100
    event_rule_score = db.Column(db.Float, nullable=True)        # rule-based part of E, 0-100
    event_score = db.Column(db.Float, nullable=True)             # E, 0-100 (rules + human if present)
    human_brand_rating = db.Column(db.Integer, nullable=True)    # 1-5
    human_event_rating = db.Column(db.Integer, nullable=True)    # 1-5
    human_score = db.Column(db.Float, nullable=True)             # H, 0-100
    rated_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    tvs_score = db.Column(db.Float, nullable=True)
    tvs_is_provisional = db.Column(db.Boolean, nullable=False, default=True)
    details = db.Column(db.JSON, nullable=True)  # per-metric explanations and raw values

    asset = db.relationship("GeneratedAsset", back_populates="evaluations")

    def to_dict(self):
        return {
            "id": self.id,
            "asset_id": self.asset_id,
            "file_valid": self.file_valid,
            "width": self.width,
            "height": self.height,
            "aspect_ratio": self.aspect_ratio,
            "sharpness_variance": self.sharpness_variance,
            "brand_colour_score": self.brand_colour_score,
            "histogram_similarity": self.histogram_similarity,
            "colour_consistency": self.colour_consistency,
            "quality_score": self.quality_score,
            "event_rule_score": self.event_rule_score,
            "event_score": self.event_score,
            "human_brand_rating": self.human_brand_rating,
            "human_event_rating": self.human_event_rating,
            "human_score": self.human_score,
            "tvs_score": self.tvs_score,
            "tvs_is_provisional": self.tvs_is_provisional,
            "details": self.details or {},
            "created_at": iso(self.created_at),
        }


class ApprovalRecord(TimestampMixin, db.Model):
    __tablename__ = "approval_records"
    __table_args__ = (
        in_list_check("decision", ("approved", "rejected"), "ck_approval_decision"),
    )

    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey("generated_assets.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decision = db.Column(db.String(20), nullable=False)
    previous_status = db.Column(db.String(20), nullable=False)
    new_status = db.Column(db.String(20), nullable=False)
    reason = db.Column(db.String(500), nullable=True)

    asset = db.relationship("GeneratedAsset", back_populates="approvals")
    reviewer = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "asset_id": self.asset_id,
            "reviewer": self.reviewer.full_name if self.reviewer else "(deleted user)",
            "reviewer_id": self.reviewer_id,
            "decision": self.decision,
            "previous_status": self.previous_status,
            "new_status": self.new_status,
            "reason": self.reason,
            "created_at": iso(self.created_at),
        }


class AssetVersion(TimestampMixin, db.Model):
    """Append-only history of what happened to an asset."""
    __tablename__ = "asset_versions"
    __table_args__ = (db.UniqueConstraint("asset_id", "version_number", name="uq_asset_version"),)

    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey("generated_assets.id", ondelete="CASCADE"), nullable=False)
    version_number = db.Column(db.Integer, nullable=False)
    change_type = db.Column(db.String(30), nullable=False)  # created | evaluated | rated | approved | rejected | saved
    note = db.Column(db.String(500), nullable=True)
    snapshot = db.Column(db.JSON, nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    asset = db.relationship("GeneratedAsset", back_populates="versions")
    created_by = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "version_number": self.version_number,
            "change_type": self.change_type,
            "note": self.note,
            "snapshot": self.snapshot or {},
            "created_by": self.created_by.full_name if self.created_by else None,
            "created_at": iso(self.created_at),
        }


class ExperimentRun(TimestampMixin, db.Model):
    """One row per generated output that belongs to a research experiment."""
    __tablename__ = "experiment_runs"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    experiment_key = db.Column(db.String(80), nullable=False, index=True)  # e.g. EXP1-generic-vs-brand
    variant = db.Column(db.String(60), nullable=False)                    # e.g. generic | brand_aware
    brand_id = db.Column(db.Integer, db.ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    event_code = db.Column(db.String(40), nullable=False)
    prompt_version = db.Column(db.String(20), nullable=False)
    prompt = db.Column(db.Text, nullable=False)
    model_id = db.Column(db.String(200), nullable=True)
    seed = db.Column(db.BigInteger, nullable=False)
    settings = db.Column(db.JSON, nullable=False)
    asset_id = db.Column(db.Integer, db.ForeignKey("generated_assets.id", ondelete="SET NULL"), nullable=True)
    metrics = db.Column(db.JSON, nullable=True)
    is_placeholder = db.Column(db.Boolean, nullable=False, default=False)

    def to_dict(self):
        return {
            "id": self.id,
            "experiment_key": self.experiment_key,
            "variant": self.variant,
            "brand_id": self.brand_id,
            "event_code": self.event_code,
            "prompt_version": self.prompt_version,
            "prompt": self.prompt,
            "model_id": self.model_id,
            "seed": self.seed,
            "settings": self.settings,
            "asset_id": self.asset_id,
            "metrics": self.metrics,
            "is_placeholder": self.is_placeholder,
            "created_at": iso(self.created_at),
        }
