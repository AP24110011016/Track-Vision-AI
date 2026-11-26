"""All API blueprints, registered by app.create_app()."""
from backend.routes.assets import assets_bp
from backend.routes.auth import auth_bp
from backend.routes.brands import brands_bp
from backend.routes.dashboard import dashboard_bp
from backend.routes.generation import generation_bp
from backend.routes.prompts import prompts_bp
from backend.routes.settings import settings_bp
from backend.routes.shipments import shipments_bp
from backend.routes.tracking import tracking_bp
from backend.routes.tracking_pages import tracking_pages_bp

ALL_BLUEPRINTS = [auth_bp, dashboard_bp, brands_bp, shipments_bp, prompts_bp, generation_bp, assets_bp,
                  tracking_bp, tracking_pages_bp, settings_bp]
