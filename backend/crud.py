import uuid
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from .auth_utils import hash_password, verify_password
from .db_models import (
    ClimateModel,
    MaterialModel,
    ShelterModel,
    SimulationModel,
    ThermalSimulationModel,
    OptimizationRunModel,
    DesignReportModel,
    UserModel,
    FloorPlanModel
)
from .models import ShelterDesign, SimulationResult, DesignReport, AdvancedSettings

# ==========================================
# CLIMATE CRUD
# ==========================================

def climate_model_to_dict(r: ClimateModel) -> Dict[str, Any]:
    return {
        "id": r.id,
        "name": r.name,
        "region": r.region,
        "altitude_m": r.altitude_m,
        "description": r.description,
        "latitude": r.latitude,
        "longitude": r.longitude,
        "design_day": r.design_day,
        "hourly_outdoor_temp": r.hourly_outdoor_temp,
        "hourly_relative_humidity": r.hourly_relative_humidity,
        "hourly_solar_irradiance": r.hourly_solar_irradiance,
        "hourly_dni": r.hourly_dni,
        "hourly_dhi": r.hourly_dhi,
        "hourly_wind_speed": r.hourly_wind_speed,
        "hourly_wind_direction": r.hourly_wind_direction,
        "ground_temp": r.ground_temp,
        "recommended_focus": r.recommended_focus,
        "data_type": r.data_type or "typical_meteorological",
        "source_name": r.source_name,
        "source_reference": r.source_reference,
        "observation_period": r.observation_period,
        "verification_status": r.verification_status or "verified",
    }


def get_climates(db: Session) -> List[Dict[str, Any]]:
    rows = db.query(ClimateModel).all()
    return [climate_model_to_dict(r) for r in rows]


def get_climate_by_id(db: Session, climate_id: str) -> Optional[Dict[str, Any]]:
    r = db.query(ClimateModel).filter(ClimateModel.id == climate_id).first()
    if not r:
        return None
    return climate_model_to_dict(r)


def create_climate(db: Session, data: Dict[str, Any]) -> ClimateModel:
    climate = ClimateModel(
        id=data["id"],
        name=data["name"],
        region=data["region"],
        altitude_m=float(data["altitude_m"]),
        description=data.get("description", ""),
        latitude=float(data["latitude"]),
        longitude=float(data["longitude"]) if data.get("longitude") is not None else None,
        design_day=data["design_day"],
        hourly_outdoor_temp=data["hourly_outdoor_temp"],
        hourly_relative_humidity=data.get("hourly_relative_humidity"),
        hourly_solar_irradiance=data["hourly_solar_irradiance"],
        hourly_dni=data.get("hourly_dni"),
        hourly_dhi=data.get("hourly_dhi"),
        hourly_wind_speed=data["hourly_wind_speed"],
        hourly_wind_direction=data.get("hourly_wind_direction"),
        ground_temp=float(data["ground_temp"]),
        recommended_focus=data.get("recommended_focus", ""),
        data_type=data.get("data_type", "typical_meteorological"),
        source_name=data.get("source_name"),
        source_reference=data.get("source_reference"),
        observation_period=data.get("observation_period"),
        verification_status=data.get("verification_status", "verified"),
    )
    db.merge(climate)
    db.commit()
    return climate

def update_climate(db: Session, climate_id: str, data: Dict[str, Any]) -> Optional[ClimateModel]:
    climate = db.query(ClimateModel).filter(ClimateModel.id == climate_id).first()
    if not climate:
        return None
    for k, v in data.items():
        if hasattr(climate, k):
            setattr(climate, k, v)
    db.commit()
    db.refresh(climate)
    return climate

def delete_climate(db: Session, climate_id: str) -> bool:
    climate = db.query(ClimateModel).filter(ClimateModel.id == climate_id).first()
    if not climate:
        return False
    db.delete(climate)
    db.commit()
    return True


# ==========================================
# MATERIAL CRUD
# ==========================================

def get_materials_dict(db: Session) -> Dict[str, List[Dict[str, Any]]]:
    rows = db.query(MaterialModel).all()
    grouped = {
        "wall_materials": [],
        "roof_materials": [],
        "insulation_materials": [],
        "glazing_types": []
    }
    for r in rows:
        item = material_model_to_dict(r)
        if not item:
            continue
        if r.material_type == "wall":
            grouped["wall_materials"].append(item)
        elif r.material_type == "roof":
            grouped["roof_materials"].append(item)
        elif r.material_type == "insulation":
            grouped["insulation_materials"].append(item)
        elif r.material_type == "glazing":
            grouped["glazing_types"].append(item)

    return grouped


