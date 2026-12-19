from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional

from ..models import ShelterDesign


class ThermalLayerInput(BaseModel):
    name: str
    material_id: Optional[str] = None
    thickness_m: float = Field(..., gt=0.0, le=2.0)
    conductivity_w_mk: Optional[float] = Field(default=None, gt=0.0)
    density_kg_m3: Optional[float] = Field(default=None, gt=0.0)
    specific_heat_j_kgk: Optional[float] = Field(default=None, gt=0.0)


class ThermalSimulationRunRequest(BaseModel):
    design: ShelterDesign
    simulation_type: str = Field(default="transient", description="'steady_state' or 'transient'")
    design_version: str = Field(default="current", description="'current' or 'optimized'")
    parent_simulation_id: Optional[str] = None
    wall_thickness_m: Optional[float] = Field(default=None, gt=0.01, le=1.5)
    roof_thickness_m: Optional[float] = Field(default=None, gt=0.001, le=1.0)
    insulation_thickness_m: Optional[float] = Field(default=None, ge=0.0, le=0.5)
    initial_temp_c: Optional[float] = None
    steady_state_hour: int = Field(default=2, ge=0, le=23, description="Hour of day used for steady-state outdoor boundary if simulation_type='steady_state'")
    time_step_sec: int = Field(default=3600, ge=300, le=3600)
    duration_hours: int = Field(default=24, ge=1, le=72)
    extra_wall_layers: Optional[List[ThermalLayerInput]] = None
    extra_roof_layers: Optional[List[ThermalLayerInput]] = None
    climate_override: Optional[Dict[str, Any]] = None
    run_in_background: bool = False


class SurfaceThermalPerformance(BaseModel):
    surface_id: str
    name: str
    area_m2: float
    thickness_m: float
    u_value_w_m2k: float
    r_total_m2k_w: float
    mean_exterior_temp_c: float
    mean_interior_temp_c: float
    min_exterior_temp_c: float
    max_exterior_temp_c: float
    heat_flux_w_m2: float
    heat_transfer_w: float
    heat_loss_percent: float
    flux_method: str = "surface_integrated_area_average"
    heat_transfer_direction: str = "outward_loss"


class MaterialThermalContribution(BaseModel):
    component: str
    material_id: str
    material_name: str
    material_family: Optional[str] = None
    thickness_m: float
    conductivity_w_mk: float
    density_kg_m3: float
    specific_heat_j_kgk: float
    thermal_resistance_m2k_w: float
    thermal_capacitance_kj_k: float
    verification_status: str = "verified"


class ElmerHourlyPoint(BaseModel):
    hour: int
    time_label: str
    time_sec: Optional[float] = None
    outdoor_temp_c: float
    sol_air_roof_c: float
    indoor_temp_c: float
    wall_ext_temp_c: float
    wall_int_temp_c: float
    roof_ext_temp_c: float
    roof_int_temp_c: float
    solar_irradiance_w_m2: float
    relative_humidity_pct: Optional[float] = None
    wind_speed_m_s: float
    wind_direction_deg: Optional[float] = None
    wall_heat_flux_w_m2: float
    roof_heat_flux_w_m2: float
    total_heat_loss_w: float
    solar_gain_w: float
    is_sunset: bool = False
    is_2am: bool = False
    is_sunrise: bool = False


class ElmerSolverMetadata(BaseModel):
    solver_executable: str
    solver_version: Optional[str] = None
    mesh_nodes: int
    mesh_elements: int
    mesh_boundary_elements: int
    execution_time_sec: float
    simulation_dir: str
    vtu_files: List[str] = []
    scalars_file: Optional[str] = None
    solver_log_file: Optional[str] = None


class ThermalSimulationResult(BaseModel):
    simulation_id: str
    shelter_id: str
    shelter_name: str
    design_version: str = "current"
    parent_simulation_id: Optional[str] = None
    simulation_type: str
    engine_used: str = "Elmer FEM Heat Equation Solver (HeatSolve)"
    status: str = "completed"
    # Core temperature metrics parsed from Elmer FEM
    mean_indoor_temp_c: float
    min_indoor_temp_c: float
    max_indoor_temp_c: float
    indoor_temp_at_2am_c: float
    outdoor_temp_at_2am_c: float
    mean_outdoor_temp_c: float
    # Heat flux & energy metrics
    total_heat_loss_kwh: float
    peak_heat_loss_kw: float
    total_solar_gain_kwh: float
    mean_wall_heat_flux_w_m2: float
    mean_roof_heat_flux_w_m2: float
    thermal_damping_ratio: float
    thermal_lag_hours: float
    comfort_verdict: str
    # Breakdown & spatial data for 3D contours
    surface_performance: List[SurfaceThermalPerformance]
    material_performance: List[MaterialThermalContribution]
    hourly_data: List[ElmerHourlyPoint]
    surface_temperatures_3d: Dict[str, float] = {}
    nodal_temperature_range_c: Dict[str, Any] = {}
    nodal_temperature_samples: List[Dict[str, Any]] = []
    geometry: Dict[str, Any] = {}
    timestep_metadata: Dict[str, Any] = {}
    # Provenance & solver execution metadata
    weather_provenance: Dict[str, Any] = {}
    solver_metadata: ElmerSolverMetadata
    design_suggestions: List[str] = []
    analytical_check: Optional[Dict[str, Any]] = None


class ThermalSimulationStatusResponse(BaseModel):
    simulation_id: str
    shelter_id: str
    simulation_type: str
    status: str  # 'queued' | 'running' | 'completed' | 'failed'
    progress_stage: str
    error_message: Optional[str] = None
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
