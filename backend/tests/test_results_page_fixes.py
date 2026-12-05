import math
import os
import shutil
import tempfile
from unittest.mock import patch

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

from backend.chart_service import find_coldest_point, generate_temperature_chart
from backend.material_service import get_verified_materials_catalog
from backend.models import ShelterDesign
from backend.thermal_simulation.result_parser import compute_surface_heat_transfer_from_vtu
from backend.thermal_simulation.simulation_models import ThermalSimulationRunRequest
from backend.thermal_simulation.simulation_service import ThermalSimulationService
from backend.weather_service import get_verified_reference_climates


def _get_climate_by_id(cid: str):
    return next(c for c in get_verified_reference_climates() if c["id"] == cid)


def _bhopal_climate():
    # Realistic Bhopal composite summer/pre-monsoon profile: coldest hour is 06:00 (19.2°C),
    # daytime peak is 15:00 (37.8°C) so envelope experiences inward heat gain during day.
    return {
        "id": "bhopal",
        "name": "Bhopal (Composite Plateau)",
        "region": "Madhya Pradesh",
        "altitude_m": 527.0,
        "description": "Central Indian plateau diurnal profile.",
        "latitude": 23.25,
        "longitude": 77.41,
        "design_day": "Pre-Monsoon Representative Day",
        "hourly_outdoor_temp": [
            23.5, 22.4, 21.3, 20.4, 19.8, 19.5, 19.2, 21.0,
            24.5, 28.0, 31.2, 34.0, 36.1, 37.2, 37.6, 37.8,
            36.5, 34.2, 31.4, 29.0, 27.2, 25.8, 24.6, 23.8,
        ],
        "hourly_relative_humidity": [
            52, 55, 58, 61, 63, 65, 66, 58,
            48, 39, 32, 27, 24, 22, 21, 22,
            24, 28, 34, 39, 43, 46, 49, 51,
        ],
        "hourly_solar_irradiance": [
            0, 0, 0, 0, 0, 0, 45, 240,
            490, 700, 860, 950, 980, 930, 810, 620,
            380, 140, 10, 0, 0, 0, 0, 0,
        ],
        "hourly_wind_speed": [
            2.1, 2.0, 1.8, 1.7, 1.6, 1.8, 2.2, 2.8,
            3.4, 4.0, 4.4, 4.6, 4.5, 4.3, 4.0, 3.8,
            3.4, 3.0, 2.6, 2.4, 2.3, 2.2, 2.1, 2.1,
        ],
        "hourly_wind_direction": [270] * 24,
        "ground_temp": 26.5,
        "data_type": "historical_observations",
        "source_name": "Bhopal IMD Test Fixture",
        "source_reference": "Bhopal 23.25N 77.41E",
        "observation_period": "24h Diurnal Profile",
        "verification_status": "verified",
    }


def _capture_chart_axes(hourly_data):
    captured = {}
    orig_subplots = plt.subplots

    def _spy_subplots(*args, **kwargs):
        fig, ax = orig_subplots(*args, **kwargs)
        captured["fig"] = fig
        captured["ax"] = ax
        return fig, ax

    with patch("backend.chart_service.plt.subplots", side_effect=_spy_subplots):
        png_bytes = generate_temperature_chart(hourly_data)
    return png_bytes, captured["ax"]