def material_model_to_dict(r: Optional[MaterialModel]) -> Optional[Dict[str, Any]]:
    if not r:
        return None
    item: Dict[str, Any] = {
        "id": r.id,
        "name": r.name,
        "category": r.category,
        "material_type": r.material_type,
        "material_family": r.material_family,
        "grade_variant": r.grade_variant,
        "moisture_level": r.moisture_level,
        "manufacturing_process": r.manufacturing_process,
        "is_local_earth": r.is_local_earth,
        "description": r.description or "",
        "verification_status": r.verification_status or "verified",
    }
    for field in [
        "thickness_m",
        "conductivity_w_mk",
        "density_kg_m3",
        "specific_heat_j_kgk",
        "thermal_resistance_m2k_w",
        "solar_absorptance",
        "thermal_absorptance",
        "emissivity",
        "u_value_w_m2k",
        "u_reduction_factor",
        "u_value",
        "shgc",
        "thermal_mass_rating",
        "moisture_properties",
        "structural_strength",
        "durability_properties",
        "property_records",
        "datasheet_filename",
        "uploaded_by_user_id",
    ]:
        val = getattr(r, field, None)
        if val is not None:
            item[field] = val
    return item


def get_material_by_id(db: Session, mat_id: str) -> Optional[MaterialModel]:
    return db.query(MaterialModel).filter(MaterialModel.id == mat_id).first()


def create_material(db: Session, data: Dict[str, Any], material_type: Optional[str] = None) -> MaterialModel:
    mat_type = material_type or data.get("material_type") or data.get("category", "wall")
    thermal_abs = data.get("thermal_absorptance") if data.get("thermal_absorptance") is not None else data.get("emissivity")
    mat = MaterialModel(
        id=data["id"],
        name=data["name"],
        category=data.get("category", mat_type),
        material_type=mat_type,
        material_family=data.get("material_family"),
        grade_variant=data.get("grade_variant"),
        moisture_level=data.get("moisture_level"),
        manufacturing_process=data.get("manufacturing_process"),
        is_local_earth=bool(data.get("is_local_earth", False)),
        description=data.get("description", ""),
        thickness_m=data.get("thickness_m"),
        conductivity_w_mk=data.get("conductivity_w_mk"),
        density_kg_m3=data.get("density_kg_m3"),
        specific_heat_j_kgk=data.get("specific_heat_j_kgk"),
        thermal_resistance_m2k_w=data.get("thermal_resistance_m2k_w"),
        solar_absorptance=data.get("solar_absorptance"),
        thermal_absorptance=thermal_abs,
        emissivity=thermal_abs,
        u_value_w_m2k=data.get("u_value_w_m2k"),
        u_reduction_factor=data.get("u_reduction_factor"),
        u_value=data.get("u_value"),
        shgc=data.get("shgc"),
        thermal_mass_rating=data.get("thermal_mass_rating"),
        moisture_properties=data.get("moisture_properties"),
        structural_strength=data.get("structural_strength"),
        durability_properties=data.get("durability_properties"),
        property_records=data.get("property_records"),
        verification_status=data.get("verification_status", "verified"),
        datasheet_filename=data.get("datasheet_filename"),
        datasheet_path=data.get("datasheet_path"),
        uploaded_by_user_id=data.get("uploaded_by_user_id"),
    )
    db.merge(mat)
    db.commit()
    return mat

def update_material(db: Session, mat_id: str, data: Dict[str, Any]) -> Optional[MaterialModel]:
    mat = db.query(MaterialModel).filter(MaterialModel.id == mat_id).first()
    if not mat:
        return None
    for k, v in data.items():
        if hasattr(mat, k):
            setattr(mat, k, v)
    db.commit()
    db.refresh(mat)
    return mat

def delete_material(db: Session, mat_id: str) -> bool:
    mat = db.query(MaterialModel).filter(MaterialModel.id == mat_id).first()
    if not mat:
        return False
    db.delete(mat)
    db.commit()
    return True


