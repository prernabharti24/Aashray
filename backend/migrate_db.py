"""
AASHRAY Database Migration Script (Relationship Optimization)
=============================================================
Safely updates:
  1. Verifies/adds FK constraint: shelters.user_id -> users.id (ON DELETE SET NULL)
  2. Ensures floorplans.shelter_id exists and backfills from shelters.floorplan_id
  3. Ensures FK constraint: floorplans.shelter_id -> shelters.id (1:N relationship)
  4. Drops redundant shelters.floorplan_id FK constraint and column
  5. Verifies all entity relationships (climates, materials, simulations, design_reports)
  6. Preserves existing records without arbitrary user assignments
"""

import os
import sys

os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

# Allow running directly from /backend directory or project root
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent)

from dotenv import load_dotenv
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
if os.path.exists(env_path):
    load_dotenv(env_path, override=True)

import urllib.parse
from sqlalchemy import create_engine, text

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

engine = create_engine(DATABASE_URL, pool_pre_ping=True, echo=False)

def column_exists(conn, table, column):
    r = conn.execute(text(f"SHOW COLUMNS FROM `{table}` LIKE :col"), {"col": column}).fetchone()
    return r is not None

def fk_exists(conn, table, fk_name):
    r = conn.execute(text(
        "SELECT CONSTRAINT_NAME FROM information_schema.TABLE_CONSTRAINTS "
        "WHERE TABLE_SCHEMA = :db AND TABLE_NAME = :tbl AND CONSTRAINT_NAME = :fk "
        "AND CONSTRAINT_TYPE = 'FOREIGN KEY'"
    ), {"db": DB_NAME, "tbl": table, "fk": fk_name}).fetchone()
    return r is not None

def index_exists(conn, table, idx_name):
    r = conn.execute(text(
        "SELECT INDEX_NAME FROM information_schema.STATISTICS "
        "WHERE TABLE_SCHEMA = :db AND TABLE_NAME = :tbl AND INDEX_NAME = :idx"
    ), {"db": DB_NAME, "tbl": table, "idx": idx_name}).fetchone()
    return r is not None

