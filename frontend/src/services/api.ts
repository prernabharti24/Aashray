import type {
  ShelterDesign,
  Climate,
  MaterialsDB,
  MaterialItem,
  ComparisonResponse,
  FloorPlanAnalysisResponse,
  ArchitectProfile,
  ProjectSummary,
  ProjectDetailResponse,
  CreateProjectInput,
  ThermalSimulationResult,
  ThermalSimulationStatus,
  ElmerHealthStatus,
  ArchitecturalGeometry,
  OptimizationPlanResponse,
  ElmerGuiLaunchResponse
} from '../types';

const API_BASE = 'http://localhost:8000/api';

// Fallback embedded datasets for client-side resilience
export const DEFAULT_CLIMATES: Climate[] = [
  {
    id: "ladakh",
    name: "Ladakh (High-Altitude Cold Desert)",
    region: "Northern Himalayas, India",
    altitude_m: 3500,
    description: "Sub-zero night temperatures, extreme diurnal swings, high solar irradiance due to thin atmosphere, strong cold winds.",
    latitude: 34.15,
    design_day: "Winter Peak (January)",
    hourly_outdoor_temp: [-12.0, -13.5, -14.2, -14.8, -15.0, -14.5, -13.0, -9.5, -5.0, -1.0, 2.0, 3.5, 4.0, 3.0, 0.5, -2.5, -6.0, -8.5, -9.8, -10.5, -11.0, -11.5, -11.8, -12.0],
    hourly_solar_irradiance: [0, 0, 0, 0, 0, 0, 80, 320, 580, 780, 920, 980, 950, 840, 650, 410, 150, 0, 0, 0, 0, 0, 0, 0],
    hourly_wind_speed: [3.5, 3.2, 3.0, 2.8, 3.0, 3.5, 4.2, 5.0, 6.2, 7.5, 8.0, 8.5, 8.0, 7.2, 6.5, 5.8, 5.0, 4.5, 4.0, 3.8, 3.6, 3.5, 3.5, 3.5],
    ground_temp: -2.0,
    recommended_focus: "High thermal mass for night heat retention, heavy roof insulation, double glazed south-facing windows for solar heat trap."
  },
  {
    id: "dras",
    name: "Dras (Extreme Cold / High Altitude)",
    region: "Kargil, Ladakh",
    altitude_m: 3280,
    description: "Second coldest inhabited place on earth. Severe freezing winds and extreme night thermal shock.",
    latitude: 34.43,
    design_day: "Winter Peak (January)",
    hourly_outdoor_temp: [-22.0, -23.5, -24.5, -25.0, -25.2, -24.8, -23.0, -18.5, -14.0, -9.0, -5.5, -3.0, -2.5, -4.0, -7.5, -11.0, -15.0, -18.0, -19.5, -20.5, -21.0, -21.5, -21.8, -22.0],
    hourly_solar_irradiance: [0, 0, 0, 0, 0, 0, 50, 280, 520, 710, 850, 900, 870, 760, 580, 350, 100, 0, 0, 0, 0, 0, 0, 0],
    hourly_wind_speed: [4.5, 4.2, 4.0, 3.8, 4.0, 4.5, 5.5, 6.8, 8.0, 9.5, 10.0, 10.5, 10.0, 9.0, 8.0, 7.0, 6.0, 5.5, 5.0, 4.8, 4.6, 4.5, 4.5, 4.5],
    ground_temp: -6.0,
    recommended_focus: "Maximum envelope airtightness, multi-layer earth/straw composite walls, super-insulated roof."
  },
  {
    id: "jaisalmer",
    name: "Jaisalmer (Hot & Dry Desert)",
    region: "Thar Desert, Rajasthan",
    altitude_m: 225,
    description: "Intense daytime solar baking, high ambient temperatures, cool desert nights with large diurnal range.",
    latitude: 26.91,
    design_day: "Summer Peak (May)",
    hourly_outdoor_temp: [28.0, 27.0, 26.2, 25.5, 25.0, 25.5, 28.0, 32.0, 36.5, 40.0, 43.0, 45.5, 46.5, 46.0, 44.5, 42.0, 39.0, 36.0, 33.5, 31.8, 30.5, 29.5, 28.8, 28.2],
    hourly_solar_irradiance: [0, 0, 0, 0, 0, 0, 120, 380, 650, 850, 980, 1040, 1010, 910, 740, 500, 240, 40, 0, 0, 0, 0, 0, 0],
    hourly_wind_speed: [2.5, 2.2, 2.0, 1.8, 2.0, 2.5, 3.0, 3.8, 4.5, 5.2, 5.8, 6.0, 5.8, 5.5, 5.0, 4.5, 4.0, 3.5, 3.0, 2.8, 2.6, 2.5, 2.5, 2.5],
    ground_temp: 30.0,
    recommended_focus: "Thick sandstone/earth walls for time-lag thermal damping, shaded roof overhangs, minimal west glazed openings."
  },
  {
    id: "delhi",
    name: "Delhi / NCR (Composite Climate)",
    region: "Northern Plains",
    altitude_m: 216,
    description: "Extreme seasons: intensely hot summers, cold winter snaps, high humidity during monsoon.",
    latitude: 28.61,
    design_day: "Winter / Spring Transition",
    hourly_outdoor_temp: [7.0, 6.2, 5.5, 4.8, 4.5, 5.0, 7.5, 11.0, 15.0, 18.5, 21.0, 23.0, 23.8, 23.0, 21.5, 19.0, 16.0, 13.5, 11.5, 10.0, 9.0, 8.2, 7.6, 7.2],
    hourly_solar_irradiance: [0, 0, 0, 0, 0, 0, 60, 250, 480, 680, 820, 880, 850, 740, 560, 340, 110, 0, 0, 0, 0, 0, 0, 0],
    hourly_wind_speed: [1.5, 1.2, 1.0, 1.0, 1.2, 1.5, 2.0, 2.5, 3.0, 3.5, 3.8, 4.0, 3.8, 3.5, 3.0, 2.5, 2.0, 1.8, 1.5, 1.4, 1.3, 1.2, 1.2, 1.2],
    ground_temp: 14.0,
    recommended_focus: "Balanced insulation and cross-ventilation flexibility with moderate thermal mass."
  },
  {
    id: "shillong",
    name: "Shillong (Cold & Cloudy Mountain)",
    region: "Meghalaya, North East",
    altitude_m: 1525,
    description: "High humidity, overcast skies, cool temperatures year-round, damp chill.",
    latitude: 25.57,
    design_day: "Winter Cloud (December)",
    hourly_outdoor_temp: [4.0, 3.5, 3.0, 2.5, 2.2, 2.8, 4.5, 7.0, 9.8, 12.0, 13.5, 14.5, 14.8, 14.0, 12.5, 10.5, 8.5, 7.0, 6.0, 5.2, 4.8, 4.5, 4.2, 4.0],
    hourly_solar_irradiance: [0, 0, 0, 0, 0, 0, 40, 180, 340, 460, 540, 580, 560, 490, 380, 220, 70, 0, 0, 0, 0, 0, 0, 0],
    hourly_wind_speed: [2.0, 1.8, 1.8, 1.5, 1.8, 2.2, 2.8, 3.5, 4.0, 4.5, 4.8, 5.0, 4.8, 4.2, 3.8, 3.2, 2.8, 2.5, 2.2, 2.0, 2.0, 2.0, 2.0, 2.0],
    ground_temp: 8.0,
    recommended_focus: "Moisture barrier with local bamboo-timber hybrid walls, insulated sloping roof."
  },
  {
    id: "bhopal",
    name: "Bhopal (Composite / Central Plateau)",
    region: "Madhya Pradesh, Central India",
    altitude_m: 527,
    description: "Central plateau climate with warm dry summers, mild winters (no snowfall), and July-August monsoon precipitation.",
    latitude: 23.25,
    design_day: "Composite Assessment",
    hourly_outdoor_temp: [12.0, 11.2, 10.5, 9.8, 9.5, 10.2, 12.5, 16.0, 19.5, 22.5, 24.5, 25.5, 25.0, 24.0, 22.5, 20.0, 17.5, 15.5, 14.5, 13.8, 13.2, 12.8, 12.5, 12.2],
    hourly_solar_irradiance: [0, 0, 0, 0, 0, 0, 70, 290, 530, 720, 840, 890, 860, 750, 570, 340, 100, 0, 0, 0, 0, 0, 0, 0],
    hourly_wind_speed: [2.0, 1.8, 1.5, 1.5, 1.8, 2.2, 2.8, 3.2, 3.8, 4.2, 4.5, 4.6, 4.5, 4.0, 3.5, 3.0, 2.6, 2.4, 2.2, 2.0, 2.0, 2.0, 2.0, 2.0],
    ground_temp: 20.0,
    recommended_focus: "High thermal mass earth walls (Adobe/CSEB) for daytime damping, shaded south overhangs, night cross-ventilation."
  }
];

