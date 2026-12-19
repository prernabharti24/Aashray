import React, { useCallback, useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
import {
  AlertTriangle,
  Box,
  CheckCircle2,
  Compass,
  Download,
  Loader2,
  Save,
  SlidersHorizontal,
} from 'lucide-react';
import { useShelter } from '../../context/ShelterContext';
import { generateArchitectureApi } from '../../services/api';
import { ArchitecturalViewer3D } from '../architecture/ArchitecturalViewer3D';
import {
  InteractiveFloorPlan2D,
  type CadTool,
  type SelectedElement,
} from '../architecture/InteractiveFloorPlan2D';
import type {
  ArchitecturalDoor,
  ArchitecturalGeometry,
  ArchitecturalRoom,
  ArchitecturalWallSegment,
  ArchitecturalWindow,
} from '../../types';

const SHELTER_TYPES = [
  'Community Shelter',
  'Worker / Army Barrack',
  'Transit / Bus Shelter',
  'High-Altitude Residence',
  'Custom Architecture',
];

export const DesignPage: React.FC = () => {
  const {
    currentDesign,
    updateDesign,
    materials,
    saveCurrentProject,
    currentProjectId,
    setCurrentGeometry,
  } = useShelter();

  const [leftTab, setLeftTab] = useState<'2d' | '3d'>('2d');
  const [activeTool, setActiveTool] = useState<CadTool>('select');
  const [selected, setSelected] = useState<SelectedElement>(null);
  const [liveGeom, setLiveGeom] = useState<ArchitecturalGeometry | null>(null);
  const [geomError, setGeomError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [saveFeedback, setSaveFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null);
  const [isExporting, setIsExporting] = useState(false);
  const buildingGroupRef = useRef<THREE.Group | null>(null);

  const handleBuildingGroupChange = useCallback((group: THREE.Group | null) => {
    buildingGroupRef.current = group;
  }, []);

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      generateArchitectureApi({
        design: currentDesign,
        designVersion: 'current',
        wallThicknessM: currentDesign.advanced_settings?.wall_thickness_override_m,
      })
        .then(g => {
          if (!active) return;
          setLiveGeom(g);
          setCurrentGeometry(g);
          setGeomError(null);
        })
        .catch(err => {
          if (!active) return;
          setGeomError(err instanceof Error ? err.message : 'Unable to synchronize architectural geometry.');
        });
    }, 150);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [currentDesign, setCurrentGeometry]);

  const handleSaveDesign = async () => {
    setIsSaving(true);
    setSaveFeedback(null);
    try {
      if (currentProjectId) {
        await saveCurrentProject();
        setSaveFeedback({ type: 'ok', msg: 'Design saved to your AASHRAY project.' });
      } else {
        setSaveFeedback({
          type: 'ok',
          msg: 'Design state synchronized. Open or create a project in Dashboard to persist to MySQL.',
        });
      }
    } catch (e) {
      setSaveFeedback({
        type: 'err',
        msg: e instanceof Error ? e.message : 'Failed to save shelter design.',
      });
    } finally {
      setIsSaving(false);
    }
  };

  const handleExport3D = () => {
    const group = buildingGroupRef.current;
    if (!group) {
      setSaveFeedback({ type: 'err', msg: '3D model is still initializing. Please try again in a moment.' });
      return;
    }
    setIsExporting(true);
    setSaveFeedback(null);
    try {
      const exporter = new GLTFExporter();
      exporter.parse(
        group,
        result => {
          const blob =
            result instanceof ArrayBuffer
              ? new Blob([result], { type: 'model/gltf-binary' })
              : new Blob([JSON.stringify(result, null, 2)], { type: 'model/gltf+json' });
          const ext = result instanceof ArrayBuffer ? 'glb' : 'gltf';
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = `${(currentDesign.name || 'aashray-shelter').toLowerCase().replace(/[^a-z0-9]+/g, '-')}.${ext}`;
          a.click();
          URL.revokeObjectURL(url);
          setIsExporting(false);
          setSaveFeedback({ type: 'ok', msg: `Exported synchronized 3D model (.${ext}).` });
        },
        err => {
          setIsExporting(false);
          setSaveFeedback({
            type: 'err',
            msg: err instanceof Error ? err.message : '3D GLB export failed.',
          });
        },
        { binary: true }
      );
    } catch (e) {
      setIsExporting(false);
      setSaveFeedback({ type: 'err', msg: e instanceof Error ? e.message : '3D export failed.' });
    }
  };

  const updateAdv = (patch: Partial<NonNullable<typeof currentDesign.advanced_settings>>) => {
    updateDesign({
      advanced_settings: {
        ...currentDesign.advanced_settings,
        ...patch,
      },
    });
  };

  const handleShelterTypeChange = (nextType: string) => {
    // Clear previous custom layout overrides so typology-authentic layout generates cleanly
    updateDesign({
      shelter_type: nextType,
      advanced_settings: {
        ...currentDesign.advanced_settings,
        custom_rooms: undefined,
        custom_partitions: undefined,
        custom_doors: undefined,
        custom_windows: undefined,
        extracted_layout: null,
      },
    });
    setSelected(null);
  };

  const handleAddPartition = (part: ArchitecturalWallSegment) => {
    const existing = currentDesign.advanced_settings?.custom_partitions ?? [];
    const curRooms = currentDesign.advanced_settings?.custom_rooms ?? liveGeom?.rooms;
    updateAdv({
      custom_rooms: curRooms,
      custom_partitions: [...existing, part],
    });
  };

  const handleAddDoor = (door: ArchitecturalDoor) => {
    const base = currentDesign.advanced_settings?.custom_doors ?? liveGeom?.doors ?? [];
    updateAdv({ custom_doors: [...base, door] });
  };

  const handleAddWindow = (win: ArchitecturalWindow) => {
    const base = currentDesign.advanced_settings?.custom_windows ?? liveGeom?.windows ?? [];
    const next = [...base, win];
    updateDesign({
      window_count: next.length,
      advanced_settings: {
        ...currentDesign.advanced_settings,
        custom_windows: next,
      },
    });
  };

  const handleAddRoom = (room: ArchitecturalRoom) => {
    const base = currentDesign.advanced_settings?.custom_rooms ?? liveGeom?.rooms ?? [];
    updateAdv({ custom_rooms: [...base, room] });
  };

  const handleDeleteSelected = () => {
    if (!selected) return;
    if (selected.kind === 'partition') {
      const parts = (currentDesign.advanced_settings?.custom_partitions ?? liveGeom?.walls.filter(w => w.role === 'partition') ?? []).filter(
        p => p.id !== selected.id
      );
      updateAdv({ custom_partitions: parts });
    } else if (selected.kind === 'room') {
      const rms = (currentDesign.advanced_settings?.custom_rooms ?? liveGeom?.rooms ?? []).filter(r => r.id !== selected.id);
      updateAdv({ custom_rooms: rms.length ? rms : undefined });
    } else if (selected.kind === 'door') {
      const drs = (currentDesign.advanced_settings?.custom_doors ?? liveGeom?.doors ?? []).filter(d => d.id !== selected.id);
      updateAdv({ custom_doors: drs });
    } else if (selected.kind === 'window') {
      const wins = (currentDesign.advanced_settings?.custom_windows ?? liveGeom?.windows ?? []).filter(w => w.id !== selected.id);
      updateDesign({
        window_count: wins.length,
        advanced_settings: {
          ...currentDesign.advanced_settings,
          custom_windows: wins,
        },
      });
    }
    setSelected(null);
  };

  const handleRenameSelectedRoom = (label: string) => {
    if (selected?.kind !== 'room') return;
    const base = currentDesign.advanced_settings?.custom_rooms ?? liveGeom?.rooms ?? [];
    const updated = base.map(r => (r.id === selected.id ? { ...r, label } : r));
    updateAdv({ custom_rooms: updated });
    setSelected({ ...selected, label });
  };

  const currentWallThickness =
    currentDesign.advanced_settings?.wall_thickness_override_m ??
    liveGeom?.envelope.wall_thickness_m ??
    0.23;

  const currentRoofType =
    currentDesign.advanced_settings?.roof_type_override ??
    liveGeom?.envelope.roof_type ??
    'gable';

  return (
    <div className="max-w-[1560px] mx-auto px-4 sm:px-6 lg:px-8 py-5 space-y-4">
      {/* Compact Page Heading */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <div className="text-[11px] font-bold uppercase tracking-widest text-[#9A4E16]">
            ARCHITECTURAL STUDIO
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-[#064C42] tracking-tight mt-0.5">
            Design Your Shelter
          </h1>
          <p className="text-xs sm:text-sm text-gray-600 mt-0.5">
            Create your floor plan and visualize your shelter in 2D and 3D views.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={handleSaveDesign}
            disabled={isSaving}
            className="px-4 py-2.5 rounded-xl bg-white hover:bg-[#FAF8F2] border border-[#D5D3C5] text-[#064C42] text-xs font-bold inline-flex items-center space-x-1.5 shadow-2xs disabled:opacity-50 cursor-pointer"
          >
            {isSaving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
            <span>{isSaving ? 'Saving...' : 'Save Design'}</span>
          </button>

          <button
            type="button"
            onClick={handleExport3D}
            disabled={isExporting || !liveGeom}
            className="px-4 py-2.5 rounded-xl bg-[#064C42] hover:bg-[#0B6257] text-white text-xs font-bold inline-flex items-center space-x-1.5 shadow-sm disabled:opacity-50 cursor-pointer"
          >
            {isExporting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}
            <span>Export 3D Model</span>
          </button>
        </div>
      </div>

      {saveFeedback && (
        <div
          className={`px-4 py-2.5 rounded-xl border text-xs font-semibold flex items-center space-x-2 ${
            saveFeedback.type === 'ok'
              ? 'bg-[#E6F2E7] border-[#A5D6A7] text-[#064C42]'
              : 'bg-red-50 border-red-200 text-red-900'
          }`}
        >
          {saveFeedback.type === 'ok' ? (
            <CheckCircle2 className="w-4 h-4 shrink-0" />
          ) : (
            <AlertTriangle className="w-4 h-4 shrink-0" />
          )}
          <span>{saveFeedback.msg}</span>
        </div>
      )}

      {geomError && (
        <div className="px-4 py-2.5 rounded-xl border border-amber-300 bg-amber-50 text-xs text-amber-900 flex items-center space-x-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{geomError}</span>
        </div>
      )}

      {/* Main Two-Column Architectural Workspace (~55% Left / ~45% Right) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
        {/* LEFT PANEL: 2D Floor Plan Editor + Design Properties (~55% -> 7 of 12 cols on xl, 7/12 on lg) */}
        <div className="lg:col-span-7 bg-white rounded-2xl border border-[#DFDCCE] shadow-xs overflow-hidden flex flex-col">
          {/* Panel Header */}
          <div className="px-3 sm:px-4 py-2.5 border-b border-[#ECEAE0] bg-white flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center space-x-1 bg-[#FAF8F2] p-1 rounded-xl border border-[#E5E1D5]">
              <button
                type="button"
                onClick={() => setLeftTab('2d')}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold inline-flex items-center space-x-1.5 transition-colors cursor-pointer ${
                  leftTab === '2d'
                    ? 'bg-[#064C42] text-white shadow-2xs'
                    : 'text-[#3E504A] hover:text-[#064C42]'
                }`}
              >
                <SlidersHorizontal className="w-3.5 h-3.5" />
                <span>2D Floor Plan</span>
              </button>
              <button
                type="button"
                onClick={() => setLeftTab('3d')}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold inline-flex items-center space-x-1.5 transition-colors cursor-pointer ${
                  leftTab === '3d'
                    ? 'bg-[#064C42] text-white shadow-2xs'
                    : 'text-[#3E504A] hover:text-[#064C42]'
                }`}
              >
                <Box className="w-3.5 h-3.5" />
                <span>3D View</span>
              </button>
            </div>

            <select
              value={currentDesign.shelter_type}
              onChange={e => handleShelterTypeChange(e.target.value)}
              aria-label="Shelter Type"
              className="px-3 py-1.5 rounded-xl border border-[#DFDCCE] bg-[#FAF8F2] text-xs font-bold text-[#064C42] focus:outline-none focus:ring-2 focus:ring-[#064C42]/25 cursor-pointer"
            >
              {SHELTER_TYPES.map(t => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          {/* Left Workspace Body: CAD Canvas + Compact Properties Column */}
          <div className="flex-1 grid grid-cols-1 md:grid-cols-12 min-h-[460px]">
            <div className="md:col-span-8 flex flex-col border-b md:border-b-0 md:border-r border-[#ECEAE0]">
              {!liveGeom ? (
                <div className="flex-1 flex items-center justify-center bg-[#FAF8F2] text-xs text-gray-500 p-8">
                  <Loader2 className="w-5 h-5 animate-spin text-[#064C42] mr-2" />
                  Building canonical shelter geometry...
                </div>
              ) : leftTab === '2d' ? (
                <InteractiveFloorPlan2D
                  geometry={liveGeom}
                  activeTool={activeTool}
                  onToolChange={setActiveTool}
                  selected={selected}
                  onSelect={setSelected}
                  onResizeEnvelope={(len, wid) => updateDesign({ length_m: len, width_m: wid })}
                  onAddPartition={handleAddPartition}
                  onAddDoor={handleAddDoor}
                  onAddWindow={handleAddWindow}
                  onAddRoom={handleAddRoom}
                  onDeleteSelected={handleDeleteSelected}
                />
              ) : (
                <div className="flex-1 p-2 bg-[#FAF8F2]">
                  <ArchitecturalViewer3D
                    geometry={liveGeom}
                    materials={materials}
                    heightClass="h-[430px]"
                    variant="studio"
                  />
                </div>
              )}
            </div>

            {/* Compact Design Properties Panel */}
            <aside className="md:col-span-4 bg-white p-3.5 space-y-3 overflow-y-auto max-h-[520px]">
              <div className="flex items-center justify-between border-b border-[#ECEAE0] pb-2">
                <h2 className="text-xs font-extrabold uppercase tracking-wider text-[#064C42]">
                  Design Properties
                </h2>
                {liveGeom && (
                  <span className="text-[10px] font-mono text-gray-400">
                    {liveGeom.envelope.floor_area_m2} m²
                  </span>
                )}
              </div>

              <div className="space-y-1">
                <label className="block text-[11px] font-bold text-gray-600">Shelter Type</label>
                <select
                  value={currentDesign.shelter_type}
                  onChange={e => handleShelterTypeChange(e.target.value)}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-[#D5D3C5] bg-[#FAF8F2] text-xs font-semibold text-[#1A2E2B]"
                >
                  {SHELTER_TYPES.map(t => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <div className="text-[11px] font-bold text-gray-600 mb-1">Dimensions (m)</div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="block text-[10px] text-gray-500">Length</label>
                    <input
                      type="number"
                      min={2}
                      max={25}
                      step={0.25}
                      value={currentDesign.length_m}
                      onChange={e =>
                        updateDesign({ length_m: Math.max(2, Math.min(25, Number(e.target.value) || 2)) })
                      }
                      className="w-full px-2 py-1.5 rounded-lg border border-[#D5D3C5] bg-white text-xs font-bold text-[#064C42]"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] text-gray-500">Width</label>
                    <input
                      type="number"
                      min={2}
                      max={25}
                      step={0.25}
                      value={currentDesign.width_m}
                      onChange={e =>
                        updateDesign({ width_m: Math.max(2, Math.min(25, Number(e.target.value) || 2)) })
                      }
                      className="w-full px-2 py-1.5 rounded-lg border border-[#D5D3C5] bg-white text-xs font-bold text-[#064C42]"
                    />
                  </div>
                </div>
              </div>

              <div className="space-y-1">
                <label className="block text-[11px] font-bold text-gray-600">
                  Wall Thickness (m)
                </label>
                <input
                  type="number"
                  min={0.1}
                  max={0.6}
                  step={0.02}
                  value={Number(currentWallThickness.toFixed(2))}
                  onChange={e =>
                    updateAdv({
                      wall_thickness_override_m: Math.max(0.1, Math.min(0.6, Number(e.target.value) || 0.23)),
                    })
                  }
                  className="w-full px-2.5 py-1.5 rounded-lg border border-[#D5D3C5] bg-white text-xs font-bold text-[#064C42]"
                />
              </div>

              <div className="space-y-1">
                <label className="block text-[11px] font-bold text-gray-600">Roof Type</label>
                <select
                  value={currentRoofType}
                  onChange={e =>
                    updateAdv({ roof_type_override: e.target.value as 'gable' | 'flat' | 'shed' })
                  }
                  className="w-full px-2.5 py-1.5 rounded-lg border border-[#D5D3C5] bg-[#FAF8F2] text-xs font-semibold text-[#1A2E2B]"
                >
                  <option value="gable">Sloped Roof (Gable)</option>
                  <option value="flat">Flat Roof</option>
                  <option value="shed">Mono-Pitch (Shed)</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="block text-[11px] font-bold text-gray-600">Orientation</label>
                <div className="flex items-center space-x-2">
                  <Compass className="w-4 h-4 text-[#9A4E16] shrink-0" />
                  <select
                    value={Math.round(currentDesign.orientation_deg / 90) * 90}
                    onChange={e => updateDesign({ orientation_deg: Number(e.target.value) })}
                    className="flex-1 px-2.5 py-1.5 rounded-lg border border-[#D5D3C5] bg-[#FAF8F2] text-xs font-semibold text-[#1A2E2B]"
                  >
                    <option value={0}>North (0°)</option>
                    <option value={90}>East (90°)</option>
                    <option value={180}>South (180°)</option>
                    <option value={270}>West (270°)</option>
                  </select>
                </div>
              </div>

              <div className="pt-1 border-t border-[#ECEAE0] space-y-2">
                <div className="text-[11px] font-bold text-gray-600">Envelope Materials</div>
                <select
                  value={currentDesign.wall_material_id}
                  onChange={e => updateDesign({ wall_material_id: e.target.value })}
                  aria-label="Wall Material"
                  className="w-full px-2 py-1.5 rounded-lg border border-[#D5D3C5] bg-white text-[11px] font-semibold"
                >
                  {materials.wall_materials.map(m => (
                    <option key={m.id} value={m.id}>
                      Wall: {m.name}
                    </option>
                  ))}
                </select>
                <select
                  value={currentDesign.roof_material_id}
                  onChange={e => updateDesign({ roof_material_id: e.target.value })}
                  aria-label="Roof Material"
                  className="w-full px-2 py-1.5 rounded-lg border border-[#D5D3C5] bg-white text-[11px] font-semibold"
                >
                  {materials.roof_materials.map(m => (
                    <option key={m.id} value={m.id}>
                      Roof: {m.name}
                    </option>
                  ))}
                </select>
                <select
                  value={currentDesign.insulation_id}
                  onChange={e => updateDesign({ insulation_id: e.target.value })}
                  aria-label="Insulation"
                  className="w-full px-2 py-1.5 rounded-lg border border-[#D5D3C5] bg-white text-[11px] font-semibold"
                >
                  {materials.insulation_materials.map(m => (
                    <option key={m.id} value={m.id}>
                      Insul.: {m.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="pt-1 border-t border-[#ECEAE0] space-y-1.5">
                <div className="text-[11px] font-bold text-gray-600">Openings</div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="block text-[10px] text-gray-500">Windows</label>
                    <input
                      type="number"
                      min={0}
                      max={12}
                      value={currentDesign.window_count}
                      onChange={e =>
                        updateDesign({
                          window_count: Math.max(0, Math.min(12, Number(e.target.value) || 0)),
                          advanced_settings: {
                            ...currentDesign.advanced_settings,
                            custom_windows: undefined,
                          },
                        })
                      }
                      className="w-full px-2 py-1 rounded-lg border border-[#D5D3C5] text-xs font-bold"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] text-gray-500">Height (m)</label>
                    <input
                      type="number"
                      min={2.0}
                      max={6.0}
                      step={0.1}
                      value={currentDesign.height_m}
                      onChange={e =>
                        updateDesign({ height_m: Math.max(2.0, Math.min(6.0, Number(e.target.value) || 2.8)) })
                      }
                      className="w-full px-2 py-1 rounded-lg border border-[#D5D3C5] text-xs font-bold"
                    />
                  </div>
                </div>
              </div>

              {selected?.kind === 'room' && (
                <div className="p-2.5 rounded-xl bg-[#FAF8F2] border border-[#DFDCCE] space-y-1.5">
                  <div className="text-[10px] font-bold uppercase text-[#9A4E16]">Selected Room</div>
                  <input
                    type="text"
                    value={selected.label}
                    onChange={e => handleRenameSelectedRoom(e.target.value)}
                    className="w-full px-2 py-1 rounded-lg border border-[#D5D3C5] bg-white text-xs font-bold text-[#064C42]"
                  />
                </div>
              )}
            </aside>
          </div>
        </div>

        {/* RIGHT PANEL: Synchronized 3D Preview (~45% -> 5 of 12 cols) */}
        <div className="lg:col-span-5 flex flex-col min-h-[480px]">
          {liveGeom ? (
            <ArchitecturalViewer3D
              geometry={liveGeom}
              materials={materials}
              heightClass="h-[460px]"
              variant="studio"
              onBuildingGroupChange={handleBuildingGroupChange}
            />
          ) : (
            <div className="flex-1 bg-white rounded-2xl border border-[#DFDCCE] flex items-center justify-center text-xs text-gray-500 p-8">
              <Loader2 className="w-5 h-5 animate-spin text-[#064C42] mr-2" />
              Loading synchronized 3D preview...
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
