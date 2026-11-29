import React, { useEffect, useState, useCallback } from 'react';
import { useShelter } from '../../context/ShelterContext';
import {
  User,
  Folder,
  CheckCircle2,
  Clock,
  Activity,
  ArrowRight,
  RefreshCw,
  PlusCircle,
  Thermometer,
  MapPin,
  Layers,
  Calendar,
  BarChart2,
  AlertCircle,
  LogIn,
  CheckSquare
} from 'lucide-react';
import {
  fetchUserDashboardApi,
  fetchArchitectProjectsApi,
  updateArchitectProjectStatusApi,
  deleteArchitectProjectApi,
  type UserDashboardData
} from '../../services/api';
import type { ProjectSummary } from '../../types';

// ─── Helper: format a date string to a human-readable relative time ──────────
function relativeTime(dateStr?: string): string {
  if (!dateStr) return 'Unknown';
  const d = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - d.getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return 'Just now';
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 30) return `${days}d ago`;
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}

// ─── Stat Card ───────────────────────────────────────────────────────────────
function StatCard({
  icon: Icon,
  value,
  label,
  color,
  onClick
}: {
  icon: React.ElementType;
  value: number;
  label: string;
  color: string;
  onClick?: () => void;
}) {
  return (
    <div
      onClick={onClick}
      className={`bg-white rounded-2xl p-5 border border-[#E2DFD2] shadow-sm flex flex-col gap-3 ${
        onClick ? 'cursor-pointer hover:shadow-md hover:border-forest/40 transition-all' : ''
      }`}
    >
      <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${color}`}>
        <Icon className="w-5 h-5" />
      </div>
      <div>
        <div className="text-3xl font-extrabold text-forest font-mono">{value}</div>
        <div className="text-xs font-semibold text-gray-500 uppercase tracking-wider mt-0.5">{label}</div>
      </div>
    </div>
  );
}

// ─── Project Card ─────────────────────────────────────────────────────────────
function ProjectCard({
  project,
  onLoad,
  onMarkComplete,
  onDelete
}: {
  project: ProjectSummary;
  onLoad: (p: ProjectSummary) => void;
  onMarkComplete?: (id: string) => void;
  onDelete?: (id: string) => void;
}) {
  const isCompleted = project.status === 'completed';

  return (
    <div className="bg-white rounded-2xl border border-[#E2DFD2] shadow-sm hover:shadow-md hover:border-forest/30 transition-all p-5 flex flex-col gap-4">
      {/* Header */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span
              className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                isCompleted
                  ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                  : 'bg-solar/30 text-earth border border-solar'
              }`}
            >
              {isCompleted ? <CheckCircle2 className="w-3 h-3" /> : <Activity className="w-3 h-3" />}
              {isCompleted ? 'Completed' : 'In Progress'}
            </span>
            <span className="text-[10px] text-gray-400 font-medium bg-gray-50 px-2 py-0.5 rounded-full border border-gray-100">
              {project.shelter_type}
            </span>
          </div>
          <h3 className="text-base font-bold text-forest truncate">{project.name}</h3>
        </div>
      </div>

      {/* Meta info */}
      <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs text-gray-500">
        <div className="flex items-center gap-1.5">
          <MapPin className="w-3.5 h-3.5 text-forest/60 shrink-0" />
          <span className="truncate">{project.location_name || project.location_id}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <Layers className="w-3.5 h-3.5 text-forest/60 shrink-0" />
          <span className="truncate">{project.wall_material_name || project.wall_material_id}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <Thermometer className="w-3.5 h-3.5 text-forest/60 shrink-0" />
          <span>
            {project.has_simulation && project.comfort_verdict
              ? project.comfort_verdict.split('—')[0].trim()
              : 'Not simulated'}
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <Calendar className="w-3.5 h-3.5 text-forest/60 shrink-0" />
          <span>{relativeTime(project.updated_at)}</span>
        </div>
      </div>

      {/* Simulation badge */}
      {project.has_simulation && project.temp_at_2am !== undefined && (
        <div className="bg-[#F5F7F5] rounded-xl px-3 py-2 flex items-center justify-between text-xs">
          <span className="text-gray-500 font-medium">2 AM Indoor Temp</span>
          <span className="font-bold text-forest font-mono">{project.temp_at_2am.toFixed(1)}°C</span>
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-2 pt-1 border-t border-[#F0EFE6]">
        <button
          onClick={() => onLoad(project)}
          className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-forest hover:bg-teal-700 text-white font-semibold text-xs transition-all active:scale-95 cursor-pointer"
        >
          <span>Open Project</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
        {!isCompleted && onMarkComplete && (
          <button
            onClick={() => onMarkComplete(project.id)}
            className="flex items-center gap-1 py-2 px-3 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-200 font-semibold text-xs transition-all active:scale-95 cursor-pointer"
            title="Mark as completed"
          >
            <CheckSquare className="w-3.5 h-3.5" />
          </button>
        )}
        {onDelete && (
          <button
            onClick={() => onDelete(project.id)}
            className="flex items-center gap-1 py-2 px-2.5 rounded-xl bg-red-50 hover:bg-red-100 text-red-500 border border-red-100 font-semibold text-xs transition-all active:scale-95 cursor-pointer"
            title="Delete project"
          >
            ×
          </button>
        )}
      </div>
    </div>
  );
}

// ─── Activity Timeline Item ───────────────────────────────────────────────────
function ActivityItem({ project, onClick }: { project: ProjectSummary; onClick: () => void }) {
  const isCompleted = project.status === 'completed';
  return (
    <button
      onClick={onClick}
      className="w-full flex items-start gap-3 p-3 rounded-xl hover:bg-[#F5F7F5] transition-colors text-left cursor-pointer"
    >
      <div
        className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 mt-0.5 ${
          isCompleted ? 'bg-emerald-100 text-emerald-600' : 'bg-solar/30 text-earth'
        }`}
      >
        {isCompleted ? <CheckCircle2 className="w-4 h-4" /> : <Activity className="w-4 h-4" />}
      </div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between gap-2">
          <span className="text-sm font-semibold text-forest truncate">{project.name}</span>
          <span className="text-[11px] text-gray-400 shrink-0">{relativeTime(project.updated_at)}</span>
        </div>
        <div className="text-xs text-gray-500 mt-0.5">
          {project.location_name || project.location_id} · {project.shelter_type}
          {project.has_simulation ? ' · Simulated ✓' : ''}
        </div>
      </div>
    </button>
  );
}

// ─── Empty State ─────────────────────────────────────────────────────────────
function EmptyState({ icon: Icon, title, subtitle, action }: {
  icon: React.ElementType;
  title: string;
  subtitle: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center py-12 px-4 text-center">
      <div className="w-14 h-14 rounded-2xl bg-[#F5F3EE] text-gray-400 flex items-center justify-center mb-4">
        <Icon className="w-7 h-7" />
      </div>
      <h4 className="text-sm font-bold text-gray-600 mb-1">{title}</h4>
      <p className="text-xs text-gray-400 max-w-xs">{subtitle}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

// ─── Main Page Component ──────────────────────────────────────────────────────
export const UserDashboardPage: React.FC = () => {
  const { currentUser, authToken, loadProject, setActivePage, setIsOnboardingOpen } = useShelter();

  const [dashboard, setDashboard] = useState<UserDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'active' | 'completed' | 'activity'>('active');

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchUserDashboardApi();
      setDashboard(data);
    } catch (e: any) {
      setError(e.message || 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (authToken) loadDashboard();
    else setLoading(false);
  }, [authToken, loadDashboard]);

  const handleLoadProject = async (project: ProjectSummary) => {
    try {
      await loadProject(project.id);
      setActivePage('dashboard');
    } catch (e: any) {
      alert(`Could not open project: ${e.message}`);
    }
  };

  const handleMarkComplete = async (projectId: string) => {
    try {
      await updateArchitectProjectStatusApi(projectId, 'completed');
      await loadDashboard();
    } catch (e: any) {
      alert(`Error: ${e.message}`);
    }
  };

  const handleDelete = async (projectId: string) => {
    if (!confirm('Are you sure you want to delete this project? This cannot be undone.')) return;
    try {
      await deleteArchitectProjectApi(projectId);
      await loadDashboard();
    } catch (e: any) {
      alert(`Error: ${e.message}`);
    }
  };

  // ── Not logged in ──────────────────────────────────────────────────────────
  if (!authToken || !currentUser) {
    return (
      <div className="max-w-2xl mx-auto px-4 py-24 text-center">
        <div className="w-16 h-16 rounded-2xl bg-forest/10 text-forest flex items-center justify-center mx-auto mb-6">
          <User className="w-8 h-8" />
        </div>
        <h2 className="text-2xl font-extrabold text-forest mb-3">My Dashboard</h2>
        <p className="text-gray-500 mb-8">
          Log in to view your personal project workspace, track your shelter designs, and monitor simulation results.
        </p>
        <button
          onClick={() => setActivePage('login')}
          className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-forest hover:bg-teal-700 text-white font-bold shadow-md transition-all active:scale-95"
        >
          <LogIn className="w-5 h-5" />
          Log In to Continue
        </button>
      </div>
    );
  }

  // ── Loading ────────────────────────────────────────────────────────────────
  if (loading) {
    return (
      <div className="max-w-6xl mx-auto px-4 py-16 flex flex-col items-center gap-4">
        <div className="w-10 h-10 border-4 border-forest/20 border-t-forest rounded-full animate-spin" />
        <p className="text-sm text-gray-500 font-medium">Loading your dashboard…</p>
      </div>
    );
  }

  // ── Error ──────────────────────────────────────────────────────────────────
  if (error) {
    return (
      <div className="max-w-2xl mx-auto px-4 py-16 text-center">
        <div className="w-14 h-14 rounded-2xl bg-red-50 text-red-500 flex items-center justify-center mx-auto mb-4">
          <AlertCircle className="w-7 h-7" />
        </div>
        <h3 className="text-lg font-bold text-gray-700 mb-2">Could not load dashboard</h3>
        <p className="text-sm text-gray-500 mb-6">{error}</p>
        <button
          onClick={loadDashboard}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-forest text-white font-semibold text-sm transition-all active:scale-95 hover:bg-teal-700"
        >
          <RefreshCw className="w-4 h-4" /> Retry
        </button>
      </div>
    );
  }

  if (!dashboard) return null;

  const { statistics, active_projects, completed_projects, recent_activity } = dashboard;
  const displayName = dashboard.user.name || currentUser.name;

  // ── Tab content ────────────────────────────────────────────────────────────
  const tabProjects =
    activeTab === 'active'
      ? active_projects
      : activeTab === 'completed'
      ? completed_projects
      : recent_activity;

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">

      {/* ── Page Header ─────────────────────────────────────────────────── */}
      <div className="bg-white rounded-3xl p-6 sm:p-8 border border-[#E2DFD2] shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="w-14 h-14 rounded-2xl bg-forest text-white flex items-center justify-center text-2xl font-extrabold shadow-md shrink-0">
              {displayName.charAt(0).toUpperCase()}
            </div>
            <div>
              <div className="text-[11px] font-bold text-earth uppercase tracking-widest bg-solar/30 px-2.5 py-0.5 rounded-full border border-solar inline-block mb-1">
                Personal Workspace
              </div>
              <h1 className="text-2xl font-extrabold text-forest">
                Welcome back, {displayName.split(' ')[0]}!
              </h1>
              <p className="text-xs text-gray-500 mt-0.5">
                {dashboard.user.email} · {dashboard.user.role}
                {dashboard.user.member_since && (
                  <span> · Member since {new Date(dashboard.user.member_since).getFullYear()}</span>
                )}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={() => { setIsOnboardingOpen(true); setActivePage('dashboard'); }}
              className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-forest hover:bg-teal-700 text-white font-semibold text-xs shadow-md transition-all active:scale-95"
            >
              <PlusCircle className="w-4 h-4" />
              New Project
            </button>
            <button
              onClick={loadDashboard}
              className="flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-[#FAF9F5] hover:bg-white text-forest border border-[#D5D3C5] font-semibold text-xs transition-all active:scale-95"
              title="Refresh dashboard"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* ── Statistics ──────────────────────────────────────────────────── */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          icon={Folder}
          value={statistics.total_projects}
          label="Total Projects"
          color="bg-mint text-forest"
          onClick={() => setActiveTab('active')}
        />
        <StatCard
          icon={Activity}
          value={statistics.active_projects}
          label="Active Projects"
          color="bg-solar/40 text-earth"
          onClick={() => setActiveTab('active')}
        />
        <StatCard
          icon={CheckCircle2}
          value={statistics.completed_projects}
          label="Completed"
          color="bg-emerald-100 text-emerald-700"
          onClick={() => setActiveTab('completed')}
        />
        <StatCard
          icon={BarChart2}
          value={statistics.recent_activity_count}
          label="Recent Updates"
          color="bg-blue-50 text-blue-700"
          onClick={() => setActiveTab('activity')}
        />
      </div>

      {/* ── Tab Navigation ──────────────────────────────────────────────── */}
      <div className="bg-white rounded-3xl border border-[#E2DFD2] shadow-sm overflow-hidden">

        {/* Tab bar */}
        <div className="flex border-b border-[#E2DFD2] bg-[#FAFAF7]">
          {([
            { key: 'active',    icon: Activity,     label: 'My Projects',     count: statistics.active_projects },
            { key: 'completed', icon: CheckCircle2, label: 'Completed',       count: statistics.completed_projects },
            { key: 'activity',  icon: Clock,        label: 'Recent Activity', count: statistics.recent_activity_count }
          ] as const).map(tab => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.key;
            return (
              <button
                key={tab.key}
                onClick={() => setActiveTab(tab.key)}
                className={`flex items-center gap-2 px-5 py-4 text-sm font-semibold transition-all border-b-2 ${
                  isActive
                    ? 'border-forest text-forest bg-white'
                    : 'border-transparent text-gray-500 hover:text-forest hover:bg-white/60'
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{tab.label}</span>
                <span
                  className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${
                    isActive ? 'bg-forest text-white' : 'bg-gray-100 text-gray-500'
                  }`}
                >
                  {tab.count}
                </span>
              </button>
            );
          })}
        </div>

        {/* Tab content */}
        <div className="p-6">

          {/* ── Active / Completed Projects grid ───────────────────────── */}
          {activeTab !== 'activity' && (
            <>
              {tabProjects.length === 0 ? (
                <EmptyState
                  icon={activeTab === 'active' ? Folder : CheckCircle2}
                  title={activeTab === 'active' ? 'No active projects yet' : 'No completed projects yet'}
                  subtitle={
                    activeTab === 'active'
                      ? 'Start a new shelter design project using the wizard.'
                      : 'Mark your in-progress projects as complete when done.'
                  }
                  action={
                    activeTab === 'active' ? (
                      <button
                        onClick={() => { setIsOnboardingOpen(true); setActivePage('dashboard'); }}
                        className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-forest text-white font-semibold text-sm transition-all active:scale-95 hover:bg-teal-700"
                      >
                        <PlusCircle className="w-4 h-4" /> Start New Design
                      </button>
                    ) : undefined
                  }
                />
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {tabProjects.map(project => (
                    <ProjectCard
                      key={project.id}
                      project={project}
                      onLoad={handleLoadProject}
                      onMarkComplete={activeTab === 'active' ? handleMarkComplete : undefined}
                      onDelete={handleDelete}
                    />
                  ))}
                </div>
              )}
            </>
          )}

          {/* ── Recent Activity timeline ───────────────────────────────── */}
          {activeTab === 'activity' && (
            <>
              {recent_activity.length === 0 ? (
                <EmptyState
                  icon={Clock}
                  title="No recent activity"
                  subtitle="Your project activity will appear here as you work on designs and run simulations."
                />
              ) : (
                <div className="divide-y divide-[#F0EFE6]">
                  {recent_activity.map(project => (
                    <div key={project.id} className="py-1">
                      <ActivityItem
                        project={project}
                        onClick={() => handleLoadProject(project)}
                      />
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>

      {/* ── Quick Links ─────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {[
          {
            icon: Layers,
            color: 'bg-mint text-forest',
            title: '3D Design Studio',
            desc: 'Configure shelter dimensions, materials, and orientation.',
            action: () => setActivePage('design'),
            label: 'Open Studio'
          },
          {
            icon: Thermometer,
            color: 'bg-blue-50 text-blue-700',
            title: 'Thermal Solver',
            desc: 'Run 24-hour diurnal simulation for your current design.',
            action: () => setActivePage('simulation'),
            label: 'Run Simulation'
          },
          {
            icon: BarChart2,
            color: 'bg-solar/30 text-earth',
            title: 'Simulation Results',
            desc: 'View temperature curves, heat-loss breakdown, and design advice.',
            action: () => setActivePage('results'),
            label: 'View Results'
          }
        ].map(card => {
          const Icon = card.icon;
          return (
            <div key={card.title} className="bg-white rounded-2xl border border-[#E2DFD2] shadow-sm p-5 flex flex-col gap-3">
              <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${card.color}`}>
                <Icon className="w-5 h-5" />
              </div>
              <div>
                <h4 className="text-sm font-bold text-forest">{card.title}</h4>
                <p className="text-xs text-gray-500 mt-0.5 leading-relaxed">{card.desc}</p>
              </div>
              <button
                onClick={card.action}
                className="mt-auto flex items-center gap-1.5 text-xs font-bold text-forest hover:text-teal-700 transition-colors"
              >
                {card.label} <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          );
        })}
      </div>

    </div>
  );
};