export const DEFAULT_MATERIALS: MaterialsDB = {
  wall_materials: [
    {
      id: "adobe_mud",
      name: "Adobe / Sun-Dried Mud Brick (300mm)",
      category: "earth",
      is_local_earth: true,
      description: "Traditional high thermal mass earthen brick with excellent diurnal thermal damping and zero embodied carbon.",
      thickness_m: 0.30,
      conductivity_w_mk: 0.55,
      density_kg_m3: 1700,
      specific_heat_j_kgk: 1150,
      solar_absorptance: 0.65,
      emissivity: 0.90,
      u_value_w_m2k: 1.45,
      thermal_mass_rating: "High (10-12h lag)"
    },
    {
      id: "rammed_earth",
      name: "Stabilized Rammed Earth (350mm)",
      category: "earth",
      is_local_earth: true,
      description: "Compacted monolithic earth wall offering superb heat retention for cold nights and thermal flywheels.",
      thickness_m: 0.35,
      conductivity_w_mk: 0.70,
      density_kg_m3: 1950,
      specific_heat_j_kgk: 1260,
      solar_absorptance: 0.70,
      emissivity: 0.90,
      u_value_w_m2k: 1.60,
      thermal_mass_rating: "Very High (12-14h lag)"
    },
    {
      id: "cseb_blocks",
      name: "Compressed Stabilized Earth Block - CSEB (230mm)",
      category: "earth",
      is_local_earth: true,
      description: "Engineered local soil blocks stabilized with 5% lime/cement for high durability and thermal capacitance.",
      thickness_m: 0.23,
      conductivity_w_mk: 0.85,
      density_kg_m3: 1850,
      specific_heat_j_kgk: 1000,
      solar_absorptance: 0.68,
      emissivity: 0.88,
      u_value_w_m2k: 2.30,
      thermal_mass_rating: "Moderate-High (8-10h lag)"
    },
    {
      id: "local_stone",
      name: "Local Rubble / Granite Masonry (350mm)",
      category: "stone",
      is_local_earth: true,
      description: "Traditional Himalayan / desert stone construction. Extreme thermal mass, high conductivity.",
      thickness_m: 0.35,
      conductivity_w_mk: 1.80,
      density_kg_m3: 2300,
      specific_heat_j_kgk: 880,
      solar_absorptance: 0.75,
      emissivity: 0.92,
      u_value_w_m2k: 2.85,
      thermal_mass_rating: "High mass, needs insulation in cold"
    },
    {
      id: "red_brick",
      name: "Standard Red Clay Brick (230mm)",
      category: "masonry",
      is_local_earth: false,
      description: "Standard kiln-fired clay brick with mortar plaster.",
      thickness_m: 0.23,
      conductivity_w_mk: 0.80,
      density_kg_m3: 1800,
      specific_heat_j_kgk: 840,
      solar_absorptance: 0.70,
      emissivity: 0.90,
      u_value_w_m2k: 2.20,
      thermal_mass_rating: "Moderate (6-8h lag)"
    },
    {
      id: "concrete_block",
      name: "Concrete Block Wall (200mm)",
      category: "masonry",
      is_local_earth: false,
      description: "Cast hollow or dense concrete masonry block.",
      thickness_m: 0.20,
      conductivity_w_mk: 1.30,
      density_kg_m3: 2100,
      specific_heat_j_kgk: 880,
      solar_absorptance: 0.65,
      emissivity: 0.90,
      u_value_w_m2k: 3.10,
      thermal_mass_rating: "Moderate mass, poor insulation"
    }
  ],
  roof_materials: [
    {
      id: "mud_straw_timber",
      name: "Mud-Plastered Timber / Poplar Twig Roof (150mm)",
      category: "earth",
      is_local_earth: true,
      description: "Traditional Ladakhi flat roof composed of local poplar rafters, willow twigs, dry straw, and compacted clay silt.",
      thickness_m: 0.15,
      conductivity_w_mk: 0.35,
      density_kg_m3: 1200,
      specific_heat_j_kgk: 1300,
      solar_absorptance: 0.60,
      emissivity: 0.90,
      u_value_w_m2k: 1.60
    },
    {
      id: "thatch_bamboo",
      name: "Thatch & Bamboo Sloped Roof (120mm)",
      category: "bio",
      is_local_earth: true,
      description: "Bio-based local thatch grass / reed on bamboo frame. Natural micro-porous insulating layer.",
      thickness_m: 0.12,
      conductivity_w_mk: 0.15,
      density_kg_m3: 350,
      specific_heat_j_kgk: 1600,
      solar_absorptance: 0.50,
      emissivity: 0.85,
      u_value_w_m2k: 1.10
    },
    {
      id: "rcc_concrete",
      name: "RCC Concrete Slab (150mm)",
      category: "masonry",
      is_local_earth: false,
      description: "Reinforced cement concrete flat slab. Rapid night cooling without insulation.",
      thickness_m: 0.15,
      conductivity_w_mk: 1.40,
      density_kg_m3: 2400,
      specific_heat_j_kgk: 900,
      solar_absorptance: 0.70,
      emissivity: 0.90,
      u_value_w_m2k: 3.40
    },
    {
      id: "cgi_sheet",
      name: "Corrugated Galvanized Iron (CGI) Sheet (1.5mm)",
      category: "metal",
      is_local_earth: false,
      description: "Uninsulated corrugated tin/sheet metal roof. Extremely high thermal conductivity and rapid heat loss.",
      thickness_m: 0.0015,
      conductivity_w_mk: 45.0,
      density_kg_m3: 7800,
      specific_heat_j_kgk: 480,
      solar_absorptance: 0.75,
      emissivity: 0.25,
      u_value_w_m2k: 5.80
    }
  ],
  insulation_materials: [
    {
      id: "none",
      name: "None (Uninsulated)",
      category: "none",
      is_local_earth: false,
      description: "Direct envelope heat transfer without thermal resistance layer.",
      thickness_m: 0.0,
      conductivity_w_mk: 1.0,
      density_kg_m3: 0,
      specific_heat_j_kgk: 0,
      u_reduction_factor: 1.0
    },
    {
      id: "straw_woodwool",
      name: "Compressed Straw / Wood-Wool Board (50mm)",
      category: "bio",
      is_local_earth: true,
      description: "Agricultural bio-waste straw insulation board bonded with natural mineral binders.",
      thickness_m: 0.05,
      conductivity_w_mk: 0.055,
      density_kg_m3: 280,
      specific_heat_j_kgk: 1800,
      u_reduction_factor: 0.45
    },
    {
      id: "eps_50",
      name: "Expanded Polystyrene - EPS (50mm)",
      category: "synthetic",
      is_local_earth: false,
      description: "Rigid closed-cell lightweight thermal insulation board.",
      thickness_m: 0.05,
      conductivity_w_mk: 0.036,
      density_kg_m3: 25,
      specific_heat_j_kgk: 1450,
      u_reduction_factor: 0.32
    },
    {
      id: "xps_100",
      name: "Extruded Polystyrene - High Performance XPS (100mm)",
      category: "synthetic",
      is_local_earth: false,
      description: "High-density moisture-resistant insulation for severe sub-zero cold climates.",
      thickness_m: 0.10,
      conductivity_w_mk: 0.028,
      density_kg_m3: 35,
      specific_heat_j_kgk: 1500,
      u_reduction_factor: 0.18
    }
  ],
  glazing_types: [
    {
      id: "single_clear",
      name: "Single Glazed Clear (4mm)",
      category: "glazing",
      is_local_earth: false,
      description: "Standard 4mm single pane float glass.",
      u_value: 5.7,
      shgc: 0.82
    },
    {
      id: "double_clear",
      name: "Double Glazed Air Gap (4-12-4mm)",
      category: "glazing",
      is_local_earth: false,
      description: "Insulated double pane unit with air spacer.",
      u_value: 2.8,
      shgc: 0.70
    },
    {
      id: "double_low_e",
      name: "Double Glazed Low-E Argon (4-12-4mm)",
      category: "glazing",
      is_local_earth: false,
      description: "High performance Low-E coating with argon gas fill.",
      u_value: 1.6,
      shgc: 0.55
    }
  ]
};

