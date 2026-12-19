import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  CloudSun,
  Compass,
  Cpu,
  Download,
  ExternalLink,
  Eye,
  FileText,
  Flame,
  GitCompare,
  Layers,
  Loader2,
  MapPin,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Sun,
  Thermometer,
  Wind,
  X,
} from 'lucide-react';
import { useShelter } from '../../context/ShelterContext';
import { FloorPlan2D } from '../architecture/FloorPlan2D';
import { ArchitecturalViewer3D } from '../architecture/ArchitecturalViewer3D';
import { WeatherDataModal } from '../design/WeatherDataModal';
import { StageNavBar } from './StageNavBar';
import {
  downloadElmerPdf,
  fetchComparisonGraphApi,
  fetchElmerPdfBlob,
  fetchEnvelopeTransferGraphApi,
  fetchHeatFluxGraphApi,
  fetchThermalContourGraphApi,
  getCaseFileUrl,
  openInElmerGuiApi,
} from '../../services/api';
import type { ArchitecturalGeometry, ElmerGuiLaunchResponse } from '../../types';

// ─────────────────────────────────────────────────────────────────────────────
// STAGE 3: CLIMATE ANALYSIS
// ─────────────────────────────────────────────────────────────────────────────
export const ClimateAnalysisPage: React.FC = () => {
  const { currentDesign, climates, setIsOnboardingOpen } = useShelter();
  const [isWeatherOpen, setIsWeatherOpen] = useState(false);

  const climate = climates.find(c => c.id === currentDesign.location_id);
  const temps = climate?.hourly_outdoor_temp || [];
  const solar = climate?.hourly_solar_irradiance || [];
  const winds = climate?.hourly_wind_speed || [];
  const rh = climate?.hourly_relative_humidity || [];

  const minT = temps.length ? Math.min(...temps) : 0;
  const maxT = temps.length ? Math.max(...temps) : 0;
  const meanT = temps.length ? temps.reduce((a, b) => a + b, 0) / temps.length : 0;
  const peakSolar = solar.length ? Math.max(...solar) : 0;
  const avgWind = winds.length ? winds.reduce((a, b) => a + b, 0) / winds.length : 0;
  const avgRh = rh.length ? rh.reduce((a, b) => a + b, 0) / rh.length : null;

  // Responsive SVG 24h climate plot for instant client-side preview
  const chartW = 760;
  const chartH = 220;
  const pad = { l: 46, r: 46, t: 20, b: 32 };
  const innerW = chartW - pad.l - pad.r;
  const innerH = chartH - pad.t - pad.b;
  const tSpan = Math.max(4, maxT - minT);
  const sMax = Math.max(200, peakSolar);
  const xPos = (i: number) => pad.l + (i / Math.max(1, temps.length - 1)) * innerW;
  const yTemp = (v: number) => pad.t + innerH - ((v - (minT - tSpan * 0.1)) / (tSpan * 1.2)) * innerH;
  const ySol = (v: number) => pad.t + innerH - (v / (sMax * 1.15)) * innerH;

  const tempPath = temps.map((v, i) => `${i === 0 ? 'M' : 'L'} ${xPos(i).toFixed(1)} ${yTemp(v).toFixed(1)}`).join(' ');
  const solArea = solar.length
    ? `M ${xPos(0)} ${pad.t + innerH} ` +
      solar.map((v, i) => `L ${xPos(i).toFixed(1)} ${ySol(v).toFixed(1)}`).join(' ') +
      ` L ${xPos(solar.length - 1)} ${pad.t + innerH} Z`
    : '';

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      <div className="bg-white rounded-3xl border border-[#DFDCCE] p-6 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-widest text-[#9A4E16]">
            Stage 3 · Climate Analysis
          </span>
          <h1 className="text-2xl font-extrabold text-[#064C42] mt-1">
            {climate?.name || currentDesign.location_id}
          </h1>
          <p className="text-xs text-gray-600 mt-1">
            {climate?.region} · Elevation {climate?.altitude_m} m · Source:{' '}
            <strong>{climate?.source_name || 'Verified Reference Dataset'}</strong>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setIsOnboardingOpen(true)}
            className="px-4 py-2 rounded-xl border border-[#D5D3C5] bg-[#FAF8F2] hover:bg-white text-xs font-bold text-[#064C42] cursor-pointer"
          >
            Edit Wizard Inputs
          </button>
          <button
            type="button"
            onClick={() => setIsWeatherOpen(true)}
            className="px-4 py-2 rounded-xl bg-[#0B6257] hover:bg-[#064C42] text-white text-xs font-bold inline-flex items-center space-x-1.5 cursor-pointer"
          >
            <CloudSun className="w-4 h-4 text-[#FFF2A8]" />
            <span>Update Weather / Upload EPW</span>
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      {!climate || temps.length === 0 ? (
        <div className="bg-amber-50 border border-amber-200 rounded-3xl p-6 space-y-3">
          <div className="flex items-start space-x-3">
            <AlertTriangle className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
            <div>
              <h2 className="text-base font-bold text-amber-900">
                Verified Climate Dataset Unavailable for “{currentDesign.location_id}”
              </h2>
              <p className="text-xs text-amber-800 mt-1">
                AASHRAY never substitutes another city&apos;s weather or fabricates meteorological data. Fetch live Open-Meteo observations or upload an EnergyPlus <code>.epw</code> file for this site before running Elmer FEM simulations.
              </p>
            </div>
          </div>
        </div>
      ) : (
      <>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl border border-[#DFDCCE] p-4">
          <div className="flex items-center justify-between text-xs text-gray-500 font-bold">
            <span>Diurnal Temperature</span>
            <Thermometer className="w-4 h-4 text-[#9A4E16]" />
          </div>
          <div className="text-2xl font-extrabold text-[#064C42] mt-1.5">
            {minT.toFixed(1)}° to {maxT.toFixed(1)}°C
          </div>
          <div className="text-[11px] text-gray-500 mt-0.5">
            Mean {meanT.toFixed(1)}°C · Swing {(maxT - minT).toFixed(1)} K
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-[#DFDCCE] p-4">
          <div className="flex items-center justify-between text-xs text-gray-500 font-bold">
            <span>Peak Solar GHI</span>
            <Sun className="w-4 h-4 text-amber-500" />
          </div>
          <div className="text-2xl font-extrabold text-[#064C42] mt-1.5">
            {peakSolar.toFixed(0)} W/m²
          </div>
          <div className="text-[11px] text-gray-500 mt-0.5">
            Design day: {climate?.observation_period || climate?.design_day}
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-[#DFDCCE] p-4">
          <div className="flex items-center justify-between text-xs text-gray-500 font-bold">
            <span>Mean Wind Speed</span>
            <Wind className="w-4 h-4 text-sky-600" />
          </div>
          <div className="text-2xl font-extrabold text-[#064C42] mt-1.5">
            {avgWind.toFixed(1)} m/s
          </div>
          <div className="text-[11px] text-gray-500 mt-0.5">
            Ground temp: {climate?.ground_temp ?? 'N/A'}°C
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-[#DFDCCE] p-4">
          <div className="flex items-center justify-between text-xs text-gray-500 font-bold">
            <span>Humidity &amp; Focus</span>
            <MapPin className="w-4 h-4 text-[#0B6257]" />
          </div>
          <div className="text-2xl font-extrabold text-[#064C42] mt-1.5">
            {avgRh !== null ? `${avgRh.toFixed(0)}% RH` : 'Dry / N/A'}
          </div>
          <div className="text-[11px] text-gray-500 mt-0.5 truncate">
            {climate?.data_type || 'typical_meteorological'}
          </div>
        </div>
      </div>

      {/* 24h Climate Graph */}
      <div className="bg-white rounded-3xl border border-[#DFDCCE] p-6 space-y-3 shadow-xs">
        <h2 className="text-base font-bold text-[#064C42]">
          24-Hour Verified Outdoor Temperature &amp; Solar Irradiance
        </h2>
        <div className="overflow-x-auto">
          <svg viewBox={`0 0 ${chartW} ${chartH}`} className="w-full h-auto max-h-[250px]">
            {[0, 0.25, 0.5, 0.75, 1].map(f => {
              const y = pad.t + f * innerH;
              return <line key={f} x1={pad.l} y1={y} x2={pad.l + innerW} y2={y} stroke="#ECEAE0" strokeDasharray="3,3" />;
            })}
            {solArea && <path d={solArea} fill="#FDE68A" fillOpacity="0.48" />}
            {tempPath && <path d={tempPath} fill="none" stroke="#064C42" strokeWidth="2.8" />}
            {temps.map((v, i) =>
              i % 3 === 0 ? (
                <g key={i}>
                  <circle cx={xPos(i)} cy={yTemp(v)} r="3.2" fill="#064C42" />
                  <text x={xPos(i)} y={chartH - 10} textAnchor="middle" fontSize="9.5" fill="#5A6660">
                    {`${String(i).padStart(2, '0')}:00`}
                  </text>
                </g>
              ) : null
            )}
            <text x={pad.l - 8} y={pad.t + 6} textAnchor="end" fontSize="9.5" fill="#064C42" fontWeight="700">
              {maxT.toFixed(0)}°C
            </text>
            <text x={pad.l - 8} y={pad.t + innerH} textAnchor="end" fontSize="9.5" fill="#064C42" fontWeight="700">
              {minT.toFixed(0)}°C
            </text>
            <text x={pad.l + innerW + 8} y={pad.t + 6} fontSize="9.5" fill="#B45309" fontWeight="700">
              {sMax.toFixed(0)} W/m²
            </text>
          </svg>
        </div>
        <div className="bg-[#FAF8F2] border border-[#E2DFD2] rounded-xl p-3.5 text-xs text-gray-700">
          <strong className="text-[#064C42]">Design Priority for this Climate:</strong>{' '}
          {climate?.recommended_focus || 'Optimize envelope resistance, thermal mass, and solar orientation for occupant thermal comfort.'}
        </div>
      </div>
      </>
      )}

      <StageNavBar
        backPage="design"
        backLabel="Back to Design Studio"
        nextPage="current-model"
        nextLabel="Continue to Current 2D & 3D Model"
      />
      <WeatherDataModal isOpen={isWeatherOpen} onClose={() => setIsWeatherOpen(false)} />
    </div>
  );
};

// ─────────────────────────────────────────────────────────────────────────────
// STAGE 4: CURRENT ARCHITECTURAL MODEL (SYNCHRONIZED 2D + 3D)
// ─────────────────────────────────────────────────────────────────────────────
export const CurrentModelPage: React.FC = () => {
  const {
    currentDesign,
    updateDesign,
    materials,
    currentGeometry,
    refreshCurrentGeometry,
    thermalResult,
  } = useShelter();
  const [isGenerating, setIsGenerating] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    setIsGenerating(true);
    setErrMsg(null);
    refreshCurrentGeometry(currentDesign)
      .catch(e => {
        if (mounted) setErrMsg(e instanceof Error ? e.message : 'Failed to build architectural geometry.');
      })
      .finally(() => {
        if (mounted) setIsGenerating(false);
      });
    return () => {
      mounted = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    currentDesign.length_m,
    currentDesign.width_m,
    currentDesign.height_m,
    currentDesign.floorplan_id,
    currentDesign.advanced_settings?.custom_rooms,
    currentDesign.shelter_type,
    currentDesign.wall_material_id,
    currentDesign.roof_material_id,
    currentDesign.insulation_id,
    currentDesign.orientation_deg,
    currentDesign.window_count,
    currentDesign.window_width_m,
    currentDesign.window_height_m,
    currentDesign.glazing_id,
  ]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      <div className="bg-white rounded-3xl border border-[#DFDCCE] p-6 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-widest text-[#9A4E16]">
            Stage 4 · Synchronized Current Architectural Visualization
          </span>
          <h1 className="text-2xl font-extrabold text-[#064C42] mt-1">
            {currentDesign.name} — {currentDesign.shelter_type}
          </h1>
          <p className="text-xs text-gray-600 mt-1">
            Both the 2D floor plan and Three.js 3D model are rendered from the{' '}
            <strong>exact same parametric geometry JSON</strong> ({currentDesign.length_m}m × {currentDesign.width_m}m × {currentDesign.height_m}m).
          </p>
        </div>
        {currentGeometry && (
          <div className="bg-[#E6F2E7] border border-[#A5D6A7] px-3.5 py-2 rounded-xl text-xs font-mono text-[#064C42] font-bold">
            Geometry ID: {currentGeometry.fingerprint}
          </div>
        )}
      </div>

      {/* Live Parameter Adjustment Bar */}
      <div className="bg-white rounded-2xl border border-[#DFDCCE] p-4 grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3 text-xs">
        <label className="space-y-1">
          <span className="font-bold text-[#064C42] block">Length (m)</span>
          <input
            type="number"
            step="0.5"
            min="2"
            max="25"
            value={currentDesign.length_m}
            onChange={e => updateDesign({ length_m: parseFloat(e.target.value) || 4 })}
            className="w-full px-2.5 py-1.5 rounded-lg border border-[#D5D3C5] bg-[#FAF8F2] font-bold"
          />
        </label>
        <label className="space-y-1">
          <span className="font-bold text-[#064C42] block">Width (m)</span>
          <input
            type="number"
            step="0.5"
            min="2"
            max="20"
            value={currentDesign.width_m}
            onChange={e => updateDesign({ width_m: parseFloat(e.target.value) || 3 })}
            className="w-full px-2.5 py-1.5 rounded-lg border border-[#D5D3C5] bg-[#FAF8F2] font-bold"
          />
        </label>
        <label className="space-y-1">
          <span className="font-bold text-[#064C42] block">Height (m)</span>
          <input
            type="number"
            step="0.1"
            min="2"
            max="6"
            value={currentDesign.height_m}
            onChange={e => updateDesign({ height_m: parseFloat(e.target.value) || 2.8 })}
            className="w-full px-2.5 py-1.5 rounded-lg border border-[#D5D3C5] bg-[#FAF8F2] font-bold"
          />
        </label>
        <label className="space-y-1">
          <span className="font-bold text-[#064C42] block">Orientation</span>
          <select
            value={currentDesign.orientation_deg}
            onChange={e => updateDesign({ orientation_deg: Number(e.target.value) })}
            className="w-full px-2 py-1.5 rounded-lg border border-[#D5D3C5] bg-[#FAF8F2] font-bold"
          >
            <option value={0}>0° North</option>
            <option value={90}>90° East</option>
            <option value={180}>180° South</option>
            <option value={270}>270° West</option>
          </select>
        </label>
        <label className="space-y-1">
          <span className="font-bold text-[#064C42] block">Windows</span>
          <input
            type="number"
            min="0"
            max="10"
            value={currentDesign.window_count}
            onChange={e => updateDesign({ window_count: parseInt(e.target.value, 10) || 0 })}
            className="w-full px-2.5 py-1.5 rounded-lg border border-[#D5D3C5] bg-[#FAF8F2] font-bold"
          />
        </label>
        <label className="space-y-1">
          <span className="font-bold text-[#064C42] block">Wall Material</span>
          <select
            value={currentDesign.wall_material_id}
            onChange={e => updateDesign({ wall_material_id: e.target.value })}
            className="w-full px-2 py-1.5 rounded-lg border border-[#D5D3C5] bg-[#FAF8F2] font-bold"
          >
            {materials.wall_materials.map(w => (
              <option key={w.id} value={w.id}>{w.name.split(' (')[0]}</option>
            ))}
          </select>
        </label>
        <label className="space-y-1">
          <span className="font-bold text-[#064C42] block">Insulation</span>
          <select
            value={currentDesign.insulation_id}
            onChange={e => updateDesign({ insulation_id: e.target.value })}
            className="w-full px-2 py-1.5 rounded-lg border border-[#D5D3C5] bg-[#FAF8F2] font-bold"
          >
            {materials.insulation_materials.map(i => (
              <option key={i.id} value={i.id}>{i.name.split(' (')[0]}</option>
            ))}
          </select>
        </label>
      </div>

      {errMsg && (
        <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800 font-semibold">
          {errMsg}
        </div>
      )}

      {currentGeometry ? (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <FloorPlan2D geometry={currentGeometry} materials={materials} />
          <ArchitecturalViewer3D
            geometry={currentGeometry}
            materials={materials}
            surfaceTemps={thermalResult?.surface_temperatures_3d || null}
            tempRange={thermalResult?.nodal_temperature_range_c || null}
          />
        </div>
      ) : (
        <div className="bg-white rounded-2xl border border-[#DFDCCE] p-12 text-center text-xs text-gray-500">
          {isGenerating ? (
            <span className="inline-flex items-center space-x-2">
              <Loader2 className="w-4 h-4 animate-spin text-[#064C42]" />
              <span>Generating canonical parametric geometry from backend...</span>
            </span>
          ) : (
            'Ensure backend is running on http://localhost:8000 to generate canonical geometry.'
          )}
        </div>
      )}

      {currentGeometry?.limitations?.length ? (
        <div className="bg-[#FAF8F2] border border-[#E2DFD2] rounded-2xl p-4 text-[11px] text-gray-600 space-y-1">
          <div className="font-bold text-[#064C42]">Geometry &amp; Elmer FEM Representation Notes:</div>
          {currentGeometry.limitations.map((l, i) => (
            <div key={i}>• {l}</div>
          ))}
        </div>
      ) : null}

      <StageNavBar
        backPage="climate"
        backLabel="Back to Climate Analysis"
        nextPage="current-simulation"
        nextLabel="Continue to Current Design Elmer FEM"
        nextDisabled={!currentGeometry}
      />
    </div>
  );
};

// ─────────────────────────────────────────────────────────────────────────────
// STAGE 7: ARCHITECTURAL OPTIMIZATION
// ─────────────────────────────────────────────────────────────────────────────
export const OptimizationPage: React.FC = () => {
  const {
    currentDesign,
    thermalResult,
    optimizationPlan,
    generateOptimizationPlan,
    setActivePage,
    isLoading,
  } = useShelter();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleGenerate = async () => {
    setErrorMsg(null);
    try {
      await generateOptimizationPlan();
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : 'Failed to generate optimization plan.');
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      <div className="bg-white rounded-3xl border border-[#DFDCCE] p-6 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-widest text-[#9A4E16]">
            Stage 7 · Climate-Driven Architectural Optimization
          </span>
          <h1 className="text-2xl font-extrabold text-[#064C42] mt-1">
            Optimize {currentDesign.name}
          </h1>
          <p className="text-xs text-gray-600 mt-1">
            Uses verified location climate, current materials, and actual Elmer FEM results to propose targeted upgrades without overwriting your original shelter.
          </p>
        </div>
        <button
          type="button"
          onClick={handleGenerate}
          disabled={isLoading || !thermalResult}
          className="px-5 py-3 rounded-2xl bg-[#064C42] hover:bg-[#0B6257] disabled:opacity-50 text-white text-xs font-bold inline-flex items-center space-x-2 cursor-pointer"
        >
          {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4 text-[#FFF2A8]" />}
          <span>{optimizationPlan ? 'Regenerate Optimization Plan' : 'Generate Optimization Plan'}</span>
        </button>
      </div>

      {!thermalResult && (
        <div className="p-4 rounded-2xl bg-amber-50 border border-amber-300 text-xs text-amber-900 flex items-center justify-between gap-3">
          <div className="flex items-center space-x-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>Complete the Current Design Elmer FEM simulation first so optimization uses real solver outputs.</span>
          </div>
          <button
            type="button"
            onClick={() => setActivePage('current-simulation')}
            className="px-3 py-1.5 rounded-lg bg-white border border-amber-300 font-bold text-[#064C42] cursor-pointer"
          >
            Run Current Simulation
          </button>
        </div>
      )}

      {errorMsg && (
        <div className="p-4 rounded-2xl bg-red-50 border border-red-200 text-xs text-red-900 font-semibold">
          {errorMsg}
        </div>
      )}

      {optimizationPlan && (
        <div className="space-y-5">
          <div className="bg-[#E6F2E7] border border-[#A5D6A7] rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div>
              <div className="font-bold text-[#064C42]">
                Climate Regime: {optimizationPlan.objective_name}
              </div>
              <div className="text-gray-700 mt-0.5 font-mono">
                Climate Hash: {optimizationPlan.climate_dataset_hash} · Original Design Preserved: {optimizationPlan.shelter_id}
              </div>
            </div>
            <span className="px-3 py-1 rounded-full bg-[#064C42] text-white font-bold">
              {optimizationPlan.change_records.length} Modification(s) Proposed
            </span>
          </div>

          <div className="bg-white rounded-3xl border border-[#DFDCCE] p-6 shadow-xs space-y-4">
            <h2 className="text-base font-bold text-[#064C42]">
              Itemized Recommended Changes &amp; Physical Rationale
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-[#DFDCCE] text-gray-500 uppercase text-[10px]">
                    <th className="py-2.5 pr-3">Parameter</th>
                    <th className="py-2.5 px-3">Category</th>
                    <th className="py-2.5 px-3">Current Design</th>
                    <th className="py-2.5 px-3">Proposed Design</th>
                    <th className="py-2.5 px-3">Reason</th>
                    <th className="py-2.5 pl-3">Expected Effect</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F0EFE6]">
                  {optimizationPlan.change_records.map((rec, i) => (
                    <tr key={i} className="hover:bg-[#FAF8F2]">
                      <td className="py-2.5 pr-3 font-bold text-[#064C42]">{rec.parameter}</td>
                      <td className="py-2.5 px-3 uppercase text-[10px] font-bold text-[#9A4E16]">{rec.category}</td>
                      <td className="py-2.5 px-3 font-mono text-gray-600">{rec.current_value}</td>
                      <td className="py-2.5 px-3 font-mono font-bold text-[#0B6257]">{rec.recommended_value}</td>
                      <td className="py-2.5 px-3 text-gray-700">{rec.reason}</td>
                      <td className="py-2.5 pl-3 text-gray-700">{rec.expected_effect}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="bg-[#FAF8F2] rounded-xl border border-[#E2DFD2] p-3.5 text-[11px] text-gray-600 space-y-1">
              <strong className="text-[#064C42] block">Method Transparency:</strong>
              {optimizationPlan.architectural_reasoning.slice(0, 2).map((r, i) => (
                <div key={i}>• {r}</div>
              ))}
            </div>
          </div>
        </div>
      )}

      <StageNavBar
        backPage="results"
        backLabel="Back to Results"
        nextPage="modified-model"
        nextLabel="Continue to Modified 2D & 3D Model"
        nextDisabled={!optimizationPlan}
      />
    </div>
  );
};

// ─────────────────────────────────────────────────────────────────────────────
// STAGE 8: MODIFIED ARCHITECTURAL MODEL (CURRENT | OPTIMIZED SWITCHER)
// ─────────────────────────────────────────────────────────────────────────────
export const ModifiedModelPage: React.FC = () => {
  const {
    currentGeometry,
    optimizedGeometry,
    materials,
    thermalResult,
    optimizedThermalResult,
    setActivePage,
  } = useShelter();
  const [viewMode, setViewMode] = useState<'optimized' | 'current' | 'side-by-side'>('optimized');

  if (!optimizedGeometry) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-12">
        <div className="bg-white rounded-3xl border border-[#DFDCCE] p-10 text-center space-y-4">
          <Layers className="w-10 h-10 text-[#9A4E16] mx-auto" />
          <h2 className="text-xl font-bold text-[#064C42]">Modified Architectural Model Not Generated Yet</h2>
          <p className="text-sm text-gray-600">
            Generate an optimization plan first to create the separate, versioned optimized floor plan and 3D model.
          </p>
          <button
            type="button"
            onClick={() => setActivePage('optimization')}
            className="px-5 py-2.5 rounded-xl bg-[#064C42] text-white text-xs font-bold cursor-pointer"
          >
            Go to Optimization Stage
          </button>
        </div>
      </div>
    );
  }

  const activeGeom: ArchitecturalGeometry = viewMode === 'current' && currentGeometry ? currentGeometry : optimizedGeometry;
  const activeTemps =
    viewMode === 'current'
      ? thermalResult?.surface_temperatures_3d || null
      : optimizedThermalResult?.surface_temperatures_3d || null;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      <div className="bg-white rounded-3xl border border-[#DFDCCE] p-6 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-widest text-[#9A4E16]">
            Stage 8 · Versioned Architectural Comparison
          </span>
          <h1 className="text-2xl font-extrabold text-[#064C42] mt-1">
            Current vs. Modified Shelter Geometry
          </h1>
          <p className="text-xs text-gray-600 mt-1">
            Original design is preserved separately ({currentGeometry?.fingerprint || 'n/a'}). Modified version ID:{' '}
            <span className="font-mono font-bold text-[#064C42]">{optimizedGeometry.fingerprint}</span>
          </p>
        </div>

        {/* CURRENT DESIGN | OPTIMIZED DESIGN Switcher */}
        <div className="flex items-center bg-[#FAF8F2] p-1 rounded-xl border border-[#D5D3C5]">
          {([
            { id: 'current', label: 'Current Design' },
            { id: 'optimized', label: 'Optimized Design' },
            { id: 'side-by-side', label: '2D Side-by-Side' },
          ] as const).map(tab => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setViewMode(tab.id)}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all cursor-pointer ${
                viewMode === tab.id ? 'bg-[#064C42] text-white shadow-xs' : 'text-gray-600 hover:text-[#064C42]'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {viewMode === 'side-by-side' && currentGeometry ? (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <FloorPlan2D geometry={currentGeometry} materials={materials} title="CURRENT DESIGN (Preserved Original)" />
          <FloorPlan2D geometry={optimizedGeometry} materials={materials} title="OPTIMIZED DESIGN (Modified Version)" />
        </div>
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <FloorPlan2D
            geometry={activeGeom}
            materials={materials}
            title={viewMode === 'current' ? 'CURRENT DESIGN (Original)' : 'OPTIMIZED DESIGN (Modified)'}
          />
          <ArchitecturalViewer3D
            geometry={activeGeom}
            materials={materials}
            surfaceTemps={activeTemps}
            title={viewMode === 'current' ? 'Current 3D Model' : 'Optimized 3D Model'}
          />
        </div>
      )}

      <StageNavBar
        backPage="optimization"
        backLabel="Back to Optimization"
        nextPage="optimized-simulation"
        nextLabel="Continue to Second Elmer FEM Run"
      />
    </div>
  );
};

// ─────────────────────────────────────────────────────────────────────────────
// STAGE 9: OPTIMIZED DESIGN — SECOND ELMER FEM SIMULATION
// ─────────────────────────────────────────────────────────────────────────────
export const OptimizedSimulationPage: React.FC = () => {
  const {
    thermalResult,
    optimizedThermalResult,
    optimizedDesign,
    optimizationPlan,
    elmerHealth,
    simulationStatus,
    runOptimizedSimulation,
    isLoading,
    setActivePage,
  } = useShelter();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [guiResp, setGuiResp] = useState<ElmerGuiLaunchResponse | null>(null);
  const [guiError, setGuiError] = useState<string | null>(null);

  const handleRun = async () => {
    setErrorMsg(null);
    setGuiResp(null);
    try {
      await runOptimizedSimulation();
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : 'Optimized Elmer FEM simulation failed.');
    }
  };

  const handleOpenGui = async () => {
    if (!optimizedThermalResult?.simulation_id) return;
    setGuiError(null);
    try {
      const r = await openInElmerGuiApi(optimizedThermalResult.simulation_id);
      setGuiResp(r);
    } catch (e) {
      setGuiError(e instanceof Error ? e.message : 'Could not launch ElmerGUI.');
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      <div className="bg-white rounded-3xl border border-[#DFDCCE] p-6 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex items-start space-x-3">
          <div className="p-3 rounded-2xl bg-[#064C42]/10 text-[#064C42]">
            <Cpu className="w-7 h-7" />
          </div>
          <div>
            <span className="text-[11px] font-bold uppercase tracking-widest text-[#9A4E16]">
              Stage 9 · Optimized Design Elmer FEM Simulation
            </span>
            <h1 className="text-2xl font-extrabold text-[#064C42]">
              Run Second Genuine ElmerSolver Job
            </h1>
            <p className="text-xs text-gray-600 mt-0.5">
              Uses optimized geometry &amp; materials with the{' '}
              <strong>exact same climate dataset hash</strong> ({optimizationPlan?.climate_dataset_hash || thermalResult?.weather_provenance?.climate_dataset_hash || 'n/a'}).
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={handleRun}
          disabled={isLoading || !optimizedDesign || !thermalResult || (elmerHealth !== null && !elmerHealth.solver_available)}
          className="px-6 py-3 rounded-2xl bg-[#064C42] hover:bg-[#0B6257] disabled:opacity-50 text-white text-sm font-bold inline-flex items-center space-x-2 cursor-pointer"
        >
          {isLoading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4 fill-current" />}
          <span>{isLoading ? 'Solving Optimized Mesh...' : 'Run Optimized Elmer Simulation'}</span>
        </button>
      </div>

      {!thermalResult && (
        <div className="p-4 rounded-2xl bg-amber-50 border border-amber-300 text-xs text-amber-900 flex items-center justify-between">
          <span>The baseline Current Design simulation must complete before running the optimized simulation.</span>
          <button onClick={() => setActivePage('current-simulation')} className="px-3 py-1.5 rounded-lg bg-white border border-amber-300 font-bold text-[#064C42] cursor-pointer">
            Go to Current Simulation
          </button>
        </div>
      )}

      {errorMsg && (
        <div className="p-4 rounded-2xl bg-red-50 border border-red-200 text-xs text-red-900 font-semibold">
          {errorMsg}
        </div>
      )}

      {/* Status card */}
      <div className="bg-[#FAF8F2] rounded-2xl border border-[#DFDCCE] p-5 space-y-3">
        <div className="flex items-center justify-between text-xs font-bold text-[#064C42]">
          <span className="inline-flex items-center space-x-1.5">
            <Activity className="w-4 h-4 text-[#9A4E16]" />
            <span>Second ElmerSolver Execution Status</span>
          </span>
          {optimizedThermalResult && (
            <span className="px-2.5 py-0.5 rounded-full bg-[#E6F2E7] text-[#064C42] uppercase text-[10px]">
              COMPLETED
            </span>
          )}
        </div>
        <div className="text-xs text-gray-700">
          {isLoading && simulationStatus
            ? `${simulationStatus.progress_stage} (${simulationStatus.simulation_id})`
            : optimizedThermalResult
            ? `Solved Job ${optimizedThermalResult.simulation_id} in ${optimizedThermalResult.solver_metadata.execution_time_sec}s — ${optimizedThermalResult.solver_metadata.mesh_nodes.toLocaleString()} nodes / ${optimizedThermalResult.solver_metadata.mesh_elements.toLocaleString()} elements. Mean indoor: ${optimizedThermalResult.mean_indoor_temp_c.toFixed(2)}°C | 02:00 AM: ${optimizedThermalResult.indoor_temp_at_2am_c.toFixed(2)}°C.`
            : 'Ready to generate a separate ElmerGrid mesh, case.sif, ELMERSOLVER_STARTINFO, and execute ElmerSolver.exe on the modified design.'}
        </div>

        {optimizedThermalResult && (
          <div className="pt-2 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleOpenGui}
              className="px-4 py-2 rounded-xl bg-[#9A4E16] hover:bg-[#7F3F11] text-white text-xs font-bold inline-flex items-center space-x-1.5 cursor-pointer"
            >
              <ExternalLink className="w-3.5 h-3.5" />
              <span>Open Optimized Case in ElmerGUI</span>
            </button>
            {(['case.sif', 'ELMERSOLVER_STARTINFO', 'elmer_solver.log', 'geometry.json', 'simulation_metadata.json'] as const).map(f => (
              <a
                key={f}
                href={getCaseFileUrl(optimizedThermalResult.simulation_id, f)}
                target="_blank"
                rel="noreferrer"
                className="px-2.5 py-1.5 rounded-lg bg-white border border-[#D5D3C5] text-[11px] font-bold text-[#064C42] inline-flex items-center space-x-1"
              >
                <Download className="w-3 h-3" />
                <span>{f}</span>
              </a>
            ))}
          </div>
        )}
        {guiResp && (
          <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-[11px] text-emerald-900">
            <strong>ElmerGUI launched (PID {guiResp.pid}):</strong> {guiResp.note}
          </div>
        )}
        {guiError && (
          <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-[11px] text-red-900">{guiError}</div>
        )}
      </div>

      <StageNavBar
        backPage="modified-model"
        backLabel="Back to Modified Model"
        nextPage="comparison"
        nextLabel="Continue to Final Comparison"
        nextDisabled={!optimizedThermalResult}
      />
    </div>
  );
};

// ─────────────────────────────────────────────────────────────────────────────
// STAGE 10: FINAL VERIFIED COMPARISON
// ─────────────────────────────────────────────────────────────────────────────
export const FinalComparisonPage: React.FC = () => {
  const {
    thermalResult,
    optimizedThermalResult,
    comparisonResult,
    currentGeometry,
    optimizedGeometry,
    buildVerifiedComparison,
    setActivePage,
    isLoading,
  } = useShelter();
  const [compUrl, setCompUrl] = useState<string | null>(null);
  const [fluxUrl, setFluxUrl] = useState<string | null>(null);
  const [transferUrl, setTransferUrl] = useState<string | null>(null);
  const [contourCurUrl, setContourCurUrl] = useState<string | null>(null);
  const [contourOptUrl, setContourOptUrl] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (thermalResult && optimizedThermalResult && !comparisonResult) {
      buildVerifiedComparison().catch(e => setErrMsg(e instanceof Error ? e.message : 'Comparison failed.'));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [thermalResult?.simulation_id, optimizedThermalResult?.simulation_id]);

  useEffect(() => {
    if (!comparisonResult || !thermalResult || !optimizedThermalResult) return;
    const urls: string[] = [];
    let active = true;

    fetchComparisonGraphApi(comparisonResult.current_result.hourly_data, comparisonResult.recommended_result.hourly_data)
      .then(u => { if (active) { urls.push(u); setCompUrl(u); } }).catch(() => {});
    fetchHeatFluxGraphApi(thermalResult.hourly_data, optimizedThermalResult.hourly_data)
      .then(u => { if (active) { urls.push(u); setFluxUrl(u); } }).catch(() => {});
    fetchEnvelopeTransferGraphApi(thermalResult.surface_performance, optimizedThermalResult.surface_performance)
      .then(u => { if (active) { urls.push(u); setTransferUrl(u); } }).catch(() => {});

    if (thermalResult.nodal_temperature_samples?.length) {
      fetchThermalContourGraphApi({
        samples: thermalResult.nodal_temperature_samples,
        geometry: currentGeometry || thermalResult.geometry,
        timeLabel: thermalResult.nodal_temperature_range_c?.time_label,
        title: 'Current Design — VTU Thermal Contour',
      }).then(u => { if (active) { urls.push(u); setContourCurUrl(u); } }).catch(() => {});
    }
    if (optimizedThermalResult.nodal_temperature_samples?.length) {
      fetchThermalContourGraphApi({
        samples: optimizedThermalResult.nodal_temperature_samples,
        geometry: optimizedGeometry || optimizedThermalResult.geometry,
        timeLabel: optimizedThermalResult.nodal_temperature_range_c?.time_label,
        title: 'Optimized Design — VTU Thermal Contour',
      }).then(u => { if (active) { urls.push(u); setContourOptUrl(u); } }).catch(() => {});
    }

    return () => {
      active = false;
      urls.forEach(u => URL.revokeObjectURL(u));
    };
  }, [comparisonResult, thermalResult, optimizedThermalResult, currentGeometry, optimizedGeometry]);

  if (!thermalResult || !optimizedThermalResult) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-12">
        <div className="bg-white rounded-3xl border border-[#DFDCCE] p-10 text-center space-y-4">
          <GitCompare className="w-10 h-10 text-[#9A4E16] mx-auto" />
          <h2 className="text-xl font-bold text-[#064C42]">Both Elmer Simulations Required</h2>
          <p className="text-sm text-gray-600">
            Final comparison is strictly locked until BOTH the Current Design and Optimized Design Elmer FEM runs complete successfully.
          </p>
          <div className="flex justify-center gap-3">
            {!thermalResult && (
              <button onClick={() => setActivePage('current-simulation')} className="px-4 py-2 rounded-xl bg-[#064C42] text-white text-xs font-bold cursor-pointer">
                Run Current Simulation
              </button>
            )}
            {thermalResult && !optimizedThermalResult && (
              <button onClick={() => setActivePage('optimized-simulation')} className="px-4 py-2 rounded-xl bg-[#064C42] text-white text-xs font-bold cursor-pointer">
                Run Optimized Simulation
              </button>
            )}
          </div>
        </div>
      </div>
    );
  }

  const status = comparisonResult?.recommendation_status || 'neutral';
  const statusStyle =
    status === 'improved'
      ? 'bg-[#E6F2E7] border-[#A5D6A7] text-[#064C42]'
      : status === 'not_recommended'
      ? 'bg-red-50 border-red-200 text-red-900'
      : 'bg-amber-50 border-amber-200 text-amber-900';

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      <div className={`rounded-3xl border p-6 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-4 ${statusStyle}`}>
        <div>
          <span className="text-[11px] font-bold uppercase tracking-widest opacity-80">
            Stage 10 · Verified Dual-Run Comparison
          </span>
          <h1 className="text-2xl font-extrabold mt-1">
            {status === 'improved'
              ? 'Optimized Design Verified Improved'
              : status === 'not_recommended'
              ? 'Warning: Modified Design Did Not Improve Objective'
              : 'Neutral Outcome — Marginal Performance Change'}
          </h1>
          <p className="text-xs opacity-90 mt-1 font-mono">
            Current: {thermalResult.simulation_id} · Optimized: {optimizedThermalResult.simulation_id} ·{' '}
            {(() => {
              const bHash = thermalResult?.weather_provenance?.climate_dataset_hash;
              const oHash = optimizedThermalResult?.weather_provenance?.climate_dataset_hash;
              const resolvedHash =
                comparisonResult?.climate_dataset_hash ||
                (bHash && (!oHash || bHash === oHash) ? bHash : null);
              return resolvedHash ? (
                <span>Climate Hash: <strong>{resolvedHash}</strong></span>
              ) : (
                <span className="text-amber-800 font-semibold">
                  Climate Hash: Unavailable (missing verified dataset hash)
                </span>
              );
            })()}
          </p>
        </div>
        {comparisonResult?.current_score !== undefined && comparisonResult?.optimized_score !== undefined && (
          <div className="bg-white/85 px-4 py-2.5 rounded-2xl border border-black/10 text-xs text-center">
            <div className="font-bold text-gray-500 uppercase text-[10px]">Comfort Objective</div>
            <div className="text-lg font-extrabold text-[#064C42]">
              {comparisonResult.current_score} → {comparisonResult.optimized_score}
            </div>
          </div>
        )}
      </div>

      {errMsg && <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-900">{errMsg}</div>}
      {isLoading && <div className="p-4 text-xs text-gray-600 flex items-center space-x-2"><Loader2 className="w-4 h-4 animate-spin" /><span>Verifying dual simulation records...</span></div>}

      {comparisonResult && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            {comparisonResult.metrics.map((m, i) => (
              <div key={i} className="bg-white rounded-2xl border border-[#DFDCCE] p-4 shadow-2xs">
                <div className="text-[11px] font-bold text-gray-500">{m.metric}</div>
                <div className="text-xs text-gray-400 line-through mt-1">{m.current_value} {m.unit}</div>
                <div className="text-xl font-extrabold text-[#064C42]">{m.recommended_value} {m.unit}</div>
                <span className={`inline-block mt-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold ${
                  m.is_better ? 'bg-[#E6F2E7] text-[#064C42]' : 'bg-gray-100 text-gray-700'
                }`}>
                  {m.difference > 0 ? '+' : ''}{m.difference} {m.unit}
                </span>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {compUrl && (
              <div className="bg-white rounded-3xl border border-[#DFDCCE] p-5 space-y-2">
                <h3 className="text-sm font-bold text-[#064C42]">Indoor Temperature Profile Comparison</h3>
                <img src={compUrl} alt="Current vs Optimized Temperature" className="w-full h-auto rounded-xl border border-[#ECEAE0]" />
              </div>
            )}
            {fluxUrl && (
              <div className="bg-white rounded-3xl border border-[#DFDCCE] p-5 space-y-2">
                <h3 className="text-sm font-bold text-[#064C42]">Wall &amp; Roof Heat Flux Comparison (W/m²)</h3>
                <img src={fluxUrl} alt="Wall and Roof Heat Flux" className="w-full h-auto rounded-xl border border-[#ECEAE0]" />
              </div>
            )}
            {transferUrl && (
              <div className="bg-white rounded-3xl border border-[#DFDCCE] p-5 space-y-2 lg:col-span-2">
                <h3 className="text-sm font-bold text-[#064C42]">Envelope Heat Transfer Breakdown Comparison (W)</h3>
                <img src={transferUrl} alt="Envelope Transfer Comparison" className="w-full max-w-3xl mx-auto h-auto rounded-xl border border-[#ECEAE0]" />
              </div>
            )}
          </div>

          {(contourCurUrl || contourOptUrl) && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              {contourCurUrl && (
                <div className="bg-white rounded-3xl border border-[#DFDCCE] p-5 space-y-2">
                  <h3 className="text-sm font-bold text-[#9A4E16]">Current Design VTU Thermal Contour</h3>
                  <img src={contourCurUrl} alt="Current VTU Contour" className="w-full h-auto rounded-xl border border-[#ECEAE0]" />
                </div>
              )}
              {contourOptUrl && (
                <div className="bg-white rounded-3xl border border-[#DFDCCE] p-5 space-y-2">
                  <h3 className="text-sm font-bold text-[#064C42]">Optimized Design VTU Thermal Contour</h3>
                  <img src={contourOptUrl} alt="Optimized VTU Contour" className="w-full h-auto rounded-xl border border-[#ECEAE0]" />
                </div>
              )}
            </div>
          )}
        </>
      )}

      <StageNavBar
        backPage="optimized-simulation"
        backLabel="Back to Optimized Simulation"
        nextPage="report"
        nextLabel="Continue to Five-Page PDF Report"
      />
    </div>
  );
};

// ─────────────────────────────────────────────────────────────────────────────
// STAGE 11: FIVE-PAGE ENGINEERING PDF REPORT
// ─────────────────────────────────────────────────────────────────────────────
export const ReportStagePage: React.FC = () => {
  const {
    currentDesign,
    climates,
    materials,
    simulationResult,
    thermalResult,
    optimizedThermalResult,
    currentGeometry,
    optimizedGeometry,
    comparisonResult,
    setActivePage,
  } = useShelter();
  const [isDownloading, setIsDownloading] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [doneMsg, setDoneMsg] = useState<string | null>(null);
  const [isPreviewOpen, setIsPreviewOpen] = useState(false);
  const [isPreviewLoading, setIsPreviewLoading] = useState(false);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const previewUrlRef = React.useRef<string | null>(null);

  const revokePreviewUrl = () => {
    if (previewUrlRef.current) {
      URL.revokeObjectURL(previewUrlRef.current);
      previewUrlRef.current = null;
    }
    setPreviewUrl(null);
  };

  useEffect(() => {
    return () => {
      if (previewUrlRef.current) {
        URL.revokeObjectURL(previewUrlRef.current);
        previewUrlRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    if (!isPreviewOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsPreviewOpen(false);
        revokePreviewUrl();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isPreviewOpen]);

  const buildPdfPayload = () => {
    const activeClimate = climates.find(c => c.id === currentDesign.location_id) || {};
    return {
      design: currentDesign,
      climate_info: activeClimate,
      simulation_result: simulationResult,
      comparison: comparisonResult,
      nodal_samples: thermalResult?.nodal_temperature_samples || [],
      current_geometry: currentGeometry || thermalResult?.geometry,
      optimized_geometry: optimizedGeometry || optimizedThermalResult?.geometry,
      current_thermal_result: thermalResult,
      optimized_thermal_result: optimizedThermalResult,
      materials_db: materials,
    };
  };

  const handleDownloadPdf = async () => {
    if (!simulationResult) return;
    setIsDownloading(true);
    setErrMsg(null);
    setDoneMsg(null);
    try {
      await downloadElmerPdf(buildPdfPayload());
      setDoneMsg('Five-page AASHRAY Engineering PDF Dossier generated and downloaded.');
    } catch (e) {
      setErrMsg(e instanceof Error ? e.message : 'PDF generation failed.');
    } finally {
      setIsDownloading(false);
    }
  };

  const loadPdfPreview = async () => {
    if (!simulationResult) return;
    setIsPreviewLoading(true);
    setPreviewError(null);
    try {
      const blob = await fetchElmerPdfBlob(buildPdfPayload());
      const nextUrl = URL.createObjectURL(blob);
      if (previewUrlRef.current) {
        URL.revokeObjectURL(previewUrlRef.current);
      }
      previewUrlRef.current = nextUrl;
      setPreviewUrl(nextUrl);
    } catch (e) {
      setPreviewError(e instanceof Error ? e.message : 'Unable to generate PDF preview.');
    } finally {
      setIsPreviewLoading(false);
    }
  };

  const handleViewReport = async () => {
    if (!thermalResult || !simulationResult) return;
    setIsPreviewOpen(true);
    if (!previewUrlRef.current) {
      await loadPdfPreview();
    }
  };

  const handleClosePreview = () => {
    setIsPreviewOpen(false);
    setPreviewError(null);
    revokePreviewUrl();
  };

  const pageManifest = [
    { p: 1, title: 'Project Overview & Climate Analysis', desc: 'AASHRAY branding, location, climate classification, typology, dimensions, orientation, 24h climate chart & spatial program.' },
    { p: 2, title: 'Current Architectural Design', desc: 'High-resolution Current 2D Floor Plan, Current 3D Axonometric Model, verified material schedule & door/window schedule.' },
    { p: 3, title: 'Optimization & Modified Design', desc: 'Current vs recommended properties, objective score, Modified 2D Floor Plan, Modified 3D Model & itemized change log.' },
    { p: 4, title: 'Elmer FEM Simulation Results', desc: 'ElmerSolver version, mesh node/element counts, aligned temperature graphs, wall/roof heat flux & VTU thermal contour maps.' },
    { p: 5, title: 'Final Comparison & Recommendations', desc: 'Quantitative deltas, improvement %, envelope transfer chart, final configuration recommendation, limitations & conclusion.' },
  ];

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      <div className="bg-[#064C42] text-white rounded-3xl p-6 sm:p-8 shadow-md flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-widest text-[#FFF2A8]">
            Stage 11 · Five-Page Engineering PDF Dossier
          </span>
          <h1 className="text-2xl font-extrabold mt-1">AASHRAY Architectural Thermal Report</h1>
          <p className="text-xs text-[#D1FAE5] mt-1">
            Exactly 5 A4 pages generated via Python &amp; Matplotlib strictly from verified simulation artifacts.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <button
            type="button"
            disabled={!thermalResult || isDownloading}
            onClick={handleViewReport}
            className="px-5 py-3.5 rounded-2xl border border-white/35 bg-white/10 hover:bg-white/20 text-white font-bold text-xs inline-flex items-center space-x-2 backdrop-blur-xs transition-all disabled:opacity-50 cursor-pointer shrink-0"
          >
            <Eye className="w-4 h-4 text-[#FFF2A8]" />
            <span>View Report</span>
          </button>
          <button
            type="button"
            disabled={!thermalResult || isDownloading}
            onClick={handleDownloadPdf}
            className="px-6 py-3.5 rounded-2xl bg-[#FFF2A8] hover:bg-white text-[#064C42] font-extrabold text-xs inline-flex items-center space-x-2 shadow-sm disabled:opacity-50 cursor-pointer shrink-0"
          >
            {isDownloading ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileText className="w-4 h-4" />}
            <span>{isDownloading ? 'Rendering 5-Page PDF...' : 'Download 5-Page Engineering PDF'}</span>
          </button>
        </div>
      </div>

      {!thermalResult && (
        <div className="p-4 rounded-2xl bg-amber-50 border border-amber-300 text-xs text-amber-900 flex items-center justify-between">
          <span>Run at least the Current Design Elmer FEM simulation before generating the dossier.</span>
          <button onClick={() => setActivePage('current-simulation')} className="px-3 py-1.5 rounded-lg bg-white border border-amber-300 font-bold text-[#064C42] cursor-pointer">
            Run Simulation
          </button>
        </div>
      )}
      {doneMsg && (
        <div className="p-4 rounded-2xl bg-[#E6F2E7] border border-[#A5D6A7] text-xs text-[#064C42] font-bold flex items-center space-x-2">
          <CheckCircle2 className="w-4 h-4" />
          <span>{doneMsg}</span>
        </div>
      )}
      {errMsg && (
        <div className="p-4 rounded-2xl bg-red-50 border border-red-200 text-xs text-red-900 font-semibold">{errMsg}</div>
      )}

      <div className="grid grid-cols-1 gap-3">
        {pageManifest.map(pg => (
          <div key={pg.p} className="bg-white rounded-2xl border border-[#DFDCCE] p-4 flex items-start space-x-4 shadow-2xs">
            <div className="w-10 h-10 rounded-xl bg-[#064C42] text-[#FFF2A8] font-extrabold text-sm flex items-center justify-center shrink-0">
              P{pg.p}
            </div>
            <div className="min-w-0">
              <h3 className="text-sm font-bold text-[#064C42]">{pg.title}</h3>
              <p className="text-xs text-gray-600 mt-0.5">{pg.desc}</p>
            </div>
            <div className="ml-auto shrink-0">
              {pg.p <= 2 || (pg.p === 4 && thermalResult) || (thermalResult && comparisonResult) ? (
                <span className="px-2.5 py-0.5 rounded-full bg-[#E6F2E7] text-[#064C42] text-[10px] font-bold inline-flex items-center space-x-1">
                  <ShieldCheck className="w-3 h-3" />
                  <span>Ready</span>
                </span>
              ) : (
                <span className="px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-800 text-[10px] font-bold">
                  Pending Opt.
                </span>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Unused icon suppress guard */}
      <span className="hidden"><Compass /><Flame /></span>

      <StageNavBar backPage="comparison" backLabel="Back to Final Comparison" />

      {isPreviewOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-3 sm:p-6"
          onClick={handleClosePreview}
          role="dialog"
          aria-modal="true"
          aria-label="AASHRAY Engineering PDF Dossier (5 Pages)"
        >
          <div
            className="bg-[#FAF8F2] w-full max-w-6xl h-[88vh] rounded-3xl border border-[#DFDCCE] shadow-2xl overflow-hidden flex flex-col"
            onClick={e => e.stopPropagation()}
          >
            <div className="bg-[#064C42] text-white px-4 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-3 border-b border-[#0B6257]">
              <div className="flex items-center space-x-2.5 min-w-0">
                <FileText className="w-5 h-5 text-[#FFF2A8] shrink-0" />
                <h2 className="text-sm sm:text-base font-extrabold truncate">
                  AASHRAY Engineering PDF Dossier (5 Pages)
                </h2>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {previewUrl && (
                  <button
                    type="button"
                    onClick={() => window.open(previewUrl, '_blank', 'noopener,noreferrer')}
                    className="px-3.5 py-2 rounded-xl border border-white/30 bg-white/10 hover:bg-white/20 text-white text-xs font-bold inline-flex items-center space-x-1.5 cursor-pointer"
                  >
                    <ExternalLink className="w-3.5 h-3.5" />
                    <span>Open in New Tab</span>
                  </button>
                )}
                <button
                  type="button"
                  disabled={!thermalResult || isDownloading}
                  onClick={handleDownloadPdf}
                  className="px-3.5 py-2 rounded-xl bg-[#FFF2A8] hover:bg-white text-[#064C42] text-xs font-extrabold inline-flex items-center space-x-1.5 disabled:opacity-50 cursor-pointer"
                >
                  {isDownloading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}
                  <span>Download PDF</span>
                </button>
                <button
                  type="button"
                  onClick={handleClosePreview}
                  aria-label="Close PDF preview"
                  className="p-2 rounded-xl bg-white/10 hover:bg-white/20 text-white cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="flex-1 bg-[#EAE6D9] relative flex items-center justify-center overflow-hidden">
              {isPreviewLoading ? (
                <div className="flex flex-col items-center space-y-3 text-[#064C42] p-6">
                  <Loader2 className="w-8 h-8 animate-spin" />
                  <p className="text-sm font-bold">Rendering 5-Page Engineering PDF Dossier...</p>
                </div>
              ) : previewError ? (
                <div className="max-w-md bg-white rounded-2xl border border-red-200 p-6 text-center space-y-3 shadow-sm m-4">
                  <p className="text-sm font-bold text-red-900">Unable to Load PDF Preview</p>
                  <p className="text-xs text-red-700">{previewError}</p>
                  <button
                    type="button"
                    onClick={loadPdfPreview}
                    className="px-4 py-2 rounded-xl bg-[#064C42] hover:bg-[#0B6257] text-white text-xs font-bold inline-flex items-center space-x-1.5 cursor-pointer"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    <span>Retry</span>
                  </button>
                </div>
              ) : previewUrl ? (
                <iframe
                  src={previewUrl}
                  title="AASHRAY Engineering PDF Dossier (5 Pages)"
                  className="w-full h-full border-0 bg-white"
                />
              ) : null}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
