/**
 * Pure normalization, risk-tier classification, and multi-parametric filtering utilities.
 * Aligned with backend/app/schemas/project.py and ml_engine/risk_engine/scoring.py.
 */

import {
  BackendProjectResponse,
  KpiSummary,
  ProjectFilterState,
  ProjectItem,
  RiskTier,
} from '../types';

export const DEFAULT_FILTERS: ProjectFilterState = {
  search: '',
  state: 'ALL',
  district: 'ALL',
  constituency: 'ALL',
  financialYear: 'ALL',
  category: 'ALL',
  agency: 'ALL',
  riskLevel: 'ALL',
  status: 'ALL',
  priorityQuota: 'ALL',
};

/**
 * Map numeric 0-100 risk score to official 4-tier stratification:
 * LOW (0-30), MEDIUM (30.01-60), HIGH (60.01-80), CRITICAL (80.01-100).
 */
export function classifyRiskTier(score: number): RiskTier {
  if (score > 80) return 'CRITICAL';
  if (score > 60) return 'HIGH';
  if (score > 30) return 'MEDIUM';
  return 'LOW';
}

/**
 * Derive Indian Fiscal Year string (e.g. "2026-27") from YYYY-MM-DD date.
 */
export function deriveFinancialYear(isoDate?: string | null): string {
  if (!isoDate) return '2026-27';
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return '2026-27';
  const year = parsed.getFullYear();
  const month = parsed.getMonth() + 1; // 1-12
  const startYear = month >= 4 ? year : year - 1;
  const endShort = String((startYear + 1) % 100).padStart(2, '0');
  return `${startYear}-${endShort}`;
}

/**
 * Infer approximate state/district/constituency metadata from project_code & address
 * when backend ProjectResponse only provides UUID foreign keys.
 */
function inferLocationMetadata(raw: BackendProjectResponse): {
  state: string;
  district_name: string;
  constituency_name: string;
  agency_name: string;
} {
  const code = raw.project_code.toUpperCase();
  const addr = (raw.location_address || '').toLowerCase();

  if (code.includes('-UP-') || code.includes('VNS') || addr.includes('varanasi') || addr.includes('rohania')) {
    return {
      state: 'Uttar Pradesh',
      district_name: 'Varanasi',
      constituency_name: 'Varanasi (UP-77)',
      agency_name: 'UP Jal Nigam Rural Division',
    };
  }
  if (code.includes('-KL-') || code.includes('WAY') || addr.includes('wayanad') || addr.includes('bathery')) {
    return {
      state: 'Kerala',
      district_name: 'Wayanad',
      constituency_name: 'Wayanad (KL-04)',
      agency_name: 'Kerala Infrastructure & Tech (KITE)',
    };
  }
  if (code.includes('-DL-') || code.includes('NDL') || addr.includes('delhi') || addr.includes('moti bagh')) {
    return {
      state: 'Delhi',
      district_name: 'New Delhi',
      constituency_name: 'New Delhi (DL-04)',
      agency_name: 'Central Public Works Department (CPWD)',
    };
  }
  if (code.includes('-KA-') || addr.includes('bengaluru') || addr.includes('bangalore')) {
    return {
      state: 'Karnataka',
      district_name: 'Bengaluru Urban',
      constituency_name: 'Bangalore South (KA-26)',
      agency_name: 'Bruhat Bengaluru Mahanagara Palike (BBMP)',
    };
  }
  if (code.includes('-MH-') || addr.includes('pune') || addr.includes('baramati')) {
    return {
      state: 'Maharashtra',
      district_name: 'Pune',
      constituency_name: 'Baramati (MH-35)',
      agency_name: 'Zilla Parishad Pune Minor Irrigation',
    };
  }

  return {
    state: 'National',
    district_name: raw.location_address?.split(',')[0]?.trim() || 'District Nodal Office',
    constituency_name: `Constituency (${raw.constituency_id.slice(0, 6)})`,
    agency_name: raw.agency_id ? `Agency (${raw.agency_id.slice(0, 6)})` : 'Unassigned',
  };
}

/**
 * Convert FastAPI BackendProjectResponse into enriched frontend ProjectItem.
 */