export const DEFAULT_SHELTER: ShelterDesign = {
  id: "ladakh_winter_shelter_01",
  name: "Ladakh Winter Shelter",
  location_id: "ladakh",
  shelter_type: "Community Shelter",
  length_m: 4.0,
  width_m: 3.0,
  height_m: 2.8,
  orientation_deg: 180.0,
  wall_material_id: "red_brick",
  roof_material_id: "rcc_concrete",
  insulation_id: "none",
  window_count: 2,
  window_width_m: 1.2,
  window_height_m: 1.0,
  glazing_id: "single_clear",
  advanced_settings: {
    internal_convection_coeff: 8.0,
    external_convection_coeff: 22.0,
    infiltration_rate_ach: 1.0,
    internal_heat_gain_w: 150.0,
    ground_coupling_factor: 0.7,
    time_step_sec: 3600
  }
};

export async function fetchClimates(): Promise<Climate[]> {
  try {
    const res = await fetch(`${API_BASE}/climates`);
    if (res.ok) return await res.json();
  } catch (e) {
    console.warn("Using fallback climates", e);
  }
  return DEFAULT_CLIMATES;
}

export async function fetchMaterials(): Promise<MaterialsDB> {
  try {
    const res = await fetch(`${API_BASE}/materials`);
    if (res.ok) return await res.json();
  } catch (e) {
    console.warn("Using fallback materials", e);
  }
  return DEFAULT_MATERIALS;
}

