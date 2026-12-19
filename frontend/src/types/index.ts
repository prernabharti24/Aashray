export interface AdvancedSettings {
  solar_absorptance_override?: number;
  internal_convection_coeff: number;
  external_convection_coeff: number;
  infiltration_rate_ach: number;
  internal_heat_gain_w: number;
  ground_coupling_factor: number;
  time_step_sec: number;
  custom_rooms?: ArchitecturalRoom[];
  custom_partitions?: ArchitecturalWallSegment[];
  custom_doors?: ArchitecturalDoor[];
  custom_windows?: ArchitecturalWindow[];
  wall_thickness_override_m?: number;
  roof_type_override?: 'gable' | 'flat' | 'shed';
  extracted_layout?: {
    source?: string;
    rooms?: ArchitecturalRoom[];
    partitions?: ArchitecturalWallSegment[];
    doors?: ArchitecturalDoor[];
    windows?: ArchitecturalWindow[];
  } | null;
}

export interface ShelterDesign {
  id: string;
  name: string;
  user_id?: string;
  location_id: string;
  shelter_type: string;
  length_m: number;
  width_m: number;
  height_m: number;
  orientation_deg: number;
  wall_material_id: string;
  roof_material_id: string;
  insulation_id: string;
  window_count: number;
  window_width_m: number;
  window_height_m: number;
  glazing_id: string;
  advanced_settings: AdvancedSettings;
  floorplan_id?: string;
  status?: 'in_progress' | 'completed';
  redesigned_config?: any;
  last_active_step?: string;
  created_at?: string;
  updated_at?: string;
}

export interface User {
  id: string;
  email: string;
  name: string;
  role: string;
}

export interface ArchitectProfile extends User {
  total_projects: number;
  in_progress_projects: number;
  completed_projects: number;
  created_at?: string;
}

export interface ProjectSummary {
  id: string;
  name: string;
  user_id?: string;
  location_id: string;
  location_name?: string;
  region?: string;
  shelter_type: string;
  length_m: number;
  width_m: number;
  height_m: number;
  orientation_deg: number;
  wall_material_id: string;
  wall_material_name?: string;
  roof_material_id: string;
  roof_material_name?: string;
  insulation_id: string;
  insulation_name?: string;
  window_count: number;
  window_width_m: number;
  window_height_m: number;
  glazing_id: string;
  glazing_name?: string;
  advanced_settings?: AdvancedSettings;
  floorplan_id?: string;
  status: 'in_progress' | 'completed';
  redesigned_config?: any;
  last_active_step: string;
  created_at?: string;
  updated_at?: string;
  has_simulation?: boolean;
  mean_indoor_temp?: number;
  temp_at_2am?: number;
  peak_heat_loss_kw?: number;
  comfort_verdict?: string;
  simulation_id?: string;
}

export interface ProjectDetailResponse {
  project: ProjectSummary;
  design: ShelterDesign;
  latest_simulation?: SimulationResult | null;
  latest_thermal_simulation?: ThermalSimulationResult | null;
}

export interface SurfaceThermalPerformance {
  surface_id: string;
  name: string;
  area_m2: number;
  thickness_m: number;
  u_value_w_m2k: number;
  r_total_m2k_w: number;
  mean_exterior_temp_c: number;
  mean_interior_temp_c: number;
  min_exterior_temp_c: number;
  max_exterior_temp_c: number;
  heat_flux_w_m2: number;
  heat_transfer_w: number;
  heat_loss_percent: number;
  flux_method?: string;
  heat_transfer_direction?: string;
}

export interface MaterialThermalContribution {
  component: string;
  material_id: string;
  material_name: string;
  material_family?: string | null;
  thickness_m: number;
  conductivity_w_mk: number;
  density_kg_m3: number;
  specific_heat_j_kgk: number;
  thermal_resistance_m2k_w: number;
  thermal_capacitance_kj_k: number;
  verification_status: string;
}

