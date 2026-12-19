import React, { createContext, useContext, useState, useEffect, useRef } from 'react';
import type {
  ShelterDesign,
  SimulationResult,
  ThermalSimulationResult,
  ThermalSimulationStatus,
  ElmerHealthStatus,
  ComparisonResponse,
  Climate,
  MaterialsDB,
  User,
  ArchitectProfile,
  ProjectSummary,
  ProjectDetailResponse,
  CreateProjectInput,
  ArchitecturalGeometry,
  OptimizationPlanResponse
} from '../types';
import {
  DEFAULT_SHELTER,
  DEFAULT_CLIMATES,
  DEFAULT_MATERIALS,
  fetchClimates,
  fetchMaterials,
  checkElmerHealthApi,
  runThermalSimulationApi,
  getThermalSimulationStatusApi,
  getThermalSimulationResultsApi,
  fetchRecommendationApi,
  generateArchitectureApi,
  createOptimizationPlanApi,
  compareTwoElmerRunsApi,
  getAuthToken,
  setAuthToken,
  fetchCurrentUserApi,
  fetchProjectByIdApi,
  createArchitectProjectApi,
  updateArchitectProjectApi
} from '../services/api';

export interface RunThermalOptions {
  simulationType?: 'steady_state' | 'transient';
  designVersion?: 'current' | 'optimized';
  parentSimulationId?: string;
  designOverride?: ShelterDesign;
  wallThicknessM?: number;
  roofThicknessM?: number;
  insulationThicknessM?: number;
  initialTempC?: number;
  steadyStateHour?: number;
  runInBackground?: boolean;
}

function thermalToLegacySummary(res: ThermalSimulationResult): SimulationResult {
  const wallsSurf = res.surface_performance.find(s => s.surface_id === 'walls_envelope');
  const roofSurf = res.surface_performance.find(s => s.surface_id === 'roof_deck');
  const winSurf = res.surface_performance.find(s => s.surface_id === 'windows_glazing');
  const floorSurf = res.surface_performance.find(s => s.surface_id === 'floor_ground');

  const wPct = wallsSurf?.heat_loss_percent ?? 0;
  const rPct = roofSurf?.heat_loss_percent ?? 0;
  const winPct = winSurf?.heat_loss_percent ?? 0;
  const gPct = floorSurf?.heat_loss_percent ?? 0;
  const vPct = Math.max(0, Number((100 - (wPct + rPct + winPct + gPct)).toFixed(1)));
  const candidates = [
    { name: 'Roof', val: rPct },
    { name: 'Walls', val: wPct },
    { name: 'Windows', val: winPct },
    { name: 'Ground', val: gPct },
  ];
  const dom = candidates.reduce((a, b) => (b.val > a.val ? b : a), candidates[0]);

  return {
    design_id: res.shelter_id,
    design_name: res.shelter_name,
    engine_used: res.engine_used,
    is_reduced_order: false,
    transparency_disclaimer: `Calculated by Elmer FEM (${res.solver_metadata.solver_version || 'ElmerSolver'}) on ${res.solver_metadata.mesh_elements} 3D hexahedral elements.`,
    mean_indoor_temp: res.mean_indoor_temp_c,
    min_indoor_temp: res.min_indoor_temp_c,
    max_indoor_temp: res.max_indoor_temp_c,
    temp_at_2am: res.indoor_temp_at_2am_c,
    outdoor_temp_at_2am: res.outdoor_temp_at_2am_c,
    total_heat_loss_kwh: res.total_heat_loss_kwh,
    peak_heat_loss_kw: res.peak_heat_loss_kw,
    total_solar_gain_kwh: res.total_solar_gain_kwh,
    thermal_damping_ratio: res.thermal_damping_ratio,
    thermal_lag_hours: res.thermal_lag_hours,
    comfort_verdict: res.comfort_verdict,
    hourly_data: res.hourly_data.map(p => ({
      hour: p.hour,
      time_label: p.time_label,
      outdoor_temp: p.outdoor_temp_c,
      indoor_temp: p.indoor_temp_c,
      solar_irradiance: p.solar_irradiance_w_m2,
      solar_gain_w: p.solar_gain_w,
      heat_loss_w: p.total_heat_loss_w,
      relative_humidity: p.relative_humidity_pct,
      wind_speed: p.wind_speed_m_s,
      wind_direction: p.wind_direction_deg,
      is_sunset: p.is_sunset,
      is_2am: p.is_2am,
      is_sunrise: p.is_sunrise,
    })),
    heat_loss_breakdown: {
      roof_percent: rPct,
      roof_watts: roofSurf?.heat_transfer_w ?? 0,
      walls_percent: wPct,
      walls_watts: wallsSurf?.heat_transfer_w ?? 0,
      windows_percent: winPct,
      windows_watts: winSurf?.heat_transfer_w ?? 0,
      ventilation_percent: vPct,
      ventilation_watts: 0,
      ground_percent: gPct,
      ground_watts: floorSurf?.heat_transfer_w ?? 0,
      dominant_path: `${dom.name} (${dom.val}%)`,
    },
    design_suggestions: res.design_suggestions,
    weather_provenance: res.weather_provenance,
  };
}

