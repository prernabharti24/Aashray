from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class AdvancedSettings(BaseModel):
    solar_absorptance_override: Optional[float] = None
    internal_convection_coeff: float = Field(default=8.0, description="W/m2K")
    external_convection_coeff: float = Field(default=22.0, description="W/m2K")
    infiltration_rate_ach: float = Field(default=1.0, description="Air changes per hour")
    internal_heat_gain_w: float = Field(default=150.0, description="Heat from occupants & lighting (W)")
    ground_coupling_factor: float = Field(default=0.7, description="Ground thermal coupling factor")
    time_step_sec: int = Field(default=3600, description="Physics numerical time step in seconds")
    custom_rooms: Optional[List[Dict[str, Any]]] = None
    custom_partitions: Optional[List[Dict[str, Any]]] = None
    custom_doors: Optional[List[Dict[str, Any]]] = None
    custom_windows: Optional[List[Dict[str, Any]]] = None
    wall_thickness_override_m: Optional[float] = None
    roof_type_override: Optional[str] = None
    extracted_layout: Optional[Dict[str, Any]] = None

class ShelterDesign(BaseModel):
    id: str = "shelter_01"
    name: str = "Ladakh Winter Shelter"
    user_id: Optional[str] = None
    location_id: str = "ladakh"
    shelter_type: str = "Community Shelter"
    length_m: float = Field(default=4.0, ge=1.5, le=30.0)
    width_m: float = Field(default=3.0, ge=1.5, le=30.0)
    height_m: float = Field(default=2.8, ge=1.8, le=10.0)
    orientation_deg: float = Field(default=180.0, ge=0.0, le=360.0, description="0=North, 90=East, 180=South, 270=West")
    wall_material_id: str = "red_brick"
    roof_material_id: str = "rcc_concrete"
    insulation_id: str = "none"
    window_count: int = Field(default=2, ge=0, le=12)
    window_width_m: float = Field(default=1.2, ge=0.3, le=4.0)
    window_height_m: float = Field(default=1.0, ge=0.3, le=3.0)
    glazing_id: str = "single_clear"
    advanced_settings: AdvancedSettings = Field(default_factory=AdvancedSettings)
    floorplan_id: Optional[str] = None
    status: str = "in_progress"
    redesigned_config: Optional[Dict[str, Any]] = None
    last_active_step: str = "design"
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

class HourlyPoint(BaseModel):
    hour: int
    time_label: str
    outdoor_temp: float
    indoor_temp: float
    solar_irradiance: float
    solar_gain_w: float
    heat_loss_w: float
    relative_humidity: Optional[float] = None
    wind_speed: Optional[float] = None
    wind_direction: Optional[float] = None
    is_sunset: bool = False
    is_2am: bool = False
    is_sunrise: bool = False

class HeatLossBreakdown(BaseModel):
    roof_percent: float
    roof_watts: float
    walls_percent: float
    walls_watts: float
    windows_percent: float
    windows_watts: float
    ventilation_percent: float
    ventilation_watts: float
    ground_percent: float
    ground_watts: float
    dominant_path: str

class SimulationRequest(BaseModel):
    design: ShelterDesign
    initial_temp_c: Optional[float] = None
    engine_type: str = "reduced_order"
    duration_hours: int = 24
    climate_override: Optional[Dict[str, Any]] = None

class SimulationResult(BaseModel):
    design_id: str
    design_name: str
    engine_used: str
    is_reduced_order: bool = True
    transparency_disclaimer: str
    mean_indoor_temp: float
    min_indoor_temp: float
    max_indoor_temp: float
    temp_at_2am: float
    outdoor_temp_at_2am: float
    total_heat_loss_kwh: float
    peak_heat_loss_kw: float
    total_solar_gain_kwh: float
    thermal_damping_ratio: float
    thermal_lag_hours: float
    comfort_verdict: str
    hourly_data: List[HourlyPoint]
    heat_loss_breakdown: HeatLossBreakdown
    design_suggestions: List[str]
    weather_provenance: Optional[Dict[str, Any]] = None
    material_provenance: Optional[Dict[str, Any]] = None

