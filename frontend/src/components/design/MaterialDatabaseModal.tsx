import React, { useState, useMemo } from 'react';
import {
  X,
  Database,
  CheckCircle2,
  AlertTriangle,
  Upload,
  FileText,
  Plus,
  ShieldCheck,
  Search,
  Layers
} from 'lucide-react';
import { useShelter } from '../../context/ShelterContext';
import type { MaterialItem, PropertyRecord } from '../../types';
import {
  createCustomMaterialApi,
  verifyMaterialPropertyApi,
  uploadMaterialDatasheetApi
} from '../../services/api';

interface Props {
  isOpen: boolean;
  onClose: () => void;
  initialMaterialId?: string;
}

const PROPERTY_LABELS: Record<string, string> = {
  thermal_conductivity: 'Thermal Conductivity (k)',
  density: 'Bulk Density (ρ)',
  specific_heat_capacity: 'Specific Heat Capacity (Cp)',
  thermal_resistance: 'Thermal Resistance (R-Value)',
  thickness: 'Material Thickness (d)',
  solar_absorptance: 'Solar Absorptance (α)',
  thermal_absorptance: 'Thermal Absorptance / Emissivity (ε)',
  moisture_properties: 'Moisture-Related Properties',
  structural_strength: 'Structural Strength',
  durability_properties: 'Durability Properties',
  thermal_transmittance: 'Thermal Transmittance (U-Value)',
  solar_heat_gain_coefficient: 'Solar Heat Gain Coefficient (SHGC)'
};

function formatPropValue(val: any): string {
  if (val === null || val === undefined) return 'Unavailable';
  if (typeof val === 'object') {
    return Object.entries(val)
      .map(([k, v]) => `${k.replace(/_/g, ' ')}: ${v}`)
      .join(' • ');
  }
  return String(val);
}

