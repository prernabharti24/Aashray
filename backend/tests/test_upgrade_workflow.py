"""
Tests for AASHRAY upgraded architectural workflow, climate-specific optimizer,
ElmerGUI case preparation, Matplotlib charts, and exact 5-page engineering PDF.
"""

import os
import tempfile

import pypdfium2 as pdfium
import pytest

from backend.chart_service import (
    generate_3d_axon_figure,
    generate_climate_profile_chart,
    generate_envelope_transfer_chart,
    generate_floorplan_figure,
    generate_heat_flux_chart,
    generate_thermal_contour_chart,
)
from backend.models import ShelterDesign
from backend.pdf_report import build_five_page_pdf
from backend.thermal_simulation.elmer_service import ensure_elmer_gui_case_files
from backend.thermal_simulation.geometry_model import build_shelter_geometry, geometry_fingerprint
from backend.thermal_simulation.optimizer import (
    build_optimization_plan,
    classify_climate_regime,
    evaluate_optimization_outcome,
)


def _sample_design(**kwargs):
    defaults = dict(
        id="test_upgrade_01",
        name="Upgrade Test Shelter",
        location_id="ladakh",
        shelter_type="Community Shelter",
        length_m=6.0,
        width_m=4.5,
        height_m=2.8,
        orientation_deg=180.0,
        wall_material_id="red_brick",
        roof_material_id="rcc_concrete",
        insulation_id="none",
        window_count=2,
        window_width_m=1.2,
        window_height_m=1.0,
        glazing_id="single_clear",
    )
    defaults.update(kwargs)
    return ShelterDesign(**defaults)


def _sample_climate(cid="ladakh", temps=None, rh=None):
    return {
        "id": cid,
        "name": f"Test {cid.title()}",
        "region": "India",
        "altitude_m": 3500 if cid == "ladakh" else 225,
        "latitude": 34.15,
        "longitude": 77.57,
        "design_day": "Test Day",
        "source_name": "Test Reference",
        "hourly_outdoor_temp": temps or [-12.0 + 0.8 * (12 - abs(h - 12)) for h in range(24)],
        "hourly_solar_irradiance": [max(0.0, 900.0 * (1 - abs(h - 12) / 6.0)) for h in range(24)],
        "hourly_wind_speed": [4.0] * 24,
        "hourly_relative_humidity": rh or [35.0] * 24,
        "ground_temp": 0.0,
    }


def test_typology_specific_parametric_geometry():
    # Community shelter must NOT invent residential bedrooms
    comm = build_shelter_geometry(_sample_design(shelter_type="Community Shelter"), 0.23, 0.15, 0.15, 0.0)
    assert comm["typology"] == "community"
    labels = " ".join(r["label"].lower() for r in comm["rooms"])
    assert "bedroom" not in labels
    assert "communal" in labels
    assert len(comm["doors"]) >= 1
    assert len(comm["windows"]) == 2

    # Barrack must have sleeping & service zones
    barrack = build_shelter_geometry(
        _sample_design(shelter_type="Worker / Army Barrack", length_m=9.0, width_m=4.5, window_count=4, insulation_id="straw_woodwool"),
        0.23, 0.15, 0.15, 0.05,
    )
    assert barrack["typology"] == "barrack"
    b_labels = " ".join(r["label"].lower() for r in barrack["rooms"])
    assert "sleeping" in b_labels and "service" in b_labels
    assert barrack["envelope"]["insulation_thickness_m"] == 0.05

    # Transit shelter must be semi-open without hinged entry door
    transit = build_shelter_geometry(
        _sample_design(shelter_type="Transit / Bus Shelter", length_m=4.5, width_m=2.5, window_count=1),
        0.20, 0.12, 0.15, 0.0,
    )
    assert transit["typology"] == "transit"
    assert transit["envelope"]["is_semi_open"] is True
    assert len(transit["doors"]) == 0
    assert any(w["is_open"] for w in transit["walls"])

    # High-altitude residence has enclosed insulated living & airlock
    res = build_shelter_geometry(
        _sample_design(shelter_type="High-Altitude Residence", length_m=6.0, width_m=4.5, insulation_id="straw_woodwool"),
        0.30, 0.18, 0.15, 0.08,
    )
    assert res["typology"] == "residence"
    r_labels = " ".join(r["label"].lower() for r in res["rooms"])
    assert "airlock" in r_labels and "insulated" in r_labels

    # Custom uses specified dimensions cleanly & fingerprint reacts to changes
    g1 = build_shelter_geometry(_sample_design(shelter_type="Custom Architecture", length_m=5.0), 0.23, 0.15, 0.15, 0.0)
    g2 = build_shelter_geometry(_sample_design(shelter_type="Custom Architecture", length_m=7.5), 0.23, 0.15, 0.15, 0.0)
    g3 = build_shelter_geometry(_sample_design(shelter_type="Custom Architecture", length_m=5.0, wall_material_id="adobe_mud"), 0.30, 0.15, 0.15, 0.0)
    assert g1["typology"] == "custom"
    assert geometry_fingerprint(g1) != geometry_fingerprint(g2)
    assert geometry_fingerprint(g1) != geometry_fingerprint(g3)