class ComparisonMetric(BaseModel):
    metric: str
    unit: str
    current_value: float
    recommended_value: float
    difference: float
    is_better: bool
    explanation: str

class ChangeRecord(BaseModel):
    parameter: str
    category: str = "envelope"
    current_value: str
    recommended_value: str
    reason: str
    expected_effect: str


class ComparisonResponse(BaseModel):
    current_design: ShelterDesign
    recommended_design: ShelterDesign
    current_result: SimulationResult
    recommended_result: SimulationResult
    metrics: List[ComparisonMetric]
    architectural_reasoning: List[str]
    optimization_method: str = "weighted_rule"
    optimization_run_id: Optional[str] = None
    climate_regime: Optional[str] = None
    objective_name: Optional[str] = None
    current_score: Optional[float] = None
    optimized_score: Optional[float] = None
    recommendation_status: str = "improved"  # 'improved' | 'not_recommended' | 'neutral'
    change_records: List[ChangeRecord] = []
    initial_simulation_id: Optional[str] = None
    optimized_simulation_id: Optional[str] = None
    initial_geometry: Optional[Dict[str, Any]] = None
    optimized_geometry: Optional[Dict[str, Any]] = None
    geometry_changes: List[str] = []
    climate_dataset_id: Optional[str] = None
    climate_dataset_hash: Optional[str] = None
    limitations: List[str] = []
    thickness_overrides: Dict[str, float] = {}

class DesignReport(BaseModel):
    title: str
    generated_at: str
    design: ShelterDesign
    climate_info: Dict[str, Any]
    simulation_result: SimulationResult
    comparison: Optional[ComparisonResponse] = None
    materials_summary: Dict[str, Any]
    engineering_assumptions: List[str]
    limitations: List[str]

class TemperatureGraphRequest(BaseModel):
    hourly_data: List[Dict[str, Any]]


class ComparisonGraphRequest(BaseModel):
    initial_hourly: List[Dict[str, Any]]
    optimized_hourly: List[Dict[str, Any]]


class NodalGraphRequest(BaseModel):
    samples: List[Dict[str, Any]]


class PdfFromResultsRequest(BaseModel):
    design: ShelterDesign
    climate_info: Dict[str, Any] = {}
    simulation_result: SimulationResult
    comparison: Optional[ComparisonResponse] = None
    nodal_samples: Optional[List[Dict[str, Any]]] = None
    current_geometry: Optional[Dict[str, Any]] = None
    optimized_geometry: Optional[Dict[str, Any]] = None
    current_thermal_result: Optional[Dict[str, Any]] = None
    optimized_thermal_result: Optional[Dict[str, Any]] = None
    materials_db: Optional[Dict[str, Any]] = None


class ArchitectureGenerateRequest(BaseModel):
    design: ShelterDesign
    design_version: str = "current"
    wall_thickness_m: Optional[float] = None
    roof_thickness_m: Optional[float] = None
    floor_thickness_m: float = 0.15
    insulation_thickness_m: Optional[float] = None


class OptimizationPlanRequest(BaseModel):
    design: ShelterDesign
    initial_simulation_id: Optional[str] = None
    climate_override: Optional[Dict[str, Any]] = None


class OptimizationPlanResponse(BaseModel):
    optimization_run_id: str
    shelter_id: str
    initial_simulation_id: Optional[str] = None
    climate_dataset_id: str
    climate_dataset_hash: str
    climate_regime: str
    objective_name: str
    current_design: ShelterDesign
    optimized_design: ShelterDesign
    current_geometry: Dict[str, Any]
    optimized_geometry: Dict[str, Any]
    thickness_overrides: Dict[str, float]
    change_records: List[ChangeRecord]
    architectural_reasoning: List[str]
    is_cold: bool