export const MaterialDatabaseModal: React.FC<Props> = ({ isOpen, onClose, initialMaterialId }) => {
  const { materials, refreshMaterials, updateDesign } = useShelter();

  const allMaterials = useMemo(() => {
    const list: (MaterialItem & { role: 'wall' | 'roof' | 'insulation' | 'glazing' })[] = [
      ...materials.wall_materials.map(m => ({ ...m, role: 'wall' as const })),
      ...materials.roof_materials.map(m => ({ ...m, role: 'roof' as const })),
      ...materials.insulation_materials.map(m => ({ ...m, role: 'insulation' as const })),
      ...materials.glazing_types.map(m => ({ ...m, role: 'glazing' as const }))
    ];
    return list;
  }, [materials]);

  const families = useMemo(() => {
    const set = new Set<string>();
    allMaterials.forEach(m => {
      if (m.material_family && m.material_family !== 'None') {
        set.add(m.material_family);
      }
    });
    return ['All', ...Array.from(set).sort()];
  }, [allMaterials]);

  const [selectedFamily, setSelectedFamily] = useState<string>('All');
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [selectedId, setSelectedId] = useState<string>(() => initialMaterialId || 'adobe_mud');
  const [activeTab, setActiveTab] = useState<'inspect' | 'create'>('inspect');

  // Verify single property inline form
  const [verifyingProp, setVerifyingProp] = useState<string | null>(null);
  const [propValue, setPropValue] = useState<string>('');
  const [propSource, setPropSource] = useState<string>('');
  const [propRef, setPropRef] = useState<string>('');
  const [propCond, setPropCond] = useState<string>('24°C steady-state / lab test');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);

  // Custom material creation form
  const [customName, setCustomName] = useState<string>('');
  const [customRole, setCustomRole] = useState<'wall' | 'roof' | 'insulation'>('wall');
  const [customFamily, setCustomFamily] = useState<string>('Sun-Dried Mud Blocks');
  const [customGrade, setCustomGrade] = useState<string>('');
  const [customMoisture, setCustomMoisture] = useState<string>('');
  const [customProcess, setCustomProcess] = useState<string>('');
  const [customThick, setCustomThick] = useState<string>('');
  const [customK, setCustomK] = useState<string>('');
  const [customRho, setCustomRho] = useState<string>('');
  const [customCp, setCustomCp] = useState<string>('');
  const [customSolarAlpha, setCustomSolarAlpha] = useState<string>('');
  const [customThermalAlpha, setCustomThermalAlpha] = useState<string>('');
  const [customSource, setCustomSource] = useState<string>('');
  const [customRef, setCustomRef] = useState<string>('');
  const [customCond, setCustomCond] = useState<string>('');

  if (!isOpen) return null;

  const filteredMaterials = allMaterials.filter(m => {
    if (m.id === 'none') return false;
    const matchFamily = selectedFamily === 'All' || m.material_family === selectedFamily;
    const q = searchTerm.trim().toLowerCase();
    const matchSearch =
      !q ||
      m.name.toLowerCase().includes(q) ||
      (m.material_family || '').toLowerCase().includes(q) ||
      (m.grade_variant || '').toLowerCase().includes(q);
    return matchFamily && matchSearch;
  });

  const selectedMat = allMaterials.find(m => m.id === selectedId) || filteredMaterials[0] || allMaterials[0];
  const records: Record<string, PropertyRecord> = selectedMat?.property_records || {};

  const handleVerifyPropertySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!verifyingProp || !selectedMat) return;
    setErrorMsg(null);
    setStatusMsg(null);
    setIsSubmitting(true);
    try {
      const numericProps = [
        'thermal_conductivity',
        'density',
        'specific_heat_capacity',
        'thickness',
        'thermal_resistance',
        'solar_absorptance',
        'thermal_absorptance',
        'thermal_transmittance',
        'solar_heat_gain_coefficient'
      ];
      const parsedVal = numericProps.includes(verifyingProp)
        ? parseFloat(propValue)
        : { verified_report: propValue };

      if (numericProps.includes(verifyingProp) && Number.isNaN(parsedVal)) {
        throw new Error('Please enter a valid numeric engineering value.');
      }

      await verifyMaterialPropertyApi(selectedMat.id, {
        property_name: verifyingProp,
        value: parsedVal,
        source_name: propSource,
        reference: propRef,
        test_conditions: propCond
      });
      await refreshMaterials();
      setStatusMsg(`Verified '${PROPERTY_LABELS[verifyingProp] || verifyingProp}' for ${selectedMat.name}.`);
      setVerifyingProp(null);
      setPropValue('');
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to verify property.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDatasheetUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !selectedMat) return;
    setErrorMsg(null);
    setStatusMsg(null);
    setIsSubmitting(true);
    try {
      const updated = await uploadMaterialDatasheetApi(selectedMat.id, file);
      await refreshMaterials();
      setStatusMsg(`Uploaded technical datasheet '${updated.datasheet_filename}' for ${selectedMat.name}.`);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to upload technical datasheet.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCreateCustom = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);
    setIsSubmitting(true);
    try {
      const created = await createCustomMaterialApi({
        name: customName,
        material_type: customRole,
        material_family: customFamily,
        grade_variant: customGrade || customName,
        moisture_level: customMoisture || undefined,
        manufacturing_process: customProcess || undefined,
        is_local_earth: ['Sun-Dried Mud Blocks', 'Adobe', 'Bamboo', 'Stone', 'Timber'].includes(customFamily),
        thickness_m: customThick ? parseFloat(customThick) : null,
        conductivity_w_mk: customK ? parseFloat(customK) : null,
        density_kg_m3: customRho ? parseFloat(customRho) : null,
        specific_heat_j_kgk: customCp ? parseFloat(customCp) : null,
        solar_absorptance: customSolarAlpha ? parseFloat(customSolarAlpha) : null,
        thermal_absorptance: customThermalAlpha ? parseFloat(customThermalAlpha) : null,
        source_name: customSource || undefined,
        reference: customRef || undefined,
        test_conditions: customCond || undefined
      });
      await refreshMaterials();
      setSelectedId(created.id);
      setActiveTab('inspect');
      setStatusMsg(
        `Registered '${created.name}'. Any omitted or unsourced properties are marked Unavailable until verified.`
      );
      setCustomName('');
      setCustomGrade('');
    } catch (err: any) {
      setErrorMsg(err?.message || 'Could not create custom material.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleApplyToDesign = () => {
    if (!selectedMat) return;
    if (selectedMat.role === 'wall') updateDesign({ wall_material_id: selectedMat.id });
    else if (selectedMat.role === 'roof') updateDesign({ roof_material_id: selectedMat.id });
    else if (selectedMat.role === 'insulation') updateDesign({ insulation_id: selectedMat.id });
    else if (selectedMat.role === 'glazing') updateDesign({ glazing_id: selectedMat.id });
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto">
      <div className="bg-white w-full max-w-6xl rounded-3xl shadow-2xl border border-[#E0DED3] overflow-hidden flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="bg-forest text-white px-6 py-4 flex items-center justify-between shrink-0">
          <div className="flex items-center space-x-3">
            <Database className="w-5 h-5 text-solar" />
            <div>
              <h2 className="text-base font-extrabold tracking-tight">
                Verified Engineering Material Database
              </h2>
              <p className="text-[11px] text-white/75">
                NIST SRD 81 • BEE India ECBC • BIS SP 41 • ASHRAE • Grade & Moisture Specific Provenance
              </p>
            </div>
          </div>

          <div className="flex items-center space-x-2">
            <button
              onClick={() => setActiveTab('inspect')}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-colors ${
                activeTab === 'inspect' ? 'bg-white text-forest' : 'bg-white/10 text-white hover:bg-white/20'
              }`}
            >
              Browse & Inspect
            </button>
            <button
              onClick={() => setActiveTab('create')}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold flex items-center space-x-1 transition-colors ${
                activeTab === 'create' ? 'bg-solar text-forest' : 'bg-white/10 text-white hover:bg-white/20'
              }`}
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add Custom Variant</span>
            </button>
            <button onClick={onClose} className="p-1.5 rounded-full hover:bg-white/15">
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {(statusMsg || errorMsg) && (
          <div className="px-6 pt-3 shrink-0">
            {statusMsg && (
              <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-2 rounded-xl text-xs font-semibold flex items-center space-x-2">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{statusMsg}</span>
              </div>
            )}
            {errorMsg && (
              <div className="bg-rose-50 border border-rose-200 text-rose-800 px-4 py-2 rounded-xl text-xs font-semibold flex items-center space-x-2">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>{errorMsg}</span>
              </div>
            )}
          </div>
        )}

        {activeTab === 'create' ? (
          <form onSubmit={handleCreateCustom} className="p-6 overflow-y-auto space-y-5 text-xs">
            <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 text-amber-900">
              <strong>Strict Engineering Rule:</strong> Different grades, densities, moisture levels, and manufacturing processes have distinct properties.
              Leave any unverified field blank — it will be explicitly marked <strong>Unavailable</strong> until verified via lab report or datasheet.
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block font-bold text-forest mb-1">Material Name *</label>
                <input
                  required
                  value={customName}
                  onChange={e => setCustomName(e.target.value)}
                  placeholder="e.g., Local Leh Silty-Clay Mud Block (14% MC)"
                  className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]"
                />
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Component Role *</label>
                <select
                  value={customRole}
                  onChange={e => setCustomRole(e.target.value as any)}
                  className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]"
                >
                  <option value="wall">Exterior Wall</option>
                  <option value="roof">Roof Deck</option>
                  <option value="insulation">Thermal Insulation</option>
                </select>
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Material Family *</label>
                <select
                  value={customFamily}
                  onChange={e => setCustomFamily(e.target.value)}
                  className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]"
                >
                  <option>RCC Concrete</option>
                  <option>Stone</option>
                  <option>Sun-Dried Mud Blocks</option>
                  <option>Adobe</option>
                  <option>Bamboo</option>
                  <option>Brick</option>
                  <option>Timber</option>
                  <option>Thermal Insulation</option>
                </select>
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Grade / Variant *</label>
                <input
                  required
                  value={customGrade}
                  onChange={e => setCustomGrade(e.target.value)}
                  placeholder="e.g., M25 / Density 1650 kg/m³"
                  className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]"
                />
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Moisture Level</label>
                <input
                  value={customMoisture}
                  onChange={e => setCustomMoisture(e.target.value)}
                  placeholder="e.g., Air-dry (4% MC)"
                  className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]"
                />
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Manufacturing Process</label>
                <input
                  value={customProcess}
                  onChange={e => setCustomProcess(e.target.value)}
                  placeholder="e.g., Sun-cured / Kiln-fired / Extruded"
                  className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
              <div>
                <label className="block font-bold text-forest mb-1">Thermal Conductivity (W/mK)</label>
                <input type="number" step="0.001" value={customK} onChange={e => setCustomK(e.target.value)} placeholder="Blank = Unavailable" className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Density (kg/m³)</label>
                <input type="number" step="1" value={customRho} onChange={e => setCustomRho(e.target.value)} placeholder="Blank = Unavailable" className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Specific Heat (J/kgK)</label>
                <input type="number" step="1" value={customCp} onChange={e => setCustomCp(e.target.value)} placeholder="Blank = Unavailable" className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Thickness (m)</label>
                <input type="number" step="0.001" value={customThick} onChange={e => setCustomThick(e.target.value)} placeholder="e.g., 0.30" className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Solar Absorptance (0-1)</label>
                <input type="number" step="0.01" min="0" max="1" value={customSolarAlpha} onChange={e => setCustomSolarAlpha(e.target.value)} placeholder="Blank = Unavailable" className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Thermal Absorptance (0-1)</label>
                <input type="number" step="0.01" min="0" max="1" value={customThermalAlpha} onChange={e => setCustomThermalAlpha(e.target.value)} placeholder="Blank = Unavailable" className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block font-bold text-forest mb-1">Source Name</label>
                <input value={customSource} onChange={e => setCustomSource(e.target.value)} placeholder="e.g., Lab Report / Datasheet / BEE ECBC" className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Reference / Standard</label>
                <input value={customRef} onChange={e => setCustomRef(e.target.value)} placeholder="e.g., ASTM C177 Test #2026-14" className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
              </div>
              <div>
                <label className="block font-bold text-forest mb-1">Test Conditions</label>
                <input value={customCond} onChange={e => setCustomCond(e.target.value)} placeholder="e.g., 24°C mean temp, dry state" className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
              </div>
            </div>

            <div className="flex justify-end space-x-3 pt-2">
              <button type="button" onClick={() => setActiveTab('inspect')} className="px-4 py-2 rounded-xl border border-[#D5D3C5] font-bold text-gray-600">
                Cancel
              </button>
              <button disabled={isSubmitting} type="submit" className="px-5 py-2 rounded-xl bg-forest text-white font-bold hover:bg-teal-dark disabled:opacity-50">
                {isSubmitting ? 'Saving...' : 'Register Material Variant'}
              </button>
            </div>
          </form>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 flex-1 min-h-0 overflow-hidden">
            {/* Left Sidebar: Families & Variants */}
            <div className="lg:col-span-4 border-r border-[#E8E6DB] flex flex-col min-h-0 bg-[#FAF9F5]">
              <div className="p-4 space-y-3 border-b border-[#E8E6DB]">
                <div className="relative">
                  <Search className="w-4 h-4 text-gray-400 absolute left-3 top-2.5" />
                  <input
                    value={searchTerm}
                    onChange={e => setSearchTerm(e.target.value)}
                    placeholder="Search grade, density, material..."
                    className="w-full pl-9 pr-3 py-2 text-xs bg-white border border-[#D5D3C5] rounded-xl outline-none focus:ring-2 focus:ring-forest"
                  />
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {families.map(fam => (
                    <button
                      key={fam}
                      onClick={() => setSelectedFamily(fam)}
                      className={`px-2.5 py-1 rounded-full text-[10px] font-bold border transition-colors ${
                        selectedFamily === fam
                          ? 'bg-forest text-white border-forest'
                          : 'bg-white text-gray-600 border-[#D5D3C5] hover:border-forest'
                      }`}
                    >
                      {fam}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex-1 overflow-y-auto p-3 space-y-2">
                {filteredMaterials.map(m => {
                  const isSel = selectedMat?.id === m.id;
                  const statusBadge =
                    m.verification_status === 'verified'
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                      : m.verification_status === 'partial'
                      ? 'bg-amber-50 text-amber-800 border-amber-200'
                      : 'bg-rose-50 text-rose-700 border-rose-200';
                  return (
                    <button
                      key={m.id}
                      onClick={() => {
                        setSelectedId(m.id);
                        setVerifyingProp(null);
                      }}
                      className={`w-full text-left p-3 rounded-2xl border transition-all ${
                        isSel ? 'bg-white border-forest shadow-sm' : 'bg-white/70 border-[#E5E3D8] hover:border-forest/40'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="text-xs font-bold text-forest leading-snug">{m.name}</span>
                        <span className={`px-1.5 py-0.5 rounded-md text-[9px] font-bold border shrink-0 uppercase ${statusBadge}`}>
                          {m.verification_status === 'pending_architect_verification' ? 'Needs Data' : m.verification_status || 'verified'}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5 mt-1.5 text-[10px] text-gray-500">
                        <span className="font-semibold text-earth uppercase">{m.role}</span>
                        {m.material_family && <span>• {m.material_family}</span>}
                        {m.density_kg_m3 != null && <span>• {m.density_kg_m3} kg/m³</span>}
                        {m.conductivity_w_mk != null && <span>• k={m.conductivity_w_mk}</span>}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Right Pane: Full Property Provenance Table */}
            {selectedMat && (
              <div className="lg:col-span-8 p-6 overflow-y-auto space-y-5">
                <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4 border-b border-[#ECE8DC] pb-4">
                  <div className="space-y-1">
                    <div className="flex items-center space-x-2">
                      <span className="px-2 py-0.5 rounded-full bg-mint text-forest text-[10px] font-bold uppercase">
                        {selectedMat.material_family || selectedMat.category}
                      </span>
                      <span className="text-[11px] font-bold text-earth uppercase">{selectedMat.role}</span>
                    </div>
                    <h3 className="text-lg font-extrabold text-forest">{selectedMat.name}</h3>
                    <p className="text-xs text-gray-600">{selectedMat.description}</p>
                    <div className="flex flex-wrap gap-3 pt-1 text-[11px] text-gray-600">
                      {selectedMat.grade_variant && <span><strong>Grade:</strong> {selectedMat.grade_variant}</span>}
                      {selectedMat.moisture_level && <span><strong>Moisture:</strong> {selectedMat.moisture_level}</span>}
                      {selectedMat.manufacturing_process && <span><strong>Process:</strong> {selectedMat.manufacturing_process}</span>}
                    </div>
                  </div>

                  <div className="flex flex-col items-end gap-2 shrink-0">
                    <button
                      onClick={handleApplyToDesign}
                      className="px-4 py-2 rounded-xl bg-forest hover:bg-teal-dark text-white text-xs font-bold flex items-center space-x-1.5 shadow-sm"
                    >
                      <Layers className="w-3.5 h-3.5 text-solar" />
                      <span>Use in Active Design</span>
                    </button>

                    <label className="cursor-pointer px-3 py-1.5 rounded-xl bg-[#FAF9F5] hover:bg-mint/40 border border-[#D5D3C5] text-forest text-[11px] font-bold flex items-center space-x-1.5">
                      <Upload className="w-3.5 h-3.5" />
                      <span>{selectedMat.datasheet_filename ? 'Replace Datasheet' : 'Upload Technical Datasheet'}</span>
                      <input type="file" accept=".pdf,.png,.jpg,.jpeg,.csv,.txt" className="hidden" onChange={handleDatasheetUpload} />
                    </label>
                    {selectedMat.datasheet_filename && (
                      <span className="text-[10px] text-emerald-700 font-semibold flex items-center space-x-1">
                        <FileText className="w-3 h-3" />
                        <span>Attached: {selectedMat.datasheet_filename}</span>
                      </span>
                    )}
                  </div>
                </div>

                {/* Inline Verify Property Modal/Drawer */}
                {verifyingProp && (
                  <form onSubmit={handleVerifyPropertySubmit} className="bg-amber-50/90 border border-amber-300 rounded-2xl p-4 space-y-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-amber-950">
                        Provide Verified Engineering Value for: {PROPERTY_LABELS[verifyingProp] || verifyingProp}
                      </span>
                      <button type="button" onClick={() => setVerifyingProp(null)} className="text-amber-800 font-bold">Cancel</button>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label className="block font-bold mb-1">Verified Value *</label>
                        <input required value={propValue} onChange={e => setPropValue(e.target.value)} placeholder="Numeric value or lab result" className="w-full bg-white border border-amber-300 rounded-xl px-3 py-1.5" />
                      </div>
                      <div>
                        <label className="block font-bold mb-1">Source Name * (NIST / BEE / Lab / Manufacturer)</label>
                        <input required value={propSource} onChange={e => setPropSource(e.target.value)} placeholder="e.g., CBRI Soil Lab / Manufacturer Datasheet" className="w-full bg-white border border-amber-300 rounded-xl px-3 py-1.5" />
                      </div>
                      <div>
                        <label className="block font-bold mb-1">Reference / Standard / Test ID *</label>
                        <input required value={propRef} onChange={e => setPropRef(e.target.value)} placeholder="e.g., IS 1725 Compression Test #12" className="w-full bg-white border border-amber-300 rounded-xl px-3 py-1.5" />
                      </div>
                      <div>
                        <label className="block font-bold mb-1">Test Conditions *</label>
                        <input required value={propCond} onChange={e => setPropCond(e.target.value)} className="w-full bg-white border border-amber-300 rounded-xl px-3 py-1.5" />
                      </div>
                    </div>
                    <div className="flex justify-end">
                      <button disabled={isSubmitting} type="submit" className="px-4 py-1.5 rounded-xl bg-forest text-white font-bold">
                        {isSubmitting ? 'Saving...' : 'Save & Mark Verified'}
                      </button>
                    </div>
                  </form>
                )}

                {/* Per-Property Provenance Table */}
                <div className="space-y-2">
                  <h4 className="text-xs font-bold text-forest uppercase tracking-wider flex items-center space-x-1.5">
                    <ShieldCheck className="w-4 h-4 text-leaf" />
                    <span>Per-Property Engineering Records & Provenance</span>
                  </h4>

                  <div className="border border-[#E5E3D8] rounded-2xl overflow-hidden">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-[#FAF9F5] border-b border-[#E5E3D8] text-[10px] font-bold text-forest uppercase">
                        <tr>
                          <th className="px-3 py-2.5">Property</th>
                          <th className="px-3 py-2.5">Value & Unit</th>
                          <th className="px-3 py-2.5">Source & Reference</th>
                          <th className="px-3 py-2.5">Test Conditions</th>
                          <th className="px-3 py-2.5">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#F0EFE6]">
                        {Object.entries(records).map(([key, rec]) => {
                          const isUnavail = rec.verification_status === 'unavailable' || rec.value === null || rec.value === undefined;
                          return (
                            <tr key={key} className={isUnavail ? 'bg-rose-50/40' : 'bg-white'}>
                              <td className="px-3 py-2.5 font-bold text-forest align-top">
                                {PROPERTY_LABELS[key] || key}
                              </td>
                              <td className="px-3 py-2.5 align-top">
                                {isUnavail ? (
                                  <span className="text-rose-700 font-bold">Unavailable</span>
                                ) : (
                                  <div>
                                    <span className="font-bold text-gray-900">{formatPropValue(rec.value)}</span>
                                    <span className="text-[10px] text-gray-500 block">{rec.unit}</span>
                                  </div>
                                )}
                              </td>
                              <td className="px-3 py-2.5 text-[11px] text-gray-600 align-top max-w-[220px]">
                                {isUnavail ? (
                                  <span className="text-gray-500 italic">{rec.notes || 'Upload datasheet or enter verified lab value.'}</span>
                                ) : (
                                  <div>
                                    <span className="font-semibold text-gray-800 block">{rec.source_name}</span>
                                    <span className="text-[10px] text-gray-500">{rec.reference}</span>
                                  </div>
                                )}
                              </td>
                              <td className="px-3 py-2.5 text-[10px] text-gray-500 align-top max-w-[160px]">
                                {rec.test_conditions || '—'}
                              </td>
                              <td className="px-3 py-2.5 align-top">
                                {isUnavail ? (
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setVerifyingProp(key);
                                      setPropValue('');
                                    }}
                                    className="px-2 py-1 rounded-lg bg-rose-100 hover:bg-rose-200 text-rose-800 text-[10px] font-bold"
                                  >
                                    Provide / Verify
                                  </button>
                                ) : (
                                  <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] font-bold">
                                    {rec.verification_status === 'user_verified' ? 'User Verified' : 'Verified'}
                                  </span>
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