# ==========================================
# SHELTER CRUD
# ==========================================

def shelter_model_to_schema(model: ShelterModel) -> ShelterDesign:
    adv = model.advanced_settings or {}
    return ShelterDesign(
        id=model.id,
        name=model.name,
        user_id=model.user_id,
        location_id=model.location_id,
        shelter_type=model.shelter_type,
        length_m=model.length_m,
        width_m=model.width_m,
        height_m=model.height_m,
        orientation_deg=model.orientation_deg,
        wall_material_id=model.wall_material_id,
        roof_material_id=model.roof_material_id,
        insulation_id=model.insulation_id,
        window_count=model.window_count,
        window_width_m=model.window_width_m,
        window_height_m=model.window_height_m,
        glazing_id=model.glazing_id,
        advanced_settings=AdvancedSettings(**adv) if adv else AdvancedSettings(),
        status=model.status or "in_progress",
        redesigned_config=model.redesigned_config,
        last_active_step=model.last_active_step or "design",
        created_at=str(model.created_at) if model.created_at else None,
        updated_at=str(model.updated_at) if model.updated_at else None
    )

def shelter_model_to_summary(model: ShelterModel, db: Session) -> Dict[str, Any]:
    # Look up human-readable names
    climate = db.query(ClimateModel).filter(ClimateModel.id == model.location_id).first()
    wall = db.query(MaterialModel).filter(MaterialModel.id == model.wall_material_id).first()
    roof = db.query(MaterialModel).filter(MaterialModel.id == model.roof_material_id).first()
    insul = db.query(MaterialModel).filter(MaterialModel.id == model.insulation_id).first()
    glaz = db.query(MaterialModel).filter(MaterialModel.id == model.glazing_id).first()

    # Look up latest Elmer thermal simulation first, then fallback to legacy simulations if any
    latest_elmer = get_latest_thermal_simulation_by_shelter(db, model.id)
    elmer_summary = None
    if latest_elmer and latest_elmer.result_location:
        try:
            import json as _json
            import os as _os
            if _os.path.isfile(latest_elmer.result_location):
                with open(latest_elmer.result_location, "r", encoding="utf-8") as _rf:
                    elmer_summary = _json.load(_rf)
        except Exception:
            elmer_summary = None

    latest_sim = get_latest_simulation_by_shelter(db, model.id) if elmer_summary is None else None
    # Look up latest associated floorplan if any
    latest_fp = db.query(FloorPlanModel).filter(FloorPlanModel.shelter_id == model.id).order_by(FloorPlanModel.created_at.desc()).first()

    summary = {
        "id": model.id,
        "name": model.name,
        "user_id": model.user_id,
        "location_id": model.location_id,
        "location_name": climate.name if climate else model.location_id,
        "region": climate.region if climate else "",
        "shelter_type": model.shelter_type,
        "length_m": model.length_m,
        "width_m": model.width_m,
        "height_m": model.height_m,
        "orientation_deg": model.orientation_deg,
        "wall_material_id": model.wall_material_id,
        "wall_material_name": wall.name if wall else model.wall_material_id,
        "roof_material_id": model.roof_material_id,
        "roof_material_name": roof.name if roof else model.roof_material_id,
        "insulation_id": model.insulation_id,
        "insulation_name": insul.name if insul else model.insulation_id,
        "window_count": model.window_count,
        "window_width_m": model.window_width_m,
        "window_height_m": model.window_height_m,
        "glazing_id": model.glazing_id,
        "glazing_name": glaz.name if glaz else model.glazing_id,
        "advanced_settings": model.advanced_settings,
        "floorplan_id": latest_fp.id if latest_fp else None,
        "status": model.status or "in_progress",
        "redesigned_config": model.redesigned_config,
        "last_active_step": model.last_active_step or "design",
        "created_at": str(model.created_at) if model.created_at else None,
        "updated_at": str(model.updated_at) if model.updated_at else None,
        "has_simulation": (elmer_summary is not None) or (latest_sim is not None),
        "mean_indoor_temp": elmer_summary["mean_indoor_temp_c"] if elmer_summary else (latest_sim.mean_indoor_temp if latest_sim else None),
        "temp_at_2am": elmer_summary["indoor_temp_at_2am_c"] if elmer_summary else (latest_sim.temp_at_2am if latest_sim else None),
        "peak_heat_loss_kw": elmer_summary["peak_heat_loss_kw"] if elmer_summary else (latest_sim.peak_heat_loss_kw if latest_sim else None),
        "comfort_verdict": elmer_summary["comfort_verdict"] if elmer_summary else (latest_sim.comfort_verdict if latest_sim else None),
        "simulation_id": latest_elmer.simulation_id if elmer_summary else (latest_sim.id if latest_sim else None)
    }
    return summary

