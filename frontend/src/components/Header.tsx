import React from 'react';
import { Link } from 'react-router-dom';
import {
  Bell,
  CheckCircle2,
  AlertTriangle,
  RotateCw,
  Building2,
  Menu,
  LogOut,
  LogIn,
} from 'lucide-react';
import { HealthCheckResult } from '../services/api';
import { useAuth } from '../context/AuthContext';

interface HeaderProps {
  health: HealthCheckResult | null;
  isLoadingHealth: boolean;
  onRefreshHealth: () => void;
  onOpenHealthModal: () => void;
  onToggleMobileMenu: () => void;
  activeAnomalyCount?: number;
}

export const Header: React.FC<HeaderProps> = ({
  health,
  isLoadingHealth,
  onRefreshHealth,
  onOpenHealthModal,
  onToggleMobileMenu,
  activeAnomalyCount,
}) => {
  const isOnline = health?.isOnline ?? false;
  const { user, isAuthenticated, isDemoMode, logout } = useAuth();

  const initials = user?.full_name
    ? user.full_name
        .split(' ')
        .slice(0, 2)
        .map((w) => w[0]?.toUpperCase() || '')
        .join('')
    : 'GU';

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-30 shadow-xs">
      {/* Top Gov Banner Strip */}
      <div className="bg-gov-navy px-4 sm:px-6 py-1 text-xs text-slate-300 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-white tracking-wide">
            GOVERNMENT OF INDIA
          </span>
          <span className="text-slate-500 hidden sm:inline">|</span>
          <span className="text-slate-300 hidden sm:inline">
            Ministry of Statistics and Programme Implementation (MoSPI)
          </span>
        </div>
        <div className="hidden md:flex items-center gap-3 text-xs">
          <span className="bg-gov-saffron text-slate-900 font-bold px-2 py-0.5 rounded text-[10px] tracking-wide uppercase">
            SIH 2026
          </span>
          <span className="text-slate-300 font-medium">
            Problem Statement ID: <strong className="text-white">26102</strong>
          </span>
        </div>
      </div>

      {/* Main Header Bar */}
      <div className="px-4 sm:px-6 py-3 flex items-center justify-between gap-2">
        {/* Left: Mobile Menu + Constituency Context */}
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onToggleMobileMenu}
            aria-label="Toggle navigation menu"
            className="lg:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100 border border-slate-200"
          >
            <Menu className="w-4 h-4" />
          </button>

          <div className="hidden sm:flex h-10 w-10 rounded-lg bg-slate-100 border border-slate-200 items-center justify-center text-gov-navy shrink-0">
            <Building2 className="w-5 h-5 text-slate-700" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h2 className="text-sm sm:text-base font-bold text-slate-900 truncate">
                MPLADS Command Center
              </h2>
              <span className="hidden md:inline-flex bg-blue-50 text-blue-700 text-[11px] font-semibold px-2 py-0.5 rounded border border-blue-200">
                National & Constituency
              </span>
            </div>
            <p className="text-[11px] sm:text-xs text-slate-500 truncate">
              MoSPI Monitoring, Quota Compliance & AI Anomaly Safeguards
            </p>
          </div>
        </div>

        {/* Right: Actions, Health Indicator, User Badge */}
        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          {/* Live API Health Status Badge */}
          <button
            onClick={onOpenHealthModal}
            title="Click for Gateway & Database Diagnostics"
            className={`flex items-center gap-1.5 sm:gap-2 px-2.5 sm:px-3 py-1.5 rounded-full text-xs font-medium border transition-colors shadow-2xs ${
              isOnline
                ? 'bg-emerald-50 text-emerald-800 border-emerald-300 hover:bg-emerald-100'
                : 'bg-amber-50 text-amber-900 border-amber-300 hover:bg-amber-100'
            }`}
          >
            {isOnline ? (
              <>
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                </span>
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 hidden sm:inline" />
                <span className="font-semibold">API Live</span>
                <span className="text-[10px] text-emerald-700 font-mono hidden md:inline">
                  ({health?.latencyMs}ms)
                </span>
              </>
            ) : (
              <>
                <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                <span className="font-semibold">Demo Mode</span>
              </>
            )}
            <RotateCw
              onClick={(e) => {
                e.stopPropagation();
                onRefreshHealth();
              }}
              className={`w-3 h-3 text-slate-400 hover:text-slate-700 ${
                isLoadingHealth ? 'animate-spin text-blue-600' : ''
              }`}
            />
          </button>

          {/* Fiscal Year Filter */}
          <div className="hidden xl:flex items-center text-xs bg-slate-100 border border-slate-200 rounded-lg px-2.5 py-1.5 font-medium text-slate-700">
            <span className="text-slate-400 mr-1.5">FY:</span>
            <span className="font-semibold text-slate-900">2026-2027</span>
          </div>

          {/* AI Alerts Indicator */}
          <Link
            to="/projects?risk=HIGH"
            title={
              activeAnomalyCount !== undefined
                ? `${activeAnomalyCount} Active AI Anomaly Flags — Click to inspect`
                : 'Inspect High-Risk AI Anomaly Flags'
            }
            className="relative p-2 rounded-lg text-slate-500 hover:text-slate-800 hover:bg-slate-100 transition-colors"
          >
            <Bell className="w-4 h-4" />
            {(activeAnomalyCount === undefined || activeAnomalyCount > 0) && (
              <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-amber-500 rounded-full ring-2 ring-white"></span>
            )}
          </Link>

          {/* User Profile & Auth Controls */}
          <div className="flex items-center gap-2 pl-2 border-l border-slate-200">
            {isAuthenticated && user ? (
              <>
                <div className="w-8 h-8 rounded-full bg-gov-navy text-white flex items-center justify-center font-bold text-xs ring-2 ring-slate-100">
                  {initials}
                </div>
                <div className="hidden sm:block text-left text-xs">
                  <p className="font-semibold text-slate-800 leading-none max-w-[140px] truncate">
                    {user.full_name}
                  </p>
                  <p className="text-[10px] text-slate-500 mt-0.5 font-mono">
                    {user.role}
                    {isDemoMode ? ' • Demo' : ''}
                  </p>
                </div>
                <Link
                  to="/login"
                  title="Switch role or sign in with JWT"
                  className="p-1.5 rounded-lg text-slate-500 hover:text-blue-700 hover:bg-blue-50 transition-colors text-[11px] font-semibold"
                >
                  Switch
                </Link>
                <button
                  type="button"
                  onClick={logout}
                  title="Sign out"
                  className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                >
                  <LogOut className="w-3.5 h-3.5" />
                </button>
              </>
            ) : (
              <Link
                to="/login"
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gov-navy text-white text-xs font-semibold hover:bg-gov-navy-light transition-colors"
              >
                <LogIn className="w-3.5 h-3.5" />
                <span>Sign In</span>
              </Link>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};
