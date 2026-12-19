"""
End-to-end check: initial shelter, real Elmer solve, modified geometry, second Elmer solve.

A missing Elmer installation fails the test. Outputs are never invented in Python.
"""

import math
import os
import shutil

import pytest

from backend.chart_service import generate_comparison_temperature_chart, generate_temperature_chart
from backend.database import init_db
from backend.models import ShelterDesign
from backend.pdf_report import build_five_page_pdf
from backend.seed_data import seed_database
from backend.thermal_simulation.elmer_config import detect_elmer_installation
from backend.thermal_simulation.geometry_model import build_shelter_geometry, geometry_fingerprint
from backend.thermal_simulation.optimizer import plan_shelter_optimization
from backend.thermal_simulation.simulation_models import ThermalSimulationRunRequest
from backend.thermal_simulation.simulation_service import ThermalSimulationService
from backend import crud
from backend.database import SessionLocal


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    init_db()
    seed_database()


def _require_elmer():
    cfg = detect_elmer_installation(verify_execution=True)
    if not cfg.solver_available or not cfg.grid_available:
        pytest.fail(
            "FAIL: Elmer is not available in this environment. "
            f"{cfg.error_message or 'ElmerSolver/ElmerGrid were not found.'} "
            "The pipeline was not marked successful and no substitute temperatures were generated."
        )
    return cfg