interface ShelterContextType {
  currentDesign: ShelterDesign;
  setCurrentDesign: (design: ShelterDesign) => void;
  updateDesign: (patch: Partial<ShelterDesign>) => void;
  activePage: string;
  setActivePage: (page: string) => void;
  simulationResult: SimulationResult | null;
  setSimulationResult: (res: SimulationResult | null) => void;
  thermalResult: ThermalSimulationResult | null;
  setThermalResult: (res: ThermalSimulationResult | null) => void;
  optimizedThermalResult: ThermalSimulationResult | null;
  setOptimizedThermalResult: (res: ThermalSimulationResult | null) => void;
  currentGeometry: ArchitecturalGeometry | null;
  setCurrentGeometry: (geom: ArchitecturalGeometry | null) => void;
  optimizedGeometry: ArchitecturalGeometry | null;
  setOptimizedGeometry: (geom: ArchitecturalGeometry | null) => void;
  optimizedDesign: ShelterDesign | null;
  setOptimizedDesign: (design: ShelterDesign | null) => void;
  optimizationPlan: OptimizationPlanResponse | null;
  setOptimizationPlan: (plan: OptimizationPlanResponse | null) => void;
  refreshCurrentGeometry: (overrideDesign?: ShelterDesign) => Promise<ArchitecturalGeometry | null>;
  generateOptimizationPlan: () => Promise<OptimizationPlanResponse>;
  runOptimizedSimulation: () => Promise<ThermalSimulationResult>;
  buildVerifiedComparison: () => Promise<ComparisonResponse>;
  elmerHealth: ElmerHealthStatus | null;
  refreshElmerHealth: () => Promise<void>;
  simulationStatus: ThermalSimulationStatus | null;
  simulationFailed: boolean;
  optimizedSimulationFailed: boolean;
  comparisonResult: ComparisonResponse | null;
  setComparisonResult: (res: ComparisonResponse | null) => void;
  isOnboardingOpen: boolean;
  setIsOnboardingOpen: (open: boolean) => void;
  isComparisonOpen: boolean;
  setIsComparisonOpen: (open: boolean) => void;
  isReportOpen: boolean;
  setIsReportOpen: (open: boolean) => void;
  climates: Climate[];
  addCustomClimate: (climate: Climate) => void;
  materials: MaterialsDB;
  refreshMaterials: () => Promise<void>;
  isLoading: boolean;
  hasSimulated: boolean;
  runSimulation: (initialTemp?: number) => Promise<SimulationResult>;
  runThermalSimulation: (options?: RunThermalOptions) => Promise<ThermalSimulationResult>;
  runComparison: () => Promise<ComparisonResponse>;
  applyRecommendedDesign: (recDesign: ShelterDesign) => void;