class HeatFluxGraphRequest(BaseModel):
    hourly_data: List[Dict[str, Any]]
    optimized_hourly_data: Optional[List[Dict[str, Any]]] = None
    title: Optional[str] = None


class ThermalContourGraphRequest(BaseModel):
    samples: List[Dict[str, Any]]
    geometry: Optional[Dict[str, Any]] = None
    time_label: Optional[str] = None
    title: Optional[str] = None
    plane: str = "plan"  # 'plan' (x-z) | 'section' (x-y)


class EnvelopeTransferGraphRequest(BaseModel):
    current_surfaces: List[Dict[str, Any]]
    optimized_surfaces: Optional[List[Dict[str, Any]]] = None


class FloorPlanGraphRequest(BaseModel):
    geometry: Dict[str, Any]
    title: Optional[str] = None

class DetectedAnnotation(BaseModel):
    text: str
    box: Any
    value_m: Optional[float] = None
    unit: Optional[str] = None
    orientation: str = "horizontal"

class FloorPlanAnalysisResponse(BaseModel):
    success: bool
    has_dimensions: bool
    length_m: Optional[float] = None
    width_m: Optional[float] = None
    pixel_length: Optional[float] = None
    pixel_width: Optional[float] = None
    detected_unit: Optional[str] = None
    detected_scale: Optional[str] = None
    confidence: float = 0.0
    message: str = ""
    annotations: List[DetectedAnnotation] = []
    extracted_layout: Optional[Dict[str, Any]] = None
    preview_image: str = ""
    raw_preview_image: str = ""
    image_width: int = 0
    image_height: int = 0
    outer_box: Optional[Dict[str, int]] = None
    floorplan_id: Optional[str] = None
    shelter_id: Optional[str] = None


class FloorPlanSaveRequest(BaseModel):
    floorplan_id: str
    user_corrected_length_m: Optional[float] = None
    user_corrected_width_m: Optional[float] = None
    ceiling_height_m: Optional[float] = None


class UserRegisterRequest(BaseModel):
    fullName: str
    email: str
    password: str
    confirmPassword: Optional[str] = None
    role: Optional[str] = "architect"