export interface ElmerHourlyPoint {
  hour: number;
  time_label: string;
  time_sec?: number | null;
  outdoor_temp_c: number;
  sol_air_roof_c: number;
  indoor_temp_c: number;
  wall_ext_temp_c: number;
  wall_int_temp_c: number;
  roof_ext_temp_c: number;
  roof_int_temp_c: number;
  solar_irradiance_w_m2: number;
  relative_humidity_pct?: number | null;
  wind_speed_m_s: number;
  wind_direction_deg?: number | null;
  wall_heat_flux_w_m2: number;
  roof_heat_flux_w_m2: number;
  total_heat_loss_w: number;
  solar_gain_w: number;
  is_sunset: boolean;
  is_2am: boolean;
  is_sunrise: boolean;
}

export interface ElmerSolverMetadata {
  solver_executable: string;
  solver_version?: string | null;
  mesh_nodes: number;
  mesh_elements: number;
  mesh_boundary_elements: number;
  execution_time_sec: number;
  simulation_dir: string;
  vtu_files: string[];
  scalars_file?: string | null;
  solver_log_file?: string | null;
}

export interface ThermalSimulationResult {
  simulation_id: string;
  shelter_id: string;
  shelter_name: string;
  simulation_type: 'steady_state' | 'transient' | string;
  engine_used: string;
  status: string;
  mean_indoor_temp_c: number;
  min_indoor_temp_c: number;
  max_indoor_temp_c: number;
  indoor_temp_at_2am_c: number;
  outdoor_temp_at_2am_c: number;
  mean_outdoor_temp_c: number;
  total_heat_loss_kwh: number;
  peak_heat_loss_kw: number;
  total_solar_gain_kwh: number;
  mean_wall_heat_flux_w_m2: number;
  mean_roof_heat_flux_w_m2: number;
  thermal_damping_ratio: number;
  thermal_lag_hours: number;
  comfort_verdict: string;
  surface_performance: SurfaceThermalPerformance[];
  material_performance: MaterialThermalContribution[];
  hourly_data: ElmerHourlyPoint[];
  surface_temperatures_3d: Record<string, number>;
  nodal_temperature_samples?: Array<{
    x_m: number;
    y_m: number;
    z_m: number;
    temperature_c: number;
  }>;
  geometry?: ArchitecturalGeometry | {
    fingerprint?: string;
    parameters?: Record<string, number | string>;
    components?: Array<Record<string, unknown>>;
    limitations?: string[];
    envelope?: Record<string, unknown>;
  };
  nodal_temperature_range_c: {
    min_c?: number;
    max_c?: number;
    mean_c?: number;
    timestep_index?: number;
    time_sec?: number | null;
    time_label?: string;
    vtu_file?: string;
    node_count?: number;
    [key: string]: any;
  };
  timestep_metadata?: Record<string, any>;
  weather_provenance: Record<string, any>;
  solver_metadata: ElmerSolverMetadata;
  design_suggestions: string[];
  analytical_check?: Record<string, any> | null;
}

export interface ThermalSimulationStatus {
  simulation_id: string;
  shelter_id: string;
  simulation_type: string;
  status: 'queued' | 'running' | 'completed' | 'failed';
  progress_stage: string;
  error_message?: string | null;
  created_at?: string | null;
  completed_at?: string | null;
}

export interface ElmerHealthStatus {
  solver_path?: string | null;
  grid_path?: string | null;
  gui_path?: string | null;
  solver_available: boolean;
  grid_available: boolean;
  gui_available: boolean;
  solver_version?: string | null;
  error_message?: string | null;
}

export interface CreateProjectInput {
  name: string;
  location_id: string;
  shelter_type: string;
  length_m: number;
  width_m: number;
  height_m: number;
  orientation_deg?: number;
  wall_material_id?: string;
  roof_material_id?: string;
  insulation_id?: string;
  window_count?: number;
  window_width_m?: number;
  window_height_m?: number;
  glazing_id?: string;
  advanced_settings?: Partial<AdvancedSettings>;
  floorplan_id?: string;
  status?: 'in_progress' | 'completed';
}

