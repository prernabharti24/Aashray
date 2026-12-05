import io
import json
import urllib.error
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.database import init_db, SessionLocal
from backend import crud
from backend.main import app
from backend.models import ShelterDesign
from backend.thermal_simulation.material_properties import MaterialDataUnavailableError
from backend.thermal_simulation.simulation_models import ThermalSimulationRunRequest
from backend.thermal_simulation.simulation_service import ThermalSimulationService
from backend.seed_data import seed_database
from backend.weather_service import (
    WeatherUnavailableError,
    fetch_real_weather,
    parse_epw_content,
)


@pytest.fixture(scope="module", autouse=True)
def setup_verified_db():
    init_db()
    seed_database()


def test_verified_material_families_and_variants():
    """Verify all 8 required material families exist with distinct grade/moisture variants (no universal single value)."""
    with SessionLocal() as db:
        mats = crud.get_materials_dict(db)

    all_items = (
        mats["wall_materials"]
        + mats["roof_materials"]
        + mats["insulation_materials"]
        + mats["glazing_types"]
    )
    families = {m.get("material_family") for m in all_items if m.get("material_family")}

    required_families = {
        "RCC Concrete",
        "Stone",
        "Sun-Dried Mud Blocks",
        "Adobe",
        "Bamboo",
        "Brick",
        "Timber",
        "Thermal Insulation",
    }
    assert required_families.issubset(families), f"Missing families: {required_families - families}"

    # Distinct moisture variants of Sun-Dried Mud Blocks must NOT share a universal k-value
    mud_dry = next(m for m in all_items if m["id"] == "mud_block_dry")
    mud_humid = next(m for m in all_items if m["id"] == "mud_block_humid")
    assert mud_dry["conductivity_w_mk"] < mud_humid["conductivity_w_mk"]
    assert mud_dry["density_kg_m3"] != mud_humid["density_kg_m3"]

    # Distinct EPS density variants (16 vs 24 kg/m3)
    eps16 = next(m for m in all_items if m["id"] == "eps_50")
    eps24 = next(m for m in all_items if m["id"] == "insul_eps_24")
    assert eps16["density_kg_m3"] == 16
    assert eps24["density_kg_m3"] == 24
    assert eps16["conductivity_w_mk"] > eps24["conductivity_w_mk"]

    # Verify per-property provenance fields (source_name, reference, unit, test_conditions, verification_status)
    for prop_key in [
        "thermal_conductivity",
        "density",
        "specific_heat_capacity",
        "thermal_resistance",
        "thickness",
        "solar_absorptance",
        "thermal_absorptance",
        "moisture_properties",
        "structural_strength",
        "durability_properties",
    ]:
        rec = eps16["property_records"][prop_key]
        assert "unit" in rec
        assert "verification_status" in rec
        assert "source_name" in rec
        assert "reference" in rec
        assert "test_conditions" in rec

    assert "NIST SRD 81" in eps16["property_records"]["thermal_conductivity"]["source_name"]
    assert "BEE" in mats["wall_materials"][0]["property_records"]["thermal_conductivity"]["source_name"] or any(
        "BEE" in (m["property_records"]["thermal_conductivity"]["source_name"] or "")
        for m in mats["wall_materials"]
    )

    # Verify unavailable fields are explicitly marked unavailable (not guessed)
    assert mud_dry["property_records"]["structural_strength"]["verification_status"] == "unavailable"
    assert mud_dry["property_records"]["structural_strength"]["value"] is None