  // Architect Workspace & Auth
  currentUser: ArchitectProfile | null;
  authToken: string | null;
  isAuthChecking: boolean;
  intendedPage: string | null;
  authInitialTab: 'login' | 'signup';
  openAuthScreen: (tab?: 'login' | 'signup', targetPage?: string | null) => void;
  currentProjectId: string | null;
  activeProjectSummary: ProjectSummary | null;
  login: (token: string, user: User, rememberMe?: boolean) => Promise<void>;
  logout: () => void;
  loadProject: (projectId: string) => Promise<ProjectDetailResponse>;
  createNewProject: (input: CreateProjectInput) => Promise<ProjectSummary>;
  saveCurrentProject: () => Promise<ProjectSummary | null>;
  refreshProfile: () => Promise<void>;
}

const VALID_PAGES = new Set([
  'home',
  'login',
  'signup',
  'dashboard',
  'workspace',
  'design',
  'climate',
  'current-model',
  'simulation',
  'current-simulation',
  'results',
  'optimization',
  'modified-model',
  'optimized-simulation',
  'comparison',
  'report',
]);

function pageFromLocationPath(pathname: string): { page: string; tab?: 'login' | 'signup' } {
  const clean = pathname.replace(/^\/+|\/+$/g, '').toLowerCase();
  if (!clean || clean === 'home') return { page: 'home' };
  if (clean === 'signup') return { page: 'login', tab: 'signup' };
  if (clean === 'login') return { page: 'login', tab: 'login' };
  if (clean === 'projects' || clean === 'my-projects') return { page: 'workspace' };
  if (VALID_PAGES.has(clean)) return { page: clean };
  return { page: 'home' };
}

function pathForPage(page: string, tab?: 'login' | 'signup'): string {
  if (page === 'home') return '/';
  if (page === 'login' && tab === 'signup') return '/signup';
  return `/${page}`;
}

const ShelterContext = createContext<ShelterContextType | undefined>(undefined);

