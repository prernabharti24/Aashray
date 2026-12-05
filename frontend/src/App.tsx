import React from 'react';
import { useShelter } from './context/ShelterContext';
import { Navbar } from './components/layout/Navbar';
import { Footer } from './components/layout/Footer';
import { HomePage } from './components/home/HomePage';
import { DashboardPage } from './components/dashboard/DashboardPage';
import { UserDashboardPage } from './components/workspace/UserDashboardPage';
import { DesignPage } from './components/design/DesignPage';
import { SimulationPage } from './components/simulation/SimulationPage';
import { ResultsPage } from './components/results/ResultsPage';
import { OnboardingWizard } from './components/onboarding/OnboardingWizard';
import { ComparisonModal } from './components/comparison/ComparisonModal';
import { ReportModal } from './components/report/ReportModal';
import { LoginPage } from './components/auth/LoginPage';

interface ErrorBoundaryProps {
  children: React.ReactNode;
  resetKey?: string;
  onResetToDesign?: () => void;
}

interface ErrorBoundaryState {
  hasError: boolean;
  errorMessage: string;
}

class PageErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, errorMessage: '' };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      errorMessage: error?.message || 'Unexpected rendering failure in this AASHRAY view.',
    };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    console.error('AASHRAY UI ErrorBoundary caught error:', error, info);
  }

  componentDidUpdate(prevProps: ErrorBoundaryProps) {
    if (this.state.hasError && prevProps.resetKey !== this.props.resetKey) {
      this.setState({ hasError: false, errorMessage: '' });
    }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="max-w-3xl mx-auto px-4 py-12">
          <div className="bg-white rounded-3xl border border-red-200 p-8 shadow-sm space-y-4">
            <h2 className="text-xl font-bold text-red-900">
              Unable to Render This Section
            </h2>
            <p className="text-sm text-gray-700">
              A runtime UI error occurred while switching views. Your shelter configuration and database records remain preserved.
            </p>
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 font-mono text-xs text-red-800 break-all">
              {this.state.errorMessage}
            </div>
            <div className="flex flex-wrap gap-3 pt-2">
              <button
                type="button"
                onClick={() => this.setState({ hasError: false, errorMessage: '' })}
                className="px-4 py-2 rounded-xl border border-[#D5D3C5] bg-[#FAF8F2] hover:bg-white text-xs font-bold text-forest cursor-pointer"
              >
                Retry Current View
              </button>
              {this.props.onResetToDesign && (
                <button
                  type="button"
                  onClick={() => {
                    this.setState({ hasError: false, errorMessage: '' });
                    this.props.onResetToDesign?.();
                  }}
                  className="px-4 py-2 rounded-xl bg-forest hover:bg-teal-dark text-white text-xs font-bold cursor-pointer"
                >
                  Return to Design Studio
                </button>
              )}
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export const AppContent: React.FC = () => {
  const { activePage, setActivePage } = useShelter();

  // On the login page we render a clean, full-screen auth layout —
  // the Navbar, Footer, and global modals are intentionally hidden.
  if (activePage === 'login') {
    return (
      <PageErrorBoundary resetKey={activePage} onResetToDesign={() => setActivePage('home')}>
        <LoginPage />
      </PageErrorBoundary>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-cream text-[#1A2E2B] selection:bg-mint selection:text-forest">
      <Navbar />

      <main className="flex-1">
        <PageErrorBoundary resetKey={activePage} onResetToDesign={() => setActivePage('design')}>
          {activePage === 'home' && <HomePage />}
          {activePage === 'dashboard' && <DashboardPage />}
          {activePage === 'workspace' && <UserDashboardPage />}
          {activePage === 'design' && <DesignPage />}
          {activePage === 'simulation' && <SimulationPage />}
          {activePage === 'results' && <ResultsPage />}
          {/* {activePage === 'about' && <AboutPage />} */}
        </PageErrorBoundary>
      </main>

      <Footer />

      {/* Global Modals & Wizards */}
      <PageErrorBoundary resetKey={`modals-${activePage}`}>
        <OnboardingWizard />
        <ComparisonModal />
        <ReportModal />
      </PageErrorBoundary>
    </div>
  );
};

export default function App() {
  return (
    <PageErrorBoundary>
      <AppContent />
    </PageErrorBoundary>
  );
}