def get_all_shelters(db: Session) -> List[ShelterDesign]:
    rows = db.query(ShelterModel).order_by(ShelterModel.created_at.desc()).all()
    return [shelter_model_to_schema(r) for r in rows]

def get_shelter_by_id(db: Session, shelter_id: str) -> Optional[ShelterDesign]:
    row = db.query(ShelterModel).filter(ShelterModel.id == shelter_id).first()
    return shelter_model_to_schema(row) if row else None

def get_default_shelter(db: Session) -> ShelterDesign:
    row = db.query(ShelterModel).filter(ShelterModel.is_default == True).first()
    if not row:
        row = db.query(ShelterModel).filter(ShelterModel.id == "ladakh_winter_shelter_01").first()
    if row:
        return shelter_model_to_schema(row)

    # Fallback to create and return default shelter in database
    default_design = ShelterDesign(
        id="ladakh_winter_shelter_01",
        name="Ladakh Winter Shelter",
        location_id="ladakh",
        shelter_type="Community Shelter",
        length_m=4.0,
        width_m=3.0,
        height_m=2.8,
        orientation_deg=180.0,
        wall_material_id="red_brick",
        roof_material_id="rcc_concrete",
        insulation_id="none",
        window_count=2,
        window_width_m=1.2,
        window_height_m=1.0,
        glazing_id="single_clear"
    )
    create_shelter(db, default_design, is_default=True)
    return default_design

def create_shelter(db: Session, shelter: ShelterDesign, is_default: bool = False) -> ShelterDesign:
    existing = db.query(ShelterModel).filter(ShelterModel.id == shelter.id).first()
    if existing:
        for k, v in shelter.model_dump().items():
            if k == "advanced_settings":
                existing.advanced_settings = v
            elif hasattr(existing, k):
                setattr(existing, k, v)
        if is_default:
            existing.is_default = True
        db.commit()
        db.refresh(existing)
        return shelter_model_to_schema(existing)

    adv_dict = shelter.advanced_settings.model_dump() if shelter.advanced_settings else {}
    model = ShelterModel(
        id=shelter.id or str(uuid.uuid4()),
        user_id=shelter.user_id,
        name=shelter.name,
        location_id=shelter.location_id,
        shelter_type=shelter.shelter_type,
        length_m=shelter.length_m,
        width_m=shelter.width_m,
        height_m=shelter.height_m,
        orientation_deg=shelter.orientation_deg,
        wall_material_id=shelter.wall_material_id,
        roof_material_id=shelter.roof_material_id,
        insulation_id=shelter.insulation_id,
        window_count=shelter.window_count,
        window_width_m=shelter.window_width_m,
        window_height_m=shelter.window_height_m,
        glazing_id=shelter.glazing_id,
        advanced_settings=adv_dict,
        status=shelter.status or "in_progress",
        redesigned_config=shelter.redesigned_config,
        last_active_step=shelter.last_active_step or "design",
        is_default=is_default
    )
    db.add(model)
    db.commit()
    db.refresh(model)
    return shelter_model_to_schema(model)

def update_shelter(db: Session, shelter_id: str, patch_data: Dict[str, Any]) -> Optional[ShelterDesign]:
    model = db.query(ShelterModel).filter(ShelterModel.id == shelter_id).first()
    if not model:
        return None
    for k, v in patch_data.items():
        if k in ("advanced_settings", "floorplan_id"):
            if k == "advanced_settings":
                model.advanced_settings = v
            # ignore floorplan_id as relationship is now floorplans.shelter_id
        elif hasattr(model, k):
            setattr(model, k, v)
    db.commit()
    db.refresh(model)
    return shelter_model_to_schema(model)

def delete_shelter(db: Session, shelter_id: str) -> bool:
    model = db.query(ShelterModel).filter(ShelterModel.id == shelter_id).first()
    if not model:
        return False
    db.delete(model)
    db.commit()
    return True