export async function checkElmerHealthApi(): Promise<ElmerHealthStatus> {
  const res = await fetch(`${API_BASE}/thermal-simulation/health`);
  if (!res.ok) {
    throw new Error(`Failed to check Elmer FEM status (${res.status})`);
  }
  return res.json();
}

export async function runThermalSimulationApi(params: {
  design: ShelterDesign;
  simulationType: 'steady_state' | 'transient';
  designVersion?: 'current' | 'optimized';
  parentSimulationId?: string;
  wallThicknessM?: number;
  roofThicknessM?: number;
  insulationThicknessM?: number;
  initialTempC?: number;
  steadyStateHour?: number;
  activeClimate?: Climate;
  runInBackground?: boolean;
}): Promise<ThermalSimulationResult | { simulation_id: string; status: string }> {
  const { design, simulationType, designVersion, parentSimulationId, wallThicknessM, roofThicknessM, insulationThicknessM, initialTempC, steadyStateHour, activeClimate, runInBackground } = params;
  const res = await fetch(`${API_BASE}/thermal-simulation/run`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({
      design,
      simulation_type: simulationType,
      design_version: designVersion || 'current',
      parent_simulation_id: parentSimulationId,
      wall_thickness_m: wallThicknessM,
      roof_thickness_m: roofThicknessM,
      insulation_thickness_m: insulationThicknessM,
      initial_temp_c: initialTempC,
      steady_state_hour: steadyStateHour ?? 2,
      time_step_sec: 3600,
      duration_hours: 24,
      climate_override: activeClimate && activeClimate.id === design.location_id ? activeClimate : undefined,
      run_in_background: Boolean(runInBackground)
    })
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    const detail = errBody?.detail;
    const msg = typeof detail === 'object' ? (detail.message || JSON.stringify(detail)) : (detail || `Elmer FEM simulation failed (${res.status}).`);
    const err: any = new Error(msg);
    err.code = typeof detail === 'object' ? detail.error_code : 'ELMER_ERROR';
    err.detail = detail;
    throw err;
  }
  return res.json();
}

