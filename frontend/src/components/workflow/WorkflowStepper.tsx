import React from 'react';
import {
  CheckCircle2,
  Circle,
  Loader2,
  XCircle,
} from 'lucide-react';
import { useShelter } from '../../context/ShelterContext';

export type StageState = 'completed' | 'in_progress' | 'failed' | 'pending';

interface StageDef {
  id: string;
  label: string;
  shortLabel: string;
  matchPages: string[];
}

const STAGES: StageDef[] = [
  { id: 'climate', label: 'Climate Analysis', shortLabel: 'Climate', matchPages: ['climate'] },
  { id: 'current-model', label: 'Current Model', shortLabel: 'Current Model', matchPages: ['current-model'] },
  { id: 'current-simulation', label: 'Current Simulation', shortLabel: 'Current Sim', matchPages: ['current-simulation', 'simulation'] },
  { id: 'results', label: 'Results', shortLabel: 'Results', matchPages: ['results'] },
  { id: 'optimization', label: 'Optimization', shortLabel: 'Optimize', matchPages: ['optimization'] },
  { id: 'modified-model', label: 'Modified Model', shortLabel: 'Modified Model', matchPages: ['modified-model'] },
  { id: 'optimized-simulation', label: 'Optimized Simulation', shortLabel: 'Opt. Sim', matchPages: ['optimized-simulation'] },
  { id: 'comparison', label: 'Comparison', shortLabel: 'Compare', matchPages: ['comparison'] },
  { id: 'report', label: 'Report', shortLabel: 'Report', matchPages: ['report'] },
];

export const WorkflowStepper: React.FC = () => {
  const {
    activePage,
    setActivePage,
    currentDesign,
    climates,
    currentGeometry,
    thermalResult,
    simulationFailed,
    optimizationPlan,
    optimizedGeometry,
    optimizedThermalResult,
    optimizedSimulationFailed,
    comparisonResult,
    setIsOnboardingOpen,
    currentUser,
    authToken,
    isLoading,
  } = useShelter();

  // Only show workflow bar on engineering workflow stages when authenticated (never on Design page)
  const isWorkflowView = STAGES.some(s => s.matchPages.includes(activePage));
  if (!isWorkflowView || !currentUser || !authToken) return null;

  const hasClimate = Boolean(climates.find(c => c.id === currentDesign.location_id));

  const getStageState = (stageId: string): StageState => {
    const isActive = STAGES.find(s => s.id === stageId)?.matchPages.includes(activePage);
    switch (stageId) {
      case 'climate':
        return hasClimate ? 'completed' : isActive ? 'in_progress' : 'pending';
      case 'current-model':
        return currentGeometry ? 'completed' : isActive ? 'in_progress' : 'pending';
      case 'current-simulation':
        if (isLoading && isActive) return 'in_progress';
        if (simulationFailed && !thermalResult) return 'failed';
        if (thermalResult) return 'completed';
        return isActive ? 'in_progress' : 'pending';
      case 'results':
        if (thermalResult) return isActive ? 'in_progress' : 'completed';
        return isActive ? 'in_progress' : 'pending';
      case 'optimization':
        if (isLoading && isActive) return 'in_progress';
        if (optimizationPlan) return 'completed';
        return isActive ? 'in_progress' : 'pending';
      case 'modified-model':
        if (optimizedGeometry) return 'completed';
        return isActive ? 'in_progress' : 'pending';
      case 'optimized-simulation':
        if (isLoading && isActive) return 'in_progress';
        if (optimizedSimulationFailed && !optimizedThermalResult) return 'failed';
        if (optimizedThermalResult) return 'completed';
        return isActive ? 'in_progress' : 'pending';
      case 'comparison':
        if (comparisonResult) return 'completed';
        return isActive ? 'in_progress' : 'pending';
      case 'report':
        if (thermalResult && comparisonResult) return isActive ? 'in_progress' : 'completed';
        return isActive ? 'in_progress' : 'pending';
      default:
        return 'pending';
    }
  };

  return (
    <div className="bg-[#FAF8F2] border-b border-[#E2DFD2] px-3 sm:px-6 py-2 overflow-x-auto">
      <div className="max-w-[1520px] mx-auto flex items-center gap-1 min-w-max">
        <button
          type="button"
          onClick={() => setIsOnboardingOpen(true)}
          className="flex items-center space-x-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-[#E6F2E7] text-[#064C42] hover:bg-[#D4EBD6] transition-all whitespace-nowrap cursor-pointer"
          title="5-Step Onboarding Wizard (completed — click to edit)"
        >
          <CheckCircle2 className="w-3.5 h-3.5 text-[#0B6257] shrink-0" />
          <span className="hidden xl:inline">5-Step Wizard</span>
          <span className="xl:hidden">Wizard</span>
        </button>
        <span className="text-[#C4C0B0] text-xs font-bold select-none">›</span>
        {STAGES.map((stage, idx) => {
          const isCurrent = stage.matchPages.includes(activePage);
          const state = getStageState(stage.id);
          return (
            <React.Fragment key={stage.id}>
              <button
                type="button"
                onClick={() => setActivePage(stage.id)}
                className={`flex items-center space-x-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-bold transition-all whitespace-nowrap cursor-pointer ${
                  isCurrent
                    ? 'bg-[#064C42] text-white shadow-xs'
                    : state === 'completed'
                    ? 'bg-[#E6F2E7] text-[#064C42] hover:bg-[#D4EBD6]'
                    : state === 'failed'
                    ? 'bg-red-50 text-red-700 border border-red-200 hover:bg-red-100'
                    : 'bg-white text-gray-500 border border-[#E2DFD2] hover:text-[#064C42] hover:border-[#064C42]/40'
                }`}
                title={`${stage.label} (${state.replace('_', ' ')})`}
              >
                {state === 'completed' && !isCurrent && <CheckCircle2 className="w-3.5 h-3.5 text-[#0B6257] shrink-0" />}
                {state === 'completed' && isCurrent && <CheckCircle2 className="w-3.5 h-3.5 text-[#FFF2A8] shrink-0" />}
                {state === 'in_progress' && isCurrent && <Loader2 className={`w-3.5 h-3.5 text-[#FFF2A8] shrink-0 ${isLoading ? 'animate-spin' : ''}`} />}
                {state === 'failed' && <XCircle className="w-3.5 h-3.5 text-red-600 shrink-0" />}
                {state === 'pending' && !isCurrent && <Circle className="w-3 h-3 text-gray-300 shrink-0" />}
                <span className="hidden xl:inline">{stage.label}</span>
                <span className="xl:hidden">{stage.shortLabel}</span>
              </button>
              {idx < STAGES.length - 1 && (
                <span className="text-[#C4C0B0] text-xs font-bold select-none">›</span>
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
};
