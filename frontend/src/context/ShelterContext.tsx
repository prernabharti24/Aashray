import React, { createContext, useContext, useState, useEffect } from 'react';
import type {
  ShelterDesign,
  SimulationResult,
  ComparisonResponse,
  Climate,
  MaterialsDB,
  User,
  ArchitectProfile,
  ProjectSummary,
  ProjectDetailResponse,
  CreateProjectInput
} from '../types';
import {
  DEFAULT_SHELTER,
  DEFAULT_CLIMATES,
  DEFAULT_MATERIALS,
  fetchClimates,
  fetchMaterials,
  runSimulationApi,
  fetchRecommendationApi,
  getAuthToken,
  setAuthToken,
  fetchCurrentUserApi,
  fetchProjectByIdApi,
  createArchitectProjectApi,
  updateArchitectProjectApi
} from '../services/api';

interface ShelterContextType {
  currentDesign: ShelterDesign;
  setCurrentDesign: (design: ShelterDesign) => void;
  updateDesign: (patch: Partial<ShelterDesign>) => void;
  activePage: string;
  setActivePage: (page: string) => void;
  simulationResult: SimulationResult | null;
  setSimulationResult: (res: SimulationResult | null) => void;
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
  isLoading: boolean;
  hasSimulated: boolean;
  runSimulation: (initialTemp?: number) => Promise<SimulationResult>;
  runComparison: () => Promise<ComparisonResponse>;
  applyRecommendedDesign: (recDesign: ShelterDesign) => void;

  // Architect Workspace & Auth
  currentUser: ArchitectProfile | null;
  authToken: string | null;
  currentProjectId: string | null;
  activeProjectSummary: ProjectSummary | null;
  login: (token: string, user: User, rememberMe?: boolean) => Promise<void>;
  logout: () => void;
  loadProject: (projectId: string) => Promise<ProjectDetailResponse>;
  createNewProject: (input: CreateProjectInput) => Promise<ProjectSummary>;
  saveCurrentProject: () => Promise<ProjectSummary | null>;
  refreshProfile: () => Promise<void>;
}

const ShelterContext = createContext<ShelterContextType | undefined>(undefined);

export const ShelterProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [currentDesign, setCurrentDesign] = useState<ShelterDesign>(DEFAULT_SHELTER);
  const [activePage, setActivePage] = useState<string>('home');
  const [simulationResult, setSimulationResult] = useState<SimulationResult | null>(null);
  const [comparisonResult, setComparisonResult] = useState<ComparisonResponse | null>(null);
  const [isOnboardingOpen, setIsOnboardingOpen] = useState<boolean>(false);
  const [isComparisonOpen, setIsComparisonOpen] = useState<boolean>(false);
  const [isReportOpen, setIsReportOpen] = useState<boolean>(false);
  const [climates, setClimates] = useState<Climate[]>(DEFAULT_CLIMATES);
  const [materials, setMaterials] = useState<MaterialsDB>(DEFAULT_MATERIALS);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [hasSimulated, setHasSimulated] = useState<boolean>(false);

  // Architect Workspace state
  const [currentUser, setCurrentUser] = useState<ArchitectProfile | null>(null);
  const [authToken, setAuthTokenState] = useState<string | null>(getAuthToken());
  const [currentProjectId, setCurrentProjectId] = useState<string | null>(null);
  const [activeProjectSummary, setActiveProjectSummary] = useState<ProjectSummary | null>(null);

  useEffect(() => {
    async function loadData() {
      try {
        const [c, m] = await Promise.all([fetchClimates(), fetchMaterials()]);
        setClimates(c);
        setMaterials(m);
      } catch (err) {
        console.warn("Could not load backend datasets, using defaults", err);
      }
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
        });
    }
  }, []);

  const login = async (token: string, user: User, rememberMe = true) => {
    setAuthToken(token, rememberMe);
    setAuthTokenState(token);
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
    setActivePage('workspace');
  };

  const logout = () => {
    setAuthToken(null);
    setAuthTokenState(null);
    setCurrentUser(null);
    setCurrentProjectId(null);
    setActiveProjectSummary(null);
    setCurrentDesign(DEFAULT_SHELTER);
    setSimulationResult(null);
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

      if (detail.latest_simulation) {
        setSimulationResult(detail.latest_simulation);
        setHasSimulated(true);
      } else {
        setSimulationResult(null);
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
  };

  const runSimulation = async (initialTemp?: number): Promise<SimulationResult> => {
    setIsLoading(true);
    try {
      const res = await runSimulationApi(currentDesign, initialTemp);
      setSimulationResult(res);
      setHasSimulated(true);
      setIsLoading(false);
      return res;
    } catch (e) {
      setIsLoading(false);
      throw e;
    }
  };

  const runComparison = async (): Promise<ComparisonResponse> => {
    setIsLoading(true);
    try {
      const comp = await fetchRecommendationApi(currentDesign);
      setComparisonResult(comp);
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
    setSimulationResult(comparisonResult?.recommended_result || null);
    setIsComparisonOpen(false);
    setActivePage('results');
  };

  const addCustomClimate = (climate: Climate) => {
    setClimates(prev => {
      if (prev.some(c => c.id === climate.id)) return prev;
      return [...prev, climate];
    });
  };

  return (
    <ShelterContext.Provider
      value={{
        currentDesign,
        setCurrentDesign,
        updateDesign,
        activePage,
        setActivePage,
        simulationResult,
        setSimulationResult,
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
        isLoading,
        hasSimulated,
        runSimulation,
        runComparison,
        applyRecommendedDesign,
        currentUser,
        authToken,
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
