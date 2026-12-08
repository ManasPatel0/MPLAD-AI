import { describe, it, expect } from 'vitest';
import {
  classifyRiskTier,
  computeKpisFromProjects,
  computeRiskHistogram,
  DEFAULT_FILTERS,
  deriveFinancialYear,
  filterProjects,
  normalizeBackendProject,
} from '../projectNormalizer';
import { buildProjectsCsvContent } from '../exportReports';
import { MOCK_PROJECTS } from '../../data/mockData';
import { BackendProjectResponse } from '../../types';

describe('Member 5 Project Normalizer & Risk Tiers', () => {
  it('classifies official 4-tier risk scores accurately', () => {
    expect(classifyRiskTier(0)).toBe('LOW');
    expect(classifyRiskTier(30)).toBe('LOW');
    expect(classifyRiskTier(30.01)).toBe('MEDIUM');
    expect(classifyRiskTier(60)).toBe('MEDIUM');
    expect(classifyRiskTier(60.01)).toBe('HIGH');
    expect(classifyRiskTier(80)).toBe('HIGH');
    expect(classifyRiskTier(80.01)).toBe('CRITICAL');
    expect(classifyRiskTier(100)).toBe('CRITICAL');
  });

  it('derives Indian fiscal year across April/March boundary', () => {
    expect(deriveFinancialYear('2026-04-01')).toBe('2026-27');
    expect(deriveFinancialYear('2026-03-31')).toBe('2025-26');
    expect(deriveFinancialYear('2025-11-15')).toBe('2025-26');
  });

  it('normalizes backend ProjectResponse into ProjectItem', () => {
    const raw: BackendProjectResponse = {
      id: 'uuid-123',
      project_code: 'MPLADS-2024-UP-001',
      constituency_id: 'const-1',
      district_id: 'dist-1',
      agency_id: 'ag-1',
      title: 'Solar RO Plant',
      description: 'Community RO water plant',
      category: 'DRINKING_WATER',
      priority_quota: 'SC_MANDATE',
      estimated_cost: '4500000.00',
      sanctioned_cost: '4250000.00',
      actual_expenditure: '2125000.00',
      status: 'IN_PROGRESS',
      latitude: '25.3176',
      longitude: '82.9739',
      location_address: 'Rohania Block, Varanasi District',
      recommendation_date: '2026-05-01',
      target_completion_date: '2026-12-31',
      delay_risk_score: '74.50',
      is_anomaly: true,
      created_at: '2026-05-01T00:00:00Z',
      updated_at: '2026-05-01T00:00:00Z',
    };

    const normalized = normalizeBackendProject(raw);
    expect(normalized.state).toBe('Uttar Pradesh');
    expect(normalized.district_name).toBe('Varanasi');
    expect(normalized.risk_level).toBe('HIGH');
    expect(normalized.financial_year).toBe('2026-27');
    expect(normalized.progress_percentage).toBe(50);
  });
});

describe('Member 5 Multi-Parametric Filter & Analytics Helpers', () => {
  it('filters by state, financial year, and risk tier simultaneously', () => {
    const filtered = filterProjects(MOCK_PROJECTS, {
      ...DEFAULT_FILTERS,
      state: 'Karnataka',
      riskLevel: 'CRITICAL',
    });
    expect(filtered.length).toBe(1);
    expect(filtered[0].project_code).toBe('MPLADS-KA-2025-0011');
  });

  it('computes 4-tier risk histogram summing to total projects', () => {
    const buckets = computeRiskHistogram(MOCK_PROJECTS);
    const total = buckets.reduce((acc, b) => acc + b.count, 0);
    expect(buckets).toHaveLength(4);
    expect(total).toBe(MOCK_PROJECTS.length);
  });

  it('computes KPI summary with SC/ST quota percentages', () => {
    const kpis = computeKpisFromProjects(MOCK_PROJECTS);
    expect(kpis.total_works).toBe(MOCK_PROJECTS.length);
    expect(kpis.sc_quota_pct).toBeGreaterThan(0);
    expect(kpis.st_quota_pct).toBeGreaterThan(0);
  });
});

describe('Member 5 CSV Export Formatter', () => {
  it('escapes commas and quotes cleanly with UTF-8 BOM', () => {
    const sample = [
      {
        ...MOCK_PROJECTS[0],
        title: 'Solar Lights, Phase "A"',
      },
    ];
    const csv = buildProjectsCsvContent(sample);
    expect(csv.startsWith('\uFEFFProject Code,Title,')).toBe(true);
    expect(csv).toContain('"Solar Lights, Phase ""A"""');
  });
});