export function normalizeBackendProject(raw: BackendProjectResponse): ProjectItem {
  const estimated = Number(raw.estimated_cost) || 0;
  const sanctioned = Number(raw.sanctioned_cost) || 0;
  const expenditure = Number(raw.actual_expenditure) || 0;
  const riskScore = Number(raw.delay_risk_score) || 0;
  const meta = inferLocationMetadata(raw);

  let progress = 0;
  if (raw.status === 'COMPLETED') {
    progress = 100;
  } else if (raw.status === 'PROPOSED' || raw.status === 'SCRUTINIZED' || raw.status === 'REJECTED') {
    progress = 0;
  } else if (sanctioned > 0) {
    progress = Math.min(95, Math.max(5, Math.round((expenditure / sanctioned) * 100)));
  }

  return {
    id: raw.id,
    project_code: raw.project_code,
    title: raw.title,
    description: raw.description,
    category: raw.category,
    priority_quota: raw.priority_quota,
    estimated_cost: estimated,
    sanctioned_cost: sanctioned,
    actual_expenditure: expenditure,
    status: raw.status,
    progress_percentage: progress,
    latitude: Number(raw.latitude) || 0,
    longitude: Number(raw.longitude) || 0,
    location_address: raw.location_address,
    state: meta.state,
    district_name: meta.district_name,
    constituency_name: meta.constituency_name,
    agency_name: meta.agency_name,
    financial_year: deriveFinancialYear(raw.recommendation_date),
    recommendation_date: raw.recommendation_date,
    sanction_date: raw.sanction_date,
    target_completion_date: raw.target_completion_date,
    delay_risk_score: riskScore,
    risk_level: classifyRiskTier(riskScore),
    is_anomaly: Boolean(raw.is_anomaly),
    anomaly_type: raw.is_anomaly ? 'DELAY_RISK' : 'NONE',
    constituency_id: raw.constituency_id,
    district_id: raw.district_id,
    agency_id: raw.agency_id,
  };
}

/**
 * Apply Member 5 multi-parametric filters to a list of projects.
 */
export function filterProjects(
  projects: ProjectItem[],
  filters: ProjectFilterState
): ProjectItem[] {
  const q = filters.search.trim().toLowerCase();

  return projects.filter((p) => {
    if (q) {
      const haystack = `${p.project_code} ${p.title} ${p.location_address} ${p.district_name} ${p.constituency_name} ${p.agency_name}`.toLowerCase();
      if (!haystack.includes(q)) return false;
    }
    if (filters.state !== 'ALL' && p.state !== filters.state) return false;
    if (filters.district !== 'ALL' && p.district_name !== filters.district) return false;
    if (filters.constituency !== 'ALL' && p.constituency_name !== filters.constituency) return false;
    if (filters.financialYear !== 'ALL' && p.financial_year !== filters.financialYear) return false;
    if (filters.category !== 'ALL' && p.category !== filters.category) return false;
    if (filters.agency !== 'ALL' && p.agency_name !== filters.agency) return false;
    if (filters.riskLevel !== 'ALL' && p.risk_level !== filters.riskLevel) return false;
    if (filters.status !== 'ALL' && p.status !== filters.status) return false;
    if (filters.priorityQuota !== 'ALL' && p.priority_quota !== filters.priorityQuota) return false;
    return true;
  });
}

export interface RiskBucket {
  tier: string;
  range: string;
  count: number;
  fill: string;
}

/**
 * Group projects into 4 official risk score histogram buckets.
 */
export function computeRiskHistogram(projects: ProjectItem[]): RiskBucket[] {
  const counts = { LOW: 0, MEDIUM: 0, HIGH: 0, CRITICAL: 0 };
  for (const p of projects) {
    counts[p.risk_level || classifyRiskTier(p.delay_risk_score)] += 1;
  }
  return [
    { tier: 'Low Risk', range: '0–30', count: counts.LOW, fill: '#059669' },
    { tier: 'Medium Risk', range: '31–60', count: counts.MEDIUM, fill: '#D97706' },
    { tier: 'High Risk', range: '61–80', count: counts.HIGH, fill: '#EA580C' },
    { tier: 'Critical Risk', range: '81–100', count: counts.CRITICAL, fill: '#DC2626' },
  ];
}

/**
 * Derive KPI summary from a list of projects (used for filtered exports & offline fallback).
 */
export function computeKpisFromProjects(projects: ProjectItem[]): KpiSummary {
  const total = projects.length;
  const sanctionedSum = projects.reduce((acc, p) => acc + p.sanctioned_cost, 0);
  const expSum = projects.reduce((acc, p) => acc + p.actual_expenditure, 0);
  const scCount = projects.filter((p) => p.priority_quota === 'SC_MANDATE').length;
  const stCount = projects.filter((p) => p.priority_quota === 'ST_MANDATE').length;

  return {
    total_entitlement_cr: 25.0,
    sanctioned_amount_cr: Number((sanctionedSum / 10000000).toFixed(2)),
    expenditure_amount_cr: Number((expSum / 10000000).toFixed(2)),
    unspent_balance_cr: Number(Math.max(0, (sanctionedSum - expSum) / 10000000).toFixed(2)),
    total_works: total,
    proposed_works: projects.filter((p) => p.status === 'PROPOSED' || p.status === 'SCRUTINIZED').length,
    sanctioned_works: projects.filter((p) => p.status === 'SANCTIONED' || p.status === 'WORK_ORDERED').length,
    completed_works: projects.filter((p) => p.status === 'COMPLETED').length,
    in_progress_works: projects.filter((p) => p.status === 'IN_PROGRESS').length,
    stalled_works: projects.filter((p) => p.status === 'STALLED').length,
    sc_quota_pct: total > 0 ? Number(((scCount / total) * 100).toFixed(1)) : 0,
    st_quota_pct: total > 0 ? Number(((stCount / total) * 100).toFixed(1)) : 0,
    ai_flagged_count: projects.filter((p) => p.is_anomaly || p.delay_risk_score > 60).length,
  };
}
