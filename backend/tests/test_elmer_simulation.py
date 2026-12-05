import os
import shutil

import pytest
from fastapi.testclient import TestClient

from backend import crud
from backend.database import SessionLocal, init_db
from backend.main import app
from backend.models import ShelterDesign
from backend.seed_data import seed_database
from backend.thermal_simulation.elmer_config import detect_elmer_installation
from backend.thermal_simulation.simulation_models import ThermalSimulationRunRequest
from backend.thermal_simulation.simulation_service import ThermalSimulationService
from backend.thermal_simulation.validation import run_multilayer_analytical_validation


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    init_db()
    seed_database()


def test_elmer_installation_detected_and_executable():
    cfg = detect_elmer_installation(verify_execution=True)
    assert cfg.solver_available is True, cfg.error_message
    assert cfg.grid_available is True, cfg.error_message
    assert cfg.solver_path and os.path.isfile(cfg.solver_path)
    assert cfg.grid_path and os.path.isfile(cfg.grid_path)
    assert cfg.solver_version


def test_elmer_1d_analytical_validation_dirichlet_and_robin():
    dirichlet = run_multilayer_analytical_validation(
        t_exterior_c=40.0,
        t_interior_c=25.0,
    )
    assert dirichlet["passed"] is True
    assert dirichlet["relative_error_percent"] < 0.5
    assert dirichlet["mesh_nodes"] > 20
    assert dirichlet["mesh_elements"] > 10

    robin = run_multilayer_analytical_validation(
        t_exterior_c=40.0,
        t_interior_c=25.0,
        h_exterior_w_m2k=22.0,
        h_interior_w_m2k=8.0,
    )
    assert robin["passed"] is True
    assert robin["relative_error_percent"] < 0.5


def test_elmer_3d_steady_and_transient_physical_consistency():
    service = ThermalSimulationService()

    brick_design = ShelterDesign(
        id="test_elmer_brick_ladakh",
        name="Uninsulated Brick Reference",
        location_id="ladakh",
        shelter_type="High-Altitude Post",
        length_m=6.0,
        width_m=4.0,
        height_m=2.8,
        orientation_deg=180.0,
        wall_material_id="red_brick",
        roof_material_id="rcc_concrete",
        insulation_id="none",
        window_count=2,
        window_width_m=1.0,
        window_height_m=1.0,
        glazing_id="single_clear",
    )

    adobe_design = ShelterDesign(
        id="test_elmer_adobe_ladakh",
        name="Insulated Adobe Ladakh",
        location_id="ladakh",
        shelter_type="High-Altitude Post",
        length_m=6.0,
        width_m=4.0,
        height_m=2.8,
        orientation_deg=180.0,
        wall_material_id="adobe_mud",
        roof_material_id="mud_straw_timber",
        insulation_id="straw_woodwool",
        window_count=2,
        window_width_m=1.0,
        window_height_m=1.0,
        glazing_id="double_low_e",
    )

    # Steady-state run (no DB write, isolates solver execution)
    steady_res = service.execute_simulation(
        ThermalSimulationRunRequest(
            design=brick_design,
            simulation_type="steady_state",
            steady_state_hour=2,
        )
    )
    try:
        assert steady_res.simulation_type == "steady_state"
        assert "Elmer FEM" in steady_res.engine_used
        assert steady_res.solver_metadata.mesh_nodes > 100
        assert steady_res.solver_metadata.mesh_elements > 100
        assert len(steady_res.solver_metadata.vtu_files) >= 1
        assert os.path.isdir(steady_res.solver_metadata.simulation_dir)
        assert os.path.isfile(os.path.join(steady_res.solver_metadata.simulation_dir, "shelter.sif"))
        assert os.path.isfile(os.path.join(steady_res.solver_metadata.simulation_dir, "elmer_solver.log"))
        assert len(steady_res.surface_performance) >= 3
        assert len(steady_res.material_performance) >= 2
    finally:
        shutil.rmtree(steady_res.solver_metadata.simulation_dir, ignore_errors=True)

    # Transient comparison: Insulated Adobe retains more heat than uninsulated Brick
    brick_tr = service.execute_simulation(
        ThermalSimulationRunRequest(
            design=brick_design,
            simulation_type="transient",
            initial_temp_c=14.0,
        )
    )
    adobe_tr = service.execute_simulation(
        ThermalSimulationRunRequest(
            design=adobe_design,
            simulation_type="transient",
            initial_temp_c=14.0,
        )
    )
    try:
        assert len(brick_tr.hourly_data) == 24
        assert len(adobe_tr.hourly_data) == 24
        assert adobe_tr.indoor_temp_at_2am_c > brick_tr.indoor_temp_at_2am_c
        assert adobe_tr.mean_indoor_temp_c > brick_tr.mean_indoor_temp_c
        assert adobe_tr.total_heat_loss_kwh < brick_tr.total_heat_loss_kwh
    finally:
        shutil.rmtree(brick_tr.solver_metadata.simulation_dir, ignore_errors=True)
        shutil.rmtree(adobe_tr.solver_metadata.simulation_dir, ignore_errors=True)


