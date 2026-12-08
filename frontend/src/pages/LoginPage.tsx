import React, { useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import {
  ShieldCheck,
  LogIn,
  UserPlus,
  Layers,
  AlertCircle,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { SystemRole } from '../types';

const ROLE_OPTIONS: { value: SystemRole; label: string; desc: string }[] = [
  { value: 'DISTRICT_COLLECTOR', label: 'District Collector / DM', desc: 'Sanctions & scrutiny queue' },
  { value: 'MOSPI_ADMIN', label: 'MoSPI National Admin', desc: 'National analytics & fund release' },
  { value: 'MP', label: 'Hon’ble Member of Parliament', desc: 'Work recommendations & quotas' },
  { value: 'AUDITOR', label: 'Vigilance / CAG Auditor', desc: 'AI anomaly triage & feedback' },
  { value: 'IMPLEMENTING_AGENCY', label: 'Implementing Agency', desc: 'Milestones & geotagged proof' },
  { value: 'CITIZEN', label: 'Public Citizen', desc: 'Open transparency portal' },
];

export const LoginPage: React.FC = () => {
  const { login, register, loginAsDemoRole } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const fromPath = (location.state as { from?: string } | null)?.from || '/';

  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('collector.varanasi@gov.in');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [role, setRole] = useState<SystemRole>('DISTRICT_COLLECTOR');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const result =
        mode === 'login'
          ? await login(email, password)
          : await register({ email, password, full_name: fullName, role });

      if (result.ok) {
        navigate(fromPath, { replace: true });
      } else {
        setError(result.error || 'Authentication failed.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoSelect = (selectedRole: SystemRole) => {
    loginAsDemoRole(selectedRole);
    navigate(fromPath, { replace: true });
  };

  return (
    <div className="max-w-4xl mx-auto py-6 grid grid-cols-1 lg:grid-cols-5 gap-6">
      {/* Left: JWT Auth Form */}
      <div className="lg:col-span-3 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
        <div className="flex items-center gap-2.5 mb-4">
          <div className="h-9 w-9 rounded-xl bg-gov-navy text-amber-400 flex items-center justify-center">
            <Layers className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-extrabold text-slate-900 tracking-tight">
              MPLAD-AI Access Gateway
            </h1>
            <p className="text-xs text-slate-500">
              JWT Bearer Authentication & Role-Based Access Control (RBAC)
            </p>
          </div>
        </div>

        {/* Mode Tabs */}
        <div className="flex bg-slate-100 p-1 rounded-lg mb-5 text-xs font-semibold">
          <button
            type="button"
            onClick={() => {
              setMode('login');
              setError(null);
            }}
            className={`flex-1 py-2 rounded-md flex items-center justify-center gap-1.5 transition-colors ${
              mode === 'login' ? 'bg-white text-slate-900 shadow-2xs' : 'text-slate-500'
            }`}
          >
            <LogIn className="w-3.5 h-3.5" />
            Sign In
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('register');
              setError(null);
            }}
            className={`flex-1 py-2 rounded-md flex items-center justify-center gap-1.5 transition-colors ${
              mode === 'register' ? 'bg-white text-slate-900 shadow-2xs' : 'text-slate-500'
            }`}
          >
            <UserPlus className="w-3.5 h-3.5" />
            Register Account
          </button>
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-start gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-rose-600" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4 text-xs">
          {mode === 'register' && (
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g. District Magistrate Varanasi"
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden focus:ring-2 focus:ring-blue-500"
              />
            </div>
          )}

          <div>
            <label className="block font-semibold text-slate-700 mb-1">Official Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="officer@gov.in"
              className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div>
            <label className="block font-semibold text-slate-700 mb-1">Password</label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 6 characters"
              className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden focus:ring-2 focus:ring-blue-500"
            />
          </div>

          {mode === 'register' && (
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Assigned Role</label>
              <select
                value={role}
                onChange={(e) => setRole(e.target.value as SystemRole)}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden focus:ring-2 focus:ring-blue-500"
              >
                {ROLE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-lg bg-gov-navy text-white font-semibold hover:bg-gov-navy-light transition-colors disabled:opacity-50"
          >
            {submitting
              ? 'Authenticating...'
              : mode === 'login'
              ? 'Sign In via FastAPI JWT'
              : 'Create Account & Issue Token'}
          </button>
        </form>
      </div>

      {/* Right: Hackathon Quick Demo Role Switcher */}
      <div className="lg:col-span-2 bg-slate-900 text-slate-100 rounded-2xl p-6 flex flex-col justify-between">
        <div>
          <div className="flex items-center gap-2 text-amber-400 text-xs font-bold uppercase tracking-wider mb-2">
            <Sparkles className="w-4 h-4" />
            <span>SIH 2026 Quick Demo Mode</span>
          </div>
          <h2 className="text-base font-bold text-white">Instant Role Preview</h2>
          <p className="text-xs text-slate-400 mt-1 leading-relaxed">
            Switch between official MoSPI / MPLADS personas when testing the UI standalone or without a database user seeded.
          </p>

          <div className="mt-4 space-y-2">
            {ROLE_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => handleDemoSelect(opt.value)}
                className="w-full text-left px-3 py-2 rounded-xl bg-slate-800/80 hover:bg-slate-800 border border-slate-700/80 transition-colors flex items-center justify-between group"
              >
                <div>
                  <div className="text-xs font-semibold text-white group-hover:text-blue-300">
                    {opt.label}
                  </div>
                  <div className="text-[11px] text-slate-400">{opt.desc}</div>
                </div>
                <span className="text-[10px] font-mono text-slate-400 bg-slate-900 px-1.5 py-0.5 rounded">
                  Demo
                </span>
              </button>
            ))}
          </div>
        </div>

        <div className="mt-5 pt-4 border-t border-slate-800 flex items-center gap-2 text-[11px] text-slate-400">
          <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
          <span>PBKDF2-SHA256 + HS256 JWT verified by FastAPI gateway.</span>
        </div>
      </div>
    </div>
  );
};
