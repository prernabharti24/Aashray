import pytest
from backend.database import init_db, SessionLocal
from backend import crud
from backend.models import ShelterDesign, AdvancedSettings
from backend.auth_utils import hash_password, verify_password, generate_session_token, verify_session_token

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    init_db()

@pytest.fixture(scope="function")
def db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()

def test_user_creation_and_auth_token(db_session):
    # Create test architect
    email = "test_arch_99@aashray.drdo.in"
    crud.delete_user(db_session, "test_arch_99")
    existing = crud.get_user_by_email(db_session, email)
    if existing:
        crud.delete_user(db_session, existing.id)

    user = crud.create_user(db_session, {
        "id": "test_arch_99",
        "name": "Dr. A. P. J. Shelter Architect",
        "email": email,
        "password": "Password123!",
        "role": "architect"
    })
    assert user.id == "test_arch_99"
    assert user.email == email

    # Generate and verify token
    token = generate_session_token(user.id, user.email)
    payload = verify_session_token(token)
    assert payload is not None
    assert payload["uid"] == user.id
    assert payload["email"] == user.email

def test_workspace_project_creation_and_listing(db_session):
    user_id = "test_arch_99"

    # Create 2 projects for Architect 1
    p1 = crud.create_user_project(db_session, user_id, {
        "id": "proj_ladakh_winter_test",
        "name": "Ladakh Forward Station Alpha",
        "location_id": "ladakh",
        "shelter_type": "Worker / Army Barrack",
        "length_m": 8.0,
        "width_m": 4.0,
        "height_m": 2.8,
        "orientation_deg": 180.0,
        "wall_material_id": "rammed_earth",
        "roof_material_id": "mud_straw_timber",
        "insulation_id": "straw_woodwool",
        "window_count": 4,
        "window_width_m": 1.2,
        "window_height_m": 1.0,
        "glazing_id": "double_low_e",
        "status": "in_progress"
    })
    assert p1.id == "proj_ladakh_winter_test"
    assert p1.user_id == user_id
    assert p1.status == "in_progress"

    p2 = crud.create_user_project(db_session, user_id, {
        "id": "proj_dras_test",
        "name": "Dras Sub-Zero Base Shelter",
        "location_id": "dras",
        "shelter_type": "High-Altitude Residence",
        "length_m": 5.0,
        "width_m": 3.5,
        "height_m": 2.8,
        "orientation_deg": 180.0,
        "wall_material_id": "adobe_mud",
        "roof_material_id": "thatch_bamboo",
        "insulation_id": "straw_woodwool",
        "window_count": 2,
        "window_width_m": 1.0,
        "window_height_m": 1.0,
        "glazing_id": "double_low_e",
        "status": "completed"
    })
    assert p2.status == "completed"

    # List all projects
    all_projects = crud.get_user_projects(db_session, user_id)
    ids = [p["id"] for p in all_projects]
    assert "proj_ladakh_winter_test" in ids
    assert "proj_dras_test" in ids

    # Filter by status: in_progress
    in_prog = crud.get_user_projects(db_session, user_id, status="in_progress")
    in_prog_ids = [p["id"] for p in in_prog]
    assert "proj_ladakh_winter_test" in in_prog_ids
    assert "proj_dras_test" not in in_prog_ids

    # Filter by status: completed
    completed = crud.get_user_projects(db_session, user_id, status="completed")
    comp_ids = [p["id"] for p in completed]
    assert "proj_dras_test" in comp_ids
    assert "proj_ladakh_winter_test" not in comp_ids

    # Search by keyword
    search_results = crud.get_user_projects(db_session, user_id, search="sub-zero")
    assert len(search_results) == 1
    assert search_results[0]["id"] == "proj_dras_test"

def test_architect_project_isolation(db_session):
    # Setup Architect 2
    user_2_email = "architect_isolated@aashray.drdo.in"
    existing = crud.get_user_by_email(db_session, user_2_email)
    if existing:
        crud.delete_user(db_session, existing.id)

    user_2 = crud.create_user(db_session, {
        "id": "test_arch_isolate_88",
        "name": "Major Sandeep Architect",
        "email": user_2_email,
        "password": "Password123!",
        "role": "architect"
    })

    # Architect 2 should NOT see Architect 1's projects
    arch2_projects = crud.get_user_projects(db_session, user_2.id)
    arch2_ids = [p["id"] for p in arch2_projects]
    assert "proj_ladakh_winter_test" not in arch2_ids
    assert "proj_dras_test" not in arch2_ids

    # Direct query by ID with user_id mismatch must return None
    cross_access = crud.get_user_project_by_id(db_session, "proj_ladakh_winter_test", user_2.id)
    assert cross_access is None

    # Architect 2 cannot update Architect 1's project
    update_result = crud.update_user_project(db_session, "proj_ladakh_winter_test", user_2.id, {"name": "Hacked"})
    assert update_result is None

    # Architect 2 cannot delete Architect 1's project
    delete_result = crud.delete_user_project(db_session, "proj_ladakh_winter_test", user_2.id)
    assert delete_result is False

def test_workspace_project_update_and_counts(db_session):
    user_id = "test_arch_99"

    # Rename and update status
    updated = crud.update_user_project(db_session, "proj_ladakh_winter_test", user_id, {
        "name": "Ladakh Forward Station Alpha (Renamed)",
        "status": "completed"
    })
    assert updated is not None
    assert updated.name == "Ladakh Forward Station Alpha (Renamed)"
    assert updated.status == "completed"

    # Check project counts
    counts = crud.get_user_project_counts(db_session, user_id)
    assert counts["total"] >= 2
    assert counts["completed"] >= 2

def test_workspace_project_cleanup(db_session):
    user_id = "test_arch_99"
    crud.delete_user_project(db_session, "proj_ladakh_winter_test", user_id)
    crud.delete_user_project(db_session, "proj_dras_test", user_id)

    remaining = crud.get_user_projects(db_session, user_id)
    ids = [p["id"] for p in remaining]
    assert "proj_ladakh_winter_test" not in ids
    assert "proj_dras_test" not in ids
