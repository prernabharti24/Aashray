import React, { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  ArrowRight,
  Cpu,
  Download,
  FileText,
  Flame,
  GitCompare,
  Layers,
  Play,
  ShieldCheck,
  Sparkles,
  Sun,
  Thermometer,
} from 'lucide-react';
import { useShelter } from '../../context/ShelterContext';
import {
  fetchComparisonGraphApi,
  fetchEnvelopeTransferGraphApi,
  fetchHeatFluxGraphApi,
  fetchNodalGraphApi,
  fetchTemperatureGraphApi,
  fetchThermalContourGraphApi,
  getThermalSimulationDownloadUrl,
} from '../../services/api';
import { StageNavBar } from '../workflow/StageNavBar';

export const ResultsPage: React.FC = () => {
  const {
    thermalResult,
    simulationResult,
    comparisonResult,
    setActivePage,
    runComparison,
    setIsComparisonOpen,
    setIsReportOpen,
    isLoading,
  } = useShelter();

  const [graphUrl, setGraphUrl] = useState<string | null>(null);
  const [graphError, setGraphError] = useState<string | null>(null);
  const [compareGraphUrl, setCompareGraphUrl] = useState<string | null>(null);
  const [compareGraphError, setCompareGraphError] = useState<string | null>(null);
  const [nodalGraphUrl, setNodalGraphUrl] = useState<string | null>(null);
  const [nodalGraphError, setNodalGraphError] = useState<string | null>(null);
  const [fluxGraphUrl, setFluxGraphUrl] = useState<string | null>(null);
  const [contourUrl, setContourUrl] = useState<string | null>(null);
  const [contourPlane, setContourPlane] = useState<'plan' | 'section'>('plan');
  const [transferUrl, setTransferUrl] = useState<string | null>(null);
  const [compareError, setCompareError] = useState<string | null>(null);

  const hourlySource = useMemo(
    () =>
      thermalResult?.hourly_data && thermalResult.hourly_data.length > 0
        ? thermalResult.hourly_data
        : simulationResult?.hourly_data || [],
    [thermalResult?.hourly_data, simulationResult?.hourly_data]
  );

  const hourlyValidationError = useMemo(() => {
    if (!hourlySource || hourlySource.length === 0) {
      return 'Simulation hourly temperature series is unavailable.';
    }
    const hasInvalidValues = hourlySource.some(p => {
      const tIn = (p as any).indoor_temp_c ?? (p as any).indoor_temp;
      const tOut = (p as any).outdoor_temp_c ?? (p as any).outdoor_temp;
      return typeof tIn !== 'number' || !Number.isFinite(tIn) || typeof tOut !== 'number' || !Number.isFinite(tOut);
    });
    return hasInvalidValues
      ? 'Simulation hourly temperature series contains missing or invalid values.'
      : null;
  }, [hourlySource]);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;

    if (hourlyValidationError) {
      return;
    }

    fetchTemperatureGraphApi(hourlySource)
      .then(url => {
        if (!active) {
          URL.revokeObjectURL(url);
          return;
        }
        objectUrl = url;
        setGraphError(null);
        setGraphUrl(url);
      })
      .catch(err => {
        if (active) {
          setGraphUrl(null);
          setGraphError(err instanceof Error ? err.message : 'Unable to render temperature chart.');
        }
      });

    return () => {
      active = false;
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [hourlySource, hourlyValidationError]);

  useEffect(() => {
    const samples = thermalResult?.nodal_temperature_samples;
    if (!samples || samples.length === 0) {
      setNodalGraphUrl(null);
      setNodalGraphError(thermalResult ? 'Elmer nodal temperature samples were not returned, so the distribution chart is hidden.' : null);
      return;
    }
    let active = true;
    let objectUrl: string | null = null;
    fetchNodalGraphApi(samples)
      .then(url => {
        if (!active) {
          URL.revokeObjectURL(url);
          return;
        }
        objectUrl = url;
        setNodalGraphError(null);
        setNodalGraphUrl(url);
      })
      .catch(err => {
        if (active) {
          setNodalGraphUrl(null);
          setNodalGraphError(err instanceof Error ? err.message : 'Nodal chart failed.');
        }
      });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [thermalResult]);

  useEffect(() => {
    const initial = comparisonResult?.current_result?.hourly_data;
    const optimized = comparisonResult?.recommended_result?.hourly_data;
    if (!initial?.length || !optimized?.length) {
      setCompareGraphUrl(null);
      return;
    }
    let active = true;
    let objectUrl: string | null = null;
    fetchComparisonGraphApi(initial, optimized)
      .then(url => {
        if (!active) {
          URL.revokeObjectURL(url);
          return;
        }
        objectUrl = url;
        setCompareGraphError(null);
        setCompareGraphUrl(url);
      })
      .catch(err => {
        if (active) {
          setCompareGraphUrl(null);
          setCompareGraphError(err instanceof Error ? err.message : 'Comparison chart failed.');
        }
      });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [comparisonResult]);

  useEffect(() => {
    if (!thermalResult?.hourly_data?.length) {
      setFluxGraphUrl(null);
      setTransferUrl(null);
      return;
    }
    let active = true;
    const urls: string[] = [];
    fetchHeatFluxGraphApi(thermalResult.hourly_data)
      .then(u => {
        if (!active) { URL.revokeObjectURL(u); return; }
        urls.push(u);
        setFluxGraphUrl(u);
      })
      .catch(() => { if (active) setFluxGraphUrl(null); });

    if (thermalResult.surface_performance?.length) {
      fetchEnvelopeTransferGraphApi(thermalResult.surface_performance)
        .then(u => {
          if (!active) { URL.revokeObjectURL(u); return; }
          urls.push(u);
          setTransferUrl(u);
        })
        .catch(() => { if (active) setTransferUrl(null); });
    }
    return () => {
      active = false;
      urls.forEach(u => URL.revokeObjectURL(u));
    };
  }, [thermalResult]);

  useEffect(() => {
    const samples = thermalResult?.nodal_temperature_samples;
    if (!samples?.length) {
      setContourUrl(null);
      return;
    }
    let active = true;
    let objUrl: string | null = null;
    fetchThermalContourGraphApi({
      samples,
      geometry: thermalResult?.geometry,
      timeLabel: thermalResult?.nodal_temperature_range_c?.time_label,
      plane: contourPlane,
    })
      .then(u => {
        if (!active) { URL.revokeObjectURL(u); return; }
        objUrl = u;
        setContourUrl(u);
      })
      .catch(() => { if (active) setContourUrl(null); });
    return () => {
      active = false;
      if (objUrl) URL.revokeObjectURL(objUrl);
    };
  }, [thermalResult, contourPlane]);

  if (!thermalResult && !simulationResult) {
    return (
      <div className="bg-white rounded-3xl border border-[#E2DFD2] p-12 text-center shadow-xs space-y-4">
        <div className="w-14 h-14 bg-forest/10 text-forest rounded-2xl flex items-center justify-center mx-auto">
          <Cpu className="w-7 h-7" />
        </div>
        <h2 className="text-xl font-bold text-forest">No Elmer FEM Simulation Results Yet</h2>
        <p className="text-sm text-gray-600 max-w-md mx-auto">
          Configure your shelter materials, climate boundary conditions, and solver parameters to execute a finite-element thermal analysis in ElmerSolver.
        </p>
        <button
          onClick={() => setActivePage('simulation')}
          className="px-6 py-3 rounded-2xl bg-forest hover:bg-teal-dark text-white font-bold text-sm inline-flex items-center space-x-2 cursor-pointer"
        >
          <Play className="w-4 h-4 fill-current" />
          <span>Go to Elmer Simulation Runner</span>
        </button>
      </div>
    );
  }

  const handleCompare = async () => {
    setCompareError(null);
    try {
      await runComparison();
      setIsComparisonOpen(true);
    } catch (err) {
      setCompareError(err instanceof Error ? err.message : 'Unable to generate envelope comparison.');
    }
  };

  const simId = thermalResult?.simulation_id;
  const indoorChartSeries = hourlySource
    .map(p => (p as any).indoor_temp_c ?? (p as any).indoor_temp)
    .filter((v): v is number => typeof v === 'number' && Number.isFinite(v));
  const meanIndoor: number | null =
    indoorChartSeries.length > 0 && indoorChartSeries.length === hourlySource.length
      ? indoorChartSeries.reduce((acc, v) => acc + v, 0) / indoorChartSeries.length
      : typeof thermalResult?.mean_indoor_temp_c === 'number' && Number.isFinite(thermalResult.mean_indoor_temp_c)
      ? thermalResult.mean_indoor_temp_c
      : typeof simulationResult?.mean_indoor_temp === 'number' && Number.isFinite(simulationResult.mean_indoor_temp)
      ? simulationResult.mean_indoor_temp
      : null;

  const isSteadyState = thermalResult?.simulation_type === 'steady_state';
  const snapshot2am =
    hourlySource.find(p => p.is_2am || p.hour === 2) ??
    (isSteadyState && hourlySource.length === 1 ? hourlySource[0] : undefined);
  const snapshotLabel = isSteadyState && snapshot2am ? `Snapshot @ ${snapshot2am.time_label}` : 'Critical 02:00 AM Indoor';
  const snapshotTimeText = snapshot2am ? snapshot2am.time_label : '02:00';

  const temp2am: number | null =
    snapshot2am && typeof ((snapshot2am as any).indoor_temp_c ?? (snapshot2am as any).indoor_temp) === 'number'
      ? Number((snapshot2am as any).indoor_temp_c ?? (snapshot2am as any).indoor_temp)
      : !isSteadyState && typeof thermalResult?.indoor_temp_at_2am_c === 'number' && Number.isFinite(thermalResult.indoor_temp_at_2am_c)
      ? thermalResult.indoor_temp_at_2am_c
      : !isSteadyState && typeof simulationResult?.temp_at_2am === 'number' && Number.isFinite(simulationResult.temp_at_2am)
      ? simulationResult.temp_at_2am
      : null;
  const out2am: number | null =
    snapshot2am && typeof ((snapshot2am as any).outdoor_temp_c ?? (snapshot2am as any).outdoor_temp) === 'number'
      ? Number((snapshot2am as any).outdoor_temp_c ?? (snapshot2am as any).outdoor_temp)
      : !isSteadyState && typeof thermalResult?.outdoor_temp_at_2am_c === 'number' && Number.isFinite(thermalResult.outdoor_temp_at_2am_c)
      ? thermalResult.outdoor_temp_at_2am_c
      : !isSteadyState && typeof simulationResult?.outdoor_temp_at_2am === 'number' && Number.isFinite(simulationResult.outdoor_temp_at_2am)
      ? simulationResult.outdoor_temp_at_2am
      : null;

  const peakLossKw: number | null =
    typeof thermalResult?.peak_heat_loss_kw === 'number' && Number.isFinite(thermalResult.peak_heat_loss_kw)
      ? thermalResult.peak_heat_loss_kw
      : typeof simulationResult?.peak_heat_loss_kw === 'number' && Number.isFinite(simulationResult.peak_heat_loss_kw)
      ? simulationResult.peak_heat_loss_kw
      : null;
  const totalLossKwh: number | null =
    typeof thermalResult?.total_heat_loss_kwh === 'number' && Number.isFinite(thermalResult.total_heat_loss_kwh)
      ? thermalResult.total_heat_loss_kwh
      : typeof simulationResult?.total_heat_loss_kwh === 'number' && Number.isFinite(simulationResult.total_heat_loss_kwh)
      ? simulationResult.total_heat_loss_kwh
      : null;
  const totalSolarKwh: number | null =
    typeof thermalResult?.total_solar_gain_kwh === 'number' && Number.isFinite(thermalResult.total_solar_gain_kwh)
      ? thermalResult.total_solar_gain_kwh
      : typeof simulationResult?.total_solar_gain_kwh === 'number' && Number.isFinite(simulationResult.total_solar_gain_kwh)
      ? simulationResult.total_solar_gain_kwh
      : null;

  const verdict = thermalResult?.comfort_verdict ?? simulationResult?.comfort_verdict ?? '';
  const suggestions = thermalResult?.design_suggestions ?? simulationResult?.design_suggestions ?? [];

  const nodalRange = thermalResult?.nodal_temperature_range_c;
  const nodalMin: number | null =
    nodalRange && typeof nodalRange.min_c === 'number' && Number.isFinite(nodalRange.min_c)
      ? nodalRange.min_c
      : null;
  const nodalMax: number | null =
    nodalRange && typeof nodalRange.max_c === 'number' && Number.isFinite(nodalRange.max_c)
      ? nodalRange.max_c
      : null;
  const nodalTimeLabel: string | null =
    (typeof nodalRange?.time_label === 'string' && nodalRange.time_label.trim()) ||
    (typeof thermalResult?.timestep_metadata?.nodal_snapshot_time_label === 'string' &&
      thermalResult.timestep_metadata.nodal_snapshot_time_label.trim()) ||
    null;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {compareError && (
        <div className="rounded-2xl border border-red-300 bg-red-50 px-4 py-3 text-xs text-red-900 font-semibold">
          {compareError}
        </div>
      )}
      {/* Header & Action Controls */}
      <div className="bg-white rounded-3xl border border-[#E2DFD2] p-6 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-900 text-[11px] font-bold flex items-center space-x-1">
              <Cpu className="w-3.5 h-3.5" />
              <span>{thermalResult?.engine_used || 'Elmer FEM HeatSolve'}</span>
            </span>
            {thermalResult?.simulation_type && (
              <span className="px-2.5 py-1 rounded-full bg-[#F1EFE6] text-forest text-[11px] font-bold uppercase">
                {thermalResult.simulation_type === 'steady_state' ? 'Steady-State FEM' : 'Transient 24h FEM'}
              </span>
            )}
            <span className="px-2.5 py-1 rounded-full bg-amber-50 border border-amber-200 text-earth text-[11px] font-bold">
              {verdict}
            </span>
          </div>
          <h1 className="text-2xl font-bold text-forest mt-2">
            Thermal Analysis: {thermalResult?.shelter_name || simulationResult?.design_name}
          </h1>
          {thermalResult?.solver_metadata && (
            <p className="text-xs text-gray-600 mt-1 font-mono">
              Mesh: {thermalResult.solver_metadata.mesh_nodes.toLocaleString()} nodes,{' '}
              {thermalResult.solver_metadata.mesh_elements.toLocaleString()} elements • Solved in{' '}
              {thermalResult.solver_metadata.execution_time_sec}s
              {thermalResult.solver_metadata.solver_version
                ? ` • ${thermalResult.solver_metadata.solver_version}`
                : ''}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => setActivePage('simulation')}
            className="px-4 py-2 rounded-xl border border-[#D5D3C5] bg-[#FAF8F2] hover:bg-white text-xs font-bold text-forest flex items-center space-x-1.5 cursor-pointer"
          >
            <Play className="w-3.5 h-3.5" />
            <span>Configure / Re-run</span>
          </button>
          <button
            onClick={() => setActivePage('design')}
            className="px-4 py-2 rounded-xl border border-[#D5D3C5] bg-[#FAF8F2] hover:bg-white text-xs font-bold text-forest flex items-center space-x-1.5 cursor-pointer"
          >
            <Layers className="w-3.5 h-3.5" />
            <span>View 3D Thermal Contours</span>
          </button>
          <button
            onClick={handleCompare}
            disabled={isLoading}
            className="px-4 py-2 rounded-xl bg-earth/10 border border-earth/30 hover:bg-earth/20 text-xs font-bold text-earth flex items-center space-x-1.5 cursor-pointer"
          >
            <GitCompare className="w-3.5 h-3.5" />
            <span>Compare Envelope</span>
          </button>
          <button
            onClick={() => setIsReportOpen(true)}
            className="px-4 py-2 rounded-xl bg-forest hover:bg-teal-dark text-white text-xs font-bold flex items-center space-x-1.5 cursor-pointer shadow-xs"
          >
            <FileText className="w-3.5 h-3.5" />
            <span>Engineering Report</span>
          </button>
        </div>
      </div>

      {/* KPI Metrics Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl border border-[#E2DFD2] p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-bold text-gray-500">
            <span>Mean Indoor Temperature</span>
            <Thermometer className="w-4 h-4 text-forest" />
          </div>
          <div className="text-2xl font-bold text-forest mt-2">
            {meanIndoor !== null ? `${meanIndoor.toFixed(2)}°C` : 'N/A'}
          </div>
          <div className="text-xs text-gray-500 mt-1">
            {nodalMin !== null && nodalMax !== null
              ? `Mesh nodal range${nodalTimeLabel ? ` (@ ${nodalTimeLabel})` : ''}: ${nodalMin.toFixed(1)}°C to ${nodalMax.toFixed(1)}°C`
              : 'Mesh nodal range: Unavailable'}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-[#E2DFD2] p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-bold text-gray-500">
            <span>{snapshotLabel}</span>
            <Activity className="w-4 h-4 text-sky-700" />
          </div>
          <div className="text-2xl font-bold text-sky-900 mt-2">
            {temp2am !== null ? `${temp2am.toFixed(2)}°C` : 'N/A'}
          </div>
          <div className="text-xs text-gray-500 mt-1">
            {temp2am !== null && out2am !== null
              ? `Outdoor @ ${snapshotTimeText}: ${out2am.toFixed(1)}°C (ΔT ${(temp2am - out2am).toFixed(1)} K)`
              : `Outdoor @ ${snapshotTimeText}: Unavailable`}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-[#E2DFD2] p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-bold text-gray-500">
            <span>Envelope Heat Loss</span>
            <Flame className="w-4 h-4 text-earth" />
          </div>
          <div className="text-2xl font-bold text-earth mt-2">
            {peakLossKw !== null ? `${peakLossKw.toFixed(2)} kW` : 'N/A'}
          </div>
          <div className="text-xs text-gray-500 mt-1">
            {totalLossKwh !== null
              ? totalLossKwh > 0
                ? `24h total loss: ${totalLossKwh.toFixed(2)} kWh`
                : 'Net heat gain across envelope'
              : 'Heat loss data unavailable'}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-[#E2DFD2] p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-bold text-gray-500">
            <span>Passive Solar &amp; Storage</span>
            <Sun className="w-4 h-4 text-amber-600" />
          </div>
          <div className="text-2xl font-bold text-forest mt-2">
            {totalSolarKwh !== null ? `${totalSolarKwh.toFixed(2)} kWh` : 'N/A'}
          </div>
          <div className="text-xs text-gray-500 mt-1">
            {thermalResult
              ? `Damping: ${thermalResult.thermal_damping_ratio.toFixed(2)} • Lag: ${thermalResult.thermal_lag_hours.toFixed(1)}h`
              : 'Glazing passive gain'}
          </div>
        </div>
      </div>

      {/* Elmer Artifacts & Weather Provenance */}
      {simId && (
        <div className="bg-[#FAF8F2] rounded-2xl border border-[#E2DFD2] p-4 flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="text-xs text-gray-700">
            <span className="font-bold text-forest">ElmerSolver Case Artifacts:</span>{' '}
            Download raw FEM mesh results, VTU field data, solver input file, and log for job{' '}
            <span className="font-mono font-semibold">{simId}</span>.
            {thermalResult?.weather_provenance?.source_type && (
              <span className="ml-2 text-gray-500">
                (Weather: {String(thermalResult.weather_provenance.source_type)})
              </span>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            {(['vtu', 'scalars', 'sif', 'log', 'json'] as const).map(art => (
              <a
                key={art}
                href={getThermalSimulationDownloadUrl(simId, art)}
                target="_blank"
                rel="noreferrer"
                title={art === 'sif' ? 'Download shelter.sif' : art === 'scalars' ? 'Download scalars.dat' : undefined}
                className="px-2.5 py-1 rounded-lg bg-white border border-[#D5D3C5] hover:border-forest text-[11px] font-bold text-forest inline-flex items-center space-x-1"
              >
                <Download className="w-3 h-3" />
                <span className="uppercase">{art}</span>
              </a>
            ))}
          </div>
        </div>
      )}

      {/* Hourly Profile Graph */}
      <div className="bg-white rounded-3xl border border-[#E2DFD2] p-6 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-bold text-forest">
              {thermalResult?.simulation_type === 'steady_state'
                ? 'Hourly Boundary Profile & Equilibrium Evaluation'
                : '24-Hour Transient Indoor vs. Outdoor Thermal Profile'}
            </h2>
            <p className="text-xs text-gray-500">
              Computed from ElmerSolver boundary probes across indoor air volume, walls, and roof.
            </p>
          </div>
          {thermalResult && (
            <div className="text-xs text-gray-600 font-semibold">
              Area-Avg Flux — Wall: {thermalResult.mean_wall_heat_flux_w_m2.toFixed(1)} W/m² • Roof:{' '}
              {thermalResult.mean_roof_heat_flux_w_m2.toFixed(1)} W/m²
            </div>
          )}
        </div>

        {!hourlyValidationError && graphUrl ? (
          <img
            src={graphUrl}
            alt="Elmer FEM 24-Hour Indoor and Outdoor Temperature Chart"
            className="w-full h-auto rounded-2xl border border-[#E8E6DB]"
          />
        ) : hourlyValidationError || graphError ? (
          <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
            Chart unavailable: {hourlyValidationError || graphError}
          </div>
        ) : (
          <div className="p-8 text-center text-xs text-gray-500 bg-[#FAF8F2] rounded-2xl">
            Rendering Matplotlib thermal profile from Elmer output...
          </div>
        )}
        <p className="text-[11px] text-gray-500">
          Indoor series: Elmer indoor-air probe. Outdoor series: climate boundary at the solver timestamps. Source simulation{' '}
          {thermalResult?.simulation_id || 'not recorded'}.
        </p>
      </div>

      <div className="bg-white rounded-3xl border border-[#E2DFD2] p-6 shadow-xs space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-bold text-forest">VTU Thermal Contour &amp; Nodal Distribution</h2>
            <p className="text-xs text-gray-500">
              Interpolated contour from actual Elmer VTU nodal temperatures (°C). Distinct from the indoor-air monitoring probe.
            </p>
          </div>
          <div className="flex items-center bg-[#FAF8F2] p-1 rounded-lg border border-[#D5D3C5] text-[11px] font-bold">
            <button
              type="button"
              onClick={() => setContourPlane('plan')}
              className={`px-2.5 py-1 rounded-md cursor-pointer ${contourPlane === 'plan' ? 'bg-[#064C42] text-white' : 'text-gray-600'}`}
            >
              Plan (X–Z)
            </button>
            <button
              type="button"
              onClick={() => setContourPlane('section')}
              className={`px-2.5 py-1 rounded-md cursor-pointer ${contourPlane === 'section' ? 'bg-[#064C42] text-white' : 'text-gray-600'}`}
            >
              Section (X–Y)
            </button>
          </div>
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {contourUrl ? (
            <img src={contourUrl} alt="Elmer VTU thermal contour map" className="w-full h-auto rounded-2xl border border-[#E8E6DB]" />
          ) : (
            <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
              VTU contour map unavailable until Elmer returns nodal temperatures.
            </div>
          )}
          {nodalGraphUrl ? (
            <img src={nodalGraphUrl} alt="Elmer nodal temperature samples" className="w-full h-auto rounded-2xl border border-[#E8E6DB]" />
          ) : (
            <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
              {nodalGraphError || 'Nodal distribution is unavailable until Elmer returns node temperatures.'}
            </div>
          )}
        </div>
      </div>

      {/* Wall & Roof Heat Flux + Envelope Transfer Graphs */}
      {(fluxGraphUrl || transferUrl) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {fluxGraphUrl && (
            <div className="bg-white rounded-3xl border border-[#E2DFD2] p-5 shadow-xs space-y-2">
              <h2 className="text-base font-bold text-forest">Wall &amp; Roof Heat Flux (W/m²)</h2>
              <p className="text-xs text-gray-500">
                Hourly area-averaged normal heat flux from Elmer FluxSolver (+ loss / − gain).
              </p>
              <img src={fluxGraphUrl} alt="Wall and roof heat flux chart" className="w-full h-auto rounded-2xl border border-[#E8E6DB]" />
            </div>
          )}
          {transferUrl && (
            <div className="bg-white rounded-3xl border border-[#E2DFD2] p-5 shadow-xs space-y-2">
              <h2 className="text-base font-bold text-forest">Envelope Heat Transfer Breakdown (W)</h2>
              <p className="text-xs text-gray-500">
                Surface-integrated heat transfer across walls, roof, glazing/infiltration, and ground slab.
              </p>
              <img src={transferUrl} alt="Envelope surface heat transfer bar chart" className="w-full h-auto rounded-2xl border border-[#E8E6DB]" />
            </div>
          )}
        </div>
      )}

      <div className="bg-white rounded-3xl border border-[#E2DFD2] p-6 shadow-xs space-y-3">
        <h2 className="text-base font-bold text-forest">Initial vs Optimized Temperature</h2>
        {comparisonResult ? (
          <>
            <p className="text-xs text-gray-500">
              Method: {comparisonResult.optimization_method || 'weighted_rule'}. Climate dataset{' '}
              {comparisonResult.climate_dataset_id || 'unknown'} hash {comparisonResult.climate_dataset_hash || 'n/a'}.
              Initial run {comparisonResult.initial_simulation_id}. Optimized run {comparisonResult.optimized_simulation_id}.
            </p>
            <ul className="text-xs text-gray-700 list-disc pl-5 space-y-1">
              {(comparisonResult.geometry_changes || []).map(change => (
                <li key={change}>{change}</li>
              ))}
            </ul>
            {compareGraphUrl ? (
              <img src={compareGraphUrl} alt="Initial versus optimized indoor temperature from Elmer" className="w-full h-auto rounded-2xl border border-[#E8E6DB]" />
            ) : (
              <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
                {compareGraphError || 'Comparison chart is rendering from the two Elmer hourly series.'}
              </div>
            )}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="rounded-2xl bg-[#FAF8F2] p-3">
                <div className="font-bold text-earth">Initial indoor probe</div>
                <div>Mean {comparisonResult.current_result.mean_indoor_temp}°C</div>
                <div>Min {comparisonResult.current_result.min_indoor_temp}°C · Max {comparisonResult.current_result.max_indoor_temp}°C</div>
              </div>
              <div className="rounded-2xl bg-[#E6F2E7] p-3">
                <div className="font-bold text-forest">Optimized indoor probe</div>
                <div>Mean {comparisonResult.recommended_result.mean_indoor_temp}°C</div>
                <div>Min {comparisonResult.recommended_result.min_indoor_temp}°C · Max {comparisonResult.recommended_result.max_indoor_temp}°C</div>
              </div>
            </div>
          </>
        ) : (
          <div className="p-4 rounded-xl bg-[#FAF8F2] text-xs text-gray-600">
            The optimized shelter has not been simulated. Use Compare Envelope to run Elmer on a modified geometry. No comparison curve is shown until that run finishes.
          </div>
        )}
      </div>

      {/* Surface-Wise Thermal Performance Table */}
      {thermalResult && (
        <div className="bg-white rounded-3xl border border-[#E2DFD2] p-6 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-forest">Surface-Wise Heat Transfer Breakdown</h2>
              <p className="text-xs text-gray-500">
                Area-averaged normal flux and surface-integrated transfer Q = ∫(q·n) dA from Elmer FluxSolver (+ loss, − gain); 1D steady-state U-value shown for reference.
              </p>
            </div>
            <button
              onClick={() => setActivePage('design')}
              className="text-xs font-bold text-forest hover:text-earth inline-flex items-center space-x-1 cursor-pointer"
            >
              <span>Inspect on 3D Model</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {thermalResult.surface_performance.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-[#E2DFD2] text-gray-500 uppercase text-[10px]">
                    <th className="py-2.5 pr-4">Surface</th>
                    <th className="py-2.5 px-3">Area (m²)</th>
                    <th className="py-2.5 px-3">Thickness (m)</th>
                    <th className="py-2.5 px-3">U-Value (W/m²K)</th>
                    <th className="py-2.5 px-3">Ext Temp (°C)</th>
                    <th className="py-2.5 px-3">Int Temp (°C)</th>
                    <th className="py-2.5 px-3">Flux (W/m²)</th>
                    <th className="py-2.5 px-3">Transfer (W)</th>
                    <th className="py-2.5 pl-3">Transfer Share</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F0EFE6]">
                  {thermalResult.surface_performance.map(surf => (
                    <tr key={surf.surface_id} className="hover:bg-[#FAF8F2]">
                      <td className="py-2.5 pr-4 font-bold text-forest">{surf.name}</td>
                      <td className="py-2.5 px-3">{surf.area_m2.toFixed(1)}</td>
                      <td className="py-2.5 px-3">{surf.thickness_m.toFixed(3)}</td>
                      <td className="py-2.5 px-3">{surf.u_value_w_m2k.toFixed(2)}</td>
                      <td className="py-2.5 px-3 font-mono">{surf.mean_exterior_temp_c.toFixed(2)}°C</td>
                      <td className="py-2.5 px-3 font-mono">{surf.mean_interior_temp_c.toFixed(2)}°C</td>
                      <td className="py-2.5 px-3 font-mono">{surf.heat_flux_w_m2.toFixed(2)}</td>
                      <td className="py-2.5 px-3 font-mono">{surf.heat_transfer_w.toFixed(1)}</td>
                      <td className="py-2.5 pl-3 font-bold text-earth">{surf.heat_loss_percent.toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
              Surface-wise heat transfer breakdown is unavailable for this simulation.
            </div>
          )}
        </div>
      )}

      {/* Material-Wise Thermal Performance Table */}
      {thermalResult && thermalResult.material_performance.length > 0 && (
        <div className="bg-white rounded-3xl border border-[#E2DFD2] p-6 shadow-xs space-y-4">
          <div className="flex items-center space-x-2">
            <ShieldCheck className="w-4 h-4 text-forest" />
            <h2 className="text-base font-bold text-forest">Material-Wise Thermophysical Contribution</h2>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#E2DFD2] text-gray-500 uppercase text-[10px]">
                  <th className="py-2.5 pr-4">Component</th>
                  <th className="py-2.5 px-3">Material</th>
                  <th className="py-2.5 px-3">Thickness (m)</th>
                  <th className="py-2.5 px-3">k (W/m·K)</th>
                  <th className="py-2.5 px-3">ρ (kg/m³)</th>
                  <th className="py-2.5 px-3">Cₚ (J/kg·K)</th>
                  <th className="py-2.5 px-3">R (m²K/W)</th>
                  <th className="py-2.5 pl-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F0EFE6]">
                {thermalResult.material_performance.map(mat => (
                  <tr key={`${mat.component}-${mat.material_id}`} className="hover:bg-[#FAF8F2]">
                    <td className="py-2.5 pr-4 font-bold text-forest capitalize">{mat.component}</td>
                    <td className="py-2.5 px-3 font-semibold">{mat.material_name}</td>
                    <td className="py-2.5 px-3">{mat.thickness_m.toFixed(3)}</td>
                    <td className="py-2.5 px-3 font-mono">{mat.conductivity_w_mk.toFixed(3)}</td>
                    <td className="py-2.5 px-3 font-mono">{mat.density_kg_m3.toFixed(0)}</td>
                    <td className="py-2.5 px-3 font-mono">{mat.specific_heat_j_kgk.toFixed(0)}</td>
                    <td className="py-2.5 px-3 font-mono font-bold text-forest">
                      {mat.thermal_resistance_m2k_w.toFixed(3)}
                    </td>
                    <td className="py-2.5 pl-3">
                      <span className="px-2 py-0.5 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-[10px] font-bold">
                        {mat.verification_status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Design Suggestions */}
      {suggestions.length > 0 && (
        <div className="bg-white rounded-3xl border border-[#E2DFD2] p-6 shadow-xs space-y-3">
          <div className="flex items-center space-x-2 text-forest font-bold text-base">
            <Sparkles className="w-4 h-4 text-earth" />
            <h2>Elmer FEM Engineering Recommendations</h2>
          </div>
          <ul className="space-y-2 text-xs text-gray-700 list-disc pl-5">
            {suggestions.map((s, idx) => (
              <li key={idx}>{s}</li>
            ))}
          </ul>
        </div>
      )}

      <StageNavBar
        backPage="current-simulation"
        backLabel="Back to Current Simulation"
        nextPage="optimization"
        nextLabel="Continue to Architectural Optimization"
      />
    </div>
  );
};
