import React from 'react';
import { Lock, LogIn, UserPlus, ShieldCheck, Loader2, ArrowLeft } from 'lucide-react';
import { useShelter } from '../../context/ShelterContext';

interface ProtectedRouteProps {
  pageId: string;
  children: React.ReactNode;
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ pageId, children }) => {
  const {
    currentUser,
    authToken,
    isAuthChecking,
    openAuthScreen,
    setActivePage,
  } = useShelter();

  if (isAuthChecking) {
    return (
      <div className="min-h-[60vh] flex flex-col items-center justify-center px-4 text-center space-y-3 bg-[#FAF8F2]">
        <Loader2 className="w-8 h-8 text-[#064C42] animate-spin" />
        <p className="text-sm font-semibold text-[#064C42]">
          Verifying your AASHRAY session...
        </p>
      </div>
    );
  }

  if (!authToken || !currentUser) {
    return (
      <div className="min-h-[72vh] flex items-center justify-center px-4 py-12 bg-[#FAF8F2]">
        <div className="max-w-lg w-full bg-white rounded-3xl border border-[#DFDCCE] shadow-lg overflow-hidden">
          <div className="bg-[#064C42] px-6 py-5 text-white flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="w-10 h-10 rounded-xl bg-[#0B6257] border border-white/15 flex items-center justify-center">
                <Lock className="w-5 h-5 text-[#FFF2A8]" />
              </div>
              <div>
                <div className="text-[11px] font-bold uppercase tracking-widest text-[#FFF2A8]">
                  AASHRAY · Protected Workspace
                </div>
                <div className="text-sm font-semibold text-white/90">
                  Authentication Required
                </div>
              </div>
            </div>
            <ShieldCheck className="w-5 h-5 text-[#A7F3D0]" />
          </div>

          <div className="p-6 sm:p-8 space-y-5">
            <div className="space-y-2">
              <h1 className="text-xl sm:text-2xl font-extrabold text-[#064C42] tracking-tight">
                Sign in to access your AASHRAY workspace.
              </h1>
              <p className="text-sm text-gray-600 leading-relaxed">
                Create an account or log in to design climate-adaptive shelters.
              </p>
            </div>

            <div className="flex flex-col sm:flex-row gap-3 pt-1">
              <button
                type="button"
                onClick={() => openAuthScreen('login', pageId)}
                className="flex-1 inline-flex items-center justify-center space-x-2 px-5 py-3 rounded-xl bg-[#064C42] hover:bg-[#0B6257] text-white text-sm font-bold shadow-sm transition-all cursor-pointer"
              >
                <LogIn className="w-4 h-4" />
                <span>Login</span>
              </button>
              <button
                type="button"
                onClick={() => openAuthScreen('signup', pageId)}
                className="flex-1 inline-flex items-center justify-center space-x-2 px-5 py-3 rounded-xl bg-[#9A4E16] hover:bg-[#7F3F11] text-white text-sm font-bold shadow-sm transition-all cursor-pointer"
              >
                <UserPlus className="w-4 h-4" />
                <span>Create Account</span>
              </button>
            </div>

            <div className="pt-3 border-t border-[#ECE9DC] flex items-center justify-between text-xs text-gray-500">
              <button
                type="button"
                onClick={() => setActivePage('home')}
                className="inline-flex items-center space-x-1.5 font-semibold text-[#0B6257] hover:text-[#064C42] cursor-pointer"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>Back to Home</span>
              </button>
              <span className="font-mono text-[11px] text-gray-400">
                Requested: /{pageId}
              </span>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return <>{children}</>;
};
