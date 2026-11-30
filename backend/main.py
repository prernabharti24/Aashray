import os
# Ensure SQLAlchemy pure Python mode to avoid Windows DLL control blocking
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

from fastapi import FastAPI, HTTPException, Response, Depends, status, File, UploadFile, Form, Security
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
    SimulationRequest,
    SimulationResult,
    ComparisonResponse,
    DesignReport,
    TemperatureGraphRequest,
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
    ArchitectProfileResponse
)
from .physics.simulation_manager import SimulationManager
from .chart_service import generate_temperature_chart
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

manager = SimulationManager()

@app.on_event("startup")
def startup_event():
    """
    Initializes MySQL database tables and verifies connectivity at application startup.
    """
    try:
        init_db()
        from .seed_data import seed_database
        # If climates table is empty, seed initial data from backup
        from .database import SessionLocal
        with SessionLocal() as db:
            climates = crud.get_climates(db)
            if not climates:
                print("MySQL tables empty, running seed...")
                seed_database()
            else:
                print(f"MySQL connected. {len(climates)} climates available in aashray_db.")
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
# MATERIALS (CRUD in MySQL)
# ==========================================

@app.get("/api/materials", response_model=Dict[str, Any])
def get_materials(db: Session = Depends(get_db)):
    """SELECT all materials from MySQL, grouped by type."""
    try:
        return crud.get_materials_dict(db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error fetching materials: {str(e)}")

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
# SIMULATION & RECOMMENDATION (PERSIST TO MySQL)
# ==========================================

@app.post("/api/simulate", response_model=SimulationResult)
def run_simulation(
    req: SimulationRequest,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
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
                    detail="Access denied: This shelter belongs to another user."
                )

        # Save or update shelter design in MySQL
        crud.create_shelter(db, req.design)

        result = manager.run_simulation(
            design=req.design,
            engine_type=req.engine_type,
            initial_temp_c=req.initial_temp_c,
            db=db
        )

        # Persist simulation result to MySQL simulations table
        crud.save_simulation(db, result, req.design.id)

        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Simulation error: {str(e)}")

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
def get_recommendation(
    design: ShelterDesign,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    try:
        if user:
            design.user_id = user.id

        existing = db.query(ShelterModel).filter(ShelterModel.id == design.id).first()
        if existing and existing.user_id:
            if not user or user.id != existing.user_id:
                raise HTTPException(status_code=403, detail="Access denied: You do not own this shelter.")

        # Save base shelter design in MySQL
        crud.create_shelter(db, design)

        comparison = manager.generate_recommendation(design, db=db)

        if user:
            comparison.recommended_design.user_id = user.id

        # Save recommended shelter design in MySQL
        crud.create_shelter(db, comparison.recommended_design)

        return comparison
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Recommendation error: {str(e)}")

@app.post("/api/report", response_model=DesignReport)
def generate_report(
    design: ShelterDesign,
    db: Session = Depends(get_db),
    user = Depends(get_optional_current_user)
):
    try:
        if user:
            design.user_id = user.id

        existing = db.query(ShelterModel).filter(ShelterModel.id == design.id).first()
        if existing and existing.user_id:
            if not user or user.id != existing.user_id:
                raise HTTPException(status_code=403, detail="Access denied: You do not own this shelter.")

        # Save shelter design in MySQL
        crud.create_shelter(db, design)

        report = manager.generate_report(design, db=db)

        # Save report in MySQL design_reports table
        crud.save_report(db, report, design.id)

        return report
    except HTTPException:
        raise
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
    latest_sim = crud.get_latest_simulation_by_shelter(db, project_id)
    sim_data = None
    if latest_sim:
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
        "latest_simulation": sim_data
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
        result = manager.run_simulation(design=design, db=db)
        image_bytes = generate_temperature_chart(result.hourly_data)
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

