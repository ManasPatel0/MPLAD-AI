import React from 'react';
import { ShieldCheck, AlertTriangle, Layers, Activity } from 'lucide-react';
import { ProjectItem } from '../types';

interface QuotaComplianceCardProps {
  scPct: number;
  stPct: number;
  proposedCount: number;
  sanctionedCount: number;
  inProgressCount: number;
  completedCount: number;
  stalledCount: number;
  projects: ProjectItem[];
}

export const QuotaComplianceCard: React.FC<QuotaComplianceCardProps> = ({
  scPct,
  stPct,
  proposedCount,
  sanctionedCount,
  inProgressCount,
  completedCount,
  stalledCount,
  projects,
}) => {
  const scCompliant = scPct >= 15.0;
  const stCompliant = stPct >= 7.5;

  const lowCount = projects.filter((p) => p.risk_level === 'LOW').length;
  const medCount = projects.filter((p) => p.risk_level === 'MEDIUM').length;
  const highCount = projects.filter((p) => p.risk_level === 'HIGH').length;
  const critCount = projects.filter((p) => p.risk_level === 'CRITICAL').length;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      {/* Statutory SC / ST Quota Meters */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
            <h3 className="text-sm font-bold text-slate-900">
              Statutory Demographic Quota Compliance
            </h3>
          </div>
          <span
            className={`text-[11px] font-semibold px-2 py-0.5 rounded border ${
              scCompliant && stCompliant
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-amber-50 text-amber-800 border-amber-200'
            }`}
          >
            {scCompliant && stCompliant ? 'All Mandates Met' : 'Quota Shortfall'}
          </span>
        </div>

        <div className="space-y-4">
          {/* SC 15% Meter */}
          <div>
            <div className="flex items-center justify-between text-xs mb-1.5">
              <span className="font-semibold text-slate-700">
                Scheduled Caste (SC) Mandate
              </span>
              <div className="flex items-center gap-2">
                <span className="font-mono font-bold text-slate-900">{scPct}%</span>
                <span className="text-[11px] text-slate-400">/ 15.0% min</span>
              </div>
            </div>
            <div className="relative h-2.5 bg-slate-100 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${
                  scCompliant ? 'bg-emerald-500' : 'bg-amber-500'
                }`}
                style={{ width: `${Math.min(100, (scPct / 30) * 100)}%` }}
              />
              {/* 15% marker at 50% of 30% scale */}
              <div
                title="15% Statutory Minimum"
                className="absolute top-0 bottom-0 left-1/2 w-0.5 bg-slate-700/60"
              />
            </div>
          </div>

          {/* ST 7.5% Meter */}
          <div>
            <div className="flex items-center justify-between text-xs mb-1.5">
              <span className="font-semibold text-slate-700">
                Scheduled Tribe (ST) Mandate
              </span>
              <div className="flex items-center gap-2">
                <span className="font-mono font-bold text-slate-900">{stPct}%</span>
                <span className="text-[11px] text-slate-400">/ 7.5% min</span>
              </div>
            </div>
            <div className="relative h-2.5 bg-slate-100 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${
                  stCompliant ? 'bg-emerald-500' : 'bg-rose-500'
                }`}
                style={{ width: `${Math.min(100, (stPct / 15) * 100)}%` }}
              />
              {/* 7.5% marker at 50% of 15% scale */}
              <div
                title="7.5% Statutory Minimum"
                className="absolute top-0 bottom-0 left-1/2 w-0.5 bg-slate-700/60"
              />
            </div>
          </div>
        </div>
      </div>

      {/* Lifecycle Funnel & 4-Tier Risk Stratification */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs flex flex-col justify-between gap-4">
        {/* Works Lifecycle Breakdown */}
        <div>
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Layers className="w-4 h-4 text-blue-600" />
              <h3 className="text-sm font-bold text-slate-900">
                Work Lifecycle Breakdown
              </h3>
            </div>
            <span className="text-[11px] text-slate-400 font-medium">
              Recommended → Completed
            </span>
          </div>
          <div className="grid grid-cols-5 gap-2 text-center">
            <div className="p-2 rounded-lg bg-purple-50 border border-purple-100">
              <div className="text-sm font-extrabold text-purple-800 font-mono">
                {proposedCount}
              </div>
              <div className="text-[10px] font-semibold text-purple-600 mt-0.5">
                Proposed
              </div>
            </div>
            <div className="p-2 rounded-lg bg-indigo-50 border border-indigo-100">
              <div className="text-sm font-extrabold text-indigo-800 font-mono">
                {sanctionedCount}
              </div>
              <div className="text-[10px] font-semibold text-indigo-600 mt-0.5">
                Sanctioned
              </div>
            </div>
            <div className="p-2 rounded-lg bg-blue-50 border border-blue-100">
              <div className="text-sm font-extrabold text-blue-800 font-mono">
                {inProgressCount}
              </div>
              <div className="text-[10px] font-semibold text-blue-600 mt-0.5">
                Active
              </div>
            </div>
            <div className="p-2 rounded-lg bg-emerald-50 border border-emerald-100">
              <div className="text-sm font-extrabold text-emerald-800 font-mono">
                {completedCount}
              </div>
              <div className="text-[10px] font-semibold text-emerald-600 mt-0.5">
                Completed
              </div>
            </div>
            <div className="p-2 rounded-lg bg-rose-50 border border-rose-100">
              <div className="text-sm font-extrabold text-rose-800 font-mono">
                {stalledCount}
              </div>
              <div className="text-[10px] font-semibold text-rose-600 mt-0.5">
                Stalled
              </div>
            </div>
          </div>
        </div>

        {/* 4-Tier Risk Badges */}
        <div className="pt-3 border-t border-slate-100">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-1.5 text-xs font-bold text-slate-700">
              <Activity className="w-3.5 h-3.5 text-amber-600" />
              <span>AI Risk Tier Distribution</span>
            </div>
            {highCount + critCount > 0 && (
              <span className="inline-flex items-center gap-1 text-[10px] font-bold text-rose-700">
                <AlertTriangle className="w-3 h-3" />
                {highCount + critCount} High/Critical
              </span>
            )}
          </div>
          <div className="grid grid-cols-4 gap-2 text-[11px]">
            <div className="px-2.5 py-1.5 rounded-lg bg-emerald-50 border border-emerald-200 flex items-center justify-between">
              <span className="font-semibold text-emerald-800">Low</span>
              <span className="font-mono font-bold text-emerald-700">{lowCount}</span>
            </div>
            <div className="px-2.5 py-1.5 rounded-lg bg-amber-50 border border-amber-200 flex items-center justify-between">
              <span className="font-semibold text-amber-800">Med</span>
              <span className="font-mono font-bold text-amber-700">{medCount}</span>
            </div>
            <div className="px-2.5 py-1.5 rounded-lg bg-orange-50 border border-orange-200 flex items-center justify-between">
              <span className="font-semibold text-orange-800">High</span>
              <span className="font-mono font-bold text-orange-700">{highCount}</span>
            </div>
            <div className="px-2.5 py-1.5 rounded-lg bg-rose-50 border border-rose-200 flex items-center justify-between">
              <span className="font-semibold text-rose-800">Crit</span>
              <span className="font-mono font-bold text-rose-700">{critCount}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
