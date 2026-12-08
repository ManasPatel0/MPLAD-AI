import React, { useEffect, useState } from 'react';
import {
  AreaChart,
  Area,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';
import {
  MOCK_EXPENDITURE_TRENDS,
  MOCK_SECTOR_BREAKDOWN_API,
} from '../data/mockData';
import { fetchSectorBreakdown } from '../services/api';
import { SectorBreakdown } from '../types';

const SECTOR_COLORS = [
  '#0284C7',
  '#0D9488',
  '#D97706',
  '#DC2626',
  '#7C3AED',
  '#2563EB',
  '#059669',
  '#64748B',
];

export const ExpenditureChart: React.FC = () => {
  const [sectors, setSectors] = useState<SectorBreakdown[]>(MOCK_SECTOR_BREAKDOWN_API);
  const [isLive, setIsLive] = useState(false);

  useEffect(() => {
    let active = true;
    fetchSectorBreakdown().then((res) => {
      if (!active) return;
      if (res && res.length > 0) {
        setSectors(res);
        setIsLive(true);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const pieData = sectors.map((s, idx) => ({
    name: s.category.replace(/_/g, ' '),
    value: Number((Number(s.sanctioned_amount) / 10000000).toFixed(2)),
    count: s.project_count,
    color: SECTOR_COLORS[idx % SECTOR_COLORS.length],
  }));

  const totalWorks = pieData.reduce((acc, item) => acc + item.count, 0);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      {/* 2-Column: Financial Pacing Trajectory */}
      <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-xs">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-bold text-slate-900 tracking-tight">
              Fund Utilization & Pacing Trajectory
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Sanctioned Outlay vs. Cumulative Ground Expenditure vs. MoSPI Target (₹ Crores)
            </p>
          </div>
          <span className="text-[11px] font-semibold bg-emerald-50 text-emerald-700 px-2.5 py-1 rounded-md border border-emerald-200">
            FY 2026-27 Pacing
          </span>
        </div>

        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={MOCK_EXPENDITURE_TRENDS}
              margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
            >
              <defs>
                <linearGradient id="sanctionedGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#2563EB" stopOpacity={0.25} />
                  <stop offset="95%" stopColor="#2563EB" stopOpacity={0.0} />
                </linearGradient>
                <linearGradient id="expenditureGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#059669" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#059669" stopOpacity={0.0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
              <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#64748b' }} stroke="#cbd5e1" />
              <YAxis tick={{ fontSize: 11, fill: '#64748b' }} stroke="#cbd5e1" unit=" Cr" />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0f172a',
                  borderColor: '#334155',
                  borderRadius: '8px',
                  color: '#fff',
                  fontSize: '12px',
                }}
              />
              <Legend
                verticalAlign="top"
                height={32}
                iconType="circle"
                wrapperStyle={{ fontSize: '11px', color: '#475569' }}
              />
              <Area
                type="monotone"
                dataKey="sanctioned"
                name="Sanctioned Outlay (₹ Cr)"
                stroke="#2563EB"
                strokeWidth={2}
                fillOpacity={1}
                fill="url(#sanctionedGrad)"
              />
              <Area
                type="monotone"
                dataKey="expenditure"
                name="Actual Ground Expenditure (₹ Cr)"
                stroke="#059669"
                strokeWidth={2.5}
                fillOpacity={1}
                fill="url(#expenditureGrad)"
              />
              <Area
                type="monotone"
                dataKey="pacing_target"
                name="MoSPI Linear Target (₹ Cr)"
                stroke="#D97706"
                strokeWidth={1.5}
                strokeDasharray="4 4"
                fill="none"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* 1-Column: Sectoral Outlay Pie/Donut Chart */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900 tracking-tight">
              Sector Distribution
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Outlay Share by Sector (₹ Cr)
            </p>
          </div>
          <span className="text-[10px] font-mono text-slate-500">
            {totalWorks} Works {isLive ? '• Live' : ''}
          </span>
        </div>

        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={pieData}
                dataKey="value"
                nameKey="name"
                cx="50%"
                cy="45%"
                innerRadius={45}
                outerRadius={75}
                paddingAngle={2}
              >
                {pieData.map((entry) => (
                  <Cell key={entry.name} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip
                formatter={(value, name) => [`₹ ${value ?? 0} Cr`, String(name ?? '')]}
                contentStyle={{
                  backgroundColor: '#0f172a',
                  borderColor: '#334155',
                  borderRadius: '8px',
                  color: '#fff',
                  fontSize: '11px',
                }}
              />
              <Legend
                layout="horizontal"
                verticalAlign="bottom"
                align="center"
                iconType="circle"
                wrapperStyle={{ fontSize: '10px', color: '#475569' }}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};