export type WeatherDataType = 'live_weather' | 'historical_observations' | 'typical_meteorological';

export interface Climate {
  id: string;
  name: string;
  region: string;
  altitude_m: number;
  description: string;
  latitude: number;
  longitude?: number;
  design_day: string;
  hourly_outdoor_temp: number[];
  hourly_relative_humidity?: number[];
  hourly_solar_irradiance: number[];
  hourly_dni?: number[];
  hourly_dhi?: number[];
  hourly_wind_speed: number[];
  hourly_wind_direction?: number[];
  ground_temp: number;
  recommended_focus: string;
  data_type?: WeatherDataType;
  source_name?: string;
  source_reference?: string;
  observation_period?: string;
  verification_status?: 'verified' | 'unavailable';
}

export interface PropertyRecord {
  value: any;
  unit: string;
  source_name?: string | null;
  reference?: string | null;
  test_conditions?: string | null;
  verification_status: 'verified' | 'user_verified' | 'datasheet_uploaded' | 'unavailable';
  verified_by?: string | null;
  notes?: string | null;
}

export interface MaterialItem {
  id: string;
  name: string;
  category: string;
  material_type?: 'wall' | 'roof' | 'insulation' | 'glazing';
  material_family?: string;
  grade_variant?: string;
  moisture_level?: string;
  manufacturing_process?: string;
  is_local_earth: boolean;
  description: string;
  thickness_m?: number | null;
  conductivity_w_mk?: number | null;
  density_kg_m3?: number | null;
  specific_heat_j_kgk?: number | null;
  thermal_resistance_m2k_w?: number | null;
  solar_absorptance?: number | null;
  thermal_absorptance?: number | null;
  emissivity?: number | null;
  u_value_w_m2k?: number | null;
  u_reduction_factor?: number | null;
  u_value?: number | null;
  shgc?: number | null;
  thermal_mass_rating?: string | null;
  moisture_properties?: Record<string, any> | null;
  structural_strength?: Record<string, any> | null;
  durability_properties?: Record<string, any> | null;
  property_records?: Record<string, PropertyRecord> | null;
  verification_status?: 'verified' | 'partial' | 'pending_architect_verification' | 'unavailable';
  datasheet_filename?: string | null;
}

export interface MaterialsDB {
  wall_materials: MaterialItem[];
  roof_materials: MaterialItem[];
  insulation_materials: MaterialItem[];
  glazing_types: MaterialItem[];
}

export interface HourlyPoint {
  hour: number;
  time_label: string;
  outdoor_temp: number;
  indoor_temp: number;
  solar_irradiance: number;
  solar_gain_w: number;
  heat_loss_w: number;
  relative_humidity?: number | null;
  wind_speed?: number | null;
  wind_direction?: number | null;
  is_sunset: boolean;
  is_2am: boolean;
  is_sunrise: boolean;
}

export interface HeatLossBreakdown {
  roof_percent: number;
  roof_watts: number;
  walls_percent: number;
  walls_watts: number;
  windows_percent: number;
  windows_watts: number;
  ventilation_percent: number;
  ventilation_watts: number;
  ground_percent: number;
  ground_watts: number;
  dominant_path: string;
}

export interface SimulationResult {
  design_id: string;
  design_name: string;
  engine_used: string;
  is_reduced_order: boolean;
  transparency_disclaimer: string;
  mean_indoor_temp: number;
  min_indoor_temp: number;
  max_indoor_temp: number;
  temp_at_2am: number;
  outdoor_temp_at_2am: number;
  total_heat_loss_kwh: number;
  peak_heat_loss_kw: number;
  total_solar_gain_kwh: number;
  thermal_damping_ratio: number;
  thermal_lag_hours: number;
  comfort_verdict: string;
  hourly_data: HourlyPoint[];
  heat_loss_breakdown: HeatLossBreakdown;
  design_suggestions: string[];
  weather_provenance?: {
    location_id?: string;
    location_name?: string;
    latitude?: number;
    longitude?: number;
    altitude_m?: number;
    data_type?: WeatherDataType;
    source_name?: string;
    source_reference?: string;
    observation_period?: string;
    verification_status?: string;
  };
  material_provenance?: Record<string, any>;
}