export async function getThermalSimulationStatusApi(simulationId: string): Promise<ThermalSimulationStatus> {
  const res = await fetch(`${API_BASE}/thermal-simulation/${encodeURIComponent(simulationId)}/status`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    throw new Error(`Failed to fetch Elmer simulation status (${res.status})`);
  }
  return res.json();
}

export async function getThermalSimulationResultsApi(simulationId: string): Promise<ThermalSimulationResult> {
  const res = await fetch(`${API_BASE}/thermal-simulation/${encodeURIComponent(simulationId)}/results`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody?.detail || `Failed to fetch Elmer simulation results (${res.status})`);
  }
  return res.json();
}

export function getThermalSimulationDownloadUrl(
  simulationId: string,
  artifact: 'vtu' | 'scalars' | 'sif' | 'log' | 'json' = 'vtu'
): string {
  return `${API_BASE}/thermal-simulation/${encodeURIComponent(simulationId)}/download?artifact=${artifact}`;
}

export async function fetchRecommendationApi(
  design: ShelterDesign,
  initialSimulationId?: string
): Promise<ComparisonResponse> {
  const qs = initialSimulationId ? `?initial_simulation_id=${encodeURIComponent(initialSimulationId)}` : '';
  const res = await fetch(`${API_BASE}/recommend${qs}`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(design)
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    const detail = errBody?.detail;
    const msg = typeof detail === 'object' ? (detail.message || JSON.stringify(detail)) : (detail || 'Elmer recommendation failed.');
    throw new Error(msg);
  }
  return res.json();
}

