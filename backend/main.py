import os
import re
# Ensure SQLAlchemy pure Python mode to avoid Windows DLL control blocking
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

from fastapi import FastAPI, HTTPException, Response, Depends, status, File, UploadFile, Form, Security, BackgroundTasks
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text

from .database import get_db, init_db
from . import crud
from .db_models import ShelterModel
from .auth_utils import generate_session_token, verify_session_token
from .models import (
    ShelterDesign,
    ComparisonResponse,
    DesignReport,
    TemperatureGraphRequest,
    ComparisonGraphRequest,
    NodalGraphRequest,
    PdfFromResultsRequest,
    ArchitectureGenerateRequest,
    OptimizationPlanRequest,
    OptimizationPlanResponse,
    HeatFluxGraphRequest,
    ThermalContourGraphRequest,
    EnvelopeTransferGraphRequest,
    FloorPlanGraphRequest,
    ChangeRecord,
    FloorPlanAnalysisResponse,
    FloorPlanSaveRequest,
    UserRegisterRequest,
    UserLoginRequest,
    UserAuthResponse,
    UserResponse,
    ProjectCreateRequest,
    ProjectUpdateRequest,
    ProjectRenameRequest,
    ProjectStatusRequest,
    ProjectSummaryResponse,
    ArchitectProfileResponse,
    CustomMaterialCreateRequest,
    MaterialPropertyVerifyRequest,
    WeatherFetchRequest,
)
from .thermal_simulation.elmer_config import detect_elmer_installation, ElmerConfigurationError
from .thermal_simulation.elmer_service import ElmerExecutionError, ensure_elmer_gui_case_files, launch_elmer_gui
from .thermal_simulation.geometry_model import build_shelter_geometry
from .thermal_simulation.optimizer import build_optimization_plan
from .thermal_simulation.material_properties import MaterialDataUnavailableError
from .thermal_simulation.simulation_models import (
    ThermalSimulationRunRequest,
    ThermalSimulationResult,
    ThermalSimulationStatusResponse,
)
from .thermal_simulation.simulation_service import ThermalSimulationService, SIMULATIONS_ROOT
from .thermal_simulation.validation import run_multilayer_analytical_validation
from .material_service import (
    build_custom_property_records,
    save_material_datasheet,
    _compute_overall_verification_status,
)
from .weather_service import (
    WeatherUnavailableError,
    parse_epw_content,
    fetch_real_weather,
    validate_climate_for_simulation,
    VALID_WEATHER_DATA_TYPES,
)
from .chart_service import (
    generate_comparison_temperature_chart,
    generate_envelope_transfer_chart,
    generate_floorplan_figure,
    generate_heat_flux_chart,
    generate_nodal_temperature_chart,
    generate_temperature_chart,
    generate_thermal_contour_chart,
)
from .pdf_report import build_five_page_pdf
from .floorplan_service import analyze_floorplan_image

app = FastAPI(
    title="AASHRAY API — Mitti Se Mausam Tak",
    description="Backend API with MySQL database for climate-responsive shelter design and thermal performance simulation (SIH26051 DRDO)",
    version="2.0.0"
)

# Enable CORS for frontend Vite development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer(auto_error=False)

def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security),
    db: Session = Depends(get_db)
):
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided."
        )
    token = credentials.credentials
    data = verify_session_token(token)
    if not data or "uid" not in data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token."
        )
    user = crud.get_user_by_id(db, data["uid"])
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Architect profile not found."
        )
    return user

def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security),
    db: Session = Depends(get_db)
):
    if not credentials or not credentials.credentials:
        return None
    token = credentials.credentials
    data = verify_session_token(token)
    if not data or "uid" not in data:
        return None
    return crud.get_user_by_id(db, data["uid"])

thermal_service = ThermalSimulationService()

@app.on_event("startup")
def startup_event():
    """
    Initializes MySQL database tables, verifies connectivity, and ensures
    verified material & meteorological reference datasets are populated.
    """
    try:
        init_db()
        from .seed_data import seed_database
        from .database import SessionLocal
        with SessionLocal() as db:
            climates = crud.get_climates(db)
            mats = crud.get_materials_dict(db)
            total_mats = sum(len(v) for v in mats.values())
            needs_upgrade = (
                not climates
                or total_mats < 20
                or any(c.get("hourly_relative_humidity") is None for c in climates if c.get("id") in ("ladakh", "dras", "jaisalmer", "delhi", "shillong"))
                or any(m.get("property_records") is None for m in mats.get("wall_materials", [])[:3])
            )
            if needs_upgrade:
                print("Synchronizing verified engineering material & meteorological reference database...")
                seed_database()
            else:
                print(f"MySQL connected. {len(climates)} climates & {total_mats} verified materials in aashray_db.")
    except Exception as e:
        print(f"Database startup warning: {e}")

@app.get("/")
def root():
    return {
        "app": "AASHRAY",
        "subtitle": "Mitti Se Mausam Tak",
        "tagline": "Design a shelter for its climate.",
        "status": "online",
        "database": "MySQL",
        "version": "2.0.0"
    }

@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"disconnected: {str(e)}"
    return {
        "status": "ok",
        "database": "MySQL",
        "db_status": db_status,
        "timestamp": "2026-09-28T12:00:00Z"
    }

# ==========================================
# CLIMATES (CRUD in MySQL)
# ==========================================