def test_dynamic_coldest_hour_identification_and_chart():
    # 1. Ladakh: min is -15.0°C at 04:00 (NOT hardcoded 02:00)
    ladakh = _get_climate_by_id("ladakh")
    ladakh_pts = [
        {
            "hour": (i + 1),
            "time_label": f"{i + 1:02d}:00",
            "indoor_temp_c": 8.0 + 0.1 * i,
            "outdoor_temp_c": ladakh["hourly_outdoor_temp"][(i + 1) % 24],
        }
        for i in range(24)
    ]
    idx, lbl, tmin = find_coldest_point(ladakh_pts)
    assert idx == 3  # index 3 corresponds to 04:00
    assert lbl == "04:00"
    assert tmin == pytest.approx(-15.0)

    png, ax = _capture_chart_axes(ladakh_pts)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    vlines_x = [line.get_xdata()[0] for line in ax.lines if len(line.get_xdata()) == 2 and line.get_xdata()[0] == line.get_xdata()[1]]
    assert idx in vlines_x
    coldest_texts = [t for t in ax.texts if "(Coldest)" in t.get_text()]
    assert len(coldest_texts) == 1
    assert coldest_texts[0].get_text() == "04:00 (Coldest)"
    assert abs(coldest_texts[0].get_position()[0] - idx) < 0.5

    # 2. Bhopal: min is 19.2°C at 06:00
    bhopal = _bhopal_climate()
    bhopal_pts = [
        {
            "hour": (i + 1),
            "time_label": f"{i + 1:02d}:00",
            "indoor_temp_c": 26.0,
            "outdoor_temp_c": bhopal["hourly_outdoor_temp"][(i + 1) % 24],
        }
        for i in range(24)
    ]
    idx_b, lbl_b, tmin_b = find_coldest_point(bhopal_pts)
    assert lbl_b == "06:00"
    assert tmin_b == pytest.approx(19.2)
    _, ax_b = _capture_chart_axes(bhopal_pts)
    coldest_b = [t for t in ax_b.texts if "(Coldest)" in t.get_text()]
    assert len(coldest_b) == 1
    assert coldest_b[0].get_text() == "06:00 (Coldest)"
    assert abs(coldest_b[0].get_position()[0] - idx_b) < 0.5

    # 3. Coldest at right edge (23:00)
    edge_pts = [
        {
            "hour": i,
            "time_label": f"{i:02d}:00",
            "indoor_temp_c": 15.0,
            "outdoor_temp_c": 10.0 if i != 23 else -3.5,
        }
        for i in range(24)
    ]
    _, ax_e = _capture_chart_axes(edge_pts)
    coldest_e = [t for t in ax_e.texts if "(Coldest)" in t.get_text()]
    assert coldest_e[0].get_text() == "23:00 (Coldest)"
    assert coldest_e[0].get_ha() == "right"


def test_chart_legend_rendering():
    pts = [
        {
            "hour": i,
            "time_label": f"{i:02d}:00",
            "indoor_temp_c": 12.0 + 0.2 * i,
            "outdoor_temp_c": -5.0 + 0.5 * math.sin(i / 4.0),
        }
        for i in range(24)
    ]
    png, ax = _capture_chart_axes(pts)
    assert len(png) > 1000
    legend = ax.get_legend()
    assert legend is not None
    labels = [t.get_text() for t in legend.get_texts()]
    assert any("Indoor" in l for l in labels)
    assert any("Outdoor" in l for l in labels)

    legend_lines = legend.get_lines()
    assert len(legend_lines) == 2
    assert legend_lines[0].get_color().lower() == "#064c42"
    assert legend_lines[0].get_linestyle() == "-"
    assert legend_lines[1].get_color().lower() == "#3b82f6"
    assert legend_lines[1].get_linestyle() == "--"


def test_missing_or_invalid_simulation_data_raises():
    with pytest.raises(ValueError):
        generate_temperature_chart([])

    with pytest.raises(ValueError):
        generate_temperature_chart([{"hour": 0, "time_label": "00:00", "outdoor_temp_c": 10.0}])

    with pytest.raises(ValueError):
        generate_temperature_chart([
            {"hour": 0, "time_label": "00:00", "indoor_temp_c": float("nan"), "outdoor_temp_c": 10.0}
        ])

    # Missing flux_vectors in VTU must raise ValueError rather than inventing values
    with tempfile.TemporaryDirectory() as tmpdir:
        mesh_dir = os.path.join(tmpdir, "mesh")
        os.makedirs(mesh_dir)
        with open(os.path.join(mesh_dir, "mesh.nodes"), "w") as f:
            f.write(
                "1 -1 0.0 0.0 0.0\n2 -1 1.0 0.0 0.0\n3 -1 1.0 1.0 0.0\n4 -1 0.0 1.0 0.0\n"
                "5 -1 0.0 0.0 1.0\n6 -1 1.0 0.0 1.0\n7 -1 1.0 1.0 1.0\n8 -1 0.0 1.0 1.0\n"
            )
        with open(os.path.join(mesh_dir, "mesh.boundary"), "w") as f:
            f.write(
                "1 1 1 0 404 1 2 3 4\n"
                "2 2 1 0 404 5 6 7 8\n"
                "3 3 1 0 404 1 5 8 4\n"
                "4 4 1 0 404 2 6 7 3\n"
                "5 5 1 0 404 4 3 7 8\n"
                "6 6 1 0 404 1 2 6 5\n"
                "7 7 1 0 404 5 6 7 8\n"
            )
        vtu_path = os.path.join(tmpdir, "no_flux.vtu")
        with open(vtu_path, "w") as f:
            f.write(
                '<?xml version="1.0"?><VTKFile type="UnstructuredGrid"><UnstructuredGrid>'
                '<Piece NumberOfPoints="8" NumberOfCells="1">'
                '<Points><DataArray type="Float64" NumberOfComponents="3" format="ascii">'
                "0 0 0 1 0 0 1 1 0 0 1 0 0 0 1 1 0 1 1 1 1 0 1 1</DataArray></Points>"
                '<PointData><DataArray type="Float64" Name="temperature" NumberOfComponents="1" format="ascii">'
                "10 10 10 10 10 10 10 10</DataArray></PointData>"
                "</Piece></UnstructuredGrid></VTKFile>"
            )
        with pytest.raises(ValueError, match="temperature flux"):
            compute_surface_heat_transfer_from_vtu(mesh_dir, [vtu_path])


