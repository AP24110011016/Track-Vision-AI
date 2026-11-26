-- TrackVision AI - MySQL 8 schema (reference copy).
-- Generated from the Alembic migrations with:  flask --app run db upgrade --sql
-- This is exactly the SQL the migrations run on MySQL 8. The migrations stay the source of truth:
-- set up a real database with `flask --app run db upgrade`, not by running this file by hand.
-- Create the database first with CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci (docs/installation.md).

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 152f333bfd33

CREATE TABLE companies (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    name VARCHAR(120) NOT NULL, 
    slug VARCHAR(140) NOT NULL, 
    contact_email VARCHAR(255), 
    is_sample BOOL NOT NULL, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (slug)
);

CREATE TABLE users (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    email VARCHAR(255) NOT NULL, 
    full_name VARCHAR(120) NOT NULL, 
    password_hash VARCHAR(255) NOT NULL, 
    is_active BOOL NOT NULL, 
    last_login_at DATETIME, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE activity_logs (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    company_id INTEGER NOT NULL, 
    user_id INTEGER, 
    action VARCHAR(60) NOT NULL, 
    entity_type VARCHAR(40), 
    entity_id INTEGER, 
    message VARCHAR(255) NOT NULL, 
    created_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(company_id) REFERENCES companies (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_activity_company_created ON activity_logs (company_id, created_at);

CREATE TABLE app_settings (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    company_id INTEGER NOT NULL, 
    `key` VARCHAR(80) NOT NULL, 
    value JSON, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(company_id) REFERENCES companies (id) ON DELETE CASCADE, 
    CONSTRAINT uq_setting_company_key UNIQUE (company_id, `key`)
);

CREATE TABLE brands (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    company_id INTEGER NOT NULL, 
    name VARCHAR(120) NOT NULL, 
    description TEXT, 
    tone VARCHAR(255), 
    illustration_style VARCHAR(255), 
    composition_notes VARCHAR(500), 
    logo_path VARCHAR(255), 
    logo_mime VARCHAR(50), 
    is_sample BOOL NOT NULL, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(company_id) REFERENCES companies (id) ON DELETE CASCADE, 
    CONSTRAINT uq_brand_company_name UNIQUE (company_id, name)
);

CREATE INDEX ix_brands_company_id ON brands (company_id);

CREATE TABLE company_memberships (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    user_id INTEGER NOT NULL, 
    company_id INTEGER NOT NULL, 
    `role` VARCHAR(20) NOT NULL, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_membership_role CHECK (role IN ('admin', 'editor', 'reviewer')), 
    FOREIGN KEY(company_id) REFERENCES companies (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (user_id)
);

CREATE INDEX ix_company_memberships_company_id ON company_memberships (company_id);

CREATE TABLE integration_configs (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    company_id INTEGER NOT NULL, 
    provider VARCHAR(60) NOT NULL, 
    display_name VARCHAR(120) NOT NULL, 
    is_enabled BOOL NOT NULL, 
    is_simulated BOOL NOT NULL, 
    config JSON, 
    last_tested_at DATETIME, 
    last_test_result VARCHAR(255), 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(company_id) REFERENCES companies (id) ON DELETE CASCADE, 
    CONSTRAINT uq_integration_company_provider UNIQUE (company_id, provider)
);

CREATE TABLE token_blocklist (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    jti VARCHAR(64) NOT NULL, 
    user_id INTEGER NOT NULL, 
    expires_at DATETIME NOT NULL, 
    revoked_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (jti)
);

CREATE TABLE brand_guidelines (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    brand_id INTEGER NOT NULL, 
    file_path VARCHAR(255) NOT NULL, 
    display_name VARCHAR(120) NOT NULL, 
    mime_type VARCHAR(50) NOT NULL, 
    file_size INTEGER NOT NULL, 
    notes TEXT, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(brand_id) REFERENCES brands (id) ON DELETE CASCADE
);

CREATE INDEX ix_brand_guidelines_brand_id ON brand_guidelines (brand_id);

CREATE TABLE brand_palettes (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    brand_id INTEGER NOT NULL, 
    primary_hex VARCHAR(7), 
    secondary_hex VARCHAR(7), 
    accent_hex VARCHAR(7), 
    extracted_colours JSON, 
    hue_histogram JSON, 
    source VARCHAR(20) NOT NULL, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(brand_id) REFERENCES brands (id) ON DELETE CASCADE, 
    UNIQUE (brand_id)
);

CREATE TABLE brand_reference_images (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    brand_id INTEGER NOT NULL, 
    file_path VARCHAR(255) NOT NULL, 
    display_name VARCHAR(120) NOT NULL, 
    mime_type VARCHAR(50) NOT NULL, 
    width INTEGER NOT NULL, 
    height INTEGER NOT NULL, 
    file_size INTEGER NOT NULL, 
    source VARCHAR(255), 
    licence VARCHAR(120), 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(brand_id) REFERENCES brands (id) ON DELETE CASCADE
);

CREATE INDEX ix_brand_reference_images_brand_id ON brand_reference_images (brand_id);

CREATE TABLE generation_jobs (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    company_id INTEGER NOT NULL, 
    brand_id INTEGER NOT NULL, 
    created_by_id INTEGER, 
    retry_of_id INTEGER, 
    event_code VARCHAR(40) NOT NULL, 
    prompt TEXT NOT NULL, 
    negative_prompt TEXT, 
    prompt_version VARCHAR(20) NOT NULL, 
    art_direction VARCHAR(500), 
    mode VARCHAR(20) NOT NULL, 
    model_id VARCHAR(200), 
    model_version VARCHAR(100), 
    seed BIGINT NOT NULL, 
    guidance_scale FLOAT NOT NULL, 
    inference_steps INTEGER NOT NULL, 
    width INTEGER NOT NULL, 
    height INTEGER NOT NULL, 
    num_candidates INTEGER NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    error_message VARCHAR(500), 
    generation_time_ms INTEGER, 
    started_at DATETIME, 
    finished_at DATETIME, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_job_event_code CHECK (event_code IN ('order_confirmed', 'package_processing', 'picked_up', 'in_transit', 'arrived_at_facility', 'customs_clearance', 'out_for_delivery', 'delivery_delayed', 'delivery_exception', 'delivered')), 
    CONSTRAINT ck_job_mode CHECK (mode IN ('placeholder', 'remote', 'manual_import')), 
    CONSTRAINT ck_job_status CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled')), 
    FOREIGN KEY(brand_id) REFERENCES brands (id) ON DELETE CASCADE, 
    FOREIGN KEY(company_id) REFERENCES companies (id) ON DELETE CASCADE, 
    FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(retry_of_id) REFERENCES generation_jobs (id) ON DELETE SET NULL
);

CREATE INDEX ix_generation_jobs_brand_id ON generation_jobs (brand_id);

CREATE INDEX ix_generation_jobs_status ON generation_jobs (status);

CREATE INDEX ix_job_company_created ON generation_jobs (company_id, created_at);

CREATE TABLE shipments (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    company_id INTEGER NOT NULL, 
    brand_id INTEGER, 
    tracking_id VARCHAR(32) NOT NULL, 
    status VARCHAR(40) NOT NULL, 
    origin VARCHAR(120) NOT NULL, 
    destination VARCHAR(120) NOT NULL, 
    current_location VARCHAR(120), 
    estimated_delivery DATE, 
    recipient_name VARCHAR(120), 
    recipient_email VARCHAR(255), 
    is_sample BOOL NOT NULL, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_shipment_status CHECK (status IN ('order_confirmed', 'package_processing', 'picked_up', 'in_transit', 'arrived_at_facility', 'customs_clearance', 'out_for_delivery', 'delivery_delayed', 'delivery_exception', 'delivered')), 
    FOREIGN KEY(brand_id) REFERENCES brands (id) ON DELETE SET NULL, 
    FOREIGN KEY(company_id) REFERENCES companies (id) ON DELETE CASCADE, 
    UNIQUE (tracking_id)
);

CREATE INDEX ix_shipments_brand_id ON shipments (brand_id);

CREATE INDEX ix_shipments_company_id ON shipments (company_id);

CREATE TABLE generated_assets (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    company_id INTEGER NOT NULL, 
    brand_id INTEGER NOT NULL, 
    job_id INTEGER NOT NULL, 
    event_code VARCHAR(40) NOT NULL, 
    file_path VARCHAR(255) NOT NULL, 
    mime_type VARCHAR(50) NOT NULL, 
    width INTEGER NOT NULL, 
    height INTEGER NOT NULL, 
    file_size INTEGER NOT NULL, 
    seed BIGINT, 
    candidate_index INTEGER NOT NULL, 
    is_placeholder BOOL NOT NULL, 
    is_saved BOOL NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    current_version INTEGER NOT NULL, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_asset_event_code CHECK (event_code IN ('order_confirmed', 'package_processing', 'picked_up', 'in_transit', 'arrived_at_facility', 'customs_clearance', 'out_for_delivery', 'delivery_delayed', 'delivery_exception', 'delivered')), 
    CONSTRAINT ck_asset_status CHECK (status IN ('pending_review', 'approved', 'rejected')), 
    FOREIGN KEY(brand_id) REFERENCES brands (id) ON DELETE CASCADE, 
    FOREIGN KEY(company_id) REFERENCES companies (id) ON DELETE CASCADE, 
    FOREIGN KEY(job_id) REFERENCES generation_jobs (id) ON DELETE CASCADE
);

CREATE INDEX ix_asset_brand_event ON generated_assets (brand_id, event_code);

CREATE INDEX ix_asset_company_status ON generated_assets (company_id, status);

CREATE INDEX ix_generated_assets_job_id ON generated_assets (job_id);

CREATE TABLE shipment_events (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    shipment_id INTEGER NOT NULL, 
    event_code VARCHAR(40) NOT NULL, 
    location VARCHAR(120), 
    note VARCHAR(255), 
    occurred_at DATETIME NOT NULL, 
    source VARCHAR(30) NOT NULL, 
    created_by_id INTEGER, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_shipment_event_code CHECK (event_code IN ('order_confirmed', 'package_processing', 'picked_up', 'in_transit', 'arrived_at_facility', 'customs_clearance', 'out_for_delivery', 'delivery_delayed', 'delivery_exception', 'delivered')), 
    CONSTRAINT ck_shipment_event_source CHECK (source IN ('manual', 'simulated_webhook', 'seed')), 
    FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(shipment_id) REFERENCES shipments (id) ON DELETE CASCADE
);

CREATE INDEX ix_shipment_events_shipment_id ON shipment_events (shipment_id);

CREATE TABLE approval_records (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    asset_id INTEGER NOT NULL, 
    reviewer_id INTEGER, 
    decision VARCHAR(20) NOT NULL, 
    previous_status VARCHAR(20) NOT NULL, 
    new_status VARCHAR(20) NOT NULL, 
    reason VARCHAR(500), 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_approval_decision CHECK (decision IN ('approved', 'rejected')), 
    FOREIGN KEY(asset_id) REFERENCES generated_assets (id) ON DELETE CASCADE, 
    FOREIGN KEY(reviewer_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_approval_records_asset_id ON approval_records (asset_id);

CREATE TABLE asset_evaluations (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    asset_id INTEGER NOT NULL, 
    file_valid BOOL NOT NULL, 
    width INTEGER, 
    height INTEGER, 
    aspect_ratio FLOAT, 
    sharpness_variance FLOAT, 
    brand_colour_score FLOAT, 
    histogram_similarity FLOAT, 
    colour_consistency FLOAT, 
    quality_score FLOAT, 
    event_rule_score FLOAT, 
    event_score FLOAT, 
    human_brand_rating INTEGER, 
    human_event_rating INTEGER, 
    human_score FLOAT, 
    rated_by_id INTEGER, 
    tvs_score FLOAT, 
    tvs_is_provisional BOOL NOT NULL, 
    details JSON, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(asset_id) REFERENCES generated_assets (id) ON DELETE CASCADE, 
    FOREIGN KEY(rated_by_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_asset_evaluations_asset_id ON asset_evaluations (asset_id);

CREATE TABLE asset_versions (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    asset_id INTEGER NOT NULL, 
    version_number INTEGER NOT NULL, 
    change_type VARCHAR(30) NOT NULL, 
    note VARCHAR(500), 
    snapshot JSON, 
    created_by_id INTEGER, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(asset_id) REFERENCES generated_assets (id) ON DELETE CASCADE, 
    FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE SET NULL, 
    CONSTRAINT uq_asset_version UNIQUE (asset_id, version_number)
);

CREATE TABLE experiment_runs (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    company_id INTEGER NOT NULL, 
    experiment_key VARCHAR(80) NOT NULL, 
    variant VARCHAR(60) NOT NULL, 
    brand_id INTEGER NOT NULL, 
    event_code VARCHAR(40) NOT NULL, 
    prompt_version VARCHAR(20) NOT NULL, 
    prompt TEXT NOT NULL, 
    model_id VARCHAR(200), 
    seed BIGINT NOT NULL, 
    settings JSON NOT NULL, 
    asset_id INTEGER, 
    metrics JSON, 
    is_placeholder BOOL NOT NULL, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(asset_id) REFERENCES generated_assets (id) ON DELETE SET NULL, 
    FOREIGN KEY(brand_id) REFERENCES brands (id) ON DELETE CASCADE, 
    FOREIGN KEY(company_id) REFERENCES companies (id) ON DELETE CASCADE
);

CREATE INDEX ix_experiment_runs_company_id ON experiment_runs (company_id);

CREATE INDEX ix_experiment_runs_experiment_key ON experiment_runs (experiment_key);

INSERT INTO alembic_version (version_num) VALUES ('152f333bfd33');

-- Running upgrade 152f333bfd33 -> 72062b4a8309

CREATE TABLE tracking_pages (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    company_id INTEGER NOT NULL, 
    brand_id INTEGER NOT NULL, 
    headline VARCHAR(80) NOT NULL, 
    support_message VARCHAR(200), 
    layout VARCHAR(30) NOT NULL, 
    show_timeline BOOL NOT NULL, 
    show_history BOOL NOT NULL, 
    use_brand_colours BOOL NOT NULL, 
    updated_by_id INTEGER, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_tracking_page_layout CHECK (layout IN ('illustration_left', 'illustration_top')), 
    FOREIGN KEY(brand_id) REFERENCES brands (id) ON DELETE CASCADE, 
    FOREIGN KEY(company_id) REFERENCES companies (id) ON DELETE CASCADE, 
    FOREIGN KEY(updated_by_id) REFERENCES users (id) ON DELETE SET NULL, 
    UNIQUE (brand_id)
);

CREATE INDEX ix_tracking_pages_company_id ON tracking_pages (company_id);

UPDATE alembic_version SET version_num='72062b4a8309' WHERE alembic_version.version_num = '152f333bfd33';