def test_climate_specific_optimizer_and_honest_outcome():
    d = _sample_design(orientation_deg=90.0)

    ladakh = _sample_climate("ladakh", [-14.0 + (18.0 if 10 <= h <= 15 else 0.0) for h in range(24)])
    r_l, _ = classify_climate_regime(ladakh)
    assert r_l == "cold_high_altitude"
    plan_l = build_optimization_plan(d, ladakh, [])
    assert plan_l["optimized_design"]["orientation_deg"] == 180.0
    assert plan_l["optimized_design"]["insulation_id"] != "none"
    assert plan_l["change_records"]

    jaisalmer = _sample_climate("jaisalmer", [28.0 + 16.0 * (1 - abs(h - 13) / 13.0) for h in range(24)], rh=[25.0] * 24)
    r_j, _ = classify_climate_regime(jaisalmer)
    assert r_j == "hot_dry"
    plan_j = build_optimization_plan(d, jaisalmer, [])
    assert plan_j["optimized_design"]["orientation_deg"] == 0.0
    assert plan_j["optimized_design"]["window_width_m"] < d.window_width_m

    shillong = _sample_climate("shillong", [18.0 + 5.0 * (1 - abs(h - 13) / 13.0) for h in range(24)], rh=[82.0] * 24)
    r_s, _ = classify_climate_regime(shillong)
    assert r_s == "warm_humid"
    plan_s = build_optimization_plan(d, shillong, [])
    assert plan_s["optimized_design"]["advanced_settings"]["infiltration_rate_ach"] >= 1.5

    # Worse candidate MUST NOT be marked improved
    cur_sim = {"mean_indoor_temp": 14.0, "min_indoor_temp": 10.0, "max_indoor_temp": 18.0, "total_heat_loss_kwh": 12.0, "thermal_damping_ratio": 0.5}
    worse_sim = {"mean_indoor_temp": 6.0, "min_indoor_temp": 1.0, "max_indoor_temp": 11.0, "total_heat_loss_kwh": 26.0, "thermal_damping_ratio": 0.2}
    outcome = evaluate_optimization_outcome("cold_high_altitude", cur_sim, worse_sim)
    assert outcome["recommendation_status"] == "not_recommended"


def test_elmer_gui_case_files_preparation():
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "shelter.sif"), "w", encoding="utf-8") as f:
            f.write("Header\nEnd\n")
        os.makedirs(os.path.join(tmp, "shelter_mesh"), exist_ok=True)
        with open(os.path.join(tmp, "shelter_mesh", "mesh.header"), "w", encoding="utf-8") as f:
            f.write("10 2 4\n")
        info = ensure_elmer_gui_case_files(tmp)
        assert os.path.isfile(info["case_sif"])
        assert os.path.isfile(info["startinfo"])
        with open(info["startinfo"], "r", encoding="utf-8") as sf:
            assert "case.sif" in sf.read()