def test_fastapi_thermal_simulation_endpoints_and_mysql_persistence():
    client = TestClient(app)

    health = client.get("/api/thermal-simulation/health")
    assert health.status_code == 200
    assert health.json()["solver_available"] is True

    val = client.post("/api/thermal-simulation/validate-1d")
    assert val.status_code == 200
    assert val.json()["passed"] is True

    shelter_id = "test_elmer_api_shelter_1"
    design = {
        "id": shelter_id,
        "name": "API Elmer Test Shelter",
        "location_id": "ladakh",
        "shelter_type": "Emergency Medical Shelter",
        "length_m": 6.0,
        "width_m": 4.0,
        "height_m": 2.8,
        "orientation_deg": 180.0,
        "wall_material_id": "adobe_mud",
        "roof_material_id": "mud_straw_timber",
        "insulation_id": "straw_woodwool",
        "window_count": 2,
        "window_width_m": 1.0,
        "window_height_m": 1.0,
        "glazing_id": "double_clear",
    }

    run_resp = client.post(
        "/api/thermal-simulation/run",
        json={
            "design": design,
            "simulation_type": "steady_state",
            "steady_state_hour": 2,
            "run_in_background": False,
        },
    )
    assert run_resp.status_code == 200, run_resp.text
    payload = run_resp.json()
    sim_id = payload["simulation_id"]
    sim_dir = payload["solver_metadata"]["simulation_dir"]

    try:
        assert payload["status"] == "completed"
        assert "Elmer FEM" in payload["engine_used"]

        # Status & result retrieval
        st = client.get(f"/api/thermal-simulation/{sim_id}/status")
        assert st.status_code == 200
        assert st.json()["status"] == "completed"

        res_get = client.get(f"/api/thermal-simulation/{sim_id}/results")
        assert res_get.status_code == 200
        assert res_get.json()["simulation_id"] == sim_id

        # Download real solver artifacts
        for art in ("vtu", "scalars", "sif", "log", "json"):
            dl = client.get(f"/api/thermal-simulation/{sim_id}/download?artifact={art}")
            assert dl.status_code == 200, f"Artifact {art} failed: {dl.text}"
            assert len(dl.content) > 0

        # Verify /api/recommend uses Elmer FEM cleanly without FK errors
        rec_resp = client.post("/api/recommend", json=design)
        assert rec_resp.status_code == 200, rec_resp.text
        rec_json = rec_resp.json()
        assert len(rec_json["metrics"]) > 0
        assert "Elmer FEM" in rec_json["current_result"]["engine_used"]

        # Verify MySQL thermal_simulations persistence
        with SessionLocal() as db:
            rec = crud.get_thermal_simulation_by_id(db, sim_id)
            assert rec is not None
            assert rec.shelter_id == shelter_id
            assert rec.simulation_status == "completed"
    finally:
        with SessionLocal() as db:
            crud.delete_shelter(db, shelter_id)
            crud.delete_shelter(db, f"{shelter_id}_optimized")
        shutil.rmtree(sim_dir, ignore_errors=True)