# ==========================================
# ARCHITECT WORKSPACE PROJECT CRUD
# ==========================================

def get_user_projects(
    db: Session,
    user_id: str,
    status: Optional[str] = None,
    search: Optional[str] = None
) -> List[Dict[str, Any]]:
    query = db.query(ShelterModel).filter(ShelterModel.user_id == user_id)
    if status and status in ["in_progress", "completed"]:
        query = query.filter(ShelterModel.status == status)
    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.join(ClimateModel, ShelterModel.location_id == ClimateModel.id, isouter=True).filter(
            (ShelterModel.name.ilike(term)) |
            (ShelterModel.location_id.ilike(term)) |
            (ClimateModel.name.ilike(term)) |
            (ClimateModel.region.ilike(term))
        )
    rows = query.order_by(ShelterModel.updated_at.desc()).all()
    return [shelter_model_to_summary(r, db) for r in rows]

def get_user_project_by_id(db: Session, project_id: str, user_id: str) -> Optional[ShelterModel]:
    return db.query(ShelterModel).filter(
        ShelterModel.id == project_id,
        ShelterModel.user_id == user_id
    ).first()

def create_user_project(
    db: Session,
    user_id: str,
    data: Dict[str, Any]
) -> ShelterModel:
    proj_id = data.get("id") or f"proj_{uuid.uuid4().hex[:12]}"
    adv_dict = data.get("advanced_settings") or {}
    if hasattr(adv_dict, "model_dump"):
        adv_dict = adv_dict.model_dump()

    project = ShelterModel(
        id=proj_id,
        user_id=user_id,
        name=data.get("name") or "New Shelter Project",
        location_id=data.get("location_id", "ladakh"),
        shelter_type=data.get("shelter_type", "Community Shelter"),
        length_m=float(data.get("length_m", 4.0)),
        width_m=float(data.get("width_m", 3.0)),
        height_m=float(data.get("height_m", 2.8)),
        orientation_deg=float(data.get("orientation_deg", 180.0)),
        wall_material_id=data.get("wall_material_id", "adobe_mud"),
        roof_material_id=data.get("roof_material_id", "thatch_reed"),
        insulation_id=data.get("insulation_id", "straw_bale"),
        window_count=int(data.get("window_count", 2)),
        window_width_m=float(data.get("window_width_m", 1.2)),
        window_height_m=float(data.get("window_height_m", 1.0)),
        glazing_id=data.get("glazing_id", "double_low_e"),
        advanced_settings=adv_dict,
        status=data.get("status", "in_progress"),
        redesigned_config=data.get("redesigned_config"),
        last_active_step=data.get("last_active_step", "design"),
        is_default=False
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project

def update_user_project(
    db: Session,
    project_id: str,
    user_id: str,
    patch_data: Dict[str, Any]
) -> Optional[ShelterModel]:
    project = get_user_project_by_id(db, project_id, user_id)
    if not project:
        return None
    for k, v in patch_data.items():
        if v is None:
            continue
        if k == "advanced_settings":
            adv_val = v.model_dump() if hasattr(v, "model_dump") else v
            project.advanced_settings = adv_val
        elif hasattr(project, k) and k not in ["id", "user_id", "created_at"]:
            setattr(project, k, v)
    db.commit()
    db.refresh(project)
    return project

def delete_user_project(db: Session, project_id: str, user_id: str) -> bool:
    project = get_user_project_by_id(db, project_id, user_id)
    if not project:
        return False
    db.delete(project)
    db.commit()
    return True

def get_user_project_counts(db: Session, user_id: str) -> Dict[str, int]:
    total = db.query(ShelterModel).filter(ShelterModel.user_id == user_id).count()
    in_progress = db.query(ShelterModel).filter(
        ShelterModel.user_id == user_id,
        ShelterModel.status == "in_progress"
    ).count()
    completed = db.query(ShelterModel).filter(
        ShelterModel.user_id == user_id,
        ShelterModel.status == "completed"
    ).count()
    return {
        "total": total,
        "in_progress": in_progress,
        "completed": completed
    }


def get_user_recent_activity(
    db: Session,
    user_id: str,
    limit: int = 10
) -> List[Dict[str, Any]]:
    """
    Returns the most recently updated projects for a user, regardless of status.
    Used for the Personal Dashboard 'Recent Activity' timeline.
    """
    rows = (
        db.query(ShelterModel)
        .filter(ShelterModel.user_id == user_id)
        .order_by(ShelterModel.updated_at.desc())
        .limit(limit)
        .all()
    )
    return [shelter_model_to_summary(r, db) for r in rows]


# ==========================================
# SIMULATION CRUD
# ==========================================

def save_simulation(db: Session, res: SimulationResult, shelter_id: str) -> SimulationModel:
    sim_id = f"sim_{shelter_id}_{int(uuid.uuid4().hex[:8], 16)}"
    model = SimulationModel(
        id=sim_id,
        shelter_id=shelter_id,
        engine_used=res.engine_used,
        is_reduced_order=res.is_reduced_order,
        transparency_disclaimer=res.transparency_disclaimer,
        mean_indoor_temp=res.mean_indoor_temp,
        min_indoor_temp=res.min_indoor_temp,
        max_indoor_temp=res.max_indoor_temp,
        temp_at_2am=res.temp_at_2am,
        outdoor_temp_at_2am=res.outdoor_temp_at_2am,
        total_heat_loss_kwh=res.total_heat_loss_kwh,
        peak_heat_loss_kw=res.peak_heat_loss_kw,
        total_solar_gain_kwh=res.total_solar_gain_kwh,
        thermal_damping_ratio=res.thermal_damping_ratio,
        thermal_lag_hours=res.thermal_lag_hours,
        comfort_verdict=res.comfort_verdict,
        hourly_data=[p.model_dump() for p in res.hourly_data],
        heat_loss_breakdown=res.heat_loss_breakdown.model_dump(),
        design_suggestions=res.design_suggestions
    )
    db.add(model)
    db.commit()
    db.refresh(model)
    return model

def get_simulation_by_id(db: Session, sim_id: str) -> Optional[SimulationModel]:
    return db.query(SimulationModel).filter(SimulationModel.id == sim_id).first()

def get_latest_simulation_by_shelter(db: Session, shelter_id: str) -> Optional[SimulationModel]:
    return db.query(SimulationModel).filter(SimulationModel.shelter_id == shelter_id).order_by(SimulationModel.created_at.desc()).first()

def delete_simulation(db: Session, sim_id: str) -> bool:
    row = db.query(SimulationModel).filter(SimulationModel.id == sim_id).first()
    if not row:
        return False
    db.delete(row)
    db.commit()
    return True


# ==========================================
# ELMER THERMAL SIMULATION CRUD
# ==========================================

def create_thermal_simulation_record(db: Session, data: Dict[str, Any]) -> ThermalSimulationModel:
    model = ThermalSimulationModel(
        simulation_id=data["simulation_id"],
        user_id=data.get("user_id"),
        shelter_id=data["shelter_id"],
        design_version=data.get("design_version", "current"),
        parent_simulation_id=data.get("parent_simulation_id"),
        simulation_type=data.get("simulation_type", "transient"),
        simulation_status=data.get("simulation_status", "queued"),
        climate_dataset_id=data.get("climate_dataset_id"),
        climate_dataset_hash=data.get("climate_dataset_hash"),
        geometry_fingerprint=data.get("geometry_fingerprint"),
        elmer_version=data.get("elmer_version"),
        mesh_info=data.get("mesh_info"),
        case_dir=data.get("case_dir"),
        error_message=data.get("error_message"),
        metadata_json=data.get("metadata_json"),
        input_parameters=data.get("input_parameters"),
        weather_conditions=data.get("weather_conditions"),
        material_configuration=data.get("material_configuration"),
        result_location=data.get("result_location"),
        solver_log_location=data.get("solver_log_location"),
        started_at=data.get("started_at"),
        completed_at=data.get("completed_at"),
    )
    db.merge(model)
    db.commit()
    return model


def update_thermal_simulation_record(
    db: Session,
    simulation_id: str,
    patch: Dict[str, Any],
) -> Optional[ThermalSimulationModel]:
    row = db.query(ThermalSimulationModel).filter(ThermalSimulationModel.simulation_id == simulation_id).first()
    if not row:
        return None
    for k, v in patch.items():
        if hasattr(row, k):
            setattr(row, k, v)
    db.commit()
    db.refresh(row)
    return row


def get_thermal_simulation_by_id(db: Session, simulation_id: str) -> Optional[ThermalSimulationModel]:
    return db.query(ThermalSimulationModel).filter(ThermalSimulationModel.simulation_id == simulation_id).first()


def get_latest_thermal_simulation_by_shelter(
    db: Session,
    shelter_id: str,
    design_version: Optional[str] = None,
) -> Optional[ThermalSimulationModel]:
    q = db.query(ThermalSimulationModel).filter(
        ThermalSimulationModel.shelter_id == shelter_id,
        ThermalSimulationModel.simulation_status == "completed",
    )
    if design_version:
        q = q.filter(ThermalSimulationModel.design_version == design_version)
    return q.order_by(ThermalSimulationModel.created_at.desc()).first()


def save_optimization_run(db: Session, data: Dict[str, Any]) -> OptimizationRunModel:
    run_id = data.get("id") or f"opt_{uuid.uuid4().hex[:12]}"
    fields: Dict[str, Any] = {
        "shelter_id": data["shelter_id"],
        "user_id": data.get("user_id"),
        "status": data.get("status") or "pending",
        "engine": data.get("engine") or "elmer_fem",
        "progress_stage": data.get("progress_stage"),
        "error_message": data.get("error_message"),
        "initial_simulation_id": data.get("initial_simulation_id"),
        "optimized_simulation_id": data.get("optimized_simulation_id"),
        "climate_dataset_id": data.get("climate_dataset_id"),
        "climate_dataset_hash": data.get("climate_dataset_hash"),
        "climate_regime": data.get("climate_regime"),
        "objective_name": data.get("objective_name"),
        "current_score": data.get("current_score"),
        "optimized_score": data.get("optimized_score"),
        "recommendation_status": data.get("recommendation_status", "pending"),
        "changes_json": data.get("changes_json"),
        "reasoning_json": data.get("reasoning_json"),
        "current_design_json": data.get("current_design_json"),
        "optimized_design_json": data.get("optimized_design_json"),
        "current_geometry_json": data.get("current_geometry_json"),
        "optimized_geometry_json": data.get("optimized_geometry_json"),
        "thickness_overrides_json": data.get("thickness_overrides_json"),
        "completed_at": data.get("completed_at"),
    }
    existing = db.query(OptimizationRunModel).filter(OptimizationRunModel.id == run_id).first()
    if existing:
        for k, v in fields.items():
            setattr(existing, k, v)
        target = existing
    else:
        target = OptimizationRunModel(id=run_id, **fields)
        db.add(target)
    db.commit()
    db.refresh(target)
    return target


def get_latest_optimization_run_by_shelter(db: Session, shelter_id: str) -> Optional[OptimizationRunModel]:
    return (
        db.query(OptimizationRunModel)
        .filter(OptimizationRunModel.shelter_id == shelter_id)
        .order_by(OptimizationRunModel.created_at.desc())
        .first()
    )


def get_optimization_run_by_id(db: Session, run_id: str) -> Optional[OptimizationRunModel]:
    return db.query(OptimizationRunModel).filter(OptimizationRunModel.id == run_id).first()


def list_thermal_simulations_by_shelter(db: Session, shelter_id: str) -> List[ThermalSimulationModel]:
    return (
        db.query(ThermalSimulationModel)
        .filter(ThermalSimulationModel.shelter_id == shelter_id)
        .order_by(ThermalSimulationModel.created_at.desc())
        .all()
    )


# ==========================================
# REPORT CRUD
# ==========================================

def save_report(db: Session, report: DesignReport, shelter_id: str) -> DesignReportModel:
    rep_id = f"report_{shelter_id}_{int(uuid.uuid4().hex[:8], 16)}"
    model = DesignReportModel(
        id=rep_id,
        shelter_id=shelter_id,
        title=report.title,
        generated_at=report.generated_at,
        report_data=report.model_dump()
    )
    db.add(model)
    db.commit()
    db.refresh(model)
    return model

def get_report_by_id(db: Session, report_id: str) -> Optional[DesignReportModel]:
    return db.query(DesignReportModel).filter(DesignReportModel.id == report_id).first()

def delete_report(db: Session, report_id: str) -> bool:
    row = db.query(DesignReportModel).filter(DesignReportModel.id == report_id).first()
    if not row:
        return False
    db.delete(row)
    db.commit()
    return True


# ==========================================
# USER CRUD
# ==========================================

def create_user(db: Session, data: Dict[str, Any]) -> UserModel:
    pwd_hash = data.get("password_hash")
    if not pwd_hash and "password" in data and data["password"]:
        pwd_hash = hash_password(data["password"])

    user = UserModel(
        id=data.get("id") or str(uuid.uuid4()),
        email=data["email"].strip().lower(),
        name=data["name"].strip(),
        role=data.get("role", "architect"),
        password_hash=pwd_hash
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def get_user_by_id(db: Session, user_id: str) -> Optional[UserModel]:
    return db.query(UserModel).filter(UserModel.id == user_id).first()

def get_user_by_email(db: Session, email: str) -> Optional[UserModel]:
    return db.query(UserModel).filter(UserModel.email == email.strip().lower()).first()

def authenticate_user(db: Session, email: str, password: str) -> Optional[UserModel]:
    user = get_user_by_email(db, email)
    if not user:
        return None
    if not user.password_hash:
        return None
    if verify_password(user.password_hash, password):
        return user
    return None

def update_user(db: Session, user_id: str, data: Dict[str, Any]) -> Optional[UserModel]:
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not user:
        return None
    for k, v in data.items():
        if k == "password" and v:
            user.password_hash = hash_password(v)
        elif hasattr(user, k):
            setattr(user, k, v)
    db.commit()
    db.refresh(user)
    return user

def delete_user(db: Session, user_id: str) -> bool:
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not user:
        return False
    db.delete(user)
    db.commit()
    return True


# ==========================================
# FLOOR PLAN CRUD
# ==========================================

def create_floorplan(db: Session, data: Dict[str, Any]) -> FloorPlanModel:
    fp = FloorPlanModel(
        id=data.get("id") or f"fp_{uuid.uuid4().hex[:12]}",
        filename=data["filename"],
        shelter_id=data.get("shelter_id"),
        file_path=data.get("file_path"),
        image_width_px=data.get("image_width_px"),
        image_height_px=data.get("image_height_px"),
        detected_pixel_length=data.get("detected_pixel_length"),
        detected_pixel_width=data.get("detected_pixel_width"),
        calibrated_length_m=data.get("calibrated_length_m"),
        calibrated_width_m=data.get("calibrated_width_m"),
        ceiling_height_m=data.get("ceiling_height_m", 2.8),
        detection_status=data.get("detection_status", "detected"),
        user_corrected_length_m=data.get("user_corrected_length_m"),
        user_corrected_width_m=data.get("user_corrected_width_m"),
        user_corrected_height_m=data.get("user_corrected_height_m"),
        scale_ratio=data.get("scale_ratio"),
        reference_measurement_m=data.get("reference_measurement_m")
    )
    db.add(fp)
    db.commit()
    db.refresh(fp)
    return fp

def get_floorplan_by_id(db: Session, floorplan_id: str) -> Optional[FloorPlanModel]:
    return db.query(FloorPlanModel).filter(FloorPlanModel.id == floorplan_id).first()

def get_floorplans_by_shelter_id(db: Session, shelter_id: str) -> List[FloorPlanModel]:
    return db.query(FloorPlanModel).filter(FloorPlanModel.shelter_id == shelter_id).order_by(FloorPlanModel.created_at.desc()).all()

def update_floorplan(db: Session, floorplan_id: str, data: Dict[str, Any]) -> Optional[FloorPlanModel]:
    fp = db.query(FloorPlanModel).filter(FloorPlanModel.id == floorplan_id).first()
    if not fp:
        return None
    for k, v in data.items():
        if hasattr(fp, k) and v is not None:
            setattr(fp, k, v)
    db.commit()
    db.refresh(fp)
    return fp

def list_floorplans(db: Session) -> List[FloorPlanModel]:
    return db.query(FloorPlanModel).order_by(FloorPlanModel.created_at.desc()).all()

def delete_floorplan(db: Session, floorplan_id: str) -> bool:
    fp = db.query(FloorPlanModel).filter(FloorPlanModel.id == floorplan_id).first()
    if not fp:
        return False
    db.delete(fp)
    db.commit()
    return True