def test_initial_and_optimized_elmer_runs_share_climate_and_change_geometry():
    _require_elmer()
    service = ThermalSimulationService()

    design = ShelterDesign(
        id="pipeline_initial_shelter",
        name="Pipeline Initial Shelter",
        location_id="ladakh",
        shelter_type="High-Altitude Post",
        length_m=5.0,
        width_m=4.0,
        height_m=2.6,
        orientation_deg=90.0,
        wall_material_id="red_brick",
        roof_material_id="rcc_concrete",
        insulation_id="none",
        window_count=2,
        window_width_m=1.2,
        window_height_m=1.1,
        glazing_id="single_clear",
    )

    with SessionLocal() as db:
        climate = crud.get_climate_by_id(db, design.location_id)
    assert climate and len(climate.get("hourly_outdoor_temp") or []) >= 24

    initial_geometry = build_shelter_geometry(
        design, wall_thickness_m=0.23, roof_thickness_m=0.12, floor_thickness_m=0.15, insulation_thickness_m=0.0
    )
    assert any(c["id"] == "wall_front" for c in initial_geometry["components"])
    assert any(c["kind"] == "door" and c["simulated_in_fem"] is False for c in initial_geometry["components"])

    dirs = []
    initial = service.execute_simulation(
        ThermalSimulationRunRequest(
            design=design,
            simulation_type="transient",
            duration_hours=2,
            time_step_sec=3600,
            climate_override=climate,
            initial_temp_c=12.0,
        )
    )
    dirs.append(initial.solver_metadata.simulation_dir)
    try:
        log_path = initial.solver_metadata.solver_log_file
        assert log_path and os.path.isfile(log_path)
        log_text = open(log_path, encoding="utf-8", errors="replace").read()
        assert "ALL DONE" in log_text
        assert initial.solver_metadata.mesh_nodes > 50
        assert initial.solver_metadata.mesh_elements > 20
        assert initial.geometry.get("fingerprint")
        assert len(initial.hourly_data) == 2
        assert all(math.isfinite(p.indoor_temp_c) and abs(p.indoor_temp_c) < 80 for p in initial.hourly_data)
        assert all(math.isfinite(p.outdoor_temp_c) for p in initial.hourly_data)
        assert initial.nodal_temperature_samples
        assert initial.nodal_temperature_range_c["min_c"] <= initial.nodal_temperature_range_c["max_c"]

        rec_dict, overrides, reasons, is_cold = plan_shelter_optimization(
            design, climate, initial.material_performance
        )
        assert is_cold is True
        assert reasons
        rec_design = ShelterDesign(**rec_dict)
        assert rec_design.wall_material_id != design.wall_material_id or overrides.get("wall_thickness_m")
        assert abs(float(overrides["wall_thickness_m"]) - initial.geometry["parameters"]["wall_thickness_m"]) > 0.01

        optimized = service.execute_simulation(
            ThermalSimulationRunRequest(
                design=rec_design,
                simulation_type="transient",
                duration_hours=2,
                time_step_sec=3600,
                climate_override=climate,
                initial_temp_c=12.0,
                wall_thickness_m=overrides.get("wall_thickness_m"),
                roof_thickness_m=overrides.get("roof_thickness_m"),
                insulation_thickness_m=overrides.get("insulation_thickness_m"),
            )
        )
        dirs.append(optimized.solver_metadata.simulation_dir)
        assert all(math.isfinite(p.indoor_temp_c) for p in optimized.hourly_data)

        opt_log = open(optimized.solver_metadata.solver_log_file, encoding="utf-8", errors="replace").read()
        assert "ALL DONE" in opt_log
        assert geometry_fingerprint(initial.geometry) != geometry_fingerprint(optimized.geometry)
        assert initial.weather_provenance["climate_dataset_hash"] == optimized.weather_provenance["climate_dataset_hash"]
        assert optimized.geometry["parameters"]["wall_material_id"] == rec_design.wall_material_id
        assert optimized.geometry["parameters"]["wall_thickness_m"] != initial.geometry["parameters"]["wall_thickness_m"]

        initial_grd = open(os.path.join(initial.solver_metadata.simulation_dir, "shelter_mesh.grd"), encoding="utf-8").read()
        optimized_grd = open(os.path.join(optimized.solver_metadata.simulation_dir, "shelter_mesh.grd"), encoding="utf-8").read()
        assert initial_grd != optimized_grd

        initial_sif = open(os.path.join(initial.solver_metadata.simulation_dir, "shelter.sif"), encoding="utf-8").read()
        optimized_sif = open(os.path.join(optimized.solver_metadata.simulation_dir, "shelter.sif"), encoding="utf-8").read()
        assert "Heat Conductivity" in initial_sif
        assert initial_sif != optimized_sif

        chart = generate_temperature_chart([p.model_dump() for p in initial.hourly_data])
        assert chart[:8] == b"\x89PNG\r\n\x1a\n"
        comparison_chart = generate_comparison_temperature_chart(
            [p.model_dump() for p in initial.hourly_data],
            [p.model_dump() for p in optimized.hourly_data],
        )
        assert comparison_chart[:8] == b"\x89PNG\r\n\x1a\n"

        legacy_initial = service.to_comparison_simulation_result(initial)
        legacy_optimized = service.to_comparison_simulation_result(optimized)
        for point, legacy in zip(initial.hourly_data, legacy_initial.hourly_data):
            assert point.indoor_temp_c == legacy.indoor_temp
            assert point.outdoor_temp_c == legacy.outdoor_temp

        pdf = build_five_page_pdf(
            design=design,
            climate_info=climate,
            simulation_result=legacy_initial,
            comparison={
                "current_result": legacy_initial.model_dump(),
                "recommended_result": legacy_optimized.model_dump(),
                "initial_simulation_id": initial.simulation_id,
                "optimized_simulation_id": optimized.simulation_id,
                "initial_geometry": initial.geometry,
                "optimized_geometry": optimized.geometry,
                "geometry_changes": ["wall thickness and materials changed before the second mesh"],
                "optimization_method": "weighted_rule",
                "climate_dataset_hash": initial.weather_provenance["climate_dataset_hash"],
                "architectural_reasoning": reasons,
                "metrics": [],
                "limitations": initial.geometry["limitations"],
            },
            nodal_samples=initial.nodal_temperature_samples,
        )
        assert pdf[:5] == b"%PDF-"
    finally:
        for path in dirs:
            shutil.rmtree(path, ignore_errors=True)