def test_custom_material_unavailable_and_verification_workflow():
    client = TestClient(app)

    # 1. Create custom material leaving conductivity & specific heat omitted -> marked unavailable
    resp = client.post(
        "/api/materials/custom",
        json={
            "id": "test_custom_mud_99",
            "name": "Test Custom Leh Mud Block",
            "material_type": "wall",
            "material_family": "Sun-Dried Mud Blocks",
            "grade_variant": "Unverified Site Soil Batch #4",
            "thickness_m": 0.30,
            "density_kg_m3": 1680,
            "source_name": "Site Soil Survey",
            "reference": "Field Sample #4",
            "test_conditions": "Air-dry",
        },
    )
    assert resp.status_code == 201, resp.text
    created = resp.json()
    assert created["verification_status"] == "pending_architect_verification"
    assert created["property_records"]["thermal_conductivity"]["verification_status"] == "unavailable"
    assert created["property_records"]["specific_heat_capacity"]["verification_status"] == "unavailable"

    # 2. Attempting to simulate with unverified material MUST fail with 422 MATERIAL_UNAVAILABLE (no silent substitution)
    sim_resp = client.post(
        "/api/thermal-simulation/run",
        json={
            "design": {
                "id": "test_unverified_mat_shelter",
                "name": "Unverified Material Test",
                "location_id": "ladakh",
                "wall_material_id": "test_custom_mud_99",
                "roof_material_id": "mud_straw_timber",
                "insulation_id": "none",
                "glazing_id": "double_clear",
            }
        },
    )
    assert sim_resp.status_code == 422
    assert sim_resp.json()["detail"]["error_code"] == "MATERIAL_UNAVAILABLE"

    # 3. Architect supplies verified conductivity & Cp + uploads technical datasheet
    v1 = client.post(
        "/api/materials/test_custom_mud_99/verify-property",
        json={
            "property_name": "thermal_conductivity",
            "value": 0.54,
            "source_name": "CBRI Roorkee Test Lab",
            "reference": "Lab Report CBRI-2026-88",
            "test_conditions": "Guarded hot plate 24°C, dry",
        },
    )
    assert v1.status_code == 200
    assert v1.json()["thermal_resistance_m2k_w"] == pytest.approx(0.30 / 0.54, rel=1e-2)

    v2 = client.post(
        "/api/materials/test_custom_mud_99/verify-property",
        json={
            "property_name": "specific_heat_capacity",
            "value": 1080,
            "source_name": "CBRI Roorkee Test Lab",
            "reference": "Lab Report CBRI-2026-88",
            "test_conditions": "Calorimetry at 25°C",
        },
    )
    assert v2.status_code == 200

    ds_resp = client.post(
        "/api/materials/test_custom_mud_99/datasheet",
        files={"file": ("cbri_soil_report.txt", b"Thermal Conductivity k=0.54 W/mK", "text/plain")},
    )
    assert ds_resp.status_code == 200
    assert ds_resp.json()["datasheet_filename"] == "cbri_soil_report.txt"

    # Cleanup test material
    with SessionLocal() as db:
        crud.delete_shelter(db, "test_unverified_mat_shelter")
        crud.delete_material(db, "test_custom_mud_99")


def _build_sample_epw() -> str:
    header = [
        "LOCATION,Shimla,HP,IND,ISHRAE2,420830,31.10,77.17,5.5,2202.0",
        "DESIGN CONDITIONS,0",
        "TYPICAL/EXTREME PERIODS,0",
        "GROUND TEMPERATURES,0",
        "HOLIDAYS/DAYLIGHT SAVINGS,No,0,0,0",
        "COMMENTS 1,Synthetic test EPW fixture",
        "COMMENTS 2,Test",
        "DATA PERIODS,1,1,Data,Sunday,1/1,1/2",
    ]
    rows = []
    # Day 1 (cold winter day: -4 to +6°C)
    for hr in range(1, 25):
        t = -4.0 + (10.0 if 9 <= hr <= 16 else 0.0)
        rh = 75 if hr < 8 else 45
        ghi = 720 if 9 <= hr <= 15 else 0
        wdir = 240
        wspd = 4.2
        cols = [
            "2014", "1", "1", str(hr), "0", "?9?9?9",
            f"{t:.1f}", "-8.0", str(rh), "78000",
            "0", "0", "0", str(ghi), "500", "120",
            "0", "0", "0", "0", str(wdir), f"{wspd:.1f}",
            "5", "5", "10", "77777", "9", "999999999",
            "0", "0.0", "0", "0", "0", "0", "0",
        ]
        rows.append(",".join(cols))
    # Day 2 (warmer day: 10 to 20°C)
    for hr in range(1, 25):
        t = 10.0 + (10.0 if 9 <= hr <= 16 else 0.0)
        cols = [
            "2014", "1", "2", str(hr), "0", "?9?9?9",
            f"{t:.1f}", "2.0", "55", "78000",
            "0", "0", "0", "850" if 9 <= hr <= 15 else "0", "600", "150",
            "0", "0", "0", "0", "180", "2.5",
            "5", "5", "10", "77777", "9", "999999999",
            "0", "0.0", "0", "0", "0", "0", "0",
        ]
        rows.append(",".join(cols))
    return "\n".join(header + rows)


