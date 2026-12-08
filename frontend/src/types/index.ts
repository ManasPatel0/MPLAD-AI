/**
 * Core TypeScript definitions for MPLAD-AI Frontend (Member 5).
 * SIH 2026 | Problem Statement ID: 26102
 */

export type ProjectStatus =
  | 'PROPOSED'
  | 'SCRUTINIZED'
  | 'SANCTIONED'
  | 'WORK_ORDERED'
  | 'IN_PROGRESS'
  | 'COMPLETED'
  | 'REJECTED'
  | 'STALLED';

export type WorkCategory =
  | 'DRINKING_WATER'
  | 'EDUCATION'
  | 'PUBLIC_HEALTH'
  | 'SANITATION'
  | 'ROADS_BRIDGES'
  | 'IRRIGATION'
  | 'COMMUNITY_INFRASTRUCTURE'
  | 'OTHER';

export type PriorityQuota = 'GENERAL' | 'SC_MANDATE' | 'ST_MANDATE';

export type RiskTier = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export type SystemRole =
  | 'MOSPI_ADMIN'
  | 'DISTRICT_COLLECTOR'
  | 'MP'
  | 'AUDITOR'
  | 'IMPLEMENTING_AGENCY'
  | 'CITIZEN';

export interface ProjectItem {
  id: string;
  project_code: string;
  title: string;
  description?: string;
  category: WorkCategory;
  priority_quota: PriorityQuota;
  estimated_cost: number;
  sanctioned_cost: number;
  actual_expenditure: number;
  status: ProjectStatus;
  progress_percentage: number;
  latitude: number;
  longitude: number;
  location_address: string;
  state: string;
  district_name: string;
  constituency_name: string;
  agency_name: string;
  agency_code?: string;
  financial_year: string;
  recommendation_date: string;
  sanction_date?: string | null;
  target_completion_date: string;
  delay_risk_score: number; // 0 - 100
  risk_level: RiskTier;
  is_anomaly: boolean;
  anomaly_type?: 'DELAY_RISK' | 'DUPLICATE_OVERLAP' | 'COST_OUTLIER' | 'PAYMENT_ANOMALY' | 'NONE';
  duplicate_similarity?: number;
  constituency_id?: string;
  district_id?: string;
  agency_id?: string | null;
}

/**
 * Exact shape returned by FastAPI GET /api/v1/projects
 */
export interface BackendProjectResponse {
  id: string;
  project_code: string;
  constituency_id: string;
  district_id: string;
  agency_id?: string | null;
  recommended_by_user_id?: string | null;
  title: string;
  description: string;
  category: WorkCategory;
  priority_quota: PriorityQuota;
  estimated_cost: string | number;
  sanctioned_cost: string | number;
  actual_expenditure: string | number;
  status: ProjectStatus;
  latitude: string | number;
  longitude: string | number;
  location_address: string;
  recommendation_date: string;
  sanction_date?: string | null;
  work_order_date?: string | null;
  target_completion_date: string;
  actual_completion_date?: string | null;
  delay_risk_score: string | number;
  is_anomaly: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProjectListResponse {
  total: number;
  page: number;
  limit: number;
  items: ProjectItem[];
}

export interface BackendProjectListResponse {
  total: number;
  page: number;
  limit: number;
  items: BackendProjectResponse[];
}

export interface ProjectFilterState {
  search: string;
  state: string;
  district: string;
  constituency: string;
  financialYear: string;
  category: string;
  agency: string;
  riskLevel: string;
  status: string;
  priorityQuota: string;
}

export interface KpiSummary {
  total_entitlement_cr: number;
  sanctioned_amount_cr: number;
  expenditure_amount_cr: number;
  unspent_balance_cr: number;
  total_works: number;
  proposed_works: number;
  sanctioned_works: number;
  completed_works: number;
  in_progress_works: number;
  stalled_works: number;
  sc_quota_pct: number;
  st_quota_pct: number;
  ai_flagged_count: number;
}

export interface HealthCheckData {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  timestamp: string;
  database: {
    status: 'connected' | 'disconnected' | string;
    dialect?: string;
    driver?: string;
    target?: string;
    message?: string;
    error_detail?: string;
  };
  services: Record<string, string>;
  python_version: string;
}

export interface BackendExecutiveKpis {
  total_projects: number;
  proposed_count: number;
  sanctioned_count: number;
  in_progress_count: number;
  completed_count: number;
  stalled_count: number;
  total_estimated_cost: string | number;
  total_sanctioned_cost: string | number;
  total_actual_expenditure: string | number;
  fund_utilization_percentage: number;
  sc_quota_allocation_pct: number;
  st_quota_allocation_pct: number;
  sc_quota_mandate_met: boolean;
  st_quota_mandate_met: boolean;
  active_anomalies_count: number;
}

export interface SectorBreakdown {
  category: WorkCategory;
  project_count: number;
  sanctioned_amount: string | number;
  expenditure_amount: string | number;
}

export interface AgencyRanking {
  agency_code: string;
  agency_name: string;
  department: string;
  project_count: number;
  efficiency_rating: number;
  avg_delay_days: number;
}

export interface FundForecastSummary {
  constituency_id: string;
  constituency_name: string;
  state: string;
  fiscal_year: string;
  total_entitlement: number;
  released_by_mospi: number;
  sanctioned_amount: number;
  current_expenditure: number;
  forecasted_expenditure_by_march31: number;
  estimated_unspent_lapse_risk: number;
  sc_expenditure_pct: number;
  st_expenditure_pct: number;
  risk_category: 'LOW_LAPSE_RISK' | 'MODERATE_LAPSE_HAZARD' | 'HIGH_LAPSE_RISK';
  recommendation: string;
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: SystemRole | string;
  constituency_id?: string;
  district_id?: string;
  agency_id?: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}
