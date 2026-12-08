import React, { useEffect, useState, useCallback } from 'react';
import { BarChart3, RefreshCw } from 'lucide-react';
import { ExpenditureChart } from '../components/ExpenditureChart';
import { AnalyticsCharts } from '../components/AnalyticsCharts';
import { MOCK_AGENCY_RANKINGS, MOCK_PROJECTS } from '../data/mockData';
import { fetchAgencyRankings, fetchProjects } from '../services/api';
import { AgencyRanking, ProjectItem } from '../types';

export const AnalyticsPage: React.FC = () => {
  const [agencies, setAgencies] = useState<AgencyRanking[]>(MOCK_AGENCY_RANKINGS);
  const [projects, setProjects] = useState<ProjectItem[]>(MOCK_PROJECTS);
  const [isLoading, setIsLoading] = useState(false);

  const loadAnalytics = useCallback(async () => {
    setIsLoading(true);
    try {
      const [agencyRes, projRes] = await Promise.all([
        fetchAgencyRankings(),
        fetchProjects({ limit: 100 }),
      ]);
      if (agencyRes && agencyRes.length > 0) setAgencies(agencyRes);
      if (projRes && projRes.items.length > 0) setProjects(projRes.items);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold text-blue-700 mb-1">
            <BarChart3 className="w-4 h-4" />
            <span>Member 5 • Trend & Performance Visualizations</span>
          </div>
          <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900 tracking-tight">
            Analytics & Trend Intelligence
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 mt-1">
            Interactive fund pacing curves, sector allocations, implementing agency efficiency rankings, and AI risk score distributions.
          </p>
        </div>

        <button
          type="button"
          onClick={loadAnalytics}
          disabled={isLoading}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-white border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-50 shadow-2xs self-start"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          <span>Refresh Charts</span>
        </button>
      </div>

      {/* Row 1: Fund Pacing Curve + Sector Pie */}
      <ExpenditureChart />

      {/* Row 2: Agency Efficiency & Avg Delay + Risk Histogram */}
      <AnalyticsCharts agencies={agencies} projects={projects} />
    </div>
  );
};