export async function generateArchitectureApi(params: {
  design: ShelterDesign;
  designVersion?: 'current' | 'optimized';
  wallThicknessM?: number;
  roofThicknessM?: number;
  insulationThicknessM?: number;
}): Promise<ArchitecturalGeometry> {
  const res = await fetch(`${API_BASE}/architecture/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      design: params.design,
      design_version: params.designVersion || 'current',
      wall_thickness_m: params.wallThicknessM,
      roof_thickness_m: params.roofThicknessM,
      insulation_thickness_m: params.insulationThicknessM,
    }),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody?.detail || `Architecture geometry generation failed (${res.status}).`);
  }
  return res.json();
}

export async function createOptimizationPlanApi(params: {
  design: ShelterDesign;
  initialSimulationId?: string;
  climateOverride?: Climate;
}): Promise<OptimizationPlanResponse> {
  const res = await fetch(`${API_BASE}/optimization/plan`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({
      design: params.design,
      initial_simulation_id: params.initialSimulationId,
      climate_override: params.climateOverride,
    }),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    const d = errBody?.detail;
    throw new Error(typeof d === 'object' ? (d.message || JSON.stringify(d)) : (d || 'Optimization planning failed.'));
  }
  return res.json();
}

export async function compareTwoElmerRunsApi(params: {
  design: ShelterDesign;
  initialSimulationId: string;
  optimizedSimulationId: string;
}): Promise<ComparisonResponse> {
  const res = await fetch(`${API_BASE}/optimization/compare`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({
      design: params.design,
      initial_simulation_id: params.initialSimulationId,
      optimized_simulation_id: params.optimizedSimulationId,
    }),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody?.detail || 'Verified comparison failed.');
  }
  return res.json();
}

export async function openInElmerGuiApi(simulationId: string): Promise<ElmerGuiLaunchResponse> {
  const res = await fetch(`${API_BASE}/thermal-simulation/${encodeURIComponent(simulationId)}/open-gui`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    const d = errBody?.detail;
    throw new Error(typeof d === 'object' ? (d.message || JSON.stringify(d)) : (d || 'Failed to launch ElmerGUI.'));
  }
  return res.json();
}

export async function fetchHeatFluxGraphApi(
  hourlyData: any[],
  optimizedHourlyData?: any[],
  title?: string
): Promise<string> {
  const res = await fetch(`${API_BASE}/graph/heat-flux`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      hourly_data: hourlyData,
      optimized_hourly_data: optimizedHourlyData,
      title,
    }),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody?.detail || 'Heat flux chart failed.');
  }
  return URL.createObjectURL(await res.blob());
}

export async function fetchThermalContourGraphApi(params: {
  samples: Array<Record<string, number>>;
  geometry?: ArchitecturalGeometry | Record<string, unknown>;
  timeLabel?: string;
  title?: string;
  plane?: 'plan' | 'section';
}): Promise<string> {
  const res = await fetch(`${API_BASE}/graph/thermal-contour`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      samples: params.samples,
      geometry: params.geometry,
      time_label: params.timeLabel,
      title: params.title,
      plane: params.plane || 'plan',
    }),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody?.detail || 'Thermal contour chart failed.');
  }
  return URL.createObjectURL(await res.blob());
}

export async function fetchEnvelopeTransferGraphApi(
  currentSurfaces: any[],
  optimizedSurfaces?: any[]
): Promise<string> {
  const res = await fetch(`${API_BASE}/graph/envelope-transfer`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      current_surfaces: currentSurfaces,
      optimized_surfaces: optimizedSurfaces,
    }),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody?.detail || 'Envelope transfer chart failed.');
  }
  return URL.createObjectURL(await res.blob());
}

export async function fetchFloorplanPngApi(geometry: ArchitecturalGeometry, title?: string): Promise<string> {
  const res = await fetch(`${API_BASE}/graph/floorplan`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ geometry, title }),
  });
  if (!res.ok) {
    throw new Error('Floor plan image export failed.');
  }
  return URL.createObjectURL(await res.blob());
}

export function getCaseFileUrl(simulationId: string, name: string): string {
  return `${API_BASE}/thermal-simulation/${encodeURIComponent(simulationId)}/case-file?name=${encodeURIComponent(name)}`;
}

export async function fetchComparisonGraphApi(initialHourly: any[], optimizedHourly: any[]): Promise<string> {
  const res = await fetch(`${API_BASE}/graph/comparison`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ initial_hourly: initialHourly, optimized_hourly: optimizedHourly }),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    const detail = errBody?.detail;
    throw new Error(typeof detail === 'string' ? detail : 'Comparison chart could not be drawn from the Elmer series.');
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export async function fetchNodalGraphApi(samples: Array<Record<string, number>>): Promise<string> {
  const res = await fetch(`${API_BASE}/graph/nodal-temperature`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ samples }),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    const detail = errBody?.detail;
    throw new Error(typeof detail === 'string' ? detail : 'Nodal temperature chart could not be drawn.');
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export async function fetchElmerPdfBlob(payload: Record<string, unknown>): Promise<Blob> {
  const res = await fetch(`${API_BASE}/report/pdf`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    const detail = errBody?.detail;
    throw new Error(typeof detail === 'string' ? detail : 'PDF report was not generated.');
  }
  return res.blob();
}

export async function downloadElmerPdf(payload: Record<string, unknown>): Promise<void> {
  const blob = await fetchElmerPdfBlob(payload);
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'aashray-elmer-report.pdf';
  a.click();
  URL.revokeObjectURL(url);
}

export async function fetchTemperatureGraphApi(hourlyData: any[]): Promise<string> {
  const res = await fetch(`${API_BASE}/graph/temperature`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ hourly_data: hourlyData })
  });
  if (!res.ok) {
    throw new Error(`Graph generation API failed with status ${res.status}`);
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export async function analyzeFloorPlanApi(
  file: File,
  referenceLengthM?: number,
  referencePixelSpan?: number,
  scaleRatio?: string,
  ceilingHeightM?: number,
  shelterId?: string
): Promise<FloorPlanAnalysisResponse> {
  const formData = new FormData();
  formData.append("file", file);
  if (referenceLengthM !== undefined && referenceLengthM !== null) {
    formData.append("reference_length_m", referenceLengthM.toString());
  }
  if (referencePixelSpan !== undefined && referencePixelSpan !== null) {
    formData.append("reference_pixel_span", referencePixelSpan.toString());
  }
  if (scaleRatio) {
    formData.append("scale_ratio", scaleRatio);
  }
  if (ceilingHeightM !== undefined && ceilingHeightM !== null) {
    formData.append("ceiling_height_m", ceilingHeightM.toString());
  }
  // Associate floorplan with the current shelter for proper ownership tracking
  if (shelterId) {
    formData.append("shelter_id", shelterId);
  }

  const endpoints = [`${API_BASE}/floorplan/analyze`, 'http://127.0.0.1:8000/api/floorplan/analyze'];
  let lastError: any = null;

  for (const url of endpoints) {
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: getAuthOnlyHeaders(), // auth but no Content-Type (multipart auto-sets it)
        body: formData
      });

      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        throw new Error(errorData.detail || `Floor plan analysis failed with status ${res.status}`);
      }

      return await res.json();
    } catch (err: any) {
      lastError = err;
      if (err.message && err.message.includes("Floor plan analysis failed")) {
        throw err;
      }
    }
  }

  throw new Error(
    lastError?.message?.includes("Failed to fetch") || lastError?.name === "TypeError"
      ? "Cannot connect to the Aashray backend at http://localhost:8000. Please ensure the backend server is running (python run_backend.py)."
      : (lastError?.message || "Failed to analyze floor plan.")
  );
}

export async function saveFloorPlanMeasurementsApi(
  floorplanId: string,
  userCorrectedLengthM?: number,
  userCorrectedWidthM?: number,
  ceilingHeightM?: number
): Promise<any> {
  try {
    const res = await fetch(`${API_BASE}/floorplan/save-measurements`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        floorplan_id: floorplanId,
        user_corrected_length_m: userCorrectedLengthM,
        user_corrected_width_m: userCorrectedWidthM,
        ceiling_height_m: ceilingHeightM
      })
    });
    if (res.ok) return await res.json();
  } catch (e) {
    console.warn("Error saving floor plan measurements to MySQL", e);
  }
}

export async function fetchShelterFloorplansApi(shelterId: string): Promise<any[]> {
  try {
    const res = await fetch(`${API_BASE}/shelters/${shelterId}/floorplans`, {
      headers: getAuthHeaders(),
    });
    if (res.ok) return await res.json();
    return [];
  } catch (e) {
    console.warn("Error fetching shelter floor plans from MySQL", e);
    return [];
  }
}


// Obsolete client-side simulation & recommendation fallbacks removed.
// All thermal simulations are executed exclusively by Elmer FEM (ElmerSolver) on the backend.

// ─────────────────────────────────────────────────────────────────────────────
// AUTH & ARCHITECT WORKSPACE API CALLS
// ─────────────────────────────────────────────────────────────────────────────

export function getAuthToken(): string | null {
  return localStorage.getItem('aashray_token') || sessionStorage.getItem('aashray_token');
}

export function setAuthToken(token: string | null, rememberMe = true) {
  if (!token) {
    localStorage.removeItem('aashray_token');
    sessionStorage.removeItem('aashray_token');
  } else if (rememberMe) {
    localStorage.setItem('aashray_token', token);
    sessionStorage.removeItem('aashray_token');
  } else {
    sessionStorage.setItem('aashray_token', token);
    localStorage.removeItem('aashray_token');
  }
}

export function getAuthHeaders(): HeadersInit {
  const token = getAuthToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

// Auth-only headers for multipart/form-data requests (no Content-Type override)
export function getAuthOnlyHeaders(): HeadersInit {
  const token = getAuthToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

export async function fetchCurrentUserApi(): Promise<ArchitectProfile> {
  const res = await fetch(`${API_BASE}/auth/me`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    throw new Error('Failed to fetch architect profile');
  }
  return res.json();
}

export async function fetchArchitectProjectsApi(status?: string, search?: string): Promise<ProjectSummary[]> {
  const params = new URLSearchParams();
  if (status) params.append('status', status);
  if (search) params.append('search', search);

  const query = params.toString() ? `?${params.toString()}` : '';
  const res = await fetch(`${API_BASE}/workspace/projects${query}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    throw new Error('Failed to fetch architect projects');
  }
  return res.json();
}