class UserLoginRequest(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    role: str


class UserAuthResponse(BaseModel):
    status: str = "success"
    message: str
    token: str
    user: UserResponse


class ProjectCreateRequest(BaseModel):
    name: str
    location_id: str = "ladakh"
    shelter_type: str = "Community Shelter"
    length_m: float = Field(default=4.0, ge=1.5, le=30.0)
    width_m: float = Field(default=3.0, ge=1.5, le=30.0)
    height_m: float = Field(default=2.8, ge=1.8, le=10.0)
    orientation_deg: float = Field(default=180.0, ge=0.0, le=360.0)
    wall_material_id: str = "adobe_mud"
    roof_material_id: str = "mud_straw_timber"
    insulation_id: str = "straw_woodwool"
    window_count: int = Field(default=2, ge=0, le=12)
    window_width_m: float = Field(default=1.2, ge=0.3, le=4.0)
    window_height_m: float = Field(default=1.0, ge=0.3, le=3.0)
    glazing_id: str = "double_low_e"
    advanced_settings: Optional[AdvancedSettings] = None
    floorplan_id: Optional[str] = None
    status: str = "in_progress"


class ProjectUpdateRequest(BaseModel):
    name: Optional[str] = None
    location_id: Optional[str] = None
    shelter_type: Optional[str] = None
    length_m: Optional[float] = None
    width_m: Optional[float] = None
    height_m: Optional[float] = None
    orientation_deg: Optional[float] = None
    wall_material_id: Optional[str] = None
    roof_material_id: Optional[str] = None
    insulation_id: Optional[str] = None
    window_count: Optional[int] = None
    window_width_m: Optional[float] = None
    window_height_m: Optional[float] = None
    glazing_id: Optional[str] = None
    advanced_settings: Optional[AdvancedSettings] = None
    floorplan_id: Optional[str] = None
    status: Optional[str] = None
    redesigned_config: Optional[Dict[str, Any]] = None
    last_active_step: Optional[str] = None


class ProjectRenameRequest(BaseModel):
    name: str


class ProjectStatusRequest(BaseModel):
    status: str  # 'in_progress' or 'completed'


class ProjectSummaryResponse(BaseModel):
    id: str
    name: str
    user_id: Optional[str] = None
    location_id: str
    location_name: Optional[str] = None
    region: Optional[str] = None
    shelter_type: str
    length_m: float
    width_m: float
    height_m: float
    orientation_deg: float
    wall_material_id: str
    wall_material_name: Optional[str] = None
    roof_material_id: str
    roof_material_name: Optional[str] = None
    insulation_id: str
    insulation_name: Optional[str] = None
    window_count: int
    window_width_m: float
    window_height_m: float
    glazing_id: str
    glazing_name: Optional[str] = None
    advanced_settings: Optional[Dict[str, Any]] = None
    floorplan_id: Optional[str] = None
    status: str = "in_progress"
    redesigned_config: Optional[Dict[str, Any]] = None
    last_active_step: str = "design"
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    has_simulation: bool = False
    mean_indoor_temp: Optional[float] = None
    temp_at_2am: Optional[float] = None
    peak_heat_loss_kw: Optional[float] = None
    comfort_verdict: Optional[str] = None
    simulation_id: Optional[str] = None


class ArchitectProfileResponse(BaseModel):
    id: str
    email: str
    name: str
    role: str
    total_projects: int = 0
    in_progress_projects: int = 0
    completed_projects: int = 0
    created_at: Optional[str] = None


class PropertyVerificationRecord(BaseModel):
    value: Optional[Any] = None
    unit: str
    source_name: Optional[str] = None
    reference: Optional[str] = None
    test_conditions: Optional[str] = None
    verification_status: str = "unavailable"  # 'verified' | 'user_verified' | 'datasheet_uploaded' | 'unavailable'
    verified_by: Optional[str] = None
    notes: Optional[str] = None


class CustomMaterialCreateRequest(BaseModel):
    id: Optional[str] = None
    name: str
    material_type: str  # 'wall' | 'roof' | 'insulation' | 'glazing'
    material_family: str
    grade_variant: str
    moisture_level: Optional[str] = None
    manufacturing_process: Optional[str] = None
    is_local_earth: bool = False
    description: Optional[str] = ""
    thickness_m: Optional[float] = None
    conductivity_w_mk: Optional[float] = None
    density_kg_m3: Optional[float] = None
    specific_heat_j_kgk: Optional[float] = None
    thermal_resistance_m2k_w: Optional[float] = None
    solar_absorptance: Optional[float] = None
    thermal_absorptance: Optional[float] = None
    u_value: Optional[float] = None
    shgc: Optional[float] = None
    moisture_properties: Optional[Dict[str, Any]] = None
    structural_strength: Optional[Dict[str, Any]] = None
    durability_properties: Optional[Dict[str, Any]] = None
    source_name: Optional[str] = None
    reference: Optional[str] = None
    test_conditions: Optional[str] = None
    property_records: Optional[Dict[str, Any]] = None


class MaterialPropertyVerifyRequest(BaseModel):
    property_name: str
    value: Any
    unit: Optional[str] = None
    source_name: str
    reference: str
    test_conditions: str
    notes: Optional[str] = None


class WeatherFetchRequest(BaseModel):
    location_id: Optional[str] = None
    location_name: str
    region: Optional[str] = ""
    latitude: float
    longitude: float
    altitude_m: Optional[float] = None
    mode: str = "live"  # 'live' | 'historical'
    date: Optional[str] = None  # YYYY-MM-DD for historical observations
    save_to_db: bool = True