export const ShelterProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const initialRoute = typeof window !== 'undefined'
    ? pageFromLocationPath(window.location.pathname)
    : { page: 'home' as const };
  const [currentDesign, setCurrentDesign] = useState<ShelterDesign>(DEFAULT_SHELTER);
  const [activePageState, setActivePageState] = useState<string>(initialRoute.page);
  const [intendedPage, setIntendedPage] = useState<string | null>(null);
  const [authInitialTab, setAuthInitialTab] = useState<'login' | 'signup'>(initialRoute.tab || 'login');
  const [isAuthChecking, setIsAuthChecking] = useState<boolean>(() => Boolean(getAuthToken()));
  const [simulationResult, setSimulationResult] = useState<SimulationResult | null>(null);
  const [thermalResult, setThermalResult] = useState<ThermalSimulationResult | null>(null);
  const [optimizedThermalResult, setOptimizedThermalResult] = useState<ThermalSimulationResult | null>(null);
  const [currentGeometry, setCurrentGeometry] = useState<ArchitecturalGeometry | null>(null);
  const [optimizedGeometry, setOptimizedGeometry] = useState<ArchitecturalGeometry | null>(null);
  const [optimizedDesign, setOptimizedDesign] = useState<ShelterDesign | null>(null);
  const [optimizationPlan, setOptimizationPlan] = useState<OptimizationPlanResponse | null>(null);
  const [simulationFailed, setSimulationFailed] = useState<boolean>(false);
  const [optimizedSimulationFailed, setOptimizedSimulationFailed] = useState<boolean>(false);
  const [elmerHealth, setElmerHealth] = useState<ElmerHealthStatus | null>(null);
  const [simulationStatus, setSimulationStatus] = useState<ThermalSimulationStatus | null>(null);
  const [comparisonResult, setComparisonResult] = useState<ComparisonResponse | null>(null);
  const [isOnboardingOpen, setIsOnboardingOpen] = useState<boolean>(false);
  const [isComparisonOpen, setIsComparisonOpen] = useState<boolean>(false);
  const [isReportOpen, setIsReportOpen] = useState<boolean>(false);
  const [climates, setClimates] = useState<Climate[]>(DEFAULT_CLIMATES);
  const [materials, setMaterials] = useState<MaterialsDB>(DEFAULT_MATERIALS);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [hasSimulated, setHasSimulated] = useState<boolean>(false);

  const unmountedRef = useRef<boolean>(false);
  const activeSimRunIdRef = useRef<number>(0);
  const inFlightSimRef = useRef<boolean>(false);

  useEffect(() => {
    unmountedRef.current = false;
    return () => {
      unmountedRef.current = true;
    };
  }, []);

  // Architect Workspace state
  const [currentUser, setCurrentUser] = useState<ArchitectProfile | null>(null);
  const [authToken, setAuthTokenState] = useState<string | null>(getAuthToken());
  const [currentProjectId, setCurrentProjectId] = useState<string | null>(null);
  const [activeProjectSummary, setActiveProjectSummary] = useState<ProjectSummary | null>(null);

  const setActivePage = (page: string) => {
    const normalized = page === 'signup' ? 'login' : page;
    if (page === 'signup') setAuthInitialTab('signup');
    setActivePageState(normalized);
    if (typeof window !== 'undefined') {
      const targetUrl = pathForPage(normalized, page === 'signup' ? 'signup' : undefined);
      if (window.location.pathname !== targetUrl) {
        window.history.pushState({ page: normalized }, '', targetUrl);
      }
    }
  };

  const openAuthScreen = (tab: 'login' | 'signup' = 'login', targetPage?: string | null) => {
    setAuthInitialTab(tab);
    if (targetPage && targetPage !== 'home' && targetPage !== 'login' && targetPage !== 'signup') {
      setIntendedPage(targetPage);
    }
    setActivePageState('login');
    if (typeof window !== 'undefined') {
      const targetUrl = pathForPage('login', tab);
      if (window.location.pathname !== targetUrl) {
        window.history.pushState({ page: 'login', tab }, '', targetUrl);
      }
    }
  };

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const onPopState = () => {
      const parsed = pageFromLocationPath(window.location.pathname);
      if (parsed.tab) setAuthInitialTab(parsed.tab);
      setActivePageState(parsed.page);
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const refreshElmerHealth = async () => {
    try {
      const h = await checkElmerHealthApi();
      setElmerHealth(h);
    } catch {
      setElmerHealth({
        solver_available: false,
        grid_available: false,
        gui_available: false,
        error_message: 'Cannot reach backend /api/thermal-simulation/health endpoint.'
      });
    }
  };

  useEffect(() => {
    async function loadData() {
      try {
        const [c, m] = await Promise.all([fetchClimates(), fetchMaterials()]);
        setClimates(c);
        setMaterials(m);
      } catch (err) {
        console.warn("Could not load backend datasets, using defaults", err);
      }
      refreshElmerHealth();
    }
    loadData();

    // Check for existing authenticated session
    const token = getAuthToken();
    if (token) {
      fetchCurrentUserApi()
        .then(profile => {
          setCurrentUser(profile);
          setAuthTokenState(token);
        })
        .catch(err => {
          console.warn("Session token expired or invalid:", err);
          setAuthToken(null);
          setCurrentUser(null);
          setAuthTokenState(null);
        })
        .finally(() => {
          setIsAuthChecking(false);
        });
    } else {
      setIsAuthChecking(false);
    }
  }, []);

  const login = async (token: string, user: User, rememberMe = true) => {
    setAuthToken(token, rememberMe);
    setAuthTokenState(token);
    setIsAuthChecking(false);
    try {
      const profile = await fetchCurrentUserApi();
      setCurrentUser(profile);
    } catch {
      setCurrentUser({
        ...user,
        total_projects: 0,
        in_progress_projects: 0,
        completed_projects: 0
      });
    }
    const destination = intendedPage && intendedPage !== 'login' ? intendedPage : 'workspace';
    setIntendedPage(null);
    setActivePage(destination);
  };

  const logout = () => {
    setAuthToken(null);
    setAuthTokenState(null);
    setCurrentUser(null);
    setIntendedPage(null);
    setCurrentProjectId(null);
    setActiveProjectSummary(null);
    setCurrentDesign(DEFAULT_SHELTER);
    setSimulationResult(null);
    setThermalResult(null);
    setOptimizedThermalResult(null);
    setCurrentGeometry(null);
    setOptimizedGeometry(null);
    setOptimizedDesign(null);
    setOptimizationPlan(null);
    setComparisonResult(null);
    setSimulationStatus(null);
    setSimulationFailed(false);
    setOptimizedSimulationFailed(false);
    setHasSimulated(false);
    setActivePage('home');
  };

  const refreshProfile = async () => {
    if (!authToken) return;
    try {
      const profile = await fetchCurrentUserApi();
      setCurrentUser(profile);
    } catch (e) {
      console.warn("Failed to refresh architect profile:", e);
    }
  };

  const loadProject = async (projectId: string): Promise<ProjectDetailResponse> => {
    setIsLoading(true);
    try {
      const detail = await fetchProjectByIdApi(projectId);
      setCurrentDesign(detail.design);
      setCurrentProjectId(projectId);
      setActiveProjectSummary(detail.project);

      setOptimizedThermalResult(null);
      setOptimizedGeometry(null);
      setOptimizedDesign(null);
      setOptimizationPlan(null);
      setComparisonResult(null);
      setSimulationStatus(null);
      setSimulationFailed(false);
      setOptimizedSimulationFailed(false);

      if (detail.latest_thermal_simulation) {
        setThermalResult(detail.latest_thermal_simulation);
        setSimulationResult(thermalToLegacySummary(detail.latest_thermal_simulation));
        setCurrentGeometry(
          detail.latest_thermal_simulation.geometry?.envelope
            ? (detail.latest_thermal_simulation.geometry as ArchitecturalGeometry)
            : null
        );
        setHasSimulated(true);
      } else if (detail.latest_simulation) {
        setThermalResult(null);
        setSimulationResult(detail.latest_simulation);
        setCurrentGeometry(null);
        setHasSimulated(true);
      } else {
        setThermalResult(null);
        setSimulationResult(null);
        setCurrentGeometry(null);
        setHasSimulated(false);
      }

      setIsLoading(false);
      return detail;
    } catch (e) {
      setIsLoading(false);
      throw e;
    }
  };

  const createNewProject = async (input: CreateProjectInput): Promise<ProjectSummary> => {
    setIsLoading(true);
    try {
      const created = await createArchitectProjectApi(input);
      setCurrentProjectId(created.id);
      setActiveProjectSummary(created);

      // Initialize currentDesign to this new project
      setCurrentDesign({
        id: created.id,
        name: created.name,
        user_id: created.user_id,
        location_id: created.location_id,
        shelter_type: created.shelter_type,
        length_m: created.length_m,
        width_m: created.width_m,
        height_m: created.height_m,
        orientation_deg: created.orientation_deg,
        wall_material_id: created.wall_material_id,
        roof_material_id: created.roof_material_id,
        insulation_id: created.insulation_id,
        window_count: created.window_count,
        window_width_m: created.window_width_m,
        window_height_m: created.window_height_m,
        glazing_id: created.glazing_id,
        advanced_settings: created.advanced_settings || DEFAULT_SHELTER.advanced_settings,
        status: created.status,
        floorplan_id: created.floorplan_id,
        created_at: created.created_at,
        updated_at: created.updated_at
      });

      setSimulationResult(null);
      setThermalResult(null);
      setOptimizedThermalResult(null);
      setCurrentGeometry(null);
      setOptimizedGeometry(null);
      setOptimizedDesign(null);
      setOptimizationPlan(null);
      setComparisonResult(null);
      setSimulationStatus(null);
      setSimulationFailed(false);
      setOptimizedSimulationFailed(false);
      setHasSimulated(false);
      setIsLoading(false);
      await refreshProfile();
      return created;
    } catch (e) {
      setIsLoading(false);
      throw e;
    }
  };

  const saveCurrentProject = async (): Promise<ProjectSummary | null> => {
    if (!currentProjectId || !authToken) return null;
    try {
      const updated = await updateArchitectProjectApi(currentProjectId, currentDesign);
      setActiveProjectSummary(updated);
      await refreshProfile();
      return updated;
    } catch (e) {
      console.warn("Failed to persist current project to MySQL:", e);
      throw e;
    }
  };

  const updateDesign = (patch: Partial<ShelterDesign>) => {
    setCurrentDesign(prev => ({
      ...prev,
      ...patch,
      advanced_settings: {
        ...prev.advanced_settings,
        ...(patch.advanced_settings || {})
      }
    }));

    const thermalKeys: Array<keyof ShelterDesign> = [
      'location_id',
      'shelter_type',
      'length_m',
      'width_m',
      'height_m',
      'orientation_deg',
      'wall_material_id',
      'roof_material_id',
      'insulation_id',
      'window_count',
      'window_width_m',
      'window_height_m',
      'glazing_id',
      'advanced_settings',
    ];
    if (thermalKeys.some(k => k in patch)) {
      setThermalResult(null);
      setSimulationResult(null);
      setHasSimulated(false);
      setSimulationFailed(false);
      setOptimizationPlan(null);
      setOptimizedDesign(null);
      setOptimizedGeometry(null);
      setOptimizedThermalResult(null);
      setOptimizedSimulationFailed(false);
      setComparisonResult(null);
    }
  };

  const runThermalSimulation = async (options: RunThermalOptions = {}): Promise<ThermalSimulationResult> => {
    if (inFlightSimRef.current) {
      throw new Error('An Elmer FEM simulation is already running. Please wait for it to finish.');
    }

    const version = options.designVersion || 'current';
    const targetDesign = options.designOverride || currentDesign;
    inFlightSimRef.current = true;
    const runToken = ++activeSimRunIdRef.current;
    setIsLoading(true);
    setSimulationStatus(null);
    if (version === 'optimized') setOptimizedSimulationFailed(false);
    else setSimulationFailed(false);
    try {
      const activeClimate = (climates || []).find(c => c.id === targetDesign.location_id);
      const simType = options.simulationType || 'transient';
      const useBg = options.runInBackground ?? true;

      const resp = await runThermalSimulationApi({
        design: targetDesign,
        simulationType: simType,
        designVersion: version,
        parentSimulationId: options.parentSimulationId,
        wallThicknessM: options.wallThicknessM,
        roofThicknessM: options.roofThicknessM,
        insulationThicknessM: options.insulationThicknessM,
        initialTempC: options.initialTempC,
        steadyStateHour: options.steadyStateHour,
        activeClimate,
        runInBackground: useBg,
      });

      let finalRes: ThermalSimulationResult;
      if ('mean_indoor_temp_c' in resp) {
        finalRes = resp;
      } else {
        const simId = resp.simulation_id;
        if (!simId) {
          throw new Error('Backend did not return a valid simulation_id.');
        }

        if (!unmountedRef.current) {
          setSimulationStatus({
            simulation_id: simId,
            shelter_id: targetDesign.id,
            simulation_type: simType,
            status: 'queued',
            progress_stage: 'Queued for Elmer FEM execution',
          });
        }

        const startedAt = Date.now();
        const MAX_POLL_MS = 180_000;
        let consecutiveErrors = 0;

        // Poll status until completed, failed, timed out, or unmounted
        while (true) {
          await new Promise(resolve => setTimeout(resolve, 450));
          if (unmountedRef.current || activeSimRunIdRef.current !== runToken) {
            throw new Error('Simulation polling cancelled.');
          }
          if (Date.now() - startedAt > MAX_POLL_MS) {
            throw new Error('Elmer FEM simulation timed out while waiting for status.');
          }

          let st: ThermalSimulationStatus;
          try {
            st = await getThermalSimulationStatusApi(simId);
            consecutiveErrors = 0;
          } catch (pollErr) {
            consecutiveErrors += 1;
            if (consecutiveErrors >= 4) {
              throw pollErr instanceof Error
                ? pollErr
                : new Error('Lost connection while polling Elmer simulation status.');
            }
            continue;
          }

          if (!unmountedRef.current && activeSimRunIdRef.current === runToken) {
            setSimulationStatus(st);
          }
          if (st.status === 'completed') {
            finalRes = await getThermalSimulationResultsApi(simId);
            break;
          }
          if (st.status === 'failed') {
            throw new Error(st.error_message || 'ElmerSolver execution failed.');
          }
        }
      }

      if (!unmountedRef.current) {
        if (version === 'optimized') {
          setOptimizedThermalResult(finalRes);
          if (finalRes.geometry?.envelope) {
            setOptimizedGeometry(finalRes.geometry as ArchitecturalGeometry);
          }
        } else {
          setThermalResult(finalRes);
          setSimulationResult(thermalToLegacySummary(finalRes));
          setHasSimulated(true);
          if (finalRes.geometry?.envelope) {
            setCurrentGeometry(finalRes.geometry as ArchitecturalGeometry);
          }
          // Invalidate stale comparison/optimized run if baseline changed
          setOptimizedThermalResult(null);
          setComparisonResult(null);
        }
      }
      return finalRes;
    } catch (err) {
      if (!unmountedRef.current) {
        if (version === 'optimized') setOptimizedSimulationFailed(true);
        else setSimulationFailed(true);
      }
      throw err;
    } finally {
      inFlightSimRef.current = false;
      if (!unmountedRef.current) {
        setIsLoading(false);
      }
    }
  };

  const refreshCurrentGeometry = async (overrideDesign?: ShelterDesign): Promise<ArchitecturalGeometry | null> => {
    const target = overrideDesign || currentDesign;
    try {
      const geom = await generateArchitectureApi({ design: target, designVersion: 'current' });
      setCurrentGeometry(geom);
      return geom;
    } catch (e) {
      console.warn('Could not refresh canonical geometry from backend:', e);
      return null;
    }
  };

  const generateOptimizationPlan = async (): Promise<OptimizationPlanResponse> => {
    setIsLoading(true);
    try {
      const activeClimate = (climates || []).find(c => c.id === currentDesign.location_id);
      const plan = await createOptimizationPlanApi({
        design: currentDesign,
        initialSimulationId: thermalResult?.simulation_id,
        climateOverride: activeClimate,
      });
      setOptimizationPlan(plan);
      setOptimizedDesign(plan.optimized_design);
      setOptimizedGeometry(plan.optimized_geometry);
      setCurrentGeometry(plan.current_geometry);
      // Clear stale optimized simulation until user runs it
      setOptimizedThermalResult(null);
      setComparisonResult(null);
      return plan;
    } finally {
      setIsLoading(false);
    }
  };

  const runOptimizedSimulation = async (): Promise<ThermalSimulationResult> => {
    const plan = optimizationPlan || (await generateOptimizationPlan());
    const optDesign = optimizedDesign || plan.optimized_design;
    const ov = plan.thickness_overrides || {};
    const res = await runThermalSimulation({
      designOverride: optDesign,
      designVersion: 'optimized',
      parentSimulationId: thermalResult?.simulation_id,
      simulationType: 'transient',
      wallThicknessM: ov.wall_thickness_m,
      roofThicknessM: ov.roof_thickness_m,
      insulationThicknessM: ov.insulation_thickness_m,
      initialTempC: thermalResult?.timestep_metadata?.initial_temp_c,
      runInBackground: true,
    });
    if (thermalResult?.simulation_id) {
      try {
        const comp = await compareTwoElmerRunsApi({
          design: currentDesign,
          initialSimulationId: thermalResult.simulation_id,
          optimizedSimulationId: res.simulation_id,
        });
        setComparisonResult(comp);
      } catch (e) {
        console.warn('Auto-comparison warning:', e);
      }
    }
    return res;
  };

  const buildVerifiedComparison = async (): Promise<ComparisonResponse> => {
    if (!thermalResult?.simulation_id || !optimizedThermalResult?.simulation_id) {
      throw new Error('Both Current and Optimized Elmer FEM simulations must complete before final comparison.');
    }
    setIsLoading(true);
    try {
      const comp = await compareTwoElmerRunsApi({
        design: currentDesign,
        initialSimulationId: thermalResult.simulation_id,
        optimizedSimulationId: optimizedThermalResult.simulation_id,
      });
      setComparisonResult(comp);
      return comp;
    } finally {
      setIsLoading(false);
    }
  };

  const runSimulation = async (initialTemp?: number): Promise<SimulationResult> => {
    const res = await runThermalSimulation({
      simulationType: 'transient',
      designVersion: 'current',
      initialTempC: initialTemp,
      runInBackground: true,
    });
    return thermalToLegacySummary(res);
  };

  const runComparison = async (): Promise<ComparisonResponse> => {
    if (thermalResult?.simulation_id && optimizedThermalResult?.simulation_id) {
      return buildVerifiedComparison();
    }
    setIsLoading(true);
    try {
      const comp = await fetchRecommendationApi(currentDesign, thermalResult?.simulation_id);
      setComparisonResult(comp);
      if (comp.recommended_design) setOptimizedDesign(comp.recommended_design);
      if (comp.optimized_geometry && 'envelope' in comp.optimized_geometry) {
        setOptimizedGeometry(comp.optimized_geometry as ArchitecturalGeometry);
      }
      setIsLoading(false);
      return comp;
    } catch (e) {
      setIsLoading(false);
      throw e;
    }
  };

  const applyRecommendedDesign = (recDesign: ShelterDesign) => {
    setCurrentDesign({
      ...recDesign,
      id: `shelter_${Date.now()}`,
      name: `${currentDesign.name} (Optimized)`
    });
    if (optimizedThermalResult) {
      setThermalResult(optimizedThermalResult);
      setSimulationResult(thermalToLegacySummary(optimizedThermalResult));
      setHasSimulated(true);
    } else {
      setThermalResult(null);
      setSimulationResult(comparisonResult?.recommended_result || null);
      setHasSimulated(Boolean(comparisonResult?.recommended_result));
    }
    if (optimizedGeometry) {
      setCurrentGeometry(optimizedGeometry);
    } else {
      setCurrentGeometry(null);
    }
    setOptimizedThermalResult(null);
    setOptimizedGeometry(null);
    setOptimizedDesign(null);
    setOptimizationPlan(null);
    setComparisonResult(null);
    setIsComparisonOpen(false);
    setActivePage(optimizedThermalResult ? 'results' : 'current-model');
  };

  const addCustomClimate = (climate: Climate) => {
    setClimates(prev => {
      const filtered = prev.filter(c => c.id !== climate.id);
      return [...filtered, climate];
    });
  };

  const refreshMaterials = async () => {
    const m = await fetchMaterials();
    setMaterials(m);
  };

  return (
    <ShelterContext.Provider
      value={{
        currentDesign,
        setCurrentDesign,
        updateDesign,
        activePage: activePageState,
        setActivePage,
        simulationResult,
        setSimulationResult,
        thermalResult,
        setThermalResult,
        optimizedThermalResult,
        setOptimizedThermalResult,
        currentGeometry,
        setCurrentGeometry,
        optimizedGeometry,
        setOptimizedGeometry,
        optimizedDesign,
        setOptimizedDesign,
        optimizationPlan,
        setOptimizationPlan,
        refreshCurrentGeometry,
        generateOptimizationPlan,
        runOptimizedSimulation,
        buildVerifiedComparison,
        elmerHealth,
        refreshElmerHealth,
        simulationStatus,
        simulationFailed,
        optimizedSimulationFailed,
        comparisonResult,
        setComparisonResult,
        isOnboardingOpen,
        setIsOnboardingOpen,
        isComparisonOpen,
        setIsComparisonOpen,
        isReportOpen,
        setIsReportOpen,
        climates,
        addCustomClimate,
        materials,
        refreshMaterials,
        isLoading,
        hasSimulated,
        runSimulation,
        runThermalSimulation,
        runComparison,
        applyRecommendedDesign,
        currentUser,
        authToken,
        isAuthChecking,
        intendedPage,
        authInitialTab,
        openAuthScreen,
        currentProjectId,
        activeProjectSummary,
        login,
        logout,
        loadProject,
        createNewProject,
        saveCurrentProject,
        refreshProfile
      }}
    >
      {children}
    </ShelterContext.Provider>
  );
};

export function useShelter() {
  const context = useContext(ShelterContext);
  if (!context) {
    throw new Error('useShelter must be used within a ShelterProvider');
  }
  return context;
}
