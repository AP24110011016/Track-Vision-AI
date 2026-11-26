"""Import every model so Flask-Migrate (Alembic) can detect them."""
from backend.models.brand import Brand, BrandGuideline, BrandPalette, BrandReferenceImage, TrackingPageConfig
from backend.models.generation import (
    ApprovalRecord,
    AssetEvaluation,
    AssetVersion,
    ExperimentRun,
    GeneratedAsset,
    GenerationJob,
)
from backend.models.shipment import Shipment, ShipmentEvent
from backend.models.system import ActivityLog, AppSetting, IntegrationConfig
from backend.models.user import Company, CompanyMembership, TokenBlocklist, User

__all__ = [
    "ActivityLog", "AppSetting", "ApprovalRecord", "AssetEvaluation", "AssetVersion", "Brand",
    "BrandGuideline", "BrandPalette", "BrandReferenceImage", "Company", "CompanyMembership",
    "ExperimentRun", "GeneratedAsset", "GenerationJob", "IntegrationConfig", "Shipment",
    "ShipmentEvent", "TokenBlocklist", "TrackingPageConfig", "User",
]