@app.get("/api/climates", response_model=List[Dict[str, Any]])
def get_climates(db: Session = Depends(get_db)):
    """SELECT all climate records from MySQL."""
    try:
        return crud.get_climates(db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error fetching climates: {str(e)}")

@app.get("/api/climates/{climate_id}", response_model=Dict[str, Any])
def get_climate(climate_id: str, db: Session = Depends(get_db)):
    """SELECT a single climate record from MySQL by ID."""
    try:
        clim = crud.get_climate_by_id(db, climate_id)
        if not clim:
            raise HTTPException(status_code=404, detail="Climate not found")
        return clim
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error retrieving climate: {str(e)}")

@app.post("/api/climates", status_code=status.HTTP_201_CREATED)
def create_climate(climate_data: Dict[str, Any], db: Session = Depends(get_db)):
    """INSERT a new climate record into MySQL."""
    try:
        climate = crud.create_climate(db, climate_data)
        return {"id": climate.id, "name": climate.name, "region": climate.region}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error creating climate: {str(e)}")

@app.put("/api/climates/{climate_id}")
def update_climate_put(climate_id: str, data: Dict[str, Any], db: Session = Depends(get_db)):
    """PUT / full update a climate record in MySQL."""
    try:
        updated = crud.update_climate(db, climate_id, data)
        if not updated:
            raise HTTPException(status_code=404, detail="Climate not found for update")
        return crud.get_climate_by_id(db, climate_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error updating climate: {str(e)}")

@app.patch("/api/climates/{climate_id}")
def update_climate_patch(climate_id: str, data: Dict[str, Any], db: Session = Depends(get_db)):
    """PATCH / partial update a climate record in MySQL."""
    try:
        updated = crud.update_climate(db, climate_id, data)
        if not updated:
            raise HTTPException(status_code=404, detail="Climate not found for update")
        return crud.get_climate_by_id(db, climate_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error updating climate: {str(e)}")

@app.delete("/api/climates/{climate_id}")
def delete_climate(climate_id: str, db: Session = Depends(get_db)):
    """DELETE a climate record from MySQL."""
    try:
        success = crud.delete_climate(db, climate_id)
        if not success:
            raise HTTPException(status_code=404, detail="Climate not found for deletion")
        return {"status": "deleted", "climate_id": climate_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error deleting climate: {str(e)}")


# ==========================================
# REAL WEATHER & ENERGYPLUS EPW ENDPOINTS
# ==========================================

@app.post("/api/weather/fetch")
def fetch_weather_endpoint(req: WeatherFetchRequest, db: Session = Depends(get_db)):
    """
    Retrieves real meteorological observations (historical ERA5 or live forecast)
    for the exact shelter coordinates. Never returns random data or substitutes
    another location's weather.
    """
    try:
        climate_data = fetch_real_weather(
            latitude=req.latitude,
            longitude=req.longitude,
            location_name=req.location_name,
            region=req.region or "",
            altitude_m=req.altitude_m,
            mode=req.mode,
            date=req.date,
            location_id=req.location_id,
        )
        if req.save_to_db:
            crud.create_climate(db, climate_data)
        return climate_data
    except WeatherUnavailableError as e:
        raise HTTPException(
            status_code=422,
            detail={
                "error_code": "WEATHER_UNAVAILABLE",
                "message": str(e),
                "requires_epw_upload": True,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Weather retrieval error: {str(e)}")


@app.post("/api/weather/upload-epw")
async def upload_epw_weather(
    file: UploadFile = File(...),
    selection_mode: str = Form("peak_winter"),
    month: Optional[int] = Form(None),
    day: Optional[int] = Form(None),
    save_to_db: bool = Form(True),
    db: Session = Depends(get_db),
):
    """
    Parses an EnergyPlus Weather (.epw) file uploaded by the user, extracts real
    hourly environmental parameters (Dry Bulb Temp, RH, GHI/DNI/DHI, Wind Speed,
    Wind Direction), and persists it as a verified meteorological dataset.
    """
    fname = file.filename or "weather.epw"
    if not fname.lower().endswith(".epw"):
        raise HTTPException(status_code=400, detail="Please upload a valid EnergyPlus .epw weather file.")

    try:
        raw_bytes = await file.read()
        epw_text = raw_bytes.decode("utf-8", errors="replace")
        climate_data = parse_epw_content(
            epw_text,
            filename=fname,
            month=month,
            day=day,
            selection_mode=selection_mode,
        )
        if save_to_db:
            crud.create_climate(db, climate_data)
        return climate_data
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"EPW parsing error: {str(e)}")


@app.post("/api/weather/import-verified")
def import_verified_weather(climate_data: Dict[str, Any], db: Session = Depends(get_db)):
    """
    Imports verified hourly meteorological observations supplied by the user/architect
    when external APIs and EPW files are unavailable.
    """
    data_type = climate_data.get("data_type")
    if data_type not in VALID_WEATHER_DATA_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"data_type must be one of {sorted(VALID_WEATHER_DATA_TYPES)}.",
        )
    if not climate_data.get("source_name") or not climate_data.get("source_reference"):
        raise HTTPException(
            status_code=400,
            detail="source_name and source_reference are required for verified weather data.",
        )
    climate_data["verification_status"] = "verified"
    try:
        validate_climate_for_simulation(climate_data, climate_data.get("id", "custom_weather"))
        crud.create_climate(db, climate_data)
        return climate_data
    except WeatherUnavailableError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error importing verified weather: {str(e)}")

# ==========================================
# MATERIALS (CRUD in MySQL)
# ==========================================

@app.get("/api/materials", response_model=Dict[str, Any])
def get_materials(db: Session = Depends(get_db)):
    """SELECT all materials from MySQL, grouped by type."""
    try:
        return crud.get_materials_dict(db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error fetching materials: {str(e)}")


@app.get("/api/materials/families")
def get_material_families(db: Session = Depends(get_db)):
    """Returns supported material families and variant counts."""
    try:
        grouped = crud.get_materials_dict(db)
        families: Dict[str, Dict[str, Any]] = {}
        for group_key, items in grouped.items():
            for item in items:
                fam = item.get("material_family") or "Other"
                if fam == "None":
                    continue
                entry = families.setdefault(fam, {"family": fam, "count": 0, "roles": set(), "verified_count": 0})
                entry["count"] += 1
                entry["roles"].add(group_key)
                if item.get("verification_status") in ("verified", "partial"):
                    entry["verified_count"] += 1
        return [
            {
                "family": v["family"],
                "count": v["count"],
                "roles": sorted(list(v["roles"])),
                "verified_count": v["verified_count"],
            }
            for v in sorted(families.values(), key=lambda x: x["family"])
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error listing families: {str(e)}")


@app.post("/api/materials/custom", status_code=status.HTTP_201_CREATED)
def create_custom_material(
    req: CustomMaterialCreateRequest,
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    """
    Creates a custom material grade/variant in MySQL with per-property provenance.
    Any missing property is explicitly stored as verification_status='unavailable'
    until the architect supplies a verified value or uploads a datasheet.
    """
    import re as _re
    import uuid as _uuid

    payload = req.model_dump()
    slug = _re.sub(r"[^a-z0-9]+", "_", req.name.lower()).strip("_")[:24] or "custom"
    mat_id = req.id or f"custom_{slug}_{_uuid.uuid4().hex[:6]}"
    payload["id"] = mat_id

    records = build_custom_property_records(payload)
    overall_status = _compute_overall_verification_status(records, req.material_type)

    r_val = req.thermal_resistance_m2k_w
    if r_val is None and req.thickness_m and req.conductivity_w_mk and req.conductivity_w_mk > 0:
        r_val = round(req.thickness_m / req.conductivity_w_mk, 4)

    u_val_m2k = None
    if r_val and r_val > 0 and req.material_type in ("wall", "roof"):
        r_films = 0.17 if req.material_type == "wall" else 0.14
        u_val_m2k = round(1.0 / (r_val + r_films), 2)

    data_to_save = {
        **payload,
        "category": req.material_family.lower().replace(" ", "_"),
        "thermal_resistance_m2k_w": r_val,
        "u_value_w_m2k": u_val_m2k,
        "emissivity": req.thermal_absorptance,
        "property_records": records,
        "verification_status": overall_status,
        "uploaded_by_user_id": user.id if user else None,
    }
    try:
        mat = crud.create_material(db, data_to_save, material_type=req.material_type)
        return crud.material_model_to_dict(mat)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error creating custom material: {str(e)}")


@app.post("/api/materials/{material_id}/verify-property")
def verify_material_property(
    material_id: str,
    req: MaterialPropertyVerifyRequest,
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    """
    Allows an architect to supply a verified engineering value (with source name,
    reference, and test conditions) for an unavailable or site-specific material property.
    """
    mat = crud.get_material_by_id(db, material_id)
    if not mat:
        raise HTTPException(status_code=404, detail="Material not found")

    if not req.source_name.strip() or not req.reference.strip():
        raise HTTPException(status_code=400, detail="source_name and reference are required to verify a property.")

    records = dict(mat.property_records or {})
    prop_key = req.property_name.strip()

    prop_to_column = {
        "thermal_conductivity": ("conductivity_w_mk", "W/mK", float),
        "density": ("density_kg_m3", "kg/m³", float),
        "specific_heat_capacity": ("specific_heat_j_kgk", "J/kgK", float),
        "thickness": ("thickness_m", "m", float),
        "thermal_resistance": ("thermal_resistance_m2k_w", "m²K/W", float),
        "solar_absorptance": ("solar_absorptance", "dimensionless (0-1)", float),
        "thermal_absorptance": ("thermal_absorptance", "dimensionless (0-1)", float),
        "thermal_transmittance": ("u_value", "W/m²K", float),
        "solar_heat_gain_coefficient": ("shgc", "dimensionless (0-1)", float),
        "moisture_properties": ("moisture_properties", "vapour mu / MC %", None),
        "structural_strength": ("structural_strength", "MPa", None),
        "durability_properties": ("durability_properties", "engineering class", None),
    }

    if prop_key not in prop_to_column:
        raise HTTPException(status_code=400, detail=f"Unsupported property_name '{prop_key}'.")

    col_name, default_unit, caster = prop_to_column[prop_key]
    parsed_val = caster(req.value) if caster is not None else req.value

    records[prop_key] = {
        "value": parsed_val,
        "unit": req.unit or default_unit,
        "source_name": req.source_name.strip(),
        "reference": req.reference.strip(),
        "test_conditions": req.test_conditions.strip(),
        "verification_status": "user_verified",
        "verified_by": user.email if user else "Architect",
        "notes": req.notes,
    }

    patch: Dict[str, Any] = {col_name: parsed_val}
    if prop_key == "thermal_absorptance":
        patch["emissivity"] = parsed_val

    # Recompute derived thermal resistance & U-value when thickness or conductivity changes
    new_thick = parsed_val if col_name == "thickness_m" else mat.thickness_m
    new_cond = parsed_val if col_name == "conductivity_w_mk" else mat.conductivity_w_mk
    if col_name in ("thickness_m", "conductivity_w_mk") and new_thick and new_cond and new_cond > 0:
        r_calc = round(float(new_thick) / float(new_cond), 4)
        patch["thermal_resistance_m2k_w"] = r_calc
        records["thermal_resistance"] = {
            "value": r_calc,
            "unit": "m²K/W",
            "source_name": req.source_name.strip(),
            "reference": f"Derived R = d/k ({req.reference.strip()})",
            "test_conditions": req.test_conditions.strip(),
            "verification_status": "user_verified",
            "verified_by": user.email if user else "Architect",
        }
        if mat.material_type in ("wall", "roof"):
            r_films = 0.17 if mat.material_type == "wall" else 0.14
            patch["u_value_w_m2k"] = round(1.0 / (r_calc + r_films), 2)

    patch["property_records"] = records
    patch["verification_status"] = _compute_overall_verification_status(records, mat.material_type)

    updated = crud.update_material(db, material_id, patch)
    return crud.material_model_to_dict(updated)


@app.post("/api/materials/{material_id}/datasheet")
async def upload_material_datasheet(
    material_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    """
    Uploads a manufacturer technical datasheet or lab test report (PDF, PNG, JPG, CSV, TXT)
    and links it to the material record for verification traceability.
    """
    mat = crud.get_material_by_id(db, material_id)
    if not mat:
        raise HTTPException(status_code=404, detail="Material not found")

    allowed_exts = (".pdf", ".png", ".jpg", ".jpeg", ".csv", ".txt")
    fname = file.filename or "datasheet.pdf"
    if not any(fname.lower().endswith(ext) for ext in allowed_exts):
        raise HTTPException(
            status_code=400,
            detail="Unsupported datasheet format. Upload PDF, PNG, JPG, CSV, or TXT.",
        )

    file_bytes = await file.read()
    saved = save_material_datasheet(material_id, fname, file_bytes)
    updated = crud.update_material(
        db,
        material_id,
        {
            "datasheet_filename": saved["datasheet_filename"],
            "datasheet_path": saved["datasheet_path"],
            "uploaded_by_user_id": user.id if user else mat.uploaded_by_user_id,
        },
    )
    res = crud.material_model_to_dict(updated)
    res["extracted_preview"] = saved["extracted_preview"]
    return res

@app.get("/api/materials/{material_id}")
def get_material(material_id: str, db: Session = Depends(get_db)):
    """SELECT a single material from MySQL by ID."""
    try:
        mat = crud.get_material_by_id(db, material_id)
        if not mat:
            raise HTTPException(status_code=404, detail="Material not found")
        return crud.material_model_to_dict(mat)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error retrieving material: {str(e)}")

@app.post("/api/materials", status_code=status.HTTP_201_CREATED)
def create_material(data: Dict[str, Any], db: Session = Depends(get_db)):
    """INSERT a new material record into MySQL."""
    try:
        mat = crud.create_material(db, data)
        return crud.material_model_to_dict(mat)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error creating material: {str(e)}")

@app.put("/api/materials/{material_id}")
def update_material_put(material_id: str, data: Dict[str, Any], db: Session = Depends(get_db)):
    """PUT / full update a material record in MySQL."""
    try:
        mat = crud.update_material(db, material_id, data)
        if not mat:
            raise HTTPException(status_code=404, detail="Material not found for update")
        return crud.material_model_to_dict(mat)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error updating material: {str(e)}")

@app.patch("/api/materials/{material_id}")
def update_material_patch(material_id: str, data: Dict[str, Any], db: Session = Depends(get_db)):
    """PATCH / partial update a material record in MySQL."""
    try:
        mat = crud.update_material(db, material_id, data)
        if not mat:
            raise HTTPException(status_code=404, detail="Material not found for update")
        return crud.material_model_to_dict(mat)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error updating material: {str(e)}")

@app.delete("/api/materials/{material_id}")
def delete_material(material_id: str, db: Session = Depends(get_db)):
    """DELETE a material record from MySQL."""
    try:
        success = crud.delete_material(db, material_id)
        if not success:
            raise HTTPException(status_code=404, detail="Material not found for deletion")
        return {"status": "deleted", "material_id": material_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error deleting material: {str(e)}")

# ==========================================
# SHELTERS (CRUD in MySQL)
# ==========================================

@app.get("/api/default-shelter", response_model=ShelterDesign)
def get_default_shelter(db: Session = Depends(get_db)):
    try:
        return crud.get_default_shelter(db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error fetching default shelter: {str(e)}")

@app.get("/api/shelters", response_model=List[ShelterDesign])
def list_shelters(
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """SELECT shelter records from MySQL. If authenticated, returns only the user's shelters. If unauthenticated, returns only unowned/demo shelters."""
    try:
        if user:
            # Authenticated: return only this user's shelters
            return [crud.shelter_model_to_schema(s) for s in
                    db.query(ShelterModel).filter(ShelterModel.user_id == user.id).all()]
        # Unauthenticated: return only unowned/legacy shelters (user_id is NULL)
        return [crud.shelter_model_to_schema(s) for s in
                db.query(ShelterModel).filter(ShelterModel.user_id.is_(None)).all()]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error retrieving shelters: {str(e)}")

@app.get("/api/shelters/{shelter_id}", response_model=ShelterDesign)
def get_shelter(
    shelter_id: str,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """SELECT a single shelter record from MySQL. Enforces ownership if shelter has an owner."""
    try:
        shelter = crud.get_shelter_by_id(db, shelter_id)
        if not shelter:
            raise HTTPException(status_code=404, detail="Shelter not found")
        # Ownership check: if shelter has a user_id, only that user can access it
        if shelter.user_id:
            if not user or user.id != shelter.user_id:
                raise HTTPException(
                    status_code=403,
                    detail="Access denied: This shelter belongs to another user."
                )
        return shelter
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error retrieving shelter: {str(e)}")

@app.post("/api/shelters", response_model=ShelterDesign, status_code=status.HTTP_201_CREATED)
def create_shelter(
    shelter: ShelterDesign,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """INSERT a new shelter record into MySQL. Associates with authenticated user; never trusts frontend user_id."""
    try:
        # Always use the authenticated user's ID from the token - never trust frontend user_id
        if user:
            shelter.user_id = user.id
        else:
            shelter.user_id = None  # anonymous / legacy
        return crud.create_shelter(db, shelter)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error creating shelter: {str(e)}")

@app.put("/api/shelters/{shelter_id}", response_model=ShelterDesign)
def update_shelter(
    shelter_id: str,
    patch_data: Dict[str, Any],
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """UPDATE an existing shelter record in MySQL (PUT). Enforces ownership."""
    try:
        shelter_model = db.query(ShelterModel).filter(ShelterModel.id == shelter_id).first()
        if not shelter_model:
            raise HTTPException(status_code=404, detail="Shelter not found for update")
        if shelter_model.user_id and (not user or user.id != shelter_model.user_id):
            raise HTTPException(status_code=403, detail="Access denied: You do not own this shelter.")
        # Strip user_id from patch_data to prevent ownership hijacking
        patch_data.pop("user_id", None)
        updated = crud.update_shelter(db, shelter_id, patch_data)
        return updated
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error updating shelter: {str(e)}")

@app.patch("/api/shelters/{shelter_id}", response_model=ShelterDesign)
def patch_shelter(
    shelter_id: str,
    patch_data: Dict[str, Any],
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """Partially UPDATE an existing shelter record in MySQL (PATCH). Enforces ownership."""
    try:
        shelter_model = db.query(ShelterModel).filter(ShelterModel.id == shelter_id).first()
        if not shelter_model:
            raise HTTPException(status_code=404, detail="Shelter not found for update")
        if shelter_model.user_id and (not user or user.id != shelter_model.user_id):
            raise HTTPException(status_code=403, detail="Access denied: You do not own this shelter.")
        patch_data.pop("user_id", None)
        updated = crud.update_shelter(db, shelter_id, patch_data)
        return updated
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error updating shelter: {str(e)}")

@app.delete("/api/shelters/{shelter_id}")
def delete_shelter(
    shelter_id: str,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """DELETE a shelter record and its associated simulations/reports from MySQL. Enforces ownership."""
    try:
        shelter_model = db.query(ShelterModel).filter(ShelterModel.id == shelter_id).first()
        if not shelter_model:
            raise HTTPException(status_code=404, detail="Shelter not found for deletion")
        if shelter_model.user_id and (not user or user.id != shelter_model.user_id):
            raise HTTPException(status_code=403, detail="Access denied: You do not own this shelter.")
        success = crud.delete_shelter(db, shelter_id)
        if not success:
            raise HTTPException(status_code=404, detail="Shelter not found for deletion")
        return {"status": "deleted", "shelter_id": shelter_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error deleting shelter: {str(e)}")

# ==========================================
# ELMER FEM THERMAL SIMULATION & RECOMMENDATION (PERSIST TO MySQL)
# ==========================================

@app.get("/api/thermal-simulation/health")
def get_elmer_health():
    """Verifies ElmerSolver, ElmerGrid, and ElmerGUI availability on the host."""
    cfg = detect_elmer_installation(verify_execution=True)
    return cfg.to_dict()


@app.post("/api/thermal-simulation/validate-1d")
async def validate_elmer_1d_analytical():
    """Runs real ElmerSolver on the 1D 2-layer Brick+Concrete benchmark and checks analytical agreement."""
    try:
        return await run_in_threadpool(run_multilayer_analytical_validation)
    except ElmerConfigurationError as e:
        raise HTTPException(status_code=503, detail={"error_code": "ELMER_NOT_CONFIGURED", "message": str(e)})
    except ElmerExecutionError as e:
        raise HTTPException(status_code=500, detail={"error_code": "ELMER_EXECUTION_FAILED", "message": str(e)})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Validation error: {str(e)}")


@app.post("/api/thermal-simulation/run")
@app.post("/api/simulate")
async def run_thermal_simulation(
    req: ThermalSimulationRunRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    """
    Executes a real Elmer FEM (ElmerGrid + ElmerSolver Heat Equation) thermal simulation.
    Supports synchronous non-blocking threadpool execution (default) or background queued
    execution (run_in_background=True).
    """
    try:
        # Always use authenticated user's ID from token - never trust frontend user_id
        if user:
            req.design.user_id = user.id
        else:
            req.design.user_id = None

        # Check ownership if shelter already exists
        existing_shelter = db.query(ShelterModel).filter(ShelterModel.id == req.design.id).first()
        if existing_shelter and existing_shelter.user_id:
            if not user or user.id != existing_shelter.user_id:
                raise HTTPException(
                    status_code=403,
                    detail="Access denied: This shelter belongs to another user.",
                )

        # Ensure climate exists & is verified before creating shelter FK or launching Elmer
        if req.climate_override:
            validate_climate_for_simulation(req.climate_override, req.design.location_id)
            if not crud.get_climate_by_id(db, req.design.location_id):
                override_copy = dict(req.climate_override)
                override_copy["id"] = req.design.location_id
                crud.create_climate(db, override_copy)
        else:
            existing_clim = crud.get_climate_by_id(db, req.design.location_id)
            validate_climate_for_simulation(existing_clim, req.design.location_id)

        # Persist/update shelter design record in MySQL
        crud.create_shelter(db, req.design)

        if req.run_in_background:
            sim_id = thermal_service.create_queued_job(req, user_id=user.id if user else None, db=db)
            background_tasks.add_task(thermal_service.run_background, sim_id, req, user.id if user else None)
            return {
                "simulation_id": sim_id,
                "shelter_id": req.design.id,
                "simulation_type": req.simulation_type,
                "status": "queued",
                "message": "Elmer FEM simulation queued in background.",
            }

        result = await run_in_threadpool(
            thermal_service.execute_simulation,
            req,
            None,
            user.id if user else None,
            db,
        )
        return result
    except HTTPException:
        raise
    except WeatherUnavailableError as e:
        raise HTTPException(
            status_code=422,
            detail={"error_code": "WEATHER_UNAVAILABLE", "message": str(e), "requires_epw_upload": True},
        )
    except MaterialDataUnavailableError as e:
        raise HTTPException(
            status_code=422,
            detail={
                "error_code": "MATERIAL_UNAVAILABLE",
                "message": str(e),
                "missing_properties": e.missing_properties,
            },
        )
    except ElmerConfigurationError as e:
        raise HTTPException(
            status_code=503,
            detail={"error_code": "ELMER_NOT_CONFIGURED", "message": str(e)},
        )
    except ElmerExecutionError as e:
        raise HTTPException(
            status_code=500,
            detail={"error_code": "ELMER_EXECUTION_FAILED", "message": str(e)},
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Elmer simulation error: {str(e)}")


def _verify_shelter_ownership(
    db: Session,
    shelter_id: str,
    user,
    require_exists: bool = False,
) -> Optional[ShelterModel]:
    """Single reusable shelter ownership check (404 if missing when required, 401/403 if unauthorized)."""
    shelter = db.query(ShelterModel).filter(ShelterModel.id == shelter_id).first()
    if not shelter:
        if require_exists:
            raise HTTPException(status_code=404, detail="Shelter not found")
        return None
    if shelter.user_id:
        if not user:
            raise HTTPException(status_code=401, detail="Authentication required to access this shelter.")
        if str(user.id) != str(shelter.user_id):
            raise HTTPException(status_code=403, detail="Access denied: You do not own this shelter.")
    return shelter


def _assert_simulation_access(db: Session, simulation_id: str, user) -> None:
    """Enforces ownership on simulation records and their parent shelters."""
    rec = crud.get_thermal_simulation_by_id(db, simulation_id)
    owner_id = rec.user_id if rec else None
    shelter_id = rec.shelter_id if rec else None
    if not shelter_id:
        st = thermal_service.get_job_status(simulation_id, db=db)
        if st:
            shelter_id = st.shelter_id
    if not owner_id and shelter_id:
        sh = db.query(ShelterModel).filter(ShelterModel.id == shelter_id).first()
        if sh:
            owner_id = sh.user_id
    if owner_id:
        if not user:
            raise HTTPException(status_code=401, detail="Authentication required to access this simulation.")
        if str(user.id) != str(owner_id):
            raise HTTPException(status_code=403, detail="Access denied: You do not own this simulation.")


@app.get("/api/thermal-simulation/{simulation_id}")
def get_thermal_simulation(
    simulation_id: str,
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    """Returns simulation status, MySQL metadata, and parsed results if completed."""
    _assert_simulation_access(db, simulation_id, user)
    rec = crud.get_thermal_simulation_by_id(db, simulation_id)
    status_obj = thermal_service.get_job_status(simulation_id, db=db)
    if not rec and not status_obj:
        raise HTTPException(status_code=404, detail="Thermal simulation not found")
    res = thermal_service.get_job_result(simulation_id, db=db)
    return {
        "simulation_id": simulation_id,
        "status": status_obj.status if status_obj else (rec.simulation_status if rec else "unknown"),
        "progress_stage": status_obj.progress_stage if status_obj else None,
        "error_message": status_obj.error_message if status_obj else None,
        "simulation_type": rec.simulation_type if rec else (status_obj.simulation_type if status_obj else None),
        "shelter_id": rec.shelter_id if rec else (status_obj.shelter_id if status_obj else None),
        "weather_conditions": rec.weather_conditions if rec else None,
        "material_configuration": rec.material_configuration if rec else None,
        "created_at": str(rec.created_at) if rec and rec.created_at else None,
        "completed_at": str(rec.completed_at) if rec and rec.completed_at else None,
        "results": res.model_dump() if res else None,
    }


@app.get("/api/thermal-simulation/{simulation_id}/status", response_model=ThermalSimulationStatusResponse)
def get_thermal_simulation_status(
    simulation_id: str,
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    _assert_simulation_access(db, simulation_id, user)
    status_obj = thermal_service.get_job_status(simulation_id, db=db)
    if not status_obj:
        raise HTTPException(status_code=404, detail="Thermal simulation not found")
    return status_obj


@app.get("/api/thermal-simulation/{simulation_id}/results", response_model=ThermalSimulationResult)
def get_thermal_simulation_results(
    simulation_id: str,
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    _assert_simulation_access(db, simulation_id, user)
    res = thermal_service.get_job_result(simulation_id, db=db)
    if not res:
        status_obj = thermal_service.get_job_status(simulation_id, db=db)
        if not status_obj:
            raise HTTPException(status_code=404, detail="Thermal simulation not found")
        if status_obj.status == "failed":
            raise HTTPException(status_code=500, detail=status_obj.error_message or "Elmer simulation failed")
        raise HTTPException(status_code=409, detail=f"Simulation is still {status_obj.status}")
    return res


@app.get("/api/thermal-simulation/{simulation_id}/download")
def download_thermal_simulation_artifact(
    simulation_id: str,
    artifact: str = "vtu",
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    """Downloads real Elmer FEM artifacts: vtu | scalars | sif | log | json."""
    _assert_simulation_access(db, simulation_id, user)
    if "/" in simulation_id or "\\" in simulation_id or ".." in simulation_id:
        raise HTTPException(status_code=400, detail="Invalid simulation_id")
    sim_dir = os.path.join(SIMULATIONS_ROOT, simulation_id)
    if not os.path.isdir(sim_dir):
        rec = crud.get_thermal_simulation_by_id(db, simulation_id)
        if not rec or not rec.result_location:
            raise HTTPException(status_code=404, detail="Simulation artifacts directory not found")
        sim_dir = os.path.dirname(rec.result_location)

    if artifact == "vtu":
        results_dir = os.path.join(sim_dir, "results")
        vtus = sorted(f for f in os.listdir(results_dir) if f.endswith(".vtu")) if os.path.isdir(results_dir) else []
        if not vtus:
            raise HTTPException(status_code=404, detail="VTU output file not found")
        path = os.path.join(results_dir, vtus[-1])
        return FileResponse(path, filename=f"{simulation_id}_{vtus[-1]}", media_type="application/xml")
    if artifact == "scalars":
        path = os.path.join(sim_dir, "results", "scalars.dat")
        if not os.path.isfile(path):
            raise HTTPException(status_code=404, detail="scalars.dat not found")
        return FileResponse(path, filename=f"{simulation_id}_scalars.dat", media_type="text/plain")
    if artifact == "sif":
        path = os.path.join(sim_dir, "shelter.sif")
        if not os.path.isfile(path):
            raise HTTPException(status_code=404, detail="shelter.sif not found")
        return FileResponse(path, filename=f"{simulation_id}_shelter.sif", media_type="text/plain")
    if artifact == "log":
        path = os.path.join(sim_dir, "elmer_solver.log")
        if not os.path.isfile(path):
            raise HTTPException(status_code=404, detail="elmer_solver.log not found")
        return FileResponse(path, filename=f"{simulation_id}_elmer_solver.log", media_type="text/plain")
    if artifact == "json":
        path = os.path.join(sim_dir, "elmer_result.json")
        if not os.path.isfile(path):
            raise HTTPException(status_code=404, detail="elmer_result.json not found")
        return FileResponse(path, filename=f"{simulation_id}_result.json", media_type="application/json")
    raise HTTPException(status_code=400, detail="Unsupported artifact type. Use vtu, scalars, sif, log, or json.")


def _simulation_case_dir(simulation_id: str) -> str:
    """Resolve a generated Elmer case directory without allowing path traversal."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", simulation_id):
        raise HTTPException(status_code=400, detail="Invalid simulation_id")
    root = os.path.abspath(SIMULATIONS_ROOT)
    sim_dir = os.path.abspath(os.path.join(root, simulation_id))
    if os.path.normcase(sim_dir) != os.path.normcase(os.path.join(root, simulation_id)):
        raise HTTPException(status_code=400, detail="Invalid simulation_id")
    if not os.path.isdir(sim_dir):
        raise HTTPException(status_code=404, detail="Simulation artifacts directory not found")
    return sim_dir


@app.get("/api/thermal-simulation/{simulation_id}/case-manifest")
def thermal_simulation_case_manifest(
    simulation_id: str,
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    """Absolute paths of the ElmerGrid input, mesh directory, and VTU results for one real case."""
    _assert_simulation_access(db, simulation_id, user)
    sim_dir = _simulation_case_dir(simulation_id)
    results_dir = os.path.join(sim_dir, "results")
    vtu_names = sorted(f for f in os.listdir(results_dir) if f.endswith(".vtu")) if os.path.isdir(results_dir) else []
    return {
        "simulation_id": simulation_id,
        "simulation_dir": sim_dir,
        "grd_path": os.path.join(sim_dir, "shelter_mesh.grd"),
        "mesh_dir": os.path.join(sim_dir, "shelter_mesh"),
        "mesh_header": os.path.join(sim_dir, "shelter_mesh", "mesh.header"),
        "mesh_nodes": os.path.join(sim_dir, "shelter_mesh", "mesh.nodes"),
        "mesh_elements": os.path.join(sim_dir, "shelter_mesh", "mesh.elements"),
        "result_json": os.path.join(sim_dir, "elmer_result.json"),
        "vtu_files": [os.path.join(results_dir, name) for name in vtu_names],
    }


@app.get("/api/thermal-simulation/{simulation_id}/case-file")
def thermal_simulation_case_file(
    simulation_id: str,
    name: str,
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    """Serves one generated case file so the Three.js viewer and download panel can read real Elmer artifacts."""
    _assert_simulation_access(db, simulation_id, user)
    sim_dir = _simulation_case_dir(simulation_id)
    allowed = {
        "shelter_mesh.grd": os.path.join(sim_dir, "shelter_mesh.grd"),
        "mesh.header": os.path.join(sim_dir, "shelter_mesh", "mesh.header"),
        "mesh.nodes": os.path.join(sim_dir, "shelter_mesh", "mesh.nodes"),
        "mesh.elements": os.path.join(sim_dir, "shelter_mesh", "mesh.elements"),
        "mesh.boundary": os.path.join(sim_dir, "shelter_mesh", "mesh.boundary"),
        "shelter.sif": os.path.join(sim_dir, "shelter.sif"),
        "case.sif": os.path.join(sim_dir, "case.sif"),
        "ELMERSOLVER_STARTINFO": os.path.join(sim_dir, "ELMERSOLVER_STARTINFO"),
        "elmer_solver.log": os.path.join(sim_dir, "elmer_solver.log"),
        "elmer_grid.log": os.path.join(sim_dir, "elmer_grid.log"),
        "elmer_result.json": os.path.join(sim_dir, "elmer_result.json"),
        "geometry.json": os.path.join(sim_dir, "geometry.json"),
        "simulation_metadata.json": os.path.join(sim_dir, "simulation_metadata.json"),
    }
    if name in allowed:
        path = allowed[name]
        media = "application/json" if name.endswith(".json") else "text/plain"
    elif re.fullmatch(r"case_t\d{4}\.vtu", name or ""):
        path = os.path.join(sim_dir, "results", name)
        media = "application/xml"
    else:
        raise HTTPException(status_code=400, detail="Unsupported case file")
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail=f"Case file not found: {name}")
    return FileResponse(path, filename=name, media_type=media)


@app.get("/api/thermal-simulation/{simulation_id}/artifacts")
def thermal_simulation_artifacts(
    simulation_id: str,
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    """Ensures case.sif / ELMERSOLVER_STARTINFO exist and returns full artifact manifest for ElmerGUI inspection."""
    _assert_simulation_access(db, simulation_id, user)
    sim_dir = _simulation_case_dir(simulation_id)
    files = ensure_elmer_gui_case_files(sim_dir)
    cfg = detect_elmer_installation(verify_execution=False)
    meta = None
    meta_path = os.path.join(sim_dir, "simulation_metadata.json")
    if os.path.isfile(meta_path):
        import json as _json
        with open(meta_path, "r", encoding="utf-8") as mf:
            meta = _json.load(mf)
    return {
        "simulation_id": simulation_id,
        "elmer_gui_available": cfg.gui_available,
        "elmer_gui_path": cfg.gui_path,
        "files": files,
        "metadata": meta,
    }


@app.post("/api/thermal-simulation/{simulation_id}/open-gui")
def open_simulation_in_elmer_gui(
    simulation_id: str,
    db: Session = Depends(get_db),
    user=Depends(get_optional_current_user),
):
    """
    Launches the actual installed ElmerGUI desktop executable with this simulation's
    case directory (containing shelter_mesh, shelter_mesh.grd, case.sif, ELMERSOLVER_STARTINFO).
    Never fakes an Elmer interface and honestly states that CLI ElmerSolver performed the solve.
    """
    _assert_simulation_access(db, simulation_id, user)
    sim_dir = _simulation_case_dir(simulation_id)
    try:
        return launch_elmer_gui(sim_dir)
    except ElmerConfigurationError as e:
        raise HTTPException(status_code=503, detail={"error_code": "ELMER_GUI_NOT_FOUND", "message": str(e)})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to launch ElmerGUI: {str(e)}")


# ==========================================
# PARAMETRIC ARCHITECTURE & OPTIMIZATION WORKFLOW APIs
# ==========================================

@app.post("/api/architecture/generate")
def generate_architecture_geometry(req: ArchitectureGenerateRequest, db: Session = Depends(get_db)):
    """
    Generates the canonical parametric architectural geometry JSON used identically by:
      - Current / Modified 2D Floor Plan (SVG + PDF)
      - Current / Modified 3D Model (Three.js + PDF)
      - Elmer FEM mesh metadata
    """
    mats_db = crud.get_materials_dict(db)

    def _thick(grp: str, mid: str, default: float) -> float:
        m = next((x for x in mats_db.get(grp, []) if x.get("id") == mid), None)
        if m and m.get("thickness_m") is not None:
            return float(m["thickness_m"])
        return default

    wall_t = req.wall_thickness_m if req.wall_thickness_m is not None else _thick("wall_materials", req.design.wall_material_id, 0.23)
    roof_t = req.roof_thickness_m if req.roof_thickness_m is not None else _thick("roof_materials", req.design.roof_material_id, 0.15)
    ins_t = (
        0.0
        if req.design.insulation_id in (None, "", "none")
        else (req.insulation_thickness_m if req.insulation_thickness_m is not None else _thick("insulation_materials", req.design.insulation_id, 0.05))
    )
    geom = build_shelter_geometry(
        design=req.design,
        wall_thickness_m=wall_t,
        roof_thickness_m=roof_t,
        floor_thickness_m=req.floor_thickness_m,
        insulation_thickness_m=ins_t,
        design_version=req.design_version,
    )
    return geom


@app.post("/api/optimization/plan", response_model=OptimizationPlanResponse)
def create_optimization_plan(
    req: OptimizationPlanRequest,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user),
):
    """
    Builds a transparent climate-specific optimization plan (geometry, materials, orientation, openings)
    from verified climate data + current Elmer simulation results without overwriting the original design.
    """
    import hashlib as _hl
    import json as _json
    import uuid as _uuid

    _verify_shelter_ownership(db, req.design.id, user, require_exists=False)

    climate = req.climate_override or crud.get_climate_by_id(db, req.design.location_id)
    validate_climate_for_simulation(climate, req.design.location_id)
    materials_db = crud.get_materials_dict(db)

    cur_elmer = None
    if req.initial_simulation_id:
        cur_elmer = thermal_service.get_job_result(req.initial_simulation_id, db=db)
    if cur_elmer is None:
        latest = crud.get_latest_thermal_simulation_by_shelter(db, req.design.id, design_version="current")
        if latest:
            cur_elmer = thermal_service.get_job_result(latest.simulation_id, db=db)

    mat_perf = cur_elmer.material_performance if cur_elmer else []
    plan = build_optimization_plan(
        design=req.design,
        climate=climate,
        material_performance=mat_perf,
        materials_db=materials_db,
    )

    def _thick(grp: str, mid: str, default: float) -> float:
        m = next((x for x in materials_db.get(grp, []) if x.get("id") == mid), None)
        if m and m.get("thickness_m") is not None:
            return float(m["thickness_m"])
        return default

    cur_wall_t = (cur_elmer.geometry.get("parameters", {}).get("wall_thickness_m") if cur_elmer else None) or _thick("wall_materials", req.design.wall_material_id, 0.23)
    cur_roof_t = (cur_elmer.geometry.get("parameters", {}).get("roof_thickness_m") if cur_elmer else None) or _thick("roof_materials", req.design.roof_material_id, 0.15)
    cur_ins_t = (cur_elmer.geometry.get("parameters", {}).get("insulation_thickness_m") if cur_elmer else None) or (
        0.0 if req.design.insulation_id in (None, "", "none") else _thick("insulation_materials", req.design.insulation_id, 0.05)
    )
    cur_geom = (cur_elmer.geometry if cur_elmer and cur_elmer.geometry.get("envelope") else None) or build_shelter_geometry(
        req.design, cur_wall_t, cur_roof_t, 0.15, cur_ins_t, design_version="current"
    )

    opt_design = ShelterDesign(**plan["optimized_design"])
    ov = plan["thickness_overrides"]
    opt_wall_t = ov.get("wall_thickness_m", _thick("wall_materials", opt_design.wall_material_id, cur_wall_t))
    opt_roof_t = ov.get("roof_thickness_m", _thick("roof_materials", opt_design.roof_material_id, cur_roof_t))
    opt_ins_t = 0.0 if opt_design.insulation_id in (None, "", "none") else ov.get("insulation_thickness_m", _thick("insulation_materials", opt_design.insulation_id, 0.06))
    opt_geom = build_shelter_geometry(
        opt_design, opt_wall_t, opt_roof_t, 0.15, opt_ins_t, design_version="optimized"
    )

    climate_blob = _json.dumps(
        {
            "id": climate.get("id"),
            "hourly_outdoor_temp": climate.get("hourly_outdoor_temp"),
            "hourly_solar_irradiance": climate.get("hourly_solar_irradiance"),
            "hourly_wind_speed": climate.get("hourly_wind_speed"),
        },
        sort_keys=True,
        default=str,
    )
    c_hash = _hl.sha256(climate_blob.encode("utf-8")).hexdigest()[:16]
    run_id = f"opt_{_uuid.uuid4().hex[:12]}"

    # Persist original geometry & draft optimization run without overwriting original shelter
    try:
        if db.query(ShelterModel).filter(ShelterModel.id == req.design.id).first():
            crud.update_shelter(db, req.design.id, {
                "geometry_config": cur_geom,
                "optimized_geometry_config": opt_geom,
            })
            crud.save_optimization_run(db, {
                "id": run_id,
                "shelter_id": req.design.id,
                "user_id": user.id if user else req.design.user_id,
                "status": "pending",
                "engine": "elmer_fem",
                "progress_stage": "Optimization plan generated (awaiting optimized Elmer simulation)",
                "initial_simulation_id": cur_elmer.simulation_id if cur_elmer else None,
                "climate_dataset_id": str(climate.get("id") or req.design.location_id),
                "climate_dataset_hash": c_hash,
                "climate_regime": plan["climate_regime"],
                "objective_name": plan["climate_regime_label"],
                "recommendation_status": "pending",
                "changes_json": plan["change_records"],
                "reasoning_json": plan["reasons"],
                "current_design_json": req.design.model_dump(),
                "optimized_design_json": opt_design.model_dump(),
                "current_geometry_json": cur_geom,
                "optimized_geometry_json": opt_geom,
                "thickness_overrides_json": ov,
            })
    except Exception:
        pass

    return OptimizationPlanResponse(
        optimization_run_id=run_id,
        shelter_id=req.design.id,
        initial_simulation_id=cur_elmer.simulation_id if cur_elmer else None,
        climate_dataset_id=str(climate.get("id") or req.design.location_id),
        climate_dataset_hash=c_hash,
        climate_regime=plan["climate_regime"],
        objective_name=plan["climate_regime_label"],
        current_design=req.design,
        optimized_design=opt_design,
        current_geometry=cur_geom,
        optimized_geometry=opt_geom,
        thickness_overrides=ov,
        change_records=[ChangeRecord(**c) for c in plan["change_records"]],
        architectural_reasoning=plan["reasons"],
        is_cold=plan["is_cold"],
    )


@app.post("/api/optimization/compare", response_model=ComparisonResponse)
async def compare_two_elmer_runs(
    payload: Dict[str, Any],
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user),
):
    """
    Produces a verified ComparisonResponse from two already-completed Elmer FEM simulation IDs.
    Enforces ownership, identical climate dataset hash, and aligned timestamps.
    """
    design_raw = payload.get("design")
    initial_sim_id = payload.get("initial_simulation_id")
    optimized_sim_id = payload.get("optimized_simulation_id")
    if not design_raw or not initial_sim_id or not optimized_sim_id:
        raise HTTPException(
            status_code=400,
            detail="Both initial_simulation_id and optimized_simulation_id (plus design) are required for verified comparison.",
        )
    if initial_sim_id == optimized_sim_id:
        raise HTTPException(
            status_code=400,
            detail="Baseline and optimized simulation IDs must be distinct Elmer runs.",
        )
    design = ShelterDesign(**design_raw)
    _verify_shelter_ownership(db, design.id, user, require_exists=False)
    try:
        return await run_in_threadpool(
            thermal_service.generate_elmer_recommendation,
            design,
            db,
            initial_sim_id,
            optimized_sim_id,
        )
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.get("/api/simulations/{sim_id}")
def get_simulation(
    sim_id: str,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """SELECT simulation result from MySQL. Validates access through associated shelter."""
    try:
        sim = crud.get_simulation_by_id(db, sim_id)
        if not sim:
            raise HTTPException(status_code=404, detail="Simulation not found")
        
        # Verify access through associated shelter
        shelter = db.query(ShelterModel).filter(ShelterModel.id == sim.shelter_id).first()
        if shelter and shelter.user_id:
            if not user or user.id != shelter.user_id:
                raise HTTPException(status_code=403, detail="Access denied: You do not own the shelter for this simulation.")

        return {
            "id": sim.id,
            "shelter_id": sim.shelter_id,
            "engine_used": sim.engine_used,
            "mean_indoor_temp": sim.mean_indoor_temp,
            "min_indoor_temp": sim.min_indoor_temp,
            "max_indoor_temp": sim.max_indoor_temp,
            "temp_at_2am": sim.temp_at_2am,
            "total_heat_loss_kwh": sim.total_heat_loss_kwh,
            "total_solar_gain_kwh": sim.total_solar_gain_kwh,
            "comfort_verdict": sim.comfort_verdict,
            "created_at": str(sim.created_at)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error retrieving simulation: {str(e)}")

@app.delete("/api/simulations/{sim_id}")
def delete_simulation(
    sim_id: str,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """DELETE simulation result from MySQL. Validates access through associated shelter."""
    try:
        sim = crud.get_simulation_by_id(db, sim_id)
        if not sim:
            raise HTTPException(status_code=404, detail="Simulation not found for deletion")

        shelter = db.query(ShelterModel).filter(ShelterModel.id == sim.shelter_id).first()
        if shelter and shelter.user_id:
            if not user or user.id != shelter.user_id:
                raise HTTPException(status_code=403, detail="Access denied: You do not own the shelter for this simulation.")

        success = crud.delete_simulation(db, sim_id)
        if not success:
            raise HTTPException(status_code=404, detail="Simulation not found for deletion")
        return {"status": "deleted", "simulation_id": sim_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error deleting simulation: {str(e)}")

@app.post("/api/recommend", response_model=ComparisonResponse)
async def get_recommendation(
    design: ShelterDesign,
    initial_simulation_id: Optional[str] = None,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    try:
        if user:
            design.user_id = user.id
        else:
            design.user_id = None

        existing = db.query(ShelterModel).filter(ShelterModel.id == design.id).first()
        if existing and existing.user_id:
            if not user or user.id != existing.user_id:
                raise HTTPException(status_code=403, detail="Access denied: You do not own this shelter.")

        existing_clim = crud.get_climate_by_id(db, design.location_id)
        validate_climate_for_simulation(existing_clim, design.location_id)

        # Save base shelter design in MySQL
        crud.create_shelter(db, design)

        comparison = await run_in_threadpool(
            thermal_service.generate_elmer_recommendation,
            design,
            db,
            initial_simulation_id,
        )

        comparison.recommended_design.user_id = user.id if user else None

        # Save recommended shelter design in MySQL
        crud.create_shelter(db, comparison.recommended_design)
        return comparison
    except HTTPException:
        raise
    except WeatherUnavailableError as e:
        raise HTTPException(
            status_code=422,
            detail={"error_code": "WEATHER_UNAVAILABLE", "message": str(e), "requires_epw_upload": True},
        )
    except MaterialDataUnavailableError as e:
        raise HTTPException(
            status_code=422,
            detail={"error_code": "MATERIAL_UNAVAILABLE", "message": str(e), "missing_properties": e.missing_properties},
        )
    except ElmerConfigurationError as e:
        raise HTTPException(status_code=503, detail={"error_code": "ELMER_NOT_CONFIGURED", "message": str(e)})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Recommendation error: {str(e)}")


@app.post("/api/report", response_model=DesignReport)
async def generate_report(
    design: ShelterDesign,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    try:
        if user:
            design.user_id = user.id
        else:
            design.user_id = None

        existing = db.query(ShelterModel).filter(ShelterModel.id == design.id).first()
        if existing and existing.user_id:
            if not user or user.id != existing.user_id:
                raise HTTPException(status_code=403, detail="Access denied: You do not own this shelter.")

        existing_clim = crud.get_climate_by_id(db, design.location_id)
        validate_climate_for_simulation(existing_clim, design.location_id)

        # Save shelter design in MySQL
        crud.create_shelter(db, design)
        report = await run_in_threadpool(thermal_service.generate_elmer_report, design, db)
        crud.save_report(db, report, design.id)
        return report
    except HTTPException:
        raise
    except WeatherUnavailableError as e:
        raise HTTPException(
            status_code=422,
            detail={"error_code": "WEATHER_UNAVAILABLE", "message": str(e), "requires_epw_upload": True},
        )
    except MaterialDataUnavailableError as e:
        raise HTTPException(
            status_code=422,
            detail={"error_code": "MATERIAL_UNAVAILABLE", "message": str(e), "missing_properties": e.missing_properties},
        )
    except ElmerConfigurationError as e:
        raise HTTPException(status_code=503, detail={"error_code": "ELMER_NOT_CONFIGURED", "message": str(e)})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Report generation error: {str(e)}")

@app.get("/api/reports/{report_id}")
def get_report(
    report_id: str,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """SELECT design report from MySQL. Validates access through associated shelter."""
    try:
        report = crud.get_report_by_id(db, report_id)
        if not report:
            raise HTTPException(status_code=404, detail="Report not found")

        shelter = db.query(ShelterModel).filter(ShelterModel.id == report.shelter_id).first()
        if shelter and shelter.user_id:
            if not user or user.id != shelter.user_id:
                raise HTTPException(status_code=403, detail="Access denied: You do not own the shelter for this report.")

        return {
            "id": report.id,
            "shelter_id": report.shelter_id,
            "title": report.title,
            "generated_at": report.generated_at,
            "report_data": report.report_data,
            "created_at": str(report.created_at)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error retrieving report: {str(e)}")

@app.delete("/api/reports/{report_id}")
def delete_report(
    report_id: str,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """DELETE design report from MySQL. Validates access through associated shelter."""
    try:
        report = crud.get_report_by_id(db, report_id)
        if not report:
            raise HTTPException(status_code=404, detail="Report not found for deletion")

        shelter = db.query(ShelterModel).filter(ShelterModel.id == report.shelter_id).first()
        if shelter and shelter.user_id:
            if not user or user.id != shelter.user_id:
                raise HTTPException(status_code=403, detail="Access denied: You do not own the shelter for this report.")

        success = crud.delete_report(db, report_id)
        if not success:
            raise HTTPException(status_code=404, detail="Report not found for deletion")
        return {"status": "deleted", "report_id": report_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error deleting report: {str(e)}")

# ==========================================
# AUTHENTICATION & REGISTRATION (MySQL)
# ==========================================

import re

EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
@app.post("/api/auth/signup", status_code=status.HTTP_201_CREATED)
def register_user(req: UserRegisterRequest, db: Session = Depends(get_db)):
    """
    Registers a new user into MySQL with secure password hashing.
    """
    # 1. Validation
    name = req.fullName.strip() if req.fullName else ""
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Full name must be at least 2 characters.")

    email = req.email.strip().lower() if req.email else ""
    if not EMAIL_REGEX.match(email):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")

    if not req.password or len(req.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters long.")

    if req.confirmPassword is not None and req.password != req.confirmPassword:
        raise HTTPException(status_code=400, detail="Passwords do not match.")

    # 2. Check if email already exists
    existing = crud.get_user_by_email(db, email)
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    # 3. Create user in MySQL
    try:
        user = crud.create_user(db, {
            "name": name,
            "email": email,
            "password": req.password,
            "role": req.role or "architect"
        })
        token = generate_session_token(user.id, user.email)
        return {
            "status": "success",
            "message": "Account created successfully! You can now log in.",
            "token": token,
            "user": {
                "id": user.id,
                "email": user.email,
                "name": user.name,
                "role": user.role
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        err_msg = str(e).lower()
        if "duplicate" in err_msg or "unique" in err_msg:
            raise HTTPException(status_code=400, detail="An account with this email already exists.")
        raise HTTPException(status_code=500, detail="Database registration failed. Please try again.")

@app.post("/api/auth/login")
def login_user(req: UserLoginRequest, db: Session = Depends(get_db)):
    """
    Authenticates user credentials against MySQL.
    """
    email = req.email.strip().lower() if req.email else ""
    if not email or not req.password:
        raise HTTPException(status_code=400, detail="Email and password are required.")

    user = crud.authenticate_user(db, email, req.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials. Please check your email and password."
        )

    token = generate_session_token(user.id, user.email)
    return {
        "status": "success",
        "message": "Login successful!",
        "token": token,
        "user": {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "role": user.role
        }
    }

# ==========================================
# ARCHITECT WORKSPACE ENDPOINTS (MySQL)
# ==========================================

@app.get("/api/auth/me", response_model=ArchitectProfileResponse)
def get_current_architect_profile(
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns the authenticated architect's profile information and project statistics.
    """
    counts = crud.get_user_project_counts(db, current_user.id)
    return ArchitectProfileResponse(
        id=current_user.id,
        email=current_user.email,
        name=current_user.name,
        role=current_user.role or "architect",
        total_projects=counts["total"],
        in_progress_projects=counts["in_progress"],
        completed_projects=counts["completed"],
        created_at=str(current_user.created_at) if current_user.created_at else None
    )

@app.get("/api/workspace/projects", response_model=List[ProjectSummaryResponse])
def get_architect_projects(
    status: Optional[str] = None,
    search: Optional[str] = None,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retrieve all projects belonging ONLY to the currently logged-in architect.
    Supports status filter ('in_progress', 'completed') and text search.
    """
    try:
        return crud.get_user_projects(db, current_user.id, status=status, search=search)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error fetching workspace projects: {str(e)}")

@app.post("/api/workspace/projects", response_model=ProjectSummaryResponse, status_code=status.HTTP_201_CREATED)
def create_architect_project(
    req: ProjectCreateRequest,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Creates a new shelter design project in MySQL under the authenticated architect's account.
    """
    try:
        proj_data = req.model_dump()
        project = crud.create_user_project(db, current_user.id, proj_data)
        return crud.shelter_model_to_summary(project, db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error creating project: {str(e)}")

@app.get("/api/workspace/projects/{project_id}")
def get_architect_project(
    project_id: str,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retrieves a single project by ID, verifying that it belongs to the logged-in architect.
    One architect cannot view another architect's project.
    """
    project = crud.get_shelter_by_id(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id and project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied: You do not have permission to view this project.")

    db_proj = crud.get_user_project_by_id(db, project_id, current_user.id) or db.query(ShelterModel).filter(ShelterModel.id == project_id).first()
    summary = crud.shelter_model_to_summary(db_proj, db)
    latest_elmer = crud.get_latest_thermal_simulation_by_shelter(db, project_id)
    elmer_data = None
    if latest_elmer:
        res_obj = thermal_service.get_job_result(latest_elmer.simulation_id, db=db)
        if res_obj:
            elmer_data = res_obj.model_dump()

    latest_sim = crud.get_latest_simulation_by_shelter(db, project_id) if elmer_data is None else None
    sim_data = None
    if elmer_data:
        sim_data = thermal_service.to_comparison_simulation_result(ThermalSimulationResult(**elmer_data)).model_dump()
    elif latest_sim:
        sim_data = {
            "id": latest_sim.id,
            "engine_used": latest_sim.engine_used,
            "mean_indoor_temp": latest_sim.mean_indoor_temp,
            "min_indoor_temp": latest_sim.min_indoor_temp,
            "max_indoor_temp": latest_sim.max_indoor_temp,
            "temp_at_2am": latest_sim.temp_at_2am,
            "outdoor_temp_at_2am": latest_sim.outdoor_temp_at_2am,
            "total_heat_loss_kwh": latest_sim.total_heat_loss_kwh,
            "peak_heat_loss_kw": latest_sim.peak_heat_loss_kw,
            "total_solar_gain_kwh": latest_sim.total_solar_gain_kwh,
            "thermal_damping_ratio": latest_sim.thermal_damping_ratio,
            "thermal_lag_hours": latest_sim.thermal_lag_hours,
            "comfort_verdict": latest_sim.comfort_verdict,
            "hourly_data": latest_sim.hourly_data,
            "heat_loss_breakdown": latest_sim.heat_loss_breakdown,
            "design_suggestions": latest_sim.design_suggestions
        }
    return {
        "project": summary,
        "design": project.model_dump(),
        "latest_simulation": sim_data,
        "latest_thermal_simulation": elmer_data,
    }

@app.put("/api/workspace/projects/{project_id}", response_model=ProjectSummaryResponse)
def update_architect_project(
    project_id: str,
    req: ProjectUpdateRequest,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Updates an existing project in MySQL, ensuring the logged-in architect owns it.
    """
    existing = crud.get_user_project_by_id(db, project_id, current_user.id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found or access denied")
    try:
        updated = crud.update_user_project(db, project_id, current_user.id, req.model_dump(exclude_unset=True))
        return crud.shelter_model_to_summary(updated, db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error updating project: {str(e)}")

@app.patch("/api/workspace/projects/{project_id}/status", response_model=ProjectSummaryResponse)
def update_architect_project_status(
    project_id: str,
    req: ProjectStatusRequest,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Updates status of a project (e.g. 'in_progress' <-> 'completed') in MySQL.
    """
    existing = crud.get_user_project_by_id(db, project_id, current_user.id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found or access denied")
    if req.status not in ["in_progress", "completed"]:
        raise HTTPException(status_code=400, detail="Status must be either 'in_progress' or 'completed'")
    try:
        updated = crud.update_user_project(db, project_id, current_user.id, {"status": req.status})
        return crud.shelter_model_to_summary(updated, db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error updating project status: {str(e)}")

@app.patch("/api/workspace/projects/{project_id}/rename", response_model=ProjectSummaryResponse)
def rename_architect_project(
    project_id: str,
    req: ProjectRenameRequest,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Renames a project in MySQL, ensuring the logged-in architect owns it.
    """
    existing = crud.get_user_project_by_id(db, project_id, current_user.id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found or access denied")
    if not req.name.strip():
        raise HTTPException(status_code=400, detail="Project name cannot be empty")
    try:
        updated = crud.update_user_project(db, project_id, current_user.id, {"name": req.name.strip()})
        return crud.shelter_model_to_summary(updated, db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error renaming project: {str(e)}")

@app.delete("/api/workspace/projects/{project_id}")
def delete_architect_project(
    project_id: str,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Deletes a project from MySQL after ownership confirmation.
    """
    existing = crud.get_user_project_by_id(db, project_id, current_user.id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found or access denied")
    try:
        crud.delete_user_project(db, project_id, current_user.id)
        return {"status": "deleted", "project_id": project_id, "message": "Project successfully deleted."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error deleting project: {str(e)}")

# ==========================================
# USERS (CRUD in MySQL)
# ==========================================

@app.post("/api/users", status_code=status.HTTP_201_CREATED)
def create_user(user_data: Dict[str, Any], db: Session = Depends(get_db)):
    """INSERT user profile into MySQL."""
    email = user_data.get("email", "").strip().lower()
    if email:
        existing = crud.get_user_by_email(db, email)
        if existing:
            raise HTTPException(status_code=400, detail="An account with this email already exists.")
    try:
        user = crud.create_user(db, user_data)
        return {"id": user.id, "email": user.email, "name": user.name, "role": user.role}
    except HTTPException:
        raise
    except Exception as e:
        err_msg = str(e).lower()
        if "duplicate" in err_msg or "unique" in err_msg:
            raise HTTPException(status_code=400, detail="An account with this email already exists.")
        raise HTTPException(status_code=500, detail="Database error creating user.")

@app.get("/api/users/{user_id}")
def get_user(user_id: str, db: Session = Depends(get_db)):
    """SELECT user profile from MySQL."""
    try:
        user = crud.get_user_by_id(db, user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return {"id": user.id, "email": user.email, "name": user.name, "role": user.role}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error retrieving user: {str(e)}")

@app.put("/api/users/{user_id}")
def update_user_put(user_id: str, data: Dict[str, Any], db: Session = Depends(get_db)):
    """PUT / full update a user profile in MySQL."""
    try:
        user = crud.update_user(db, user_id, data)
        if not user:
            raise HTTPException(status_code=404, detail="User not found for update")
        return {"id": user.id, "email": user.email, "name": user.name, "role": user.role}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error updating user: {str(e)}")

@app.patch("/api/users/{user_id}")
def update_user_patch(user_id: str, data: Dict[str, Any], db: Session = Depends(get_db)):
    """PATCH / partial update a user profile in MySQL."""
    try:
        user = crud.update_user(db, user_id, data)
        if not user:
            raise HTTPException(status_code=404, detail="User not found for update")
        return {"id": user.id, "email": user.email, "name": user.name, "role": user.role}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error updating user: {str(e)}")

@app.delete("/api/users/{user_id}")
def delete_user(user_id: str, db: Session = Depends(get_db)):
    """DELETE user profile from MySQL."""
    try:
        success = crud.delete_user(db, user_id)
        if not success:
            raise HTTPException(status_code=404, detail="User not found for deletion")
        return {"status": "deleted", "user_id": user_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error deleting user: {str(e)}")

# ==========================================
# MATPLOTLIB GRAPH ENDPOINTS
# ==========================================

@app.post("/api/report/pdf")
def render_report_pdf(req: PdfFromResultsRequest, db: Session = Depends(get_db)):
    """
    Renders a five-page PDF engineering dossier from real Elmer results and geometry.
    Does not invent an optimized curve when comparison is omitted.
    """
    engine = req.simulation_result.engine_used or ""
    if "Elmer" not in engine:
        raise HTTPException(
            status_code=422,
            detail="PDF report requires an Elmer FEM result. A reduced-order series will not be substituted.",
        )
    materials_db = req.materials_db or crud.get_materials_dict(db)
    climate_info = req.climate_info or crud.get_climate_by_id(db, req.design.location_id) or {}
    try:
        pdf_bytes = build_five_page_pdf(
            design=req.design,
            climate_info=climate_info,
            simulation_result=req.simulation_result,
            comparison=req.comparison,
            nodal_samples=req.nodal_samples,
            current_geometry=req.current_geometry,
            optimized_geometry=req.optimized_geometry,
            current_thermal_result=req.current_thermal_result,
            optimized_thermal_result=req.optimized_thermal_result,
            materials_db=materials_db,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="aashray-elmer-report.pdf"'},
    )


@app.post("/api/graph/heat-flux")
def get_heat_flux_graph(req: HeatFluxGraphRequest):
    try:
        image_bytes = generate_heat_flux_chart(req.hourly_data, req.optimized_hourly_data, req.title)
        return Response(content=image_bytes, media_type="image/png")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Heat flux graph error: {str(e)}")


@app.post("/api/graph/thermal-contour")
def get_thermal_contour_graph(req: ThermalContourGraphRequest):
    try:
        image_bytes = generate_thermal_contour_chart(
            req.samples,
            geometry=req.geometry,
            time_label=req.time_label,
            title=req.title,
            plane=req.plane,
        )
        return Response(content=image_bytes, media_type="image/png")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Thermal contour graph error: {str(e)}")


@app.post("/api/graph/envelope-transfer")
def get_envelope_transfer_graph(req: EnvelopeTransferGraphRequest):
    try:
        image_bytes = generate_envelope_transfer_chart(req.current_surfaces, req.optimized_surfaces)
        return Response(content=image_bytes, media_type="image/png")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Envelope transfer graph error: {str(e)}")


@app.post("/api/graph/floorplan")
def get_floorplan_graph(req: FloorPlanGraphRequest):
    try:
        image_bytes = generate_floorplan_figure(req.geometry, req.title)
        return Response(content=image_bytes, media_type="image/png")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Floor plan render error: {str(e)}")


@app.post("/api/graph/comparison")
def get_comparison_graph(req: ComparisonGraphRequest):
    try:
        image_bytes = generate_comparison_temperature_chart(req.initial_hourly, req.optimized_hourly)
        return Response(content=image_bytes, media_type="image/png")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Graph generation error: {str(e)}")


@app.post("/api/graph/nodal-temperature")
def get_nodal_temperature_graph(req: NodalGraphRequest):
    try:
        image_bytes = generate_nodal_temperature_chart(req.samples)
        return Response(content=image_bytes, media_type="image/png")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Graph generation error: {str(e)}")


@app.post("/api/graph/temperature")
def get_temperature_graph(req: TemperatureGraphRequest):
    try:
        image_bytes = generate_temperature_chart(req.hourly_data)
        return Response(content=image_bytes, media_type="image/png")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Graph generation error: {str(e)}")

@app.get("/api/graph/temperature")
def get_default_temperature_graph(location_id: Optional[str] = None, db: Session = Depends(get_db)):
    try:
        design = crud.get_default_shelter(db)
        if location_id:
            design.location_id = location_id
        res = thermal_service.execute_simulation(
            ThermalSimulationRunRequest(design=design, simulation_type="transient"),
            db=db,
        )
        image_bytes = generate_temperature_chart(res.hourly_data)
        return Response(content=image_bytes, media_type="image/png")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Graph generation error: {str(e)}")

# ==========================================
# FLOOR PLAN UPLOAD, COMPUTER VISION & MYSQL PERSISTENCE
# ==========================================

@app.post("/api/floorplan/analyze", response_model=FloorPlanAnalysisResponse)
async def analyze_floorplan(
    file: UploadFile = File(...),
    reference_length_m: Optional[float] = Form(None),
    reference_pixel_span: Optional[float] = Form(None),
    scale_ratio: Optional[str] = Form(None),
    ceiling_height_m: Optional[float] = Form(2.8),
    shelter_id: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """
    Accepts PNG, JPG, JPEG, or PDF floor plans.
    Uses OpenCV and deterministic Computer Vision (no AI/ML models).
    Extracts structural walls, architectural envelope, and pixel dimensions.
    Calibrates to real-world meters proportionally upon user reference or scale.
    Associates with the given shelter_id (must be owned by authenticated user).
    Persists analysis record into MySQL.
    """
    allowed_extensions = ('.png', '.jpg', '.jpeg', '.pdf')
    filename = file.filename or "floorplan.png"
    if not any(filename.lower().endswith(ext) for ext in allowed_extensions):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Please upload PNG, JPG, JPEG, or PDF floor plans."
        )

    # Validate shelter ownership if shelter_id provided
    if shelter_id:
        shelter_model = db.query(ShelterModel).filter(ShelterModel.id == shelter_id).first()
        if shelter_model and shelter_model.user_id:
            if not user or user.id != shelter_model.user_id:
                raise HTTPException(
                    status_code=403,
                    detail="Access denied: This shelter belongs to another user."
                )

    try:
        file_bytes = await file.read()
        if not file_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        analysis = analyze_floorplan_image(
            file_bytes=file_bytes,
            filename=filename,
            reference_length_m=reference_length_m,
            reference_pixel_span=reference_pixel_span,
            scale_ratio=scale_ratio
        )

        # Persist floor plan analysis to MySQL database
        fp_record = crud.create_floorplan(db, {
            "filename": filename,
            "shelter_id": shelter_id,
            "image_width_px": analysis.get("image_width"),
            "image_height_px": analysis.get("image_height"),
            "detected_pixel_length": analysis.get("pixel_length"),
            "detected_pixel_width": analysis.get("pixel_width"),
            "calibrated_length_m": analysis.get("length_m"),
            "calibrated_width_m": analysis.get("width_m"),
            "ceiling_height_m": ceiling_height_m or 2.8,
            "detection_status": "calibrated" if analysis.get("has_dimensions") else "uncalibrated",
            "scale_ratio": scale_ratio,
            "reference_measurement_m": reference_length_m
        })
        analysis["floorplan_id"] = fp_record.id
        analysis["shelter_id"] = shelter_id

        return analysis
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Floor plan processing error: {str(e)}")

@app.get("/api/shelters/{shelter_id}/floorplans")
def get_shelter_floorplans(
    shelter_id: str,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """SELECT all floor plan records for a specific shelter (revisions). Enforces ownership."""
    shelter = db.query(ShelterModel).filter(ShelterModel.id == shelter_id).first()
    if not shelter:
        raise HTTPException(status_code=404, detail="Shelter not found")
    if shelter.user_id:
        if not user or user.id != shelter.user_id:
            raise HTTPException(status_code=403, detail="Access denied: You do not own this shelter.")
    
    fps = crud.get_floorplans_by_shelter_id(db, shelter_id)
    return [
        {
            "id": fp.id,
            "shelter_id": fp.shelter_id,
            "filename": fp.filename,
            "detected_pixel_length": fp.detected_pixel_length,
            "detected_pixel_width": fp.detected_pixel_width,
            "calibrated_length_m": fp.calibrated_length_m,
            "calibrated_width_m": fp.calibrated_width_m,
            "ceiling_height_m": fp.ceiling_height_m,
            "user_corrected_length_m": fp.user_corrected_length_m,
            "user_corrected_width_m": fp.user_corrected_width_m,
            "user_corrected_height_m": fp.user_corrected_height_m,
            "detection_status": fp.detection_status,
            "scale_ratio": fp.scale_ratio,
            "created_at": str(fp.created_at)
        }
        for fp in fps
    ]

@app.post("/api/floorplan/save-measurements")
def save_floorplan_measurements(
    req: FloorPlanSaveRequest,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """
    Updates MySQL floor plan record with user-corrected length, width, and ceiling height.
    Enforces ownership through associated shelter.
    """
    try:
        fp = crud.get_floorplan_by_id(db, req.floorplan_id)
        if not fp:
            raise HTTPException(status_code=404, detail="Floor plan record not found in MySQL")

        if fp.shelter_id:
            shelter = db.query(ShelterModel).filter(ShelterModel.id == fp.shelter_id).first()
            if shelter and shelter.user_id:
                if not user or user.id != shelter.user_id:
                    raise HTTPException(status_code=403, detail="Access denied: You do not own the shelter for this floor plan.")

        data = {
            "user_corrected_length_m": req.user_corrected_length_m,
            "user_corrected_width_m": req.user_corrected_width_m,
            "user_corrected_height_m": req.ceiling_height_m,
            "ceiling_height_m": req.ceiling_height_m,
            "detection_status": "user_confirmed"
        }
        updated = crud.update_floorplan(db, req.floorplan_id, data)
        return {
            "status": "saved",
            "floorplan_id": updated.id,
            "shelter_id": updated.shelter_id,
            "user_corrected_length_m": updated.user_corrected_length_m,
            "user_corrected_width_m": updated.user_corrected_width_m,
            "ceiling_height_m": updated.ceiling_height_m
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error saving measurements: {str(e)}")

@app.get("/api/floorplans")
def list_floorplans(
    shelter_id: Optional[str] = None,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """SELECT floor plan records from MySQL. Optional shelter_id filter with ownership check."""
    try:
        query = db.query(crud.FloorPlanModel)
        if shelter_id:
            shelter = db.query(ShelterModel).filter(ShelterModel.id == shelter_id).first()
            if shelter and shelter.user_id:
                if not user or user.id != shelter.user_id:
                    raise HTTPException(status_code=403, detail="Access denied: You do not own this shelter.")
            query = query.filter(crud.FloorPlanModel.shelter_id == shelter_id)
        rows = query.order_by(crud.FloorPlanModel.created_at.desc()).all()
        return [
            {
                "id": r.id,
                "shelter_id": r.shelter_id,
                "filename": r.filename,
                "detected_pixel_length": r.detected_pixel_length,
                "detected_pixel_width": r.detected_pixel_width,
                "calibrated_length_m": r.calibrated_length_m,
                "calibrated_width_m": r.calibrated_width_m,
                "ceiling_height_m": r.ceiling_height_m,
                "detection_status": r.detection_status,
                "created_at": str(r.created_at)
            }
            for r in rows
        ]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error listing floorplans: {str(e)}")

# ==========================================
# PERSONAL USER DASHBOARD (MySQL)
# ==========================================

@app.get("/api/user/dashboard")
def get_user_dashboard(
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns the authenticated user's personalised dashboard data:
    - Profile statistics (total / active / completed projects)
    - All active (in_progress) projects
    - All completed projects
    - Recent project activity (last 10 updated projects across all statuses)
    """
    try:
        counts = crud.get_user_project_counts(db, current_user.id)
        active_projects = crud.get_user_projects(db, current_user.id, status="in_progress")
        completed_projects = crud.get_user_projects(db, current_user.id, status="completed")
        recent_activity = crud.get_user_recent_activity(db, current_user.id, limit=10)

        return {
            "user": {
                "id": current_user.id,
                "name": current_user.name,
                "email": current_user.email,
                "role": current_user.role or "architect",
                "member_since": str(current_user.created_at) if current_user.created_at else None
            },
            "statistics": {
                "total_projects": counts["total"],
                "active_projects": counts["in_progress"],
                "completed_projects": counts["completed"],
                "recent_activity_count": len(recent_activity)
            },
            "active_projects": active_projects,
            "completed_projects": completed_projects,
            "recent_activity": recent_activity
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Dashboard data error: {str(e)}")


@app.get("/api/floorplans/{floorplan_id}")
def get_floorplan(
    floorplan_id: str,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    """SELECT a single floor plan record from MySQL. Enforces ownership through associated shelter."""
    try:
        fp = crud.get_floorplan_by_id(db, floorplan_id)
        if not fp:
            raise HTTPException(status_code=404, detail="Floor plan record not found")
        if fp.shelter_id:
            shelter = db.query(ShelterModel).filter(ShelterModel.id == fp.shelter_id).first()
            if shelter and shelter.user_id:
                if not user or user.id != shelter.user_id:
                    raise HTTPException(status_code=403, detail="Access denied: You do not own the shelter for this floor plan.")
        return {
            "id": fp.id,
            "shelter_id": fp.shelter_id,
            "filename": fp.filename,
            "detected_pixel_length": fp.detected_pixel_length,
            "detected_pixel_width": fp.detected_pixel_width,
            "calibrated_length_m": fp.calibrated_length_m,
            "calibrated_width_m": fp.calibrated_width_m,
            "ceiling_height_m": fp.ceiling_height_m,
            "user_corrected_length_m": fp.user_corrected_length_m,
            "user_corrected_width_m": fp.user_corrected_width_m,
            "user_corrected_height_m": fp.user_corrected_height_m,
            "detection_status": fp.detection_status,
            "created_at": str(fp.created_at)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error retrieving floorplan: {str(e)}")

