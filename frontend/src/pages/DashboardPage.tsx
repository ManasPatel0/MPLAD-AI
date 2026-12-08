import React, { useState, useEffect, useCallback } from 'react';
import {
  Coins,
  ShieldCheck,
  Hammer,
  AlertOctagon,
  FileSpreadsheet,
  Download,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import { KpiCard } from '../components/KpiCard';
import { QuotaComplianceCard } from '../components/QuotaComplianceCard';
import { ExpenditureChart } from '../components/ExpenditureChart';
import { ProjectTable } from '../components/ProjectTable';
import { MOCK_KPI_SUMMARY, MOCK_PROJECTS } from '../data/mockData';
import {
  fetchExecutiveKpis,
  fetchProjects,
  seedSampleProjects,
} from '../services/api';
import { BackendExecutiveKpis, KpiSummary, ProjectItem } from '../types';
import {
  exportExecutivePdfBrief,
  exportProjectsCsv,
  exportProjectsExcel,
} from '../utils/exportReports';

export const DashboardPage: React.FC = () => {
  const [liveKpis, setLiveKpis] = useState<BackendExecutiveKpis | null>(null);
  const [projects, setProjects] = useState<ProjectItem[]>(MOCK_PROJECTS);
  const [isLiveProjects, setIsLiveProjects] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [isSeeding, setIsSeeding] = useState<boolean>(false);
  const [seedMessage, setSeedMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const loadDashboardData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [kpiRes, projRes] = await Promise.all([
        fetchExecutiveKpis(),
        fetchProjects({ limit: 100 }),
      ]);

      if (kpiRes && kpiRes.total_projects > 0) {
        setLiveKpis(kpiRes);
      } else {
        setLiveKpis(null);
      }

      if (projRes && projRes.items.length > 0) {
        setProjects(projRes.items);
        setIsLiveProjects(true);
      } else {
        setProjects(MOCK_PROJECTS);
        setIsLiveProjects(false);
      }
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboardData();
  }, [loadDashboardData]);

  const handleSeedData = async () => {
    setIsSeeding(true);
    setSeedMessage(null);
    try {
      const success = await seedSampleProjects();
      if (success) {
        await loadDashboardData();
        setSeedMessage({
          type: 'success',
          text: 'Sample MPLADS projects seeded into PostgreSQL and dashboard refreshed.',
        });
      } else {
        setSeedMessage({
          type: 'error',
          text: 'Could not reach FastAPI /ingest/seed-sample. Start the backend server or continue in Demo Mode.',
        });
      }
    } finally {
      setIsSeeding(false);
    }
  };

  const sanctionedCr = liveKpis
    ? (Number(liveKpis.total_sanctioned_cost) / 10000000).toFixed(2)
    : MOCK_KPI_SUMMARY.sanctioned_amount_cr.toFixed(2);

  const spentCr = liveKpis
    ? (Number(liveKpis.total_actual_expenditure) / 10000000).toFixed(2)
    : MOCK_KPI_SUMMARY.expenditure_amount_cr.toFixed(2);

  const utilizationPct = liveKpis
    ? liveKpis.fund_utilization_percentage
    : Number(
        (
          (MOCK_KPI_SUMMARY.expenditure_amount_cr /
            MOCK_KPI_SUMMARY.sanctioned_amount_cr) *
          100
        ).toFixed(1)
      );

  const scPct = liveKpis
    ? liveKpis.sc_quota_allocation_pct
    : MOCK_KPI_SUMMARY.sc_quota_pct;

  const stPct = liveKpis
    ? liveKpis.st_quota_allocation_pct
    : MOCK_KPI_SUMMARY.st_quota_pct;

  const totalWorks = liveKpis ? liveKpis.total_projects : MOCK_KPI_SUMMARY.total_works;
  const proposedWorks = liveKpis
    ? liveKpis.proposed_count
    : MOCK_KPI_SUMMARY.proposed_works;
  const sanctionedWorks = liveKpis
    ? liveKpis.sanctioned_count
    : MOCK_KPI_SUMMARY.sanctioned_works;
  const completedWorks = liveKpis
    ? liveKpis.completed_count
    : MOCK_KPI_SUMMARY.completed_works;
  const inProgressWorks = liveKpis
    ? liveKpis.in_progress_count
    : MOCK_KPI_SUMMARY.in_progress_works;
  const stalledWorks = liveKpis
    ? liveKpis.stalled_count
    : MOCK_KPI_SUMMARY.stalled_works;

  const anomaliesCount = liveKpis
    ? liveKpis.active_anomalies_count
    : MOCK_KPI_SUMMARY.ai_flagged_count;

  const exportKpiPayload: KpiSummary = {
    total_entitlement_cr: MOCK_KPI_SUMMARY.total_entitlement_cr,
    sanctioned_amount_cr: Number(sanctionedCr),
    expenditure_amount_cr: Number(spentCr),
    unspent_balance_cr: Number(Math.max(0, Number(sanctionedCr) - Number(spentCr)).toFixed(2)),
    total_works: totalWorks,
    proposed_works: proposedWorks,
    sanctioned_works: sanctionedWorks,
    completed_works: completedWorks,
    in_progress_works: inProgressWorks,
    stalled_works: stalledWorks,
    sc_quota_pct: scPct,
    st_quota_pct: stPct,
    ai_flagged_count: anomaliesCount,
  };

  return (
    <div className="space-y-6">
      {/* Top Banner & Context Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-500 mb-1">
            <span>MoSPI Analytics</span>
            <span>/</span>
            <span>Executive Command</span>
            {liveKpis || isLiveProjects ? (
              <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                ● Live REST API
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-bold bg-amber-50 text-amber-800 border border-amber-200">
                ● Standalone Demo Data
              </span>
            )}
          </div>
          <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900 tracking-tight">
            Executive Monitoring & Anomaly Center
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 mt-1">
            Real-time MPLADS developmental work tracking, statutory demographic quota auditing, and AI anomaly safeguards.
          </p>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            onClick={handleSeedData}
            disabled={isSeeding}
            title="Pre-populate database with multi-state MPLADS projects"
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-indigo-50 border border-indigo-200 text-indigo-700 text-xs font-semibold hover:bg-indigo-100 shadow-2xs transition-colors disabled:opacity-50"
          >
            <Sparkles className={`w-3.5 h-3.5 ${isSeeding ? 'animate-spin' : ''}`} />
            <span>{isSeeding ? 'Seeding...' : 'Seed Sample DB'}</span>
          </button>
          <button
            onClick={loadDashboardData}
            disabled={isLoading}
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-white border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-50 shadow-2xs transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
          <button
            type="button"
            onClick={() => exportExecutivePdfBrief(projects, exportKpiPayload)}
            title="Download PDF Executive Briefing"
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-white border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-50 shadow-2xs transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export PDF</span>
          </button>
          <button
            type="button"
            onClick={() => exportProjectsExcel(projects, exportKpiPayload)}
            title="Download Excel (.xlsx) Audit Workbook"
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-gov-navy text-white text-xs font-semibold hover:bg-gov-navy-light shadow-2xs transition-colors"
          >
            <FileSpreadsheet className="w-3.5 h-3.5" />
            <span>Audit Excel</span>
          </button>
          <button
            type="button"
            onClick={() => exportProjectsCsv(projects)}
            title="Download CSV"
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-white border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-50 shadow-2xs transition-colors"
          >
            <span>CSV</span>
          </button>
        </div>
      </div>

      {/* KPI Cards Row */}
      {seedMessage && (
        <div
          className={`px-4 py-2.5 rounded-xl border text-xs flex items-center justify-between ${
            seedMessage.type === 'success'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
              : 'bg-amber-50 border-amber-200 text-amber-900'
          }`}
        >
          <span>{seedMessage.text}</span>
          <button
            type="button"
            onClick={() => setSeedMessage(null)}
            className="font-bold ml-4 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          title="Funds Released vs Utilized"
          value={`₹ ${sanctionedCr} Cr`}
          subValue="Sanctioned"
          badgeText={`${utilizationPct}% Utilized`}
          badgeType={utilizationPct >= 50 ? 'success' : 'warning'}
          icon={Coins}
          iconBgColor="bg-blue-50"
          iconColor="text-blue-600"
          footerText={`Spent: ₹ ${spentCr} Cr`}
        />

        <KpiCard
          title="Demographic Quotas"
          value={`SC ${scPct}%`}
          subValue={`ST ${stPct}%`}
          badgeText={
            scPct >= 15.0 && stPct >= 7.5
              ? 'Statutory Compliant'
              : 'Quota Attention Required'
          }
          badgeType={scPct >= 15.0 && stPct >= 7.5 ? 'success' : 'danger'}
          icon={ShieldCheck}
          iconBgColor="bg-emerald-50"
          iconColor="text-emerald-600"
          footerText="Mandate: SC 15% / ST 7.5%"
        />

        <KpiCard
          title="Recommended → Completed"
          value={`${totalWorks} Works`}
          subValue={`${sanctionedWorks} Sanctioned`}
          badgeText={`${completedWorks} Completed`}
          badgeType="info"
          icon={Hammer}
          iconBgColor="bg-amber-50"
          iconColor="text-amber-600"
          footerText={`${inProgressWorks} Active • ${proposedWorks} Proposed`}
        />

        <KpiCard
          title="AI Anomaly & Delay Flags"
          value={`${anomaliesCount} Flags`}
          subValue={`${stalledWorks} Stalled`}
          badgeText={anomaliesCount > 0 ? 'Active Scrutiny' : 'All Clear'}
          badgeType={anomaliesCount > 0 ? 'danger' : 'success'}
          icon={AlertOctagon}
          iconBgColor="bg-rose-50"
          iconColor="text-rose-600"
          footerText="4-Tier Risk Engine Active"
        />
      </div>

      {/* Statutory SC/ST Meters & Lifecycle Funnel */}
      <QuotaComplianceCard
        scPct={scPct}
        stPct={stPct}
        proposedCount={proposedWorks}
        sanctionedCount={sanctionedWorks}
        inProgressCount={inProgressWorks}
        completedCount={completedWorks}
        stalledCount={stalledWorks}
        projects={projects}
      />

      {/* Visual Analytics Row */}
      <ExpenditureChart />

      {/* Primary Table Ledger */}
      <ProjectTable
        externalProjects={projects}
        isLiveApi={isLiveProjects}
        pageSize={6}
      />
    </div>
  );
};