def test_surface_integration_analytic_flux_field():
    """
    Verify Q = integral(q . n) dA on a 4m x 3m x 2m box with constant flux vector
    q = (100, -50, 25) W/m^2:
      - Walls (btype 1..4) net integral = 0 W (opposite faces cancel)
      - Roof (btype 5, n=(0,+1,0), A=8): Q = -50 * 8 = -400 W
      - Floor (btype 6, n=(0,-1,0), A=8): Q = +50 * 8 = +400 W
      - Window (btype 7, n=(0,0,+1), A=6): Q = +25 * 6 = +150 W
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        mesh_dir = os.path.join(tmpdir, "mesh")
        os.makedirs(mesh_dir)
        # Box: x in [0,4], y in [0,2], z in [0,3]
        pts = [
            (0.0, 0.0, 0.0),  # 1
            (4.0, 0.0, 0.0),  # 2
            (4.0, 2.0, 0.0),  # 3
            (0.0, 2.0, 0.0),  # 4
            (0.0, 0.0, 3.0),  # 5
            (4.0, 0.0, 3.0),  # 6
            (4.0, 2.0, 3.0),  # 7
            (0.0, 2.0, 3.0),  # 8
        ]
        with open(os.path.join(mesh_dir, "mesh.nodes"), "w") as f:
            for idx, (x, y, z) in enumerate(pts, start=1):
                f.write(f"{idx} -1 {x} {y} {z}\n")
        with open(os.path.join(mesh_dir, "mesh.boundary"), "w") as f:
            f.write("1 1 1 0 404 1 2 3 4\n")  # Back z=0, A=8, n=(0,0,-1) -> q.n = -25, Q=-200
            f.write("2 2 1 0 404 5 6 7 8\n")  # Front z=3, A=8, n=(0,0,+1) -> q.n = +25, Q=+200
            f.write("3 3 1 0 404 1 5 8 4\n")  # Left x=0, A=6, n=(-1,0,0) -> q.n = -100, Q=-600
            f.write("4 4 1 0 404 2 6 7 3\n")  # Right x=4, A=6, n=(+1,0,0) -> q.n = +100, Q=+600
            f.write("5 5 1 0 404 4 3 7 8\n")  # Roof y=2, A=12, n=(0,+1,0) -> q.n = -50, Q=-600
            f.write("6 6 1 0 404 1 2 6 5\n")  # Floor y=0, A=12, n=(0,-1,0) -> q.n = +50, Q=+600
            f.write("7 7 1 0 404 5 6 7 8\n")  # Window test patch z=3, A=8 -> q.n = +25, Q=+200

        vtu_path = os.path.join(tmpdir, "case_t0001.vtu")
        pts_str = " ".join(f"{x} {y} {z}" for x, y, z in pts)
        t_str = " ".join(["20.0"] * 8)
        q_str = " ".join(["100.0 -50.0 25.0"] * 8)
        with open(vtu_path, "w") as f:
            f.write(
                '<?xml version="1.0"?><VTKFile type="UnstructuredGrid"><UnstructuredGrid>'
                '<Piece NumberOfPoints="8" NumberOfCells="1">'
                f'<Points><DataArray type="Float64" NumberOfComponents="3" format="ascii">{pts_str}</DataArray></Points>'
                "<PointData>"
                f'<DataArray type="Float64" Name="temperature" NumberOfComponents="1" format="ascii">{t_str}</DataArray>'
                f'<DataArray type="Float64" Name="temperature flux" NumberOfComponents="3" format="ascii">{q_str}</DataArray>'
                "</PointData>"
                "</Piece></UnstructuredGrid></VTKFile>"
            )

        res = compute_surface_heat_transfer_from_vtu(mesh_dir, [vtu_path])
        surfs = res["surfaces"]
        assert surfs["walls_envelope"]["area_m2"] == pytest.approx(28.0)
        assert surfs["walls_envelope"]["heat_transfer_w"] == pytest.approx(0.0)
        assert surfs["walls_envelope"]["heat_flux_w_m2"] == pytest.approx(0.0)

        assert surfs["roof_deck"]["area_m2"] == pytest.approx(12.0)
        assert surfs["roof_deck"]["heat_flux_w_m2"] == pytest.approx(-50.0)
        assert surfs["roof_deck"]["heat_transfer_w"] == pytest.approx(-600.0)

        assert surfs["floor_ground"]["area_m2"] == pytest.approx(12.0)
        assert surfs["floor_ground"]["heat_flux_w_m2"] == pytest.approx(50.0)
        assert surfs["floor_ground"]["heat_transfer_w"] == pytest.approx(600.0)

        assert surfs["windows_glazing"]["area_m2"] == pytest.approx(8.0)
        assert surfs["windows_glazing"]["heat_flux_w_m2"] == pytest.approx(25.0)
        assert surfs["windows_glazing"]["heat_transfer_w"] == pytest.approx(200.0)


@pytest.mark.parametrize(
    "location_id,climate_fn,expected_coldest_label",
    [
        ("ladakh", lambda: _get_climate_by_id("ladakh"), "04:00"),
        ("dras", lambda: _get_climate_by_id("dras"), "04:00"),
        ("bhopal", _bhopal_climate, "06:00"),
    ],
)
def test_elmer_end_to_end_ladakh_bhopal_dras(location_id, climate_fn, expected_coldest_label):
    """
    Runs actual ElmerGrid + ElmerSolver transient simulations for Ladakh, Bhopal, and Dras
    and validates all four fixes end-to-end without MySQL dependency.
    """
    climate = climate_fn()
    mats_db = get_verified_materials_catalog()
    service = ThermalSimulationService()

    design = ShelterDesign(
        id=f"reg_test_{location_id}",
        name=f"Regression {location_id.title()} Shelter",
        location_id=location_id,
        shelter_type="Community Shelter",
        length_m=4.0,
        width_m=3.0,
        height_m=2.8,
        orientation_deg=180.0,
        wall_material_id="adobe_mud",
        roof_material_id="mud_straw_timber",
        insulation_id="straw_woodwool",
        window_count=2,
        window_width_m=1.2,
        window_height_m=1.0,
        glazing_id="double_clear",
    )

    class _DummySession:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    with patch("backend.thermal_simulation.simulation_service.SessionLocal", return_value=_DummySession()), \
         patch("backend.thermal_simulation.simulation_service.crud.get_materials_dict", return_value=mats_db):
        res = service.execute_simulation(
            ThermalSimulationRunRequest(
                design=design,
                simulation_type="transient",
                initial_temp_c=16.0,
                climate_override=climate,
            )
        )

    try:
        # 1. Timestep & outdoor series alignment
        assert len(res.hourly_data) == 24
        for idx, pt in enumerate(res.hourly_data):
            expected_t_sec = (idx + 1) * 3600.0
            assert pt.time_sec == pytest.approx(expected_t_sec)
            expected_h = idx + 1
            assert pt.hour == expected_h
            assert pt.time_label == f"{expected_h:02d}:00"
            assert pt.outdoor_temp_c == pytest.approx(climate["hourly_outdoor_temp"][expected_h % 24], abs=0.05)

        # 2. Coldest-hour marker matches actual minimum outdoor temp
        coldest_idx, coldest_lbl, coldest_t = find_coldest_point(res.hourly_data)
        assert coldest_lbl == expected_coldest_label
        assert coldest_t == pytest.approx(min(climate["hourly_outdoor_temp"]), abs=0.05)
        png, ax = _capture_chart_axes(res.hourly_data)
        assert png.startswith(b"\x89PNG\r\n\x1a\n")
        assert ax.get_legend() is not None
        coldest_texts = [t for t in ax.texts if "(Coldest)" in t.get_text()]
        assert len(coldest_texts) == 1
        assert coldest_texts[0].get_text() == f"{expected_coldest_label} (Coldest)"
        assert abs(coldest_texts[0].get_position()[0] - coldest_idx) < 0.5

        # 3. Mean Indoor Temperature matches the exact chart series
        expected_mean = sum(p.indoor_temp_c for p in res.hourly_data) / len(res.hourly_data)
        assert res.mean_indoor_temp_c == pytest.approx(round(expected_mean, 2), abs=0.01)

        # 4. Mesh nodal extrema have explicit timestep metadata and are distinct from indoor probe
        n_range = res.nodal_temperature_range_c
        assert n_range["timestep_index"] == 24
        assert n_range["time_label"] == "24:00"
        assert n_range["time_sec"] == pytest.approx(86400.0)
        assert n_range["vtu_file"] == res.solver_metadata.vtu_files[-1]
        assert n_range["min_c"] <= n_range["mean_c"] <= n_range["max_c"]
        assert res.timestep_metadata["nodal_snapshot_time_label"] == "24:00"

        # 5. Surface heat-transfer breakdown consistency: Q = q_avg * A and shares sum to 100%
        assert len(res.surface_performance) == 4
        for surf in res.surface_performance:
            assert surf.flux_method == "surface_integrated_area_average"
            assert surf.area_m2 > 0.0
            expected_q = surf.heat_flux_w_m2 * surf.area_m2
            assert abs(expected_q - surf.heat_transfer_w) <= max(1.5, abs(surf.heat_transfer_w) * 0.01)
        share_sum = sum(s.heat_loss_percent for s in res.surface_performance)
        assert share_sum == pytest.approx(100.0, abs=0.4)
    finally:
        shutil.rmtree(res.solver_metadata.simulation_dir, ignore_errors=True)


def test_sub_hourly_timestep_alignment():
    """Verify time_step_sec=1800 produces aligned 30-min timestamps and interpolated outdoor temps."""
    climate = _get_climate_by_id("ladakh")
    mats_db = get_verified_materials_catalog()
    service = ThermalSimulationService()

    design = ShelterDesign(
        id="reg_test_subhourly",
        name="Sub-Hourly Test",
        location_id="ladakh",
        length_m=4.0,
        width_m=3.0,
        height_m=2.8,
        wall_material_id="adobe_mud",
        roof_material_id="mud_straw_timber",
        insulation_id="none",
        window_count=1,
        window_width_m=1.0,
        window_height_m=1.0,
        glazing_id="double_clear",
    )

    class _DummySession:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    with patch("backend.thermal_simulation.simulation_service.SessionLocal", return_value=_DummySession()), \
         patch("backend.thermal_simulation.simulation_service.crud.get_materials_dict", return_value=mats_db):
        res = service.execute_simulation(
            ThermalSimulationRunRequest(
                design=design,
                simulation_type="transient",
                time_step_sec=1800,
                duration_hours=4,
                initial_temp_c=14.0,
                climate_override=climate,
            )
        )

    try:
        assert len(res.hourly_data) == 8
        assert res.hourly_data[0].time_label == "00:30"
        assert res.hourly_data[0].time_sec == pytest.approx(1800.0)
        # 00:30 is midpoint between 00:00 (-12.0) and 01:00 (-13.5) -> -12.75°C
        assert res.hourly_data[0].outdoor_temp_c == pytest.approx(-12.75, abs=0.05)
        assert res.hourly_data[-1].time_label == "04:00"
        assert res.nodal_temperature_range_c["time_label"] == "04:00"
        assert res.nodal_temperature_range_c["timestep_index"] == 8
    finally:
        shutil.rmtree(res.solver_metadata.simulation_dir, ignore_errors=True)