export interface ComparisonMetric {
  metric: string;
  unit: string;
  current_value: number;
  recommended_value: number;
  difference: number;
  is_better: boolean;
  explanation: string;
}

export interface ArchitecturalWallSegment {
  id: string;
  role: 'exterior' | 'partition' | 'wing' | string;
  axis: 'x' | 'z' | string;
  x: number;
  z: number;
  length_m: number;
  thickness_m: number;
  structural_thickness_m?: number;
  height_m: number;
  y_bottom_m: number;
  facade: 'front' | 'back' | 'left' | 'right' | 'interior' | string;
  material_id: string;
  has_insulation: boolean;
  insulation_thickness_m: number;
  is_open: boolean;
}

export interface ArchitecturalDoor {
  id: string;
  facade: 'front' | 'back' | 'left' | 'right' | string;
  x: number;
  z: number;
  y_bottom_m: number;
  width_m: number;
  height_m: number;
  swing: 'inward' | 'outward' | 'sliding' | string;
  hinge: 'left' | 'right' | string;
  label: string;
  simulated_in_fem?: boolean;
}

export interface ArchitecturalWindow {
  id: string;
  facade: 'front' | 'back' | 'left' | 'right' | string;
  x: number;
  z: number;
  sill_height_m: number;
  width_m: number;
  height_m: number;
  glazing_id: string;
  label: string;
  orientation_deg: number;
}

export interface ArchitecturalRoom {
  id: string;
  label: string;
  purpose: string;
  x: number;
  z: number;
  width_m: number;
  depth_m: number;
  area_m2: number;
  is_open: boolean;
}

export interface ArchitecturalGeometry {
  shelter_id: string;
  shelter_name?: string;
  shelter_type: string;
  typology: 'community' | 'barrack' | 'transit' | 'residence' | 'custom' | string;
  design_version: 'current' | 'optimized' | string;
  fingerprint: string;
  parameters: Record<string, number | string>;
  envelope: {
    length_m: number;
    width_m: number;
    height_m: number;
    wall_thickness_m: number;
    roof_thickness_m: number;
    floor_thickness_m: number;
    insulation_thickness_m: number;
    total_wall_thickness_m: number;
    roof_type: 'flat' | 'gable' | 'shed' | string;
    roof_pitch_deg: number;
    roof_ridge_height_m: number;
    roof_overhang_m: number;
    floor_area_m2: number;
    net_indoor_area_m2: number;
    volume_m3: number;
    orientation_deg: number;
    orientation_label: string;
    north_arrow_rotation_deg: number;
    gross_wall_area_m2: number;
    total_window_area_m2: number;
    wwr_percent: number;
    is_semi_open: boolean;
  };
  walls: ArchitecturalWallSegment[];
  doors: ArchitecturalDoor[];
  windows: ArchitecturalWindow[];
  rooms: ArchitecturalRoom[];
  materials: {
    wall_material_id: string;
    roof_material_id: string;
    insulation_id: string;
    glazing_id: string;
  };
  components?: Array<Record<string, unknown>>;
  annotations: {
    north_arrow_rotation_deg: number;
    front_facade_direction: string;
    back_facade_direction: string;
    left_facade_direction: string;
    right_facade_direction: string;
    unit: string;
    scale_bar_m: number;
  };
  limitations: string[];
}

export interface ChangeRecord {
  parameter: string;
  category: string;
  current_value: string;
  recommended_value: string;
  reason: string;
  expected_effect: string;
}

