"""
Test Database Relationships and User Ownership
==============================================
Verifies all scenarios from Requirement 7:
1. User A registers and logs in.
2. User A creates two shelters.
3. User B registers and logs in.
4. User B creates a separate shelter.
5. User A sees only their two shelters.
6. User B sees only their own shelter.
7. User B cannot access or modify User A's shelter by ID (403 Forbidden).
8. User B cannot delete User A's shelter (403 Forbidden).
9. Reports, simulations, and floorplans remain associated with the correct shelter.
10. Floorplans table has shelter_id FK and links correctly to shelter.
11. Existing AASHRAY functionality (climates, materials, simulation) continues working.
"""

import os
import uuid
import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

from backend.main import app
from backend.database import SessionLocal, init_db
from backend.db_models import ShelterModel, UserModel, FloorPlanModel, SimulationModel, DesignReportModel

client = TestClient(app)

@pytest.fixture(scope="module")
def setup_db():
    init_db()
    yield

def test_user_ownership_and_isolation(setup_db):
    uid_suffix = uuid.uuid4().hex[:6]
    email_a = f"usera_{uid_suffix}@example.com"
    email_b = f"userb_{uid_suffix}@example.com"
    password = "SecurePassword123!"

    # ── 1. User A registers and logs in ───────────────────────────
    reg_a = client.post("/api/auth/register", json={
        "fullName": "User Alpha",
        "email": email_a,
        "password": password,
        "confirmPassword": password
    })
    assert reg_a.status_code == 201, reg_a.text
    token_a = reg_a.json()["token"]
    user_a_id = reg_a.json()["user"]["id"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # ── 2. User A creates two shelters ────────────────────────────
    shelter_a1_id = f"shelter_a1_{uid_suffix}"
    shelter_a2_id = f"shelter_a2_{uid_suffix}"

    res_a1 = client.post("/api/shelters", json={
        "id": shelter_a1_id,
        "name": "Alpha Mountain Shelter",
        "location_id": "ladakh",
        "shelter_type": "Community Shelter",
        "length_m": 5.0,
        "width_m": 4.0,
        "height_m": 3.0,
        "orientation_deg": 180.0,
        "wall_material_id": "adobe_mud",
        "roof_material_id": "mud_straw_timber",
        "insulation_id": "straw_woodwool",
        "window_count": 2,
        "window_width_m": 1.2,
        "window_height_m": 1.0,
        "glazing_id": "double_low_e"
    }, headers=headers_a)
    assert res_a1.status_code == 201, res_a1.text
    assert res_a1.json()["user_id"] == user_a_id

    res_a2 = client.post("/api/shelters", json={
        "id": shelter_a2_id,
        "name": "Alpha Desert Cabin",
        "location_id": "jaisalmer",
        "shelter_type": "Emergency Shelter",
        "length_m": 4.0,
        "width_m": 3.0,
        "height_m": 2.8,
        "orientation_deg": 90.0,
        "wall_material_id": "rammed_earth",
        "roof_material_id": "mud_straw_timber",
        "insulation_id": "none",
        "window_count": 1,
        "window_width_m": 1.0,
        "window_height_m": 1.0,
        "glazing_id": "single_clear"
    }, headers=headers_a)
    assert res_a2.status_code == 201, res_a2.text
    assert res_a2.json()["user_id"] == user_a_id

    # ── 3. User B registers and logs in ───────────────────────────
    reg_b = client.post("/api/auth/register", json={
        "fullName": "User Beta",
        "email": email_b,
        "password": password,
        "confirmPassword": password
    })
    assert reg_b.status_code == 201, reg_b.text
    token_b = reg_b.json()["token"]
    user_b_id = reg_b.json()["user"]["id"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # ── 4. User B creates a separate shelter ──────────────────────
    shelter_b1_id = f"shelter_b1_{uid_suffix}"
    res_b1 = client.post("/api/shelters", json={
        "id": shelter_b1_id,
        "name": "Beta Forest Haven",
        "location_id": "shillong",
        "shelter_type": "Field Hospital",
        "length_m": 6.0,
        "width_m": 4.5,
        "height_m": 3.2,
        "orientation_deg": 180.0,
        "wall_material_id": "cseb_blocks",
        "roof_material_id": "thatch_bamboo",
        "insulation_id": "straw_woodwool",
        "window_count": 3,
        "window_width_m": 1.2,
        "window_height_m": 1.2,
        "glazing_id": "double_clear"
    }, headers=headers_b)
    assert res_b1.status_code == 201, res_b1.text
    assert res_b1.json()["user_id"] == user_b_id

    # ── 5. User A sees only their two shelters ────────────────────
    list_a = client.get("/api/shelters", headers=headers_a)
    assert list_a.status_code == 200
    a_ids = [s["id"] for s in list_a.json()]
    assert shelter_a1_id in a_ids
    assert shelter_a2_id in a_ids
    assert shelter_b1_id not in a_ids

    # Also test workspace projects API
    ws_a = client.get("/api/workspace/projects", headers=headers_a)
    assert ws_a.status_code == 200
    ws_a_ids = [s["id"] for s in ws_a.json()]
    assert shelter_a1_id in ws_a_ids
    assert shelter_a2_id in ws_a_ids
    assert shelter_b1_id not in ws_a_ids

    # ── 6. User B sees only their own shelter ─────────────────────
    list_b = client.get("/api/shelters", headers=headers_b)
    assert list_b.status_code == 200
    b_ids = [s["id"] for s in list_b.json()]
    assert shelter_b1_id in b_ids
    assert shelter_a1_id not in b_ids
    assert shelter_a2_id not in b_ids

    ws_b = client.get("/api/workspace/projects", headers=headers_b)
    assert ws_b.status_code == 200
    ws_b_ids = [s["id"] for s in ws_b.json()]
    assert shelter_b1_id in ws_b_ids
    assert shelter_a1_id not in ws_b_ids
    assert shelter_a2_id not in ws_b_ids

    # ── 7. User B must NOT access User A's shelter by ID ──────────
    get_cross = client.get(f"/api/shelters/{shelter_a1_id}", headers=headers_b)
    assert get_cross.status_code == 403, "User B should be forbidden from accessing User A's shelter"

    get_ws_cross = client.get(f"/api/workspace/projects/{shelter_a1_id}", headers=headers_b)
    assert get_ws_cross.status_code == 403, "User B should be forbidden from viewing User A's workspace project"

    # User B must NOT modify User A's shelter
    put_cross = client.put(f"/api/shelters/{shelter_a1_id}", json={
        "name": "Hacked Name"
    }, headers=headers_b)
    assert put_cross.status_code == 403, "User B should be forbidden from modifying User A's shelter"

    patch_cross = client.patch(f"/api/shelters/{shelter_a1_id}", json={
        "name": "Hacked Name"
    }, headers=headers_b)
    assert patch_cross.status_code == 403

    # ── 8. User B must NOT delete User A's shelter ────────────────
    del_cross = client.delete(f"/api/shelters/{shelter_a1_id}", headers=headers_b)
    assert del_cross.status_code == 403, "User B should be forbidden from deleting User A's shelter"

    # ── 9. Simulation and Report ownership checks ─────────────────
    # Run simulation for User A's shelter
    sim_res = client.post("/api/simulate", json={
        "design": {
            "id": shelter_a1_id,
            "name": "Alpha Mountain Shelter",
            "location_id": "ladakh",
            "shelter_type": "Community Shelter",
            "length_m": 5.0,
            "width_m": 4.0,
            "height_m": 3.0,
            "orientation_deg": 180.0,
            "wall_material_id": "adobe_mud",
            "roof_material_id": "mud_straw_timber",
            "insulation_id": "straw_woodwool",
            "window_count": 2,
            "window_width_m": 1.2,
            "window_height_m": 1.0,
            "glazing_id": "double_low_e"
        }
    }, headers=headers_a)
    assert sim_res.status_code == 200, sim_res.text

    # User B cannot run simulation overriding User A's shelter
    sim_cross = client.post("/api/simulate", json={
        "design": {
            "id": shelter_a1_id,
            "name": "Alpha Mountain Shelter",
            "location_id": "ladakh",
            "shelter_type": "Community Shelter",
            "length_m": 5.0,
            "width_m": 4.0,
            "height_m": 3.0,
            "orientation_deg": 180.0,
            "wall_material_id": "adobe_mud",
            "roof_material_id": "mud_straw_timber",
            "insulation_id": "straw_woodwool",
            "window_count": 2,
            "window_width_m": 1.2,
            "window_height_m": 1.0,
            "glazing_id": "double_low_e"
        }
    }, headers=headers_b)
    assert sim_cross.status_code == 403

    # User A generates report
    rep_res = client.post("/api/report", json={
        "id": shelter_a1_id,
        "name": "Alpha Mountain Shelter",
        "location_id": "ladakh",
        "shelter_type": "Community Shelter",
        "length_m": 5.0,
        "width_m": 4.0,
        "height_m": 3.0,
        "orientation_deg": 180.0,
        "wall_material_id": "adobe_mud",
        "roof_material_id": "mud_straw_timber",
        "insulation_id": "straw_woodwool",
        "window_count": 2,
        "window_width_m": 1.2,
        "window_height_m": 1.0,
        "glazing_id": "double_low_e"
    }, headers=headers_a)
    assert rep_res.status_code == 200

    # User B cannot generate report overriding User A's shelter
    rep_cross = client.post("/api/report", json={
        "id": shelter_a1_id,
        "name": "Alpha Mountain Shelter",
        "location_id": "ladakh",
        "shelter_type": "Community Shelter",
        "length_m": 5.0,
        "width_m": 4.0,
        "height_m": 3.0,
        "orientation_deg": 180.0,
        "wall_material_id": "adobe_mud",
        "roof_material_id": "mud_straw_timber",
        "insulation_id": "straw_woodwool",
        "window_count": 2,
        "window_width_m": 1.2,
        "window_height_m": 1.0,
        "glazing_id": "double_low_e"
    }, headers=headers_b)
    assert rep_cross.status_code == 403

    # ── 10. Floorplan upload, multiple revisions, & ownership ───
    fp1_id = f"fp_rev1_{uid_suffix}"
    fp2_id = f"fp_rev2_{uid_suffix}"

    with SessionLocal() as db:
        # Create revision 1
        fp_rec1 = FloorPlanModel(
            id=fp1_id,
            filename="initial_sketch_rev1.png",
            shelter_id=shelter_a1_id,
            calibrated_length_m=5.0,
            calibrated_width_m=4.0
        )
        # Create revision 2
        fp_rec2 = FloorPlanModel(
            id=fp2_id,
            filename="refined_floorplan_rev2.png",
            shelter_id=shelter_a1_id,
            calibrated_length_m=5.2,
            calibrated_width_m=4.1
        )
        db.add_all([fp_rec1, fp_rec2])
        db.commit()

    # User A can retrieve both floorplan revisions for their shelter
    revs_res = client.get(f"/api/shelters/{shelter_a1_id}/floorplans", headers=headers_a)
    assert revs_res.status_code == 200, revs_res.text
    rev_ids = [r["id"] for r in revs_res.json()]
    assert fp1_id in rev_ids
    assert fp2_id in rev_ids
    assert len(rev_ids) == 2

    # User B CANNOT view User A's shelter floorplans (403 Forbidden)
    revs_b = client.get(f"/api/shelters/{shelter_a1_id}/floorplans", headers=headers_b)
    assert revs_b.status_code == 403, "User B should be forbidden from accessing User A's shelter floorplans"

    # User B CANNOT retrieve User A's individual floorplan (403 Forbidden)
    fp_b_get = client.get(f"/api/floorplans/{fp1_id}", headers=headers_b)
    assert fp_b_get.status_code == 403, "User B should be forbidden from retrieving User A's floorplan"

    # User B CANNOT save measurements on User A's floorplan (403 Forbidden)
    save_b = client.post("/api/floorplan/save-measurements", json={
        "floorplan_id": fp1_id,
        "user_corrected_length_m": 8.0,
        "user_corrected_width_m": 6.0,
        "ceiling_height_m": 3.0
    }, headers=headers_b)
    assert save_b.status_code == 403, "User B should be forbidden from modifying User A's floorplan measurements"

    # User A CAN save measurements on their own floorplan
    save_a = client.post("/api/floorplan/save-measurements", json={
        "floorplan_id": fp1_id,
        "user_corrected_length_m": 5.5,
        "user_corrected_width_m": 4.5,
        "ceiling_height_m": 3.0
    }, headers=headers_a)
    assert save_a.status_code == 200
    assert save_a.json()["user_corrected_length_m"] == 5.5

    # ── 11. Schema Verification: No floorplan_id column on shelters ─
    from sqlalchemy import text
    with SessionLocal() as db:
        shelter_cols = [r[0] for r in db.execute(text("SHOW COLUMNS FROM shelters")).fetchall()]
        assert "floorplan_id" not in shelter_cols, "shelters table must not contain redundant floorplan_id column"
        assert "user_id" in shelter_cols
        assert "location_id" in shelter_cols
        assert "wall_material_id" in shelter_cols

        fp_cols = [r[0] for r in db.execute(text("SHOW COLUMNS FROM floorplans")).fetchall()]
        assert "shelter_id" in fp_cols, "floorplans table must contain shelter_id foreign key"

    # ── 12. Cleanup test records ──────────────────────────────────
    with SessionLocal() as db:
        db.query(FloorPlanModel).filter(FloorPlanModel.id.in_([fp1_id, fp2_id])).delete()
        db.query(SimulationModel).filter(SimulationModel.shelter_id.in_([shelter_a1_id, shelter_a2_id, shelter_b1_id])).delete()
        db.query(DesignReportModel).filter(DesignReportModel.shelter_id.in_([shelter_a1_id, shelter_a2_id, shelter_b1_id])).delete()
        db.query(ShelterModel).filter(ShelterModel.id.in_([shelter_a1_id, shelter_a2_id, shelter_b1_id])).delete()
        db.query(UserModel).filter(UserModel.id.in_([user_a_id, user_b_id])).delete()
        db.commit()

def test_existing_aashray_functionality(setup_db):
    """Ensure core AASHRAY features remain operational."""
    # Climates
    clim_res = client.get("/api/climates")
    assert clim_res.status_code == 200
    assert len(clim_res.json()) >= 5

    # Materials
    mat_res = client.get("/api/materials")
    assert mat_res.status_code == 200
    assert "wall_materials" in mat_res.json()
    assert "roof_materials" in mat_res.json()

    # Health check
    h_res = client.get("/api/health")
    assert h_res.status_code == 200
    assert h_res.json()["database"] == "MySQL"
    assert h_res.json()["db_status"] == "connected"
