import os
import urllib.parse
from dotenv import load_dotenv

# Disable SQLAlchemy Cython C-extension to avoid Windows DLL control blocking
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

# Load environment variables from possible locations
env_paths = [
    os.path.join(os.path.dirname(__file__), ".env"),
    os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"),
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env"),
]
for ep in env_paths:
    if os.path.exists(ep):
        load_dotenv(ep, override=True)

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base

# Read DB connection details from environment variables
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "aashray_db")

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    encoded_user = urllib.parse.quote_plus(DB_USER)
    encoded_pwd = urllib.parse.quote_plus(DB_PASSWORD)
    DATABASE_URL = f"mysql+pymysql://{encoded_user}:{encoded_pwd}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"

# Create SQLAlchemy engine with connection pool
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, expire_on_commit=False, bind=engine)
Base = declarative_base()

def get_db():
    """
    FastAPI dependency that yields a database session and safely closes it.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """
    Creates all database tables defined in SQLAlchemy models if they do not exist.
    Also ensures necessary schema migrations (like password_hash column in users,
    and user_id/status/floorplan_id/redesigned_config in shelters) are applied.
    """
    from . import db_models  # noqa: F401
    Base.metadata.create_all(bind=engine)

    # Ensure schema migrations are applied
    try:
        with engine.connect() as conn:
            # 1. users.password_hash
            result = conn.execute(text("SHOW COLUMNS FROM users LIKE 'password_hash'")).fetchone()
            if not result:
                conn.execute(text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255) NULL"))
                conn.commit()

            # 2. shelters.user_id
            res_uid = conn.execute(text("SHOW COLUMNS FROM shelters LIKE 'user_id'")).fetchone()
            if not res_uid:
                conn.execute(text("ALTER TABLE shelters ADD COLUMN user_id VARCHAR(100) NULL"))
                try:
                    conn.execute(text("CREATE INDEX idx_shelters_user_id ON shelters (user_id)"))
                except Exception:
                    pass
                conn.commit()

            # 3. shelters.status
            res_status = conn.execute(text("SHOW COLUMNS FROM shelters LIKE 'status'")).fetchone()
            if not res_status:
                conn.execute(text("ALTER TABLE shelters ADD COLUMN status VARCHAR(50) NOT NULL DEFAULT 'in_progress'"))
                conn.commit()

            # 4. shelters.redesigned_config
            res_redesign = conn.execute(text("SHOW COLUMNS FROM shelters LIKE 'redesigned_config'")).fetchone()
            if not res_redesign:
                conn.execute(text("ALTER TABLE shelters ADD COLUMN redesigned_config JSON NULL"))
                conn.commit()

            # 5. shelters.last_active_step
            res_step = conn.execute(text("SHOW COLUMNS FROM shelters LIKE 'last_active_step'")).fetchone()
            if not res_step:
                conn.execute(text("ALTER TABLE shelters ADD COLUMN last_active_step VARCHAR(50) DEFAULT 'design'"))
                conn.commit()

            # 7. materials verified database columns
            material_migrations = [
                ("material_family", "VARCHAR(80) NULL"),
                ("grade_variant", "VARCHAR(150) NULL"),
                ("moisture_level", "VARCHAR(100) NULL"),
                ("manufacturing_process", "VARCHAR(150) NULL"),
                ("thermal_resistance_m2k_w", "FLOAT NULL"),
                ("thermal_absorptance", "FLOAT NULL"),
                ("moisture_properties", "JSON NULL"),
                ("structural_strength", "JSON NULL"),
                ("durability_properties", "JSON NULL"),
                ("property_records", "JSON NULL"),
                ("verification_status", "VARCHAR(50) DEFAULT 'verified'"),
                ("datasheet_filename", "VARCHAR(255) NULL"),
                ("datasheet_path", "VARCHAR(500) NULL"),
                ("uploaded_by_user_id", "VARCHAR(100) NULL"),
            ]
            for col_name, col_def in material_migrations:
                exists = conn.execute(text(f"SHOW COLUMNS FROM materials LIKE '{col_name}'")).fetchone()
                if not exists:
                    conn.execute(text(f"ALTER TABLE materials ADD COLUMN {col_name} {col_def}"))
                    conn.commit()

            # 8. climates real weather metadata & parameters columns
            climate_migrations = [
                ("longitude", "FLOAT NULL"),
                ("hourly_relative_humidity", "JSON NULL"),
                ("hourly_dni", "JSON NULL"),
                ("hourly_dhi", "JSON NULL"),
                ("hourly_wind_direction", "JSON NULL"),
                ("data_type", "VARCHAR(50) DEFAULT 'typical_meteorological'"),
                ("source_name", "VARCHAR(150) NULL"),
                ("source_reference", "VARCHAR(255) NULL"),
                ("observation_period", "VARCHAR(150) NULL"),
                ("verification_status", "VARCHAR(50) DEFAULT 'verified'"),
            ]
            for col_name, col_def in climate_migrations:
                exists = conn.execute(text(f"SHOW COLUMNS FROM climates LIKE '{col_name}'")).fetchone()
                if not exists:
                    conn.execute(text(f"ALTER TABLE climates ADD COLUMN {col_name} {col_def}"))
                    conn.commit()

            # 6. floorplans.shelter_id (1:N: shelter has multiple floorplans)
            res_fp_shelter = conn.execute(text("SHOW COLUMNS FROM floorplans LIKE 'shelter_id'")).fetchone()
            if not res_fp_shelter:
                conn.execute(text("ALTER TABLE floorplans ADD COLUMN shelter_id VARCHAR(100) NULL"))
                conn.commit()

            try:
                fk_fp_shelter = conn.execute(text(
                    "SELECT CONSTRAINT_NAME FROM information_schema.TABLE_CONSTRAINTS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'floorplans' "
                    "AND CONSTRAINT_NAME = 'fk_floorplans_shelter_id' AND CONSTRAINT_TYPE = 'FOREIGN KEY'"
                )).fetchone()
                if not fk_fp_shelter:
                    conn.execute(text(
                        "ALTER TABLE floorplans ADD CONSTRAINT fk_floorplans_shelter_id "
                        "FOREIGN KEY (shelter_id) REFERENCES shelters(id) ON DELETE CASCADE"
                    ))
                    conn.commit()
            except Exception:
                pass

            try:
                idx_fp_shelter = conn.execute(text(
                    "SELECT INDEX_NAME FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'floorplans' AND INDEX_NAME = 'idx_floorplans_shelter_id'"
                )).fetchone()
                if not idx_fp_shelter:
                    conn.execute(text("CREATE INDEX idx_floorplans_shelter_id ON floorplans (shelter_id)"))
                    conn.commit()
            except Exception:
                pass

            # 7. Drop redundant shelters.floorplan_id FK and column
            try:
                fk_fp = conn.execute(text(
                    "SELECT CONSTRAINT_NAME FROM information_schema.TABLE_CONSTRAINTS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'shelters' "
                    "AND CONSTRAINT_NAME = 'fk_shelters_floorplan_id' AND CONSTRAINT_TYPE = 'FOREIGN KEY'"
                )).fetchone()
                if fk_fp:
                    conn.execute(text("ALTER TABLE shelters DROP FOREIGN KEY fk_shelters_floorplan_id"))
                    conn.commit()
            except Exception:
                pass

            try:
                res_fp_col = conn.execute(text("SHOW COLUMNS FROM shelters LIKE 'floorplan_id'")).fetchone()
                if res_fp_col:
                    conn.execute(text("ALTER TABLE shelters DROP COLUMN floorplan_id"))
                    conn.commit()
            except Exception:
                pass

            # 8. FK constraint for shelters.user_id
            try:
                fk_user = conn.execute(text(
                    "SELECT CONSTRAINT_NAME FROM information_schema.TABLE_CONSTRAINTS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'shelters' "
                    "AND CONSTRAINT_NAME = 'fk_shelters_user_id' AND CONSTRAINT_TYPE = 'FOREIGN KEY'"
                )).fetchone()
                if not fk_user:
                    conn.execute(text(
                        "ALTER TABLE shelters ADD CONSTRAINT fk_shelters_user_id "
                        "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL"
                    ))
                    conn.commit()
            except Exception:
                pass

            # 9. Versioned architectural geometry columns on shelters
            shelter_geom_migrations = [
                ("geometry_config", "JSON NULL"),
                ("optimized_geometry_config", "JSON NULL"),
                ("parent_shelter_id", "VARCHAR(100) NULL"),
            ]
            for col_name, col_def in shelter_geom_migrations:
                exists = conn.execute(text(f"SHOW COLUMNS FROM shelters LIKE '{col_name}'")).fetchone()
                if not exists:
                    conn.execute(text(f"ALTER TABLE shelters ADD COLUMN {col_name} {col_def}"))
                    conn.commit()

            # 10. Enhanced metadata columns on thermal_simulations
            ts_migrations = [
                ("design_version", "VARCHAR(30) NOT NULL DEFAULT 'current'"),
                ("parent_simulation_id", "VARCHAR(100) NULL"),
                ("climate_dataset_id", "VARCHAR(80) NULL"),
                ("climate_dataset_hash", "VARCHAR(64) NULL"),
                ("geometry_fingerprint", "VARCHAR(64) NULL"),
                ("elmer_version", "VARCHAR(120) NULL"),
                ("mesh_info", "JSON NULL"),
                ("case_dir", "VARCHAR(500) NULL"),
                ("error_message", "TEXT NULL"),
                ("metadata_json", "JSON NULL"),
                ("started_at", "DATETIME NULL"),
            ]
            for col_name, col_def in ts_migrations:
                exists = conn.execute(text(f"SHOW COLUMNS FROM thermal_simulations LIKE '{col_name}'")).fetchone()
                if not exists:
                    conn.execute(text(f"ALTER TABLE thermal_simulations ADD COLUMN {col_name} {col_def}"))
                    conn.commit()

            # 11. Enhanced metadata & versioned payload columns on optimization_runs
            opt_run_migrations = [
                ("shelter_id", "VARCHAR(100) NULL"),
                ("user_id", "VARCHAR(100) NULL"),
                ("status", "VARCHAR(50) NOT NULL DEFAULT 'pending'"),
                ("engine", "VARCHAR(50) NOT NULL DEFAULT 'elmer_fem'"),
                ("progress_stage", "VARCHAR(200) NULL"),
                ("error_message", "TEXT NULL"),
                ("initial_simulation_id", "VARCHAR(100) NULL"),
                ("optimized_simulation_id", "VARCHAR(100) NULL"),
                ("climate_dataset_id", "VARCHAR(80) NULL"),
                ("climate_dataset_hash", "VARCHAR(64) NULL"),
                ("climate_regime", "VARCHAR(50) NULL"),
                ("objective_name", "VARCHAR(150) NULL"),
                ("current_score", "FLOAT NULL"),
                ("optimized_score", "FLOAT NULL"),
                ("recommendation_status", "VARCHAR(40) NOT NULL DEFAULT 'pending'"),
                ("changes_json", "JSON NULL"),
                ("reasoning_json", "JSON NULL"),
                ("current_design_json", "JSON NULL"),
                ("optimized_design_json", "JSON NULL"),
                ("current_geometry_json", "JSON NULL"),
                ("optimized_geometry_json", "JSON NULL"),
                ("thickness_overrides_json", "JSON NULL"),
                ("created_at", "DATETIME DEFAULT CURRENT_TIMESTAMP"),
                ("completed_at", "DATETIME NULL"),
            ]
            for col_name, col_def in opt_run_migrations:
                try:
                    col_row = conn.execute(text(f"SHOW COLUMNS FROM optimization_runs LIKE '{col_name}'")).fetchone()
                    if not col_row:
                        conn.execute(text(f"ALTER TABLE optimization_runs ADD COLUMN {col_name} {col_def}"))
                        conn.commit()
                    elif col_name in ("status", "engine") and (col_row[4] is None):
                        conn.execute(text(f"ALTER TABLE optimization_runs MODIFY COLUMN {col_name} {col_def}"))
                        conn.commit()
                except Exception:
                    pass

    except Exception as e:
        # Table might not exist yet or alter failed; non-fatal
        pass
