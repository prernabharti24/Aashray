import React, { useState, useEffect } from 'react';
import { useShelter } from '../../context/ShelterContext';
import {
  Home,
  Compass,
  Thermometer,
  BarChart2,
  LogIn,
  LogOut,
  LayoutDashboard,
  User,
  Menu,
  X
} from 'lucide-react';
import { LiveWeatherIndicator } from './LiveWeatherIndicator';

export const Navbar: React.FC = () => {
  const { activePage, setActivePage, hasSimulated, currentUser, logout, openAuthScreen } = useShelter();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  // Close mobile menu on page switch or window resize
  useEffect(() => {
    setIsMobileMenuOpen(false);
  }, [activePage]);

  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth >= 1024) {
        setIsMobileMenuOpen(false);
      }
    };
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const navItems = [
    { id: 'home', label: 'Home', icon: Home },
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'design', label: 'Design', icon: Compass },
    { id: 'simulation', label: 'Simulation', icon: Thermometer },
    { id: 'results', label: 'Results', icon: BarChart2, highlight: hasSimulated },
    // { id: 'about', label: 'About', icon: Info },
  ];

  return (
    <header className="sticky top-0 z-40 bg-white/95 backdrop-blur-md border-b border-[#E2DFD2] shadow-xs">
      <div className="w-full max-w-[1600px] mx-auto px-3 sm:px-4 lg:px-6 xl:px-8">
        <div className="flex items-center justify-between h-16 sm:h-20 gap-2 lg:gap-3 xl:gap-4">
          
          {/* Logo & Brand Meaning */}
          <div 
            onClick={() => setActivePage('home')}
            className="flex items-center space-x-2 sm:space-x-3 cursor-pointer group select-none shrink-0"
          >
            <div className="w-9 h-9 sm:w-10 sm:h-10 lg:w-11 lg:h-11 rounded-xl bg-forest flex items-center justify-center text-white shadow-md group-hover:bg-teal-dark transition-colors duration-200 shrink-0">
              <span className="text-xl sm:text-2xl font-bold font-mono tracking-tighter">आ</span>
            </div>
            <div className="shrink-0">
              <div className="flex items-baseline space-x-2">
                <span className="text-xl sm:text-2xl font-extrabold tracking-tight text-forest group-hover:text-teal-dark font-sans transition-colors">
                  AASHRAY
                </span>
              </div>
              <p className="text-[10px] sm:text-xs font-medium text-earth tracking-wide hidden sm:block">
                Mitti Se Mausam Tak
              </p>
            </div>
          </div>

          {/* Nav Links (Desktop & Laptop screens >= 1024px) */}
          <nav className="hidden lg:flex items-center space-x-0.5 xl:space-x-1.5 2xl:space-x-2 shrink-0">
            {navItems.map(item => {
              const Icon = item.icon;
              const isActive = activePage === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActivePage(item.id)}
                  className={`flex items-center space-x-1 xl:space-x-1.5 px-2 py-1.5 lg:px-2.5 lg:py-2 xl:px-3 rounded-lg text-xs lg:text-[13px] xl:text-sm font-semibold transition-all duration-150 whitespace-nowrap cursor-pointer ${
                    isActive
                      ? 'bg-forest text-white shadow-xs'
                      : 'text-[#3E504A] hover:bg-[#F0EFE6] hover:text-forest'
                  }`}
                >
                  <Icon className={`w-3.5 h-3.5 xl:w-4 xl:h-4 shrink-0 ${isActive ? 'text-solar' : 'text-[#718096]'}`} />
                  <span>{item.label}</span>
                  {item.highlight && (
                    <span className="w-1.5 h-1.5 xl:w-2 xl:h-2 rounded-full bg-leaf animate-pulse ml-0.5 shrink-0" />
                  )}
                </button>
              );
            })}
          </nav>

          {/* Right Section: Live Weather & Auth Controls */}
          <div className="flex items-center space-x-1.5 sm:space-x-2 xl:space-x-3 shrink-0">
            {/* Weather Widget */}
            <div className="shrink-0">
              <LiveWeatherIndicator />
            </div>

            {currentUser ? (
              /* ── Logged-in state: Username + Logout button aligned horizontally ── */
              <div className="flex items-center space-x-1.5 sm:space-x-2 shrink-0">
                <button
                  onClick={() => setActivePage('workspace')}
                  className={`flex items-center space-x-1.5 px-2.5 sm:px-3 py-1.5 sm:py-2 rounded-xl font-semibold text-xs sm:text-sm transition-all duration-200 active:scale-95 shrink-0 cursor-pointer ${
                    activePage === 'workspace'
                      ? 'bg-forest text-white shadow-md'
                      : 'bg-[#F0EFE6] hover:bg-mint text-forest border border-[#C8E6C9]'
                  }`}
                  title={`My Dashboard — ${currentUser.name}`}
                >
                  <User className="w-3.5 h-3.5 sm:w-4 sm:h-4 shrink-0" />
                  <span className="hidden sm:inline max-w-[70px] md:max-w-[90px] xl:max-w-[120px] truncate">
                    {currentUser.name}
                  </span>
                </button>
                <button
                  onClick={logout}
                  className="flex items-center space-x-1 sm:space-x-1.5 px-2.5 sm:px-3 py-1.5 sm:py-2 rounded-xl bg-[#FEF3F2] hover:bg-red-50 text-red-600 border border-red-200 font-semibold text-xs sm:text-sm transition-all duration-200 active:scale-95 shrink-0 cursor-pointer"
                  title="Logout"
                >
                  <LogOut className="w-3.5 h-3.5 sm:w-4 sm:h-4 shrink-0" />
                  <span className="hidden sm:inline">Logout</span>
                </button>
              </div>
            ) : (
              /* ── Logged-out state: show Login & Sign Up buttons ── */
              <div className="flex items-center space-x-1.5 shrink-0">
                <button
                  onClick={() => openAuthScreen('login')}
                  className="flex items-center space-x-1.5 px-3 sm:px-3.5 py-1.5 sm:py-2 rounded-xl bg-[#075C55] hover:bg-teal-dark text-white font-semibold text-xs sm:text-sm shadow-md hover:shadow-lg transition-all duration-200 active:scale-95 shrink-0 cursor-pointer"
                  title="Login"
                >
                  <LogIn className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-white shrink-0" />
                  <span className="hidden sm:inline">Login</span>
                </button>
                <button
                  onClick={() => openAuthScreen('signup')}
                  className="hidden sm:inline-flex items-center px-3 py-1.5 sm:py-2 rounded-xl border border-[#D5D3C5] bg-[#FAF8F2] hover:bg-white text-[#064C42] font-semibold text-xs sm:text-sm transition-all duration-200 cursor-pointer"
                  title="Create Account"
                >
                  Sign Up
                </button>
              </div>
            )}

            {/* Mobile / Tablet Menu Toggle Button (< 1024px) */}
            <button
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
              className="lg:hidden p-2 rounded-xl text-forest hover:bg-[#F0EFE6] border border-[#E2DFD2] transition-colors cursor-pointer shrink-0"
              aria-label="Toggle menu"
              title="Menu"
            >
              {isMobileMenuOpen ? (
                <X className="w-5 h-5" />
              ) : (
                <Menu className="w-5 h-5" />
              )}
            </button>
          </div>

        </div>
      </div>
      
      {/* Mobile / Tablet Dropdown Menu (< 1024px) */}
      {isMobileMenuOpen && (
        <div className="lg:hidden border-t border-[#E2DFD2] bg-white/98 backdrop-blur-md px-4 py-3 shadow-md space-y-2 animate-in fade-in slide-in-from-top-2 duration-150">
          <div className="grid grid-cols-2 gap-1.5">
            {navItems.map(item => {
              const Icon = item.icon;
              const isActive = activePage === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    setActivePage(item.id);
                    setIsMobileMenuOpen(false);
                  }}
                  className={`flex items-center space-x-2 px-3 py-2.5 rounded-xl text-xs font-semibold transition-all ${
                    isActive
                      ? 'bg-forest text-white shadow-xs'
                      : 'text-[#3E504A] hover:bg-[#F0EFE6] hover:text-forest'
                  }`}
                >
                  <Icon className={`w-4 h-4 shrink-0 ${isActive ? 'text-solar' : 'text-[#718096]'}`} />
                  <span className="truncate">{item.label}</span>
                  {item.highlight && (
                    <span className="w-1.5 h-1.5 rounded-full bg-leaf animate-pulse ml-auto shrink-0" />
                  )}
                </button>
              );
            })}
          </div>

          {/* User info & Logout in mobile menu on small screens */}
          <div className="pt-2 border-t border-[#F0EFE6] sm:hidden">
            {currentUser ? (
              <div className="flex items-center justify-between gap-2">
                <button
                  onClick={() => {
                    setActivePage('workspace');
                    setIsMobileMenuOpen(false);
                  }}
                  className="flex items-center space-x-2 px-3 py-2 rounded-xl bg-[#F0EFE6] hover:bg-mint text-forest border border-[#C8E6C9] font-semibold text-xs flex-1 truncate"
                >
                  <User className="w-4 h-4 shrink-0" />
                  <span className="truncate">{currentUser.name}</span>
                </button>
                <button
                  onClick={() => {
                    logout();
                    setIsMobileMenuOpen(false);
                  }}
                  className="flex items-center space-x-1 px-3 py-2 rounded-xl bg-[#FEF3F2] hover:bg-red-50 text-red-600 border border-red-200 font-semibold text-xs shrink-0"
                >
                  <LogOut className="w-4 h-4 shrink-0" />
                  <span>Logout</span>
                </button>
              </div>
            ) : (
              <button
                onClick={() => {
                  setActivePage('login');
                  setIsMobileMenuOpen(false);
                }}
                className="w-full flex items-center justify-center space-x-2 px-4 py-2.5 rounded-xl bg-[#075C55] hover:bg-teal-dark text-white font-semibold text-xs shadow-xs"
              >
                <LogIn className="w-4 h-4 text-white shrink-0" />
                <span>Login</span>
              </button>
            )}
          </div>
        </div>
      )}

      {/* Mobile bottom navigation bar (< 768px) for quick access */}
      <div className="md:hidden border-t border-[#E8E6DB] bg-[#FDFCFA] px-2 py-1 flex justify-around">
        {navItems.map(item => {
          const Icon = item.icon;
          const isActive = activePage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setActivePage(item.id)}
              className={`flex flex-col items-center py-1 px-2 text-xs font-medium rounded-md ${
                isActive ? 'text-forest font-bold' : 'text-gray-500'
              }`}
            >
              <Icon className={`w-4 h-4 ${isActive ? 'text-forest' : 'text-gray-400'}`} />
              <span>{item.label}</span>
            </button>
          );
        })}
        {currentUser && (
          <button
            onClick={() => setActivePage('workspace')}
            className={`flex flex-col items-center py-1 px-2 text-xs font-medium rounded-md ${
              activePage === 'workspace' ? 'text-forest font-bold' : 'text-gray-500'
            }`}
          >
            <User className={`w-4 h-4 ${activePage === 'workspace' ? 'text-forest' : 'text-gray-400'}`} />
            <span>Mine</span>
          </button>
        )}
      </div>
    </header>
  );
};
