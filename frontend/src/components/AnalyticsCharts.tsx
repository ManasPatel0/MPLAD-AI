import React from 'react';
import {
  BarChart,
  Bar,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';
import { AgencyRanking, ProjectItem } from '../types';
import { computeRiskHistogram } from '../utils/projectNormalizer';

interface AnalyticsChartsProps {
  agencies: AgencyRanking[];
  projects: ProjectItem[];
}

export const AnalyticsCharts: React.FC<AnalyticsChartsProps> = ({
  agencies,
  projects,
}) => {
  const riskHistogram = computeRiskHistogram(projects);

  const agencyChartData = agencies.map((a) => ({
    name: a.agency_code,
    fullName: a.agency_name,
    efficiency: a.efficiency_rating,
    avgDelay: a.avg_delay_days,
    projects: a.project_count,
  }));

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Agency Efficiency Ranking & Average Delay Bar Chart */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-bold text-slate-900 tracking-tight">
              Agency Efficiency & Average Delay
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Efficiency Rating (1–5) vs. Historical Average Delay (Days)
            </p>
          </div>
          <span className="text-[10px] font-mono bg-slate-100 text-slate-600 px-2 py-0.5 rounded border border-slate-200">
            {agencies.length} Agencies
          </span>
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={agencyChartData}
              margin={{ top: 10, right: 10, left: -15, bottom: 5 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
              <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#475569' }} stroke="#cbd5e1" />
              <YAxis yAxisId="left" domain={[0, 5]} tick={{ fontSize: 10, fill: '#059669' }} stroke="#cbd5e1" />
              <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 10, fill: '#DC2626' }} stroke="#cbd5e1" unit="d" />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0f172a',
                  borderColor: '#334155',
                  borderRadius: '8px',
                  color: '#fff',
                  fontSize: '11px',
                }}
              />
              <Legend wrapperStyle={{ fontSize: '11px' }} />
              <Bar
                yAxisId="left"
                dataKey="efficiency"
                name="Efficiency Rating (1–5)"
                fill="#059669"
                radius={[4, 4, 0, 0]}
              />
              <Bar
                yAxisId="right"
                dataKey="avgDelay"
                name="Avg Delay (Days)"
                fill="#DC2626"
                radius={[4, 4, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* 4-Tier Risk Score Histogram */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-bold text-slate-900 tracking-tight">
              AI Risk Score Distribution Histogram
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Project Count Across Official 4-Tier Risk Buckets (0–100)
            </p>
          </div>
          <span className="text-[10px] font-mono bg-slate-100 text-slate-600 px-2 py-0.5 rounded border border-slate-200">
            {projects.length} Works
          </span>
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={riskHistogram}
              margin={{ top: 10, right: 10, left: -20, bottom: 5 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
              <XAxis dataKey="tier" tick={{ fontSize: 11, fill: '#475569' }} stroke="#cbd5e1" />
              <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} stroke="#cbd5e1" />
              <Tooltip
                formatter={(value: number) => [`${value} projects`, 'Count']}
                contentStyle={{
                  backgroundColor: '#0f172a',
                  borderColor: '#334155',
                  borderRadius: '8px',
                  color: '#fff',
                  fontSize: '11px',
                }}
              />
              <Bar dataKey="count" name="Projects" radius={[6, 6, 0, 0]}>
                {riskHistogram.map((bucket) => (
                  <Cell key={bucket.tier} fill={bucket.fill} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};