export interface OptimizationPlanResponse {
  optimization_run_id: string;
  shelter_id: string;
  initial_simulation_id?: string | null;
  climate_dataset_id: string;
  climate_dataset_hash: string;
  climate_regime: string;
  objective_name: string;
  current_design: ShelterDesign;
  optimized_design: ShelterDesign;
  current_geometry: ArchitecturalGeometry;
  optimized_geometry: ArchitecturalGeometry;
  thickness_overrides: Record<string, number>;
  change_records: ChangeRecord[];
  architectural_reasoning: string[];
  is_cold: boolean;
}

export interface ComparisonResponse {
  current_design: ShelterDesign;
  recommended_design: ShelterDesign;
  current_result: SimulationResult;
  recommended_result: SimulationResult;
  metrics: ComparisonMetric[];
  architectural_reasoning: string[];
  optimization_method?: string;
  optimization_run_id?: string | null;
  climate_regime?: string | null;
  objective_name?: string | null;
  current_score?: number | null;
  optimized_score?: number | null;
  recommendation_status?: 'improved' | 'not_recommended' | 'neutral' | string;
  change_records?: ChangeRecord[];
  initial_simulation_id?: string | null;
  optimized_simulation_id?: string | null;
  initial_geometry?: ArchitecturalGeometry | Record<string, unknown> | null;
  optimized_geometry?: ArchitecturalGeometry | Record<string, unknown> | null;
  geometry_changes?: string[];
  climate_dataset_id?: string | null;
  climate_dataset_hash?: string | null;
  limitations?: string[];
  thickness_overrides?: Record<string, number>;
}

export interface ElmerGuiLaunchResponse {
  launched: boolean;
  pid?: number;
  gui_path: string;
  target_hint?: string | null;
  files: Record<string, string | number | null>;
  note: string;
}

export type WorkflowStageId =
  | 'home'
  | 'dashboard'
  | 'workspace'
  | 'login'
  | 'design'
  | 'climate'
  | 'current-model'
  | 'current-simulation'
  | 'simulation'
  | 'results'
  | 'optimization'
  | 'modified-model'
  | 'optimized-simulation'
  | 'comparison'
  | 'report';

export interface DesignReport {
  title: string;
  generated_at: string;
  design: ShelterDesign;
  climate_info: Climate;
  simulation_result: SimulationResult;
  comparison?: ComparisonResponse;
  materials_summary: Record<string, string>;
  engineering_assumptions: string[];
  limitations: string[];
}

export interface DetectedAnnotation {
  text: string;
  box: number[][];
  value_m?: number;
  unit?: string;
  orientation?: string;
}

export interface FloorPlanAnalysisResponse {
  success: boolean;
  has_dimensions: boolean;
  length_m?: number;
  width_m?: number;
  pixel_length?: number;
  pixel_width?: number;
  floorplan_id?: string;
  shelter_id?: string;
  detected_unit?: string;
  detected_scale?: string;
  confidence: number;
  message: string;
  annotations: DetectedAnnotation[];
  extracted_layout?: {
    source?: string;
    rooms?: ArchitecturalRoom[];
    partitions?: ArchitecturalWallSegment[];
    doors?: ArchitecturalDoor[];
    windows?: ArchitecturalWindow[];
  } | null;
  preview_image: string;
  raw_preview_image: string;
  image_width: number;
  image_height: number;
  outer_box?: {
    x: number;
    y: number;
    width: number;
    height: number;
  };
}

export interface FloorPlanRecord {
  id: string;
  shelter_id?: string;
  filename: string;
  calibrated_length_m?: number;
  calibrated_width_m?: number;
  ceiling_height_m?: number;
  user_corrected_length_m?: number;
  user_corrected_width_m?: number;
  user_corrected_height_m?: number;
  detection_status?: string;
  scale_ratio?: string;
  created_at?: string;
}
