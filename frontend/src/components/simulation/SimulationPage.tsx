import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Download,
  ExternalLink,
  Layers,
  MapPin,
  Play,
  RefreshCw,
  Sliders,
  Thermometer,
} from 'lucide-react';
import { useShelter } from '../../context/ShelterContext';
import { getCaseFileUrl, openInElmerGuiApi } from '../../services/api';
import type { ElmerGuiLaunchResponse } from '../../types';
import { StageNavBar } from '../workflow/StageNavBar';

export const SimulationPage: React.FC = () => {
  const {
    currentDesign,
    climates,
    materials,
    elmerHealth,
    refreshElmerHealth,
    simulationStatus,
    thermalResult,
    runThermalSimulation,
    setActivePage,
    isLoading,
  } = useShelter();

  const [simulationType, setSimulationType] = useState<'transient' | 'steady_state'>('transient');
  const [wallThicknessM, setWallThicknessM] = useState<string>('');
  const [roofThicknessM, setRoofThicknessM] = useState<string>('');
  const [insulationThicknessM, setInsulationThicknessM] = useState<string>('');
  const [initialTempC, setInitialTempC] = useState<number>(15);
  const [steadyStateHour, setSteadyStateHour] = useState<number>(2);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [hasCompletedRun, setHasCompletedRun] = useState<boolean>(false);
  const [guiResp, setGuiResp] = useState<ElmerGuiLaunchResponse | null>(null);
  const [guiError, setGuiError] = useState<string | null>(null);

  const handleOpenElmerGui = async () => {
    if (!thermalResult?.simulation_id) return;
    setGuiError(null);
    setGuiResp(null);
    try {
      const resp = await openInElmerGuiApi(thermalResult.simulation_id);
      setGuiResp(resp);
    } catch (err: unknown) {
      setGuiError(err instanceof Error ? err.message : 'Unable to launch ElmerGUI desktop application.');
    }
  };

  useEffect(() => {
    if (!elmerHealth) {
      refreshElmerHealth();
    }
  }, [elmerHealth, refreshElmerHealth]);

  const activeClimate = (climates || []).find(c => c.id === currentDesign.location_id);
  const wallMat = (materials?.wall_materials || []).find(m => m.id === currentDesign.wall_material_id);
  const roofMat = (materials?.roof_materials || []).find(m => m.id === currentDesign.roof_material_id);
  const insMat = (materials?.insulation_materials || []).find(m => m.id === currentDesign.insulation_id);
  const glazingMat = (materials?.glazing_types || []).find(m => m.id === currentDesign.glazing_id);

  const handleRunSimulation = async () => {
    if (isLoading) return;
    setErrorMsg(null);
    setHasCompletedRun(false);

    if (!currentDesign.location_id) {
      setErrorMsg('Please select a shelter climate/location in the Design Studio first.');
      return;
    }
    if (currentDesign.length_m <= 0 || currentDesign.width_m <= 0 || currentDesign.height_m <= 0) {
      setErrorMsg('Shelter dimensions (length, width, height) must be positive numbers.');
      return;
    }

    const parsedWall = wallThicknessM.trim() ? Number(wallThicknessM) : undefined;
    const parsedRoof = roofThicknessM.trim() ? Number(roofThicknessM) : undefined;
    const parsedIns = insulationThicknessM.trim() ? Number(insulationThicknessM) : undefined;

    if (parsedWall !== undefined && (!Number.isFinite(parsedWall) || parsedWall < 0.02 || parsedWall > 1.5)) {
      setErrorMsg('Wall thickness override must be between 0.02 m and 1.50 m.');
      return;
    }
    if (parsedRoof !== undefined && (!Number.isFinite(parsedRoof) || parsedRoof < 0.001 || parsedRoof > 1.0)) {
      setErrorMsg('Roof thickness override must be between 0.001 m and 1.00 m.');
      return;
    }
    if (parsedIns !== undefined && (!Number.isFinite(parsedIns) || parsedIns < 0 || parsedIns > 0.5)) {
      setErrorMsg('Insulation thickness override must be between 0.00 m and 0.50 m.');
      return;
    }

    try {
      await runThermalSimulation({
        simulationType,
        wallThicknessM: parsedWall,
        roofThicknessM: parsedRoof,
        insulationThicknessM: parsedIns,
        initialTempC: simulationType === 'transient' && Number.isFinite(initialTempC) ? initialTempC : undefined,
        steadyStateHour: simulationType === 'steady_state' && Number.isFinite(steadyStateHour) ? steadyStateHour : undefined,
        runInBackground: true,
      });
      setHasCompletedRun(true);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Elmer FEM thermal simulation failed.';
      setErrorMsg(msg);
    }
  };

  const outTemps = activeClimate?.hourly_outdoor_temp || [];
  const solarIrr = activeClimate?.hourly_solar_irradiance || [];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Header Banner */}
      <div className="bg-white rounded-3xl border border-[#E2DFD2] p-6 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-start space-x-3.5">
          <div className="bg-forest/10 p-3 rounded-2xl text-forest">
            <Cpu className="w-7 h-7" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-forest tracking-tight">
              Elmer FEM 3D Thermal Simulation
            </h1>
            <p className="text-sm text-gray-600 mt-0.5">
              Finite Element heat-equation solver (<span className="font-mono text-xs">HeatSolve</span> &amp; <span className="font-mono text-xs">FluxSolver</span>) on multi-body shelter mesh
            </p>
          </div>
        </div>

        <button
          onClick={handleRunSimulation}
          disabled={isLoading || (elmerHealth !== null && !elmerHealth.solver_available)}
          className="px-6 py-3 rounded-2xl bg-forest hover:bg-teal-dark disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold text-sm shadow-sm flex items-center justify-center space-x-2 transition-all cursor-pointer"
        >
          {isLoading ? (
            <>
              <RefreshCw className="w-4 h-4 animate-spin" />
              <span>Solving in ElmerSolver...</span>
            </>
          ) : (
            <>
              <Play className="w-4 h-4 fill-current" />
              <span>Run Elmer FEM Simulation</span>
            </>
          )}
        </button>
      </div>

      {/* Elmer Engine Health Banner */}
      <div
        className={`rounded-2xl border p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
          elmerHealth?.solver_available
            ? 'bg-emerald-50/70 border-emerald-200 text-emerald-950'
            : 'bg-amber-50 border-amber-300 text-amber-950'
        }`}
      >
        <div className="flex items-start space-x-3">
          {elmerHealth?.solver_available ? (
            <CheckCircle2 className="w-5 h-5 text-emerald-700 shrink-0 mt-0.5" />
          ) : (
            <AlertTriangle className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
          )}
          <div className="text-xs space-y-0.5">
            <div className="font-bold text-sm">
              {elmerHealth === null
                ? 'Checking Elmer FEM installation...'
                : elmerHealth.solver_available
                ? `ElmerSolver Ready${elmerHealth.solver_version ? ` (${elmerHealth.solver_version})` : ''}`
                : 'ElmerSolver Not Detected — Simulation Blocked'}
            </div>
            <div className="text-gray-700 font-mono text-[11px] break-all">
              {elmerHealth?.solver_path
                ? `Solver: ${elmerHealth.solver_path} | ElmerGrid: ${elmerHealth.grid_available ? 'OK' : 'Missing'}`
                : elmerHealth?.error_message || 'Configure ELMER_SOLVER_PATH and ELMER_GRID_PATH in backend/.env'}
            </div>
          </div>
        </div>
        <button
          onClick={() => refreshElmerHealth()}
          className="px-3 py-1.5 rounded-xl bg-white border border-gray-300 hover:bg-gray-50 text-xs font-semibold text-gray-700 flex items-center space-x-1.5 shrink-0 cursor-pointer"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Recheck Solver</span>
        </button>
      </div>

      {/* Error Alert */}
      {errorMsg && (
        <div className="rounded-2xl border border-red-300 bg-red-50 p-4 flex items-start space-x-3 text-red-900 text-sm">
          <AlertTriangle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
          <div>
            <div className="font-bold">Elmer FEM Simulation Error</div>
            <div className="text-xs mt-1 whitespace-pre-wrap">{errorMsg}</div>
          </div>
        </div>
      )}

      {/* Main 2-Column Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Solver & Layer Configuration */}
        <div className="lg:col-span-7 bg-white rounded-3xl border border-[#E2DFD2] p-6 shadow-xs space-y-5">
          <div className="flex items-center space-x-2 text-forest font-bold text-base">
            <Sliders className="w-4 h-4 text-earth" />
            <h2>Solver Physics &amp; Envelope Configuration</h2>
          </div>

          {/* Simulation Mode Selector */}
          <div className="space-y-2">
            <label className="block text-xs font-bold uppercase tracking-wider text-gray-500">
              Analysis Mode (Heat Equation: ρCₚ ∂T/∂t = ∇·(k∇T) + Q)
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => setSimulationType('transient')}
                className={`p-3.5 rounded-2xl border text-left transition-all cursor-pointer ${
                  simulationType === 'transient'
                    ? 'bg-forest/5 border-forest ring-1 ring-forest'
                    : 'bg-[#FAF8F2] border-[#E2DFD2] hover:border-forest/50'
                }`}
              >
                <div className="font-bold text-sm text-forest">Transient 24-Hour FEM</div>
                <div className="text-xs text-gray-600 mt-1">
                  Time-dependent thermal storage, phase lag, damping ratio &amp; hourly Sol-Air boundary series.
                </div>
              </button>

              <button
                type="button"
                onClick={() => setSimulationType('steady_state')}
                className={`p-3.5 rounded-2xl border text-left transition-all cursor-pointer ${
                  simulationType === 'steady_state'
                    ? 'bg-forest/5 border-forest ring-1 ring-forest'
                    : 'bg-[#FAF8F2] border-[#E2DFD2] hover:border-forest/50'
                }`}
              >
                <div className="font-bold text-sm text-forest">Steady-State Snapshot FEM</div>
                <div className="text-xs text-gray-600 mt-1">
                  Equilibrium 3D temperature distribution &amp; surface heat flux at a selected critical hour.
                </div>
              </button>
            </div>
          </div>

          {/* Time / Initial Temperature Control */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {simulationType === 'transient' ? (
              <div>
                <label className="block text-xs font-bold text-gray-700 mb-1.5">
                  Initial Indoor Temperature (°C)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={initialTempC}
                  onChange={e => setInitialTempC(Number(e.target.value))}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#D5D3C5] bg-[#FAF8F2] text-sm font-semibold text-forest focus:outline-none focus:ring-2 focus:ring-forest"
                />
                <p className="text-[11px] text-gray-500 mt-1">
                  Uniform initial temperature before 24-hour meteorological cycling starts.
                </p>
              </div>
            ) : (
              <div>
                <label className="block text-xs font-bold text-gray-700 mb-1.5">
                  Design Evaluation Hour (0–23)
                </label>
                <input
                  type="number"
                  min={0}
                  max={23}
                  value={steadyStateHour}
                  onChange={e => setSteadyStateHour(Math.max(0, Math.min(23, Number(e.target.value))))}
                  className="w-full px-3.5 py-2 rounded-xl border border-[#D5D3C5] bg-[#FAF8F2] text-sm font-semibold text-forest focus:outline-none focus:ring-2 focus:ring-forest"
                />
                <p className="text-[11px] text-gray-500 mt-1">
                  Hour 2 (02:00 AM) reflects overnight minimum outdoor conditions; 14 reflects afternoon peak.
                </p>
              </div>
            )}

            <div>
              <label className="block text-xs font-bold text-gray-700 mb-1.5">
                Wall Thickness Override (m)
              </label>
              <input
                type="number"
                step="0.01"
                min="0.02"
                max="1.5"
                placeholder={wallMat?.thickness_m ? `${wallMat.thickness_m} (DB default)` : 'DB default'}
                value={wallThicknessM}
                onChange={e => setWallThicknessM(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-[#D5D3C5] bg-[#FAF8F2] text-sm font-semibold text-forest focus:outline-none focus:ring-2 focus:ring-forest"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-gray-700 mb-1.5">
                Roof Thickness Override (m)
              </label>
              <input
                type="number"
                step="0.01"
                min="0.02"
                max="1.0"
                placeholder={roofMat?.thickness_m ? `${roofMat.thickness_m} (DB default)` : 'DB default'}
                value={roofThicknessM}
                onChange={e => setRoofThicknessM(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-[#D5D3C5] bg-[#FAF8F2] text-sm font-semibold text-forest focus:outline-none focus:ring-2 focus:ring-forest"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-gray-700 mb-1.5">
                Insulation Thickness Override (m)
              </label>
              <input
                type="number"
                step="0.01"
                min="0"
                max="0.5"
                placeholder={insMat?.thickness_m ? `${insMat.thickness_m} (DB default)` : 'DB default'}
                value={insulationThicknessM}
                onChange={e => setInsulationThicknessM(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-[#D5D3C5] bg-[#FAF8F2] text-sm font-semibold text-forest focus:outline-none focus:ring-2 focus:ring-forest"
              />
            </div>
          </div>

          {/* Real Solver Progress Panel */}
          <div className="rounded-2xl border border-[#E2DFD2] bg-[#FAF8F2] p-4 space-y-2">
            <div className="flex items-center justify-between text-xs font-bold text-forest">
              <span className="flex items-center space-x-1.5">
                <Activity className="w-4 h-4 text-earth" />
                <span>ElmerSolver Execution Status</span>
              </span>
              {simulationStatus && (
                <span className="uppercase px-2 py-0.5 rounded-full bg-white border border-[#D5D3C5] text-[10px]">
                  {simulationStatus.status}
                </span>
              )}
            </div>
            <div className="text-xs text-gray-700">
              {isLoading && simulationStatus
                ? `${simulationStatus.progress_stage} (Job ${simulationStatus.simulation_id})`
                : isLoading
                ? 'Preparing shelter mesh, verified materials, and weather boundary conditions...'
                : hasCompletedRun && thermalResult?.solver_metadata
                ? `Completed in ${thermalResult.solver_metadata.execution_time_sec}s — ${thermalResult.solver_metadata.mesh_nodes.toLocaleString()} nodes / ${thermalResult.solver_metadata.mesh_elements.toLocaleString()} elements solved.`
                : 'Ready to generate ElmerGrid hexahedral mesh, write .sif physics deck, and execute ElmerSolver.exe.'}
            </div>
            {(hasCompletedRun || thermalResult) && !isLoading && (
              <div className="pt-2 space-y-2.5">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={handleOpenElmerGui}
                    disabled={!thermalResult?.simulation_id}
                    className="px-3.5 py-2 rounded-xl bg-[#9A4E16] hover:bg-[#7F3F11] disabled:opacity-50 text-white text-xs font-bold inline-flex items-center space-x-1.5 cursor-pointer"
                  >
                    <ExternalLink className="w-3.5 h-3.5" />
                    <span>Open in ElmerGUI</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setActivePage('results')}
                    className="inline-flex items-center space-x-1.5 px-3 py-2 rounded-xl bg-white border border-[#D5D3C5] text-xs font-bold text-forest hover:text-earth cursor-pointer"
                  >
                    <span>Inspect Thermal Results &amp; Charts</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
                {thermalResult?.simulation_id && (
                  <div className="flex flex-wrap gap-1.5">
                    {(['case.sif', 'ELMERSOLVER_STARTINFO', 'elmer_solver.log', 'geometry.json', 'simulation_metadata.json'] as const).map(fname => (
                      <a
                        key={fname}
                        href={getCaseFileUrl(thermalResult.simulation_id, fname)}
                        target="_blank"
                        rel="noreferrer"
                        className="px-2 py-1 rounded-md bg-white border border-[#D5D3C5] hover:border-[#064C42] text-[10px] font-bold text-[#064C42] inline-flex items-center space-x-1"
                      >
                        <Download className="w-3 h-3" />
                        <span>{fname}</span>
                      </a>
                    ))}
                  </div>
                )}
                {guiResp && (
                  <div className="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200 text-[11px] text-emerald-950">
                    <strong>ElmerGUI Launched (PID {guiResp.pid}):</strong> {guiResp.note}
                  </div>
                )}
                {guiError && (
                  <div className="p-2.5 rounded-xl bg-red-50 border border-red-200 text-[11px] text-red-900">
                    {guiError}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Right: Active Inputs Summary */}
        <div className="lg:col-span-5 space-y-5">
          {/* Weather / Location Card */}
          <div className="bg-white rounded-3xl border border-[#E2DFD2] p-5 shadow-xs space-y-3">
            <div className="flex items-center space-x-2 text-forest font-bold text-sm">
              <MapPin className="w-4 h-4 text-earth" />
              <h3>Meteorological Boundary Conditions</h3>
            </div>
            {activeClimate ? (
              <div className="text-xs space-y-1.5 text-gray-700">
                <div className="font-bold text-forest text-sm">{activeClimate.name}</div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Region / Altitude:</span>
                  <span className="font-semibold">{activeClimate.region} • {activeClimate.altitude_m} m</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Ambient Range:</span>
                  <span className="font-semibold">
                    {outTemps.length > 0
                      ? `${Math.min(...outTemps).toFixed(1)}°C to ${Math.max(...outTemps).toFixed(1)}°C`
                      : 'N/A'}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Peak Solar / Ground Temp:</span>
                  <span className="font-semibold">
                    {solarIrr.length > 0 ? `${Math.max(...solarIrr).toFixed(0)} W/m²` : 'N/A'} • {activeClimate.ground_temp ?? 0}°C
                  </span>
                </div>
              </div>
            ) : (
              <div className="text-xs text-amber-800">No active climate selected. Configure climate in Design Workspace.</div>
            )}
          </div>

          {/* Shelter Geometry & Verified Material Card */}
          <div className="bg-white rounded-3xl border border-[#E2DFD2] p-5 shadow-xs space-y-3">
            <div className="flex items-center space-x-2 text-forest font-bold text-sm">
              <Layers className="w-4 h-4 text-earth" />
              <h3>Shelter Geometry &amp; Verified Materials</h3>
            </div>
            <div className="text-xs space-y-2 text-gray-700">
              <div className="flex justify-between">
                <span className="text-gray-500">Dimensions (L × W × H):</span>
                <span className="font-semibold">
                  {currentDesign.length_m}m × {currentDesign.width_m}m × {currentDesign.height_m}m (Azimuth {currentDesign.orientation_deg}°)
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-gray-500 shrink-0">Wall Assembly:</span>
                <span className="font-semibold text-right">
                  {wallMat ? `${wallMat.name} (k=${wallMat.conductivity_w_mk} W/mK)` : currentDesign.wall_material_id}
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-gray-500 shrink-0">Roof Assembly:</span>
                <span className="font-semibold text-right">
                  {roofMat ? `${roofMat.name} (k=${roofMat.conductivity_w_mk} W/mK)` : currentDesign.roof_material_id}
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-gray-500 shrink-0">Insulation Layer:</span>
                <span className="font-semibold text-right">
                  {insMat ? `${insMat.name} (k=${insMat.conductivity_w_mk} W/mK)` : currentDesign.insulation_id}
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-gray-500 shrink-0">Glazing ({currentDesign.window_count} windows):</span>
                <span className="font-semibold text-right">
                  {glazingMat ? glazingMat.name : currentDesign.glazing_id}
                </span>
              </div>
            </div>
          </div>

          {/* Latest Result Quick Snapshot */}
          {thermalResult && (
            <div className="bg-forest text-white rounded-3xl p-5 shadow-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-white/80 flex items-center space-x-1.5">
                  <Thermometer className="w-3.5 h-3.5" />
                  <span>Last Solved Elmer Run</span>
                </span>
                <span className="text-[11px] bg-white/15 px-2 py-0.5 rounded-full font-semibold">
                  {thermalResult.simulation_type === 'steady_state' ? 'Steady-State' : 'Transient'}
                </span>
              </div>
              <div className="text-2xl font-bold">
                {thermalResult.mean_indoor_temp_c}°C <span className="text-xs font-normal text-white/80">mean indoor</span>
              </div>
              <div className="text-xs text-white/90">
                Range: {(thermalResult.nodal_temperature_range_c?.min_c ?? thermalResult.min_indoor_temp_c).toFixed(1)}°C to{' '}
                {(thermalResult.nodal_temperature_range_c?.max_c ?? thermalResult.max_indoor_temp_c).toFixed(1)}°C •{' '}
                {thermalResult.comfort_verdict}
              </div>
            </div>
          )}
        </div>
      </div>

      <StageNavBar
        backPage="current-model"
        backLabel="Back to Current 2D & 3D Model"
        nextPage="results"
        nextLabel="Continue to Thermal Results"
        nextDisabled={!thermalResult}
      />
    </div>
  );
};
