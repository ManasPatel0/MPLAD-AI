import React, { useState, useEffect } from 'react';
import {
  Coins,
  ShieldCheck,
  AlertTriangle,
  TrendingUp,
  CheckCircle2,
  Info,
} from 'lucide-react';
import { MOCK_FUND_FORECASTS } from '../data/mockData';
import { fetchExecutiveKpis } from '../services/api';
import { BackendExecutiveKpis, FundForecastSummary } from '../types';

export const FundsQuotaPage: React.FC = () => {
  const [selectedState, setSelectedState] = useState<string>('ALL');
  const [liveKpis, setLiveKpis] = useState<BackendExecutiveKpis | null>(null);

  useEffect(() => {
    let active = true;
    fetchExecutiveKpis().then((res) => {
      if (active && res && res.total_projects > 0) {
        setLiveKpis(res);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const states = Array.from(new Set(MOCK_FUND_FORECASTS.map((f) => f.state)));
  const forecasts: FundForecastSummary[] =
    selectedState === 'ALL'
      ? MOCK_FUND_FORECASTS
      : MOCK_FUND_FORECASTS.filter((f) => f.state === selectedState);

  const totalEntitlementCr =
    forecasts.reduce((acc, f) => acc + f.total_entitlement, 0) / 10000000;
  const totalReleasedCr =
    forecasts.reduce((acc, f) => acc + f.released_by_mospi, 0) / 10000000;
  const totalSpentCr =
    forecasts.reduce((acc, f) => acc + f.current_expenditure, 0) / 10000000;
  const totalLapseRiskCr =
    forecasts.reduce((acc, f) => acc + f.estimated_unspent_lapse_risk, 0) / 10000000;

  const formatCr = (inr: number) => `₹ ${(inr / 10000000).toFixed(2)} Cr`;

  const renderLapseBadge = (category: FundForecastSummary['risk_category']) => {
    switch (category) {
      case 'LOW_LAPSE_RISK':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
            <CheckCircle2 className="w-3 h-3" />
            Low Lapse Risk
          </span>
        );
      case 'MODERATE_LAPSE_HAZARD':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-800 border border-amber-200">
            <AlertTriangle className="w-3 h-3" />
            Moderate Lapse Hazard
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-rose-50 text-rose-700 border border-rose-200">
            <AlertTriangle className="w-3 h-3" />
            High Lapse Risk
          </span>
        );
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900 tracking-tight">
            Fund Allocation & Statutory Quota Tracker
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 mt-1">
            Monitors the ₹5.00 Crore annual entitlement per MP, tranche utilization pacing, and mandatory 15% SC / 7.5% ST quotas.
          </p>
        </div>
        <select
          value={selectedState}
          onChange={(e) => setSelectedState(e.target.value)}
          className="text-xs bg-white border border-slate-200 rounded-lg px-3 py-2 text-slate-700 font-medium shadow-2xs"
        >
          <option value="ALL">All States ({MOCK_FUND_FORECASTS.length} Constituencies)</option>
          {states.map((st) => (
            <option key={st} value={st}>
              {st}
            </option>
          ))}
        </select>
      </div>

      {/* Top Aggregate Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs text-slate-500 font-semibold">
            <span>Annual Entitlement</span>
            <Coins className="w-4 h-4 text-blue-600" />
          </div>
          <div className="text-2xl font-extrabold text-slate-900 mt-2 font-mono">
            ₹ {totalEntitlementCr.toFixed(2)} Cr
          </div>
          <p className="text-[11px] text-slate-500 mt-1">
            ₹5.00 Cr × {forecasts.length} Constituencies
          </p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs text-slate-500 font-semibold">
            <span>Released by MoSPI</span>
            <TrendingUp className="w-4 h-4 text-indigo-600" />
          </div>
          <div className="text-2xl font-extrabold text-slate-900 mt-2 font-mono">
            ₹ {totalReleasedCr.toFixed(2)} Cr
          </div>
          <p className="text-[11px] text-slate-500 mt-1">
            {totalEntitlementCr > 0
              ? `${((totalReleasedCr / totalEntitlementCr) * 100).toFixed(1)}% of annual cap`
              : '0%'}
          </p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs text-slate-500 font-semibold">
            <span>Ground Expenditure</span>
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-2xl font-extrabold text-emerald-700 mt-2 font-mono">
            ₹ {totalSpentCr.toFixed(2)} Cr
          </div>
          <p className="text-[11px] text-slate-500 mt-1">
            {totalReleasedCr > 0
              ? `${((totalSpentCr / totalReleasedCr) * 100).toFixed(1)}% utilized of released`
              : '0%'}
          </p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs text-slate-500 font-semibold">
            <span>Est. March 31 Lapse Risk</span>
            <AlertTriangle className="w-4 h-4 text-rose-600" />
          </div>
          <div className="text-2xl font-extrabold text-rose-700 mt-2 font-mono">
            ₹ {totalLapseRiskCr.toFixed(2)} Cr
          </div>
          <p className="text-[11px] text-slate-500 mt-1">
            Projected unspent balance at fiscal year-end
          </p>
        </div>
      </div>

      {/* Info Note */}
      <div className="bg-blue-50 border border-blue-200 rounded-xl px-4 py-2.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs text-blue-900">
        <div className="flex items-center gap-2">
          <Info className="w-4 h-4 text-blue-600 shrink-0" />
          <span>
            Under MPLADS guidelines, each constituency must allocate at least <strong>15%</strong> of annual entitlement to Scheduled Caste (SC) areas and <strong>7.5%</strong> to Scheduled Tribe (ST) areas.
          </span>
        </div>
        {liveKpis && (
          <span className="shrink-0 font-mono text-[11px] bg-white px-2.5 py-1 rounded-md border border-blue-200 text-blue-800">
            Live DB: SC {liveKpis.sc_quota_allocation_pct}% • ST {liveKpis.st_quota_allocation_pct}%
          </span>
        )}
      </div>

      {/* Constituency Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {forecasts.map((item) => {
          const utilPct =
            item.released_by_mospi > 0
              ? Math.round((item.current_expenditure / item.released_by_mospi) * 100)
              : 0;
          const scOk = item.sc_expenditure_pct >= 15.0;
          const stOk = item.st_expenditure_pct >= 7.5;

          return (
            <div
              key={item.constituency_id}
              className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-[11px] font-mono text-slate-500">
                    {item.constituency_id} • {item.state} • FY {item.fiscal_year}
                  </div>
                  <h3 className="text-base font-bold text-slate-900 mt-0.5">
                    {item.constituency_name}
                  </h3>
                </div>
                {renderLapseBadge(item.risk_category)}
              </div>

              {/* Financial Figures */}
              <div className="grid grid-cols-3 gap-2 text-xs bg-slate-50 rounded-lg p-3 border border-slate-100">
                <div>
                  <span className="text-slate-400 block text-[10px]">Sanctioned</span>
                  <span className="font-mono font-bold text-slate-800">
                    {formatCr(item.sanctioned_amount)}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Spent</span>
                  <span className="font-mono font-bold text-emerald-700">
                    {formatCr(item.current_expenditure)}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Lapse Risk</span>
                  <span className="font-mono font-bold text-rose-700">
                    {formatCr(item.estimated_unspent_lapse_risk)}
                  </span>
                </div>
              </div>

              {/* Utilization Progress */}
              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span className="font-semibold text-slate-600">
                    Fund Utilization Pacing
                  </span>
                  <span className="font-mono font-bold text-slate-800">{utilPct}%</span>
                </div>
                <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-blue-600 rounded-full"
                    style={{ width: `${Math.min(100, utilPct)}%` }}
                  />
                </div>
              </div>

              {/* SC/ST Quotas */}
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div
                  className={`p-2.5 rounded-lg border ${
                    scOk
                      ? 'bg-emerald-50/60 border-emerald-200'
                      : 'bg-amber-50/80 border-amber-200'
                  }`}
                >
                  <div className="flex justify-between font-semibold">
                    <span>SC Mandate (15%)</span>
                    <span className="font-mono">{item.sc_expenditure_pct}%</span>
                  </div>
                </div>
                <div
                  className={`p-2.5 rounded-lg border ${
                    stOk
                      ? 'bg-emerald-50/60 border-emerald-200'
                      : 'bg-rose-50/80 border-rose-200'
                  }`}
                >
                  <div className="flex justify-between font-semibold">
                    <span>ST Mandate (7.5%)</span>
                    <span className="font-mono">{item.st_expenditure_pct}%</span>
                  </div>
                </div>
              </div>

              <div className="text-xs text-slate-600 bg-slate-50 px-3 py-2 rounded-lg border border-slate-100">
                <strong className="text-slate-800">Action:</strong> {item.recommendation}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
