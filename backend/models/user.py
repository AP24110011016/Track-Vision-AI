"""Users, companies (workspaces), memberships and revoked tokens."""
from werkzeug.security import check_password_hash, generate_password_hash

from backend.extensions import db
from backend.models.base import ROLES, TimestampMixin, in_list_check, iso, utc_now


class Company(TimestampMixin, db.Model):
    __tablename__ = "companies"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(140), nullable=False, unique=True)
    contact_email = db.Column(db.String(255), nullable=True)
    # True for the fictional demo companies created by the seed script
    is_sample = db.Column(db.Boolean, nullable=False, default=False)

    memberships = db.relationship("CompanyMembership", back_populates="company", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "contact_email": self.contact_email,
            "is_sample": self.is_sample,
            "created_at": iso(self.created_at),
        }


class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    last_login_at = db.Column(db.DateTime, nullable=True)

    membership = db.relationship("CompanyMembership", back_populates="user", uselist=False,
                                 cascade="all, delete-orphan")

    def set_password(self, raw_password):
        # Werkzeug uses scrypt by default: salted and deliberately slow.
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password):
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self):
        data = {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "is_active": self.is_active,
            "created_at": iso(self.created_at),
        }
        if self.membership:
            data["role"] = self.membership.role
            data["company"] = self.membership.company.to_dict()
        return data


class CompanyMembership(TimestampMixin, db.Model):
    """Links a user to exactly one company workspace with a role."""
    __tablename__ = "company_memberships"
    __table_args__ = (
        in_list_check("role", ROLES, "ck_membership_role"),
    )

    id = db.Column(db.Integer, primary_key=True)
    # unique=True: in this project each user belongs to one workspace.
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False, default="editor")

    user = db.relationship("User", back_populates="membership")
    company = db.relationship("Company", back_populates="memberships")


class TokenBlocklist(db.Model):
    """JWT IDs that were logged out before they expired."""
    __tablename__ = "token_blocklist"

    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(64), nullable=False, unique=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked_at = db.Column(db.DateTime, nullable=False, default=utc_now)
