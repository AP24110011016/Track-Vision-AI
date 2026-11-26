"""Settings, integration configuration and the activity/audit log."""
from backend.extensions import db
from backend.models.base import TimestampMixin, iso


class AppSetting(TimestampMixin, db.Model):
    """Per-company key/value settings (non-secret)."""
    __tablename__ = "app_settings"
    __table_args__ = (db.UniqueConstraint("company_id", "key", name="uq_setting_company_key"),)

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    key = db.Column(db.String(80), nullable=False)
    value = db.Column(db.JSON, nullable=True)


class IntegrationConfig(TimestampMixin, db.Model):
    """
    Configuration of an external integration. `is_simulated` marks
    integrations that are only test harnesses (e.g. the simulated webhook).
    Secrets are never stored here; they belong in environment variables.
    """
    __tablename__ = "integration_configs"
    __table_args__ = (db.UniqueConstraint("company_id", "provider", name="uq_integration_company_provider"),)

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    provider = db.Column(db.String(60), nullable=False)       # e.g. "simulated_webhook"
    display_name = db.Column(db.String(120), nullable=False)
    is_enabled = db.Column(db.Boolean, nullable=False, default=False)
    is_simulated = db.Column(db.Boolean, nullable=False, default=True)
    config = db.Column(db.JSON, nullable=True)
    last_tested_at = db.Column(db.DateTime, nullable=True)
    last_test_result = db.Column(db.String(255), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "provider": self.provider,
            "display_name": self.display_name,
            "is_enabled": self.is_enabled,
            "is_simulated": self.is_simulated,
            "config": self.config or {},
            "last_tested_at": iso(self.last_tested_at),
            "last_test_result": self.last_test_result,
        }


class ActivityLog(db.Model):
    """Append-only audit trail of important actions inside a workspace."""
    __tablename__ = "activity_logs"
    __table_args__ = (db.Index("ix_activity_company_created", "company_id", "created_at"),)

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = db.Column(db.String(60), nullable=False)       # e.g. "brand.created"
    entity_type = db.Column(db.String(40), nullable=True)
    entity_id = db.Column(db.Integer, nullable=True)
    message = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False)

    user = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "action": self.action,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "message": self.message,
            "user": self.user.full_name if self.user else None,
            "created_at": iso(self.created_at),
        }