def test_epw_parser_and_upload_endpoint():
    epw_text = _build_sample_epw()
    parsed = parse_epw_content(epw_text, filename="shimla_test.epw", selection_mode="peak_winter")
    assert parsed["data_type"] == "typical_meteorological"
    assert parsed["latitude"] == pytest.approx(31.10)
    assert parsed["longitude"] == pytest.approx(77.17)
    assert parsed["altitude_m"] == pytest.approx(2202.0)
    assert len(parsed["hourly_outdoor_temp"]) == 24
    assert len(parsed["hourly_relative_humidity"]) == 24
    assert len(parsed["hourly_solar_irradiance"]) == 24
    assert len(parsed["hourly_wind_speed"]) == 24
    assert len(parsed["hourly_wind_direction"]) == 24
    assert min(parsed["hourly_outdoor_temp"]) == -4.0

    # Test upload endpoint
    client = TestClient(app)
    up_resp = client.post(
        "/api/weather/upload-epw",
        files={"file": ("shimla_test.epw", epw_text.encode("utf-8"), "text/plain")},
        data={"selection_mode": "peak_summer", "save_to_db": "true"},
    )
    assert up_resp.status_code == 200, up_resp.text
    epw_clim = up_resp.json()
    assert max(epw_clim["hourly_outdoor_temp"]) == 20.0
    assert epw_clim["data_type"] == "typical_meteorological"

    with SessionLocal() as db:
        crud.delete_climate(db, epw_clim["id"])


def test_no_silent_weather_substitution_and_weather_fetch():
    service = ThermalSimulationService()
    bad_design = ShelterDesign(
        id="test_bad_loc_shelter",
        name="Unknown Location Test",
        location_id="nonexistent_city_xyz_999",
    )
    with pytest.raises(WeatherUnavailableError):
        service.execute_simulation(ThermalSimulationRunRequest(design=bad_design))

    client = TestClient(app)
    sim_resp = client.post("/api/thermal-simulation/run", json={"design": bad_design.model_dump()})
    assert sim_resp.status_code == 422
    assert sim_resp.json()["detail"]["error_code"] == "WEATHER_UNAVAILABLE"

    # Mocked real meteorological API response -> returns verified historical_observations
    fake_api_payload = {
        "elevation": 560.0,
        "hourly": {
            "temperature_2m": [18.0 + (i % 6) for i in range(24)],
            "relative_humidity_2m": [60.0 for _ in range(24)],
            "shortwave_radiation": [500.0 if 7 <= i <= 17 else 0.0 for i in range(24)],
            "wind_speed_10m": [3.2 for _ in range(24)],
            "wind_direction_10m": [210.0 for _ in range(24)],
        },
    }

    class _FakeResp:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps(fake_api_payload).encode("utf-8")

    with patch("urllib.request.urlopen", return_value=_FakeResp()):
        clim = fetch_real_weather(
            latitude=18.52,
            longitude=73.85,
            location_name="Pune",
            mode="historical",
            date="2025-01-15",
        )
        assert clim["data_type"] == "historical_observations"
        assert "ERA5" in clim["source_name"]
        assert len(clim["hourly_wind_direction"]) == 24

    # When API fails, raises WeatherUnavailableError (never random / never substitutes another city)
    with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
        with pytest.raises(WeatherUnavailableError):
            fetch_real_weather(
                latitude=18.52,
                longitude=73.85,
                location_name="Pune",
                mode="live",
            )