export async function fetchProjectByIdApi(projectId: string): Promise<ProjectDetailResponse> {
  const res = await fetch(`${API_BASE}/workspace/projects/${projectId}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    throw new Error('Failed to retrieve project');
  }
  return res.json();
}

export async function createArchitectProjectApi(input: CreateProjectInput): Promise<ProjectSummary> {
  const res = await fetch(`${API_BASE}/workspace/projects`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(input),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to create new project');
  }
  return res.json();
}

export async function updateArchitectProjectApi(projectId: string, patch: Partial<ShelterDesign>): Promise<ProjectSummary> {
  const res = await fetch(`${API_BASE}/workspace/projects/${projectId}`, {
    method: 'PUT',
    headers: getAuthHeaders(),
    body: JSON.stringify(patch),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to update project');
  }
  return res.json();
}

export async function renameArchitectProjectApi(projectId: string, name: string): Promise<ProjectSummary> {
  const res = await fetch(`${API_BASE}/workspace/projects/${projectId}/rename`, {
    method: 'PATCH',
    headers: getAuthHeaders(),
    body: JSON.stringify({ name }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to rename project');
  }
  return res.json();
}

export async function updateArchitectProjectStatusApi(projectId: string, status: 'in_progress' | 'completed'): Promise<ProjectSummary> {
  const res = await fetch(`${API_BASE}/workspace/projects/${projectId}/status`, {
    method: 'PATCH',
    headers: getAuthHeaders(),
    body: JSON.stringify({ status }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to update project status');
  }
  return res.json();
}

export async function deleteArchitectProjectApi(projectId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/workspace/projects/${projectId}`, {
    method: 'DELETE',
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to delete project');
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// PERSONAL USER DASHBOARD
// ─────────────────────────────────────────────────────────────────────────────

export interface UserDashboardData {
  user: {
    id: string;
    name: string;
    email: string;
    role: string;
    member_since: string | null;
  };
  statistics: {
    total_projects: number;
    active_projects: number;
    completed_projects: number;
    recent_activity_count: number;
  };
  active_projects: ProjectSummary[];
  completed_projects: ProjectSummary[];
  recent_activity: ProjectSummary[];
}

export async function fetchUserDashboardApi(): Promise<UserDashboardData> {
  const res = await fetch(`${API_BASE}/user/dashboard`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to fetch dashboard data');
  }
  return res.json();
}

// ─────────────────────────────────────────────────────────────────────────────
// VERIFIED MATERIAL DATABASE & REAL WEATHER / EPW API CALLS
// ─────────────────────────────────────────────────────────────────────────────

export async function createCustomMaterialApi(payload: {
  name: string;
  material_type: 'wall' | 'roof' | 'insulation' | 'glazing';
  material_family: string;
  grade_variant: string;
  moisture_level?: string;
  manufacturing_process?: string;
  is_local_earth?: boolean;
  description?: string;
  thickness_m?: number | null;
  conductivity_w_mk?: number | null;
  density_kg_m3?: number | null;
  specific_heat_j_kgk?: number | null;
  thermal_resistance_m2k_w?: number | null;
  solar_absorptance?: number | null;
  thermal_absorptance?: number | null;
  u_value?: number | null;
  shgc?: number | null;
  source_name?: string;
  reference?: string;
  test_conditions?: string;
}): Promise<MaterialItem> {
  const res = await fetch(`${API_BASE}/materials/custom`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to create custom material');
  }
  return res.json();
}

export async function verifyMaterialPropertyApi(
  materialId: string,
  payload: {
    property_name: string;
    value: any;
    unit?: string;
    source_name: string;
    reference: string;
    test_conditions: string;
    notes?: string;
  }
): Promise<MaterialItem> {
  const res = await fetch(`${API_BASE}/materials/${materialId}/verify-property`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to verify material property');
  }
  return res.json();
}

export async function uploadMaterialDatasheetApi(
  materialId: string,
  file: File
): Promise<MaterialItem & { extracted_preview?: string }> {
  const formData = new FormData();
  formData.append('file', file);
  const token = getAuthToken();
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}/materials/${materialId}/datasheet`, {
    method: 'POST',
    headers,
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to upload technical datasheet');
  }
  return res.json();
}

export async function fetchRealWeatherApi(payload: {
  location_id?: string;
  location_name: string;
  region?: string;
  latitude: number;
  longitude: number;
  altitude_m?: number;
  mode: 'live' | 'historical';
  date?: string;
  save_to_db?: boolean;
}): Promise<Climate> {
  const res = await fetch(`${API_BASE}/weather/fetch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ save_to_db: true, ...payload }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const detail = err?.detail;
    const msg = typeof detail === 'object' ? detail.message : (detail || 'Weather data unavailable for this location.');
    throw new Error(msg);
  }
  return res.json();
}

export async function uploadEpwWeatherApi(
  file: File,
  selectionMode: 'peak_winter' | 'peak_summer' | 'specific_date' | 'monthly_mean' = 'peak_winter',
  month?: number,
  day?: number
): Promise<Climate> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('selection_mode', selectionMode);
  if (month !== undefined) formData.append('month', String(month));
  if (day !== undefined) formData.append('day', String(day));
  formData.append('save_to_db', 'true');

  const res = await fetch(`${API_BASE}/weather/upload-epw`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to parse EnergyPlus EPW file');
  }
  return res.json();
}