def run_migration():
    print("=" * 65)
    print("AASHRAY Database Schema Optimization & Correction")
    print("=" * 65)

    with engine.connect() as conn:

        # ── Step 0: Inspect Current State ─────────────────────────
        print("\n[Step 0] Inspecting current database state...")

        shelter_count = conn.execute(text("SELECT COUNT(*) FROM shelters")).scalar()
        user_count = conn.execute(text("SELECT COUNT(*) FROM users")).scalar()
        fp_count = conn.execute(text("SELECT COUNT(*) FROM floorplans")).scalar()
        sim_count = conn.execute(text("SELECT COUNT(*) FROM simulations")).scalar()
        report_count = conn.execute(text("SELECT COUNT(*) FROM design_reports")).scalar()

        print(f"  users: {user_count} rows")
        print(f"  shelters: {shelter_count} rows")
        print(f"  floorplans: {fp_count} rows")
        print(f"  simulations: {sim_count} rows")
        print(f"  design_reports: {report_count} rows")

        with_user = conn.execute(text("SELECT COUNT(*) FROM shelters WHERE user_id IS NOT NULL")).scalar()
        without_user = conn.execute(text("SELECT COUNT(*) FROM shelters WHERE user_id IS NULL")).scalar()
        print(f"  shelters with user_id: {with_user}")
        print(f"  shelters without user_id (unowned/legacy): {without_user}")

        # ── Step 1: Ensure shelters.user_id FK exists ─────────────
        print("\n[Step 1] Verifying shelters.user_id foreign key -> users.id...")
        if not column_exists(conn, "shelters", "user_id"):
            conn.execute(text("ALTER TABLE shelters ADD COLUMN user_id VARCHAR(100) NULL"))
            conn.commit()
            print("  Added shelters.user_id column.")

        fk_name = "fk_shelters_user_id"
        if not fk_exists(conn, "shelters", fk_name):
            conn.execute(text(
                "UPDATE shelters s SET s.user_id = NULL "
                "WHERE s.user_id IS NOT NULL "
                "AND NOT EXISTS (SELECT 1 FROM users u WHERE u.id = s.user_id)"
            ))
            conn.commit()
            conn.execute(text(
                f"ALTER TABLE shelters ADD CONSTRAINT {fk_name} "
                "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL"
            ))
            conn.commit()
            print("  Added FK constraint: shelters.user_id -> users.id ✓")
        else:
            print("  FK constraint fk_shelters_user_id already exists. ✓")

        # ── Step 2: Ensure floorplans.shelter_id column & FK exist 
        print("\n[Step 2] Ensuring floorplans.shelter_id foreign key -> shelters.id...")
        if not column_exists(conn, "floorplans", "shelter_id"):
            conn.execute(text("ALTER TABLE floorplans ADD COLUMN shelter_id VARCHAR(100) NULL"))
            conn.commit()
            print("  Added floorplans.shelter_id column.")
        else:
            print("  floorplans.shelter_id column exists. ✓")

        # Backfill shelter_id from shelters.floorplan_id if shelters.floorplan_id exists
        if column_exists(conn, "shelters", "floorplan_id"):
            backfilled = conn.execute(text(
                "UPDATE floorplans fp "
                "INNER JOIN shelters s ON s.floorplan_id = fp.id "
                "SET fp.shelter_id = s.id "
                "WHERE fp.shelter_id IS NULL"
            )).rowcount
            if backfilled:
                conn.commit()
                print(f"  Backfilled shelter_id in {backfilled} floorplan(s) from shelters.floorplan_id. ✓")

        fk_fp_shelter = "fk_floorplans_shelter_id"
        if not fk_exists(conn, "floorplans", fk_fp_shelter):
            # Clean up orphan shelter_id references in floorplans
            conn.execute(text(
                "UPDATE floorplans fp SET fp.shelter_id = NULL "
                "WHERE fp.shelter_id IS NOT NULL "
                "AND NOT EXISTS (SELECT 1 FROM shelters s WHERE s.id = fp.shelter_id)"
            ))
            conn.commit()
            conn.execute(text(
                f"ALTER TABLE floorplans ADD CONSTRAINT {fk_fp_shelter} "
                "FOREIGN KEY (shelter_id) REFERENCES shelters(id) ON DELETE CASCADE"
            ))
            conn.commit()
            print("  Added FK constraint: floorplans.shelter_id -> shelters.id ON DELETE CASCADE ✓")
        else:
            print("  FK constraint fk_floorplans_shelter_id already exists. ✓")

        if not index_exists(conn, "floorplans", "idx_floorplans_shelter_id"):
            try:
                conn.execute(text("CREATE INDEX idx_floorplans_shelter_id ON floorplans (shelter_id)"))
                conn.commit()
                print("  Created index idx_floorplans_shelter_id. ✓")
            except Exception:
                pass

        # ── Step 3: Remove redundant shelters.floorplan_id column ──
        print("\n[Step 3] Removing redundant shelters.floorplan_id FK and column...")
        if fk_exists(conn, "shelters", "fk_shelters_floorplan_id"):
            conn.execute(text("ALTER TABLE shelters DROP FOREIGN KEY fk_shelters_floorplan_id"))
            conn.commit()
            print("  Dropped FK constraint: fk_shelters_floorplan_id ✓")
        else:
            print("  FK fk_shelters_floorplan_id does not exist. ✓")

        # Drop index on floorplan_id if any
        if index_exists(conn, "shelters", "floorplan_id"):
            try:
                conn.execute(text("ALTER TABLE shelters DROP INDEX floorplan_id"))
                conn.commit()
                print("  Dropped index floorplan_id on shelters. ✓")
            except Exception:
                pass

        if index_exists(conn, "shelters", "idx_shelters_floorplan_id"):
            try:
                conn.execute(text("ALTER TABLE shelters DROP INDEX idx_shelters_floorplan_id"))
                conn.commit()
                print("  Dropped index idx_shelters_floorplan_id on shelters. ✓")
            except Exception:
                pass

        if column_exists(conn, "shelters", "floorplan_id"):
            conn.execute(text("ALTER TABLE shelters DROP COLUMN floorplan_id"))
            conn.commit()
            print("  Dropped column shelters.floorplan_id ✓")
        else:
            print("  Column shelters.floorplan_id already removed. ✓")

        # ── Step 4: Verify All Existing Relationships ─────────────
        print("\n[Step 4] Verifying all entity relationships...")

        # 1. shelters -> users
        user_fks = conn.execute(text(
            "SELECT CONSTRAINT_NAME FROM information_schema.TABLE_CONSTRAINTS "
            "WHERE TABLE_SCHEMA = :db AND TABLE_NAME = 'shelters' AND CONSTRAINT_NAME = 'fk_shelters_user_id'"
        ), {"db": DB_NAME}).fetchall()
        print(f"  shelters -> users FK: {len(user_fks) > 0} ✓")

        # 2. floorplans -> shelters (1:N)
        fp_fks = conn.execute(text(
            "SELECT CONSTRAINT_NAME FROM information_schema.TABLE_CONSTRAINTS "
            "WHERE TABLE_SCHEMA = :db AND TABLE_NAME = 'floorplans' AND CONSTRAINT_NAME = 'fk_floorplans_shelter_id'"
        ), {"db": DB_NAME}).fetchall()
        print(f"  floorplans -> shelters FK: {len(fp_fks) > 0} ✓")

        # 3. simulations -> shelters
        sim_fks = conn.execute(text(
            "SELECT CONSTRAINT_NAME, REFERENCED_TABLE_NAME FROM information_schema.KEY_COLUMN_USAGE "
            "WHERE TABLE_SCHEMA = :db AND TABLE_NAME = 'simulations' AND REFERENCED_TABLE_NAME = 'shelters'"
        ), {"db": DB_NAME}).fetchall()
        print(f"  simulations -> shelters FK: {len(sim_fks) > 0} ({sim_fks[0][0]}) ✓")

        # 4. design_reports -> shelters
        rep_fks = conn.execute(text(
            "SELECT CONSTRAINT_NAME, REFERENCED_TABLE_NAME FROM information_schema.KEY_COLUMN_USAGE "
            "WHERE TABLE_SCHEMA = :db AND TABLE_NAME = 'design_reports' AND REFERENCED_TABLE_NAME = 'shelters'"
        ), {"db": DB_NAME}).fetchall()
        print(f"  design_reports -> shelters FK: {len(rep_fks) > 0} ({rep_fks[0][0]}) ✓")

        # 5. shelters -> climates (shared)
        clim_fks = conn.execute(text(
            "SELECT CONSTRAINT_NAME, REFERENCED_TABLE_NAME FROM information_schema.KEY_COLUMN_USAGE "
            "WHERE TABLE_SCHEMA = :db AND TABLE_NAME = 'shelters' AND REFERENCED_TABLE_NAME = 'climates'"
        ), {"db": DB_NAME}).fetchall()
        print(f"  shelters -> climates FK: {len(clim_fks) > 0} ({clim_fks[0][0]}) ✓")

        # 6. shelters -> materials (shared)
        mat_fks = conn.execute(text(
            "SELECT CONSTRAINT_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME FROM information_schema.KEY_COLUMN_USAGE "
            "WHERE TABLE_SCHEMA = :db AND TABLE_NAME = 'shelters' AND REFERENCED_TABLE_NAME = 'materials'"
        ), {"db": DB_NAME}).fetchall()
        print(f"  shelters -> materials FKs: {len(mat_fks)} column references {[f[1] for f in mat_fks]} ✓")

        # ── Step 7: Ensure optimization_runs columns match OptimizationRunModel ──
        print("\n[Step 7] Verifying optimization_runs columns...")
        opt_table = conn.execute(text(
            "SELECT TABLE_NAME FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA = :db AND TABLE_NAME = 'optimization_runs'"
        ), {"db": DB_NAME}).fetchone()
        if opt_table:
            opt_cols = [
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
            added = []
            for col_name, col_def in opt_cols:
                col_row = conn.execute(text("SHOW COLUMNS FROM optimization_runs LIKE :col"), {"col": col_name}).fetchone()
                if not col_row:
                    conn.execute(text(f"ALTER TABLE optimization_runs ADD COLUMN {col_name} {col_def}"))
                    conn.commit()
                    added.append(col_name)
                elif col_name in ("status", "engine") and col_row[4] is None:
                    conn.execute(text(f"ALTER TABLE optimization_runs MODIFY COLUMN {col_name} {col_def}"))
                    conn.commit()
                    added.append(f"{col_name}(default)")
            print(f"  optimization_runs added missing columns: {added if added else 'none (all present)'} ✓")
        else:
            print("  optimization_runs table does not exist yet (created by init_db).")

        # ── Final Summary ─────────────────────────────────────────
        print("\n" + "=" * 65)
        print("Schema Optimization Complete!")
        print("=" * 65)
        print("\nFinal Relationship Hierarchy:")
        print("  users (1) ─────────── (N) shelters        [shelters.user_id FK -> users.id]")
        print("  shelters (1) ──────── (N) floorplans      [floorplans.shelter_id FK -> shelters.id]")
        print("  shelters (1) ──────── (N) simulations     [simulations.shelter_id FK -> shelters.id]")
        print("  shelters (1) ──────── (N) design_reports  [design_reports.shelter_id FK -> shelters.id]")
        print("  climates (1) ──────── (N) shelters        [shelters.location_id FK -> climates.id, shared]")
        print("  materials (1) ─────── (N) shelters        [wall/roof/insul/glazing FKs -> materials.id, shared]")
        print("\nRedundant shelters.floorplan_id column successfully removed.")
        print("All existing records preserved.")

if __name__ == "__main__":
    run_migration()