def test_charts_and_exact_five_page_pdf():
    d = _sample_design()
    clim = _sample_climate()
    geom_c = build_shelter_geometry(d, 0.23, 0.15, 0.15, 0.0, design_version="current")
    d_opt = _sample_design(id="test_upgrade_01_opt", wall_material_id="adobe_mud", roof_material_id="mud_straw_timber", insulation_id="straw_woodwool", glazing_id="double_low_e")
    geom_o = build_shelter_geometry(d_opt, 0.30, 0.18, 0.15, 0.08, design_version="optimized")

    hourly_c = [
        {
            "hour": h,
            "time_label": f"{h:02d}:00",
            "outdoor_temp": clim["hourly_outdoor_temp"][h],
            "indoor_temp": 8.0 + 0.25 * h if h < 12 else 14.0 - 0.25 * (h - 12),
            "wall_heat_flux_w_m2": 18.0 - 0.4 * h,
            "roof_heat_flux_w_m2": 24.0 - 0.5 * h,
            "total_heat_loss_w": 650.0,
            "solar_gain_w": 180.0 if 9 <= h <= 15 else 0.0,
        }
        for h in range(24)
    ]
    hourly_o = [
        {
            **p,
            "indoor_temp": p["indoor_temp"] + 4.5,
            "wall_heat_flux_w_m2": p["wall_heat_flux_w_m2"] * 0.45,
            "roof_heat_flux_w_m2": p["roof_heat_flux_w_m2"] * 0.38,
        }
        for p in hourly_c
    ]
    samples = [
        {"x_m": x * 1.5, "y_m": 1.4, "z_m": z * 1.5, "temperature_c": -6.0 + 2.5 * ((x + z) % 4)}
        for x in range(5)
        for z in range(4)
    ]
    surfs_c = [
        {"surface_id": "walls_envelope", "name": "Walls", "heat_transfer_w": 320.0},
        {"surface_id": "roof_deck", "name": "Roof", "heat_transfer_w": 410.0},
        {"surface_id": "windows_glazing", "name": "Windows", "heat_transfer_w": 190.0},
        {"surface_id": "floor_ground", "name": "Floor", "heat_transfer_w": 80.0},
    ]
    surfs_o = [{**s, "heat_transfer_w": s["heat_transfer_w"] * 0.42} for s in surfs_c]

    for png in (
        generate_heat_flux_chart(hourly_c, hourly_o),
        generate_thermal_contour_chart(samples, geometry=geom_c, time_label="23:00", plane="plan"),
        generate_envelope_transfer_chart(surfs_c, surfs_o),
        generate_climate_profile_chart(clim),
        generate_floorplan_figure(geom_c),
        generate_3d_axon_figure(geom_c),
    ):
        assert png[:8] == b"\x89PNG\r\n\x1a\n"

    sim_c = {
        "design_id": d.id,
        "design_name": d.name,
        "engine_used": "Elmer FEM Heat Equation Solver (HeatSolve)",
        "mean_indoor_temp": 11.2,
        "min_indoor_temp": 8.0,
        "max_indoor_temp": 14.0,
        "temp_at_2am": 8.5,
        "outdoor_temp_at_2am": -10.0,
        "total_heat_loss_kwh": 15.6,
        "peak_heat_loss_kw": 0.95,
        "total_solar_gain_kwh": 1.26,
        "thermal_damping_ratio": 0.45,
        "thermal_lag_hours": 3.0,
        "comfort_verdict": "Moderately Cool",
        "hourly_data": hourly_c,
        "heat_loss_breakdown": {"roof_percent": 41, "roof_watts": 410, "walls_percent": 32, "walls_watts": 320, "windows_percent": 19, "windows_watts": 190, "ventilation_percent": 0, "ventilation_watts": 0, "ground_percent": 8, "ground_watts": 80, "dominant_path": "Roof (41%)"},
        "design_suggestions": ["Add roof insulation."],
    }
    sim_o = {**sim_c, "design_id": d_opt.id, "mean_indoor_temp": 15.7, "min_indoor_temp": 12.5, "max_indoor_temp": 18.5, "temp_at_2am": 13.0, "total_heat_loss_kwh": 6.8, "hourly_data": hourly_o}
    comp = {
        "current_design": d.model_dump(),
        "recommended_design": d_opt.model_dump(),
        "current_result": sim_c,
        "recommended_result": sim_o,
        "initial_simulation_id": "elmer_cur_test",
        "optimized_simulation_id": "elmer_opt_test",
        "initial_geometry": geom_c,
        "optimized_geometry": geom_o,
        "climate_dataset_hash": "abc123def456",
        "climate_regime": "cold_high_altitude",
        "objective_name": "Cold-Climate Thermal Retention & Comfort Index",
        "current_score": 68.4,
        "optimized_score": 89.2,
        "recommendation_status": "improved",
        "change_records": [{"parameter": "Wall Material", "current_value": "red_brick", "recommended_value": "adobe_mud", "reason": "Lower k & higher thermal mass."}],
        "architectural_reasoning": ["Reduced envelope heat loss with insulation."],
        "limitations": ["Indoor air modeled as effective conducting cavity."],
    }

    pdf_bytes = build_five_page_pdf(
        design=d,
        climate_info=clim,
        simulation_result=sim_c,
        comparison=comp,
        nodal_samples=samples,
        current_geometry=geom_c,
        optimized_geometry=geom_o,
        current_thermal_result={
            "simulation_id": "elmer_cur_test",
            "hourly_data": hourly_c,
            "surface_performance": surfs_c,
            "nodal_temperature_samples": samples,
            "nodal_temperature_range_c": {"time_label": "23:00"},
            "solver_metadata": {"mesh_nodes": 588, "mesh_elements": 392, "execution_time_sec": 1.2, "solver_version": "Elmer 26.2"},
        },
        optimized_thermal_result={
            "simulation_id": "elmer_opt_test",
            "hourly_data": hourly_o,
            "surface_performance": surfs_o,
            "nodal_temperature_samples": samples,
            "nodal_temperature_range_c": {"time_label": "23:00"},
            "solver_metadata": {"mesh_nodes": 960, "mesh_elements": 640, "execution_time_sec": 1.6, "solver_version": "Elmer 26.2"},
        },
    )
    assert pdf_bytes[:5] == b"%PDF-"
    pdf_doc = pdfium.PdfDocument(pdf_bytes)
    assert len(pdf_doc) == 5, f"Expected exactly 5 pages, got {len(pdf_doc)}"
