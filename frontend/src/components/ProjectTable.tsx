import React, { useState, useMemo, useEffect } from 'react';
import {
  Search,
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileQuestion,
  Info,
  Copy,
  TrendingUp,
  RotateCcw,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  X,
  MapPin,
} from 'lucide-react';
import { MOCK_PROJECTS } from '../data/mockData';
import { fetchProjects } from '../services/api';
import {
  ProjectFilterState,
  ProjectItem,
  ProjectStatus,
  RiskTier,
} from '../types';
import { DEFAULT_FILTERS, filterProjects } from '../utils/projectNormalizer';

interface ProjectTableProps {
  externalProjects?: ProjectItem[];
  isLiveApi?: boolean;
  initialRiskFilter?: string;
  pageSize?: number;
  onFilteredChange?: (filtered: ProjectItem[], filters: ProjectFilterState) => void;
  toolbarActions?: React.ReactNode;
}

type SortField = 'recommendation_date' | 'delay_risk_score' | 'estimated_cost' | 'progress_percentage';

export const ProjectTable: React.FC<ProjectTableProps> = ({
  externalProjects,
  isLiveApi,
  initialRiskFilter = 'ALL',
  pageSize = 8,
  onFilteredChange,
  toolbarActions,
}) => {
  const [internalProjects, setInternalProjects] = useState<ProjectItem[]>(MOCK_PROJECTS);
  const [internalLive, setInternalLive] = useState<boolean>(false);
  const [filters, setFilters] = useState<ProjectFilterState>({
    ...DEFAULT_FILTERS,
    riskLevel: initialRiskFilter,
  });
  const [sortField, setSortField] = useState<SortField>('delay_risk_score');
  const [sortDesc, setSortDesc] = useState<boolean>(true);
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [selectedProject, setSelectedProject] = useState<ProjectItem | null>(null);

  useEffect(() => {
    if (externalProjects) return;
    let active = true;
    fetchProjects({ limit: 100 }).then((res) => {
      if (!active) return;
      if (res && res.items.length > 0) {
        setInternalProjects(res.items);
        setInternalLive(true);
      } else {
        setInternalProjects(MOCK_PROJECTS);
        setInternalLive(false);
      }
    });
    return () => {
      active = false;
    };
  }, [externalProjects]);

  useEffect(() => {
    setFilters((prev) =>
      prev.riskLevel === initialRiskFilter
        ? prev
        : { ...prev, riskLevel: initialRiskFilter || 'ALL' }
    );
    setCurrentPage(1);
  }, [initialRiskFilter]);

  const sourceProjects = externalProjects ?? internalProjects;
  const liveMode = isLiveApi ?? internalLive;

  // Dynamic dropdown option lists derived from active dataset
  const filterOptions = useMemo(() => {
    const states = Array.from(new Set(sourceProjects.map((p) => p.state))).sort();
    const districts = Array.from(
      new Set(
        sourceProjects
          .filter((p) => filters.state === 'ALL' || p.state === filters.state)
          .map((p) => p.district_name)
      )
    ).sort();
    const constituencies = Array.from(
      new Set(
        sourceProjects
          .filter((p) => filters.state === 'ALL' || p.state === filters.state)
          .map((p) => p.constituency_name)
      )
    ).sort();
    const years = Array.from(new Set(sourceProjects.map((p) => p.financial_year))).sort().reverse();
    const agencies = Array.from(new Set(sourceProjects.map((p) => p.agency_name))).sort();
    return { states, districts, constituencies, years, agencies };
  }, [sourceProjects, filters.state]);

  const filteredAndSorted = useMemo(() => {
    const filtered = filterProjects(sourceProjects, filters);
    return [...filtered].sort((a, b) => {
      let numA = 0;
      let numB = 0;
      if (sortField === 'recommendation_date') {
        numA = new Date(a.recommendation_date).getTime() || 0;
        numB = new Date(b.recommendation_date).getTime() || 0;
      } else {
        numA = Number(a[sortField]) || 0;
        numB = Number(b[sortField]) || 0;
      }
      const diff = numA - numB;
      return sortDesc ? -diff : diff;
    });
  }, [sourceProjects, filters, sortField, sortDesc]);

  useEffect(() => {
    onFilteredChange?.(filteredAndSorted, filters);
  }, [filteredAndSorted, filters, onFilteredChange]);

  const totalPages = Math.max(1, Math.ceil(filteredAndSorted.length / pageSize));
  const safePage = Math.min(currentPage, totalPages);
  const paginatedItems = filteredAndSorted.slice(
    (safePage - 1) * pageSize,
    safePage * pageSize
  );

  const updateFilter = <K extends keyof ProjectFilterState>(
    key: K,
    value: ProjectFilterState[K]
  ) => {
    setFilters((prev) => ({
      ...prev,
      [key]: value,
      ...(key === 'state' ? { district: 'ALL', constituency: 'ALL' } : {}),
    }));
    setCurrentPage(1);
  };

  const resetFilters = () => {
    setFilters(DEFAULT_FILTERS);
    setCurrentPage(1);
  };

  const toggleSort = (field: SortField) => {
    if (sortField === field) {
      setSortDesc((prev) => !prev);
    } else {
      setSortField(field);
      setSortDesc(true);
    }
  };

  const hasActiveFilters = Object.entries(filters).some(
    ([k, v]) => (k === 'search' ? v.trim() !== '' : v !== 'ALL')
  );

  const renderStatusBadge = (status: ProjectStatus) => {
    switch (status) {
      case 'COMPLETED':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
            <CheckCircle2 className="w-3 h-3 text-emerald-600" />
            Completed
          </span>
        );
      case 'IN_PROGRESS':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-blue-50 text-blue-700 border border-blue-200">
            <Clock className="w-3 h-3 text-blue-600" />
            In Progress
          </span>
        );
      case 'SCRUTINIZED':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700 border border-amber-200">
            <FileQuestion className="w-3 h-3 text-amber-600" />
            Scrutinized
          </span>
        );
      case 'PROPOSED':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-purple-50 text-purple-700 border border-purple-200">
            Proposed
          </span>
        );
      case 'STALLED':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-rose-50 text-rose-700 border border-rose-200">
            <AlertTriangle className="w-3 h-3 text-rose-600" />
            Stalled
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-100 text-slate-700">
            {status.replace(/_/g, ' ')}
          </span>
        );
    }
  };

  const renderRiskBadge = (item: ProjectItem) => {
    const tierStyles: Record<RiskTier, string> = {
      LOW: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      MEDIUM: 'bg-amber-50 text-amber-800 border-amber-200',
      HIGH: 'bg-orange-50 text-orange-800 border-orange-200',
      CRITICAL: 'bg-rose-50 text-rose-700 border-rose-200 font-bold',
    };

    return (
      <div className="inline-flex flex-col items-end gap-1">
        <span
          className={`inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded border font-semibold ${
            tierStyles[item.risk_level]
          }`}
        >
          {item.risk_level} ({item.delay_risk_score})
        </span>
        {item.is_anomaly && item.anomaly_type === 'DUPLICATE_OVERLAP' && (
          <span className="inline-flex items-center gap-1 text-[10px] text-rose-700 font-semibold">
            <Copy className="w-2.5 h-2.5" /> Duplicate
          </span>
        )}
        {item.is_anomaly && item.anomaly_type === 'COST_OUTLIER' && (
          <span className="inline-flex items-center gap-1 text-[10px] text-amber-700 font-semibold">
            <TrendingUp className="w-2.5 h-2.5" /> SOR Outlier
          </span>
        )}
      </div>
    );
  };

  const renderQuotaBadge = (quota: ProjectItem['priority_quota']) => {
    if (quota === 'SC_MANDATE') {
      return (
        <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 border border-amber-200">
          SC (15%)
        </span>
      );
    }
    if (quota === 'ST_MANDATE') {
      return (
        <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 border border-emerald-200">
          ST (7.5%)
        </span>
      );
    }
    return (
      <span className="text-[10px] font-medium px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
        General
      </span>
    );
  };

  const formatLakhs = (val: number) => {
    if (val === 0) return '₹ 0';
    return `₹ ${(val / 100000).toFixed(2)} L`;
  };

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
      {/* Header & Search */}
      <div className="p-4 border-b border-slate-200 space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-bold text-slate-900 tracking-tight">
                Multi-Parametric Project Explorer & Audit Ledger
              </h3>
              <span className="text-[10px] font-bold bg-slate-100 text-slate-700 px-2 py-0.5 rounded-full border border-slate-200 font-mono">
                {filteredAndSorted.length} / {sourceProjects.length} works
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Filter by State, District, Constituency, Financial Year, Sector, Agency, and 4-Tier AI Risk.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                placeholder="Search code, title, site..."
                value={filters.search}
                onChange={(e) => updateFilter('search', e.target.value)}
                className="text-xs pl-8 pr-3 py-1.5 bg-slate-50 border border-slate-200 rounded-lg focus:outline-hidden focus:ring-1 focus:ring-blue-500 focus:bg-white w-52 sm:w-60"
              />
            </div>

            {hasActiveFilters && (
              <button
                type="button"
                onClick={resetFilters}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-rose-700 bg-rose-50 border border-rose-200 hover:bg-rose-100 transition-colors"
              >
                <RotateCcw className="w-3 h-3" />
                Reset
              </button>
            )}

            {toolbarActions}
          </div>
        </div>

        {/* Multi-Parametric Filter Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
          <select
            aria-label="Filter by State"
            value={filters.state}
            onChange={(e) => updateFilter('state', e.target.value)}
            className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-700"
          >
            <option value="ALL">All States</option>
            {filterOptions.states.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by District"
            value={filters.district}
            onChange={(e) => updateFilter('district', e.target.value)}
            className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-700"
          >
            <option value="ALL">All Districts</option>
            {filterOptions.districts.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by Constituency"
            value={filters.constituency}
            onChange={(e) => updateFilter('constituency', e.target.value)}
            className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-700"
          >
            <option value="ALL">All Constituencies</option>
            {filterOptions.constituencies.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by Financial Year"
            value={filters.financialYear}
            onChange={(e) => updateFilter('financialYear', e.target.value)}
            className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-700"
          >
            <option value="ALL">All FYs</option>
            {filterOptions.years.map((fy) => (
              <option key={fy} value={fy}>
                FY {fy}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by Sector"
            value={filters.category}
            onChange={(e) => updateFilter('category', e.target.value)}
            className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-700"
          >
            <option value="ALL">All Sectors</option>
            <option value="DRINKING_WATER">Drinking Water</option>
            <option value="ROADS_BRIDGES">Roads & Bridges</option>
            <option value="IRRIGATION">Irrigation</option>
            <option value="COMMUNITY_INFRASTRUCTURE">Community Infra</option>
            <option value="PUBLIC_HEALTH">Public Health</option>
            <option value="SANITATION">Sanitation</option>
            <option value="EDUCATION">Education</option>
            <option value="OTHER">Other</option>
          </select>

          <select
            aria-label="Filter by Implementing Agency"
            value={filters.agency}
            onChange={(e) => updateFilter('agency', e.target.value)}
            className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-700"
          >
            <option value="ALL">All Agencies</option>
            {filterOptions.agencies.map((ag) => (
              <option key={ag} value={ag}>
                {ag}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by Risk Level"
            value={filters.riskLevel}
            onChange={(e) => updateFilter('riskLevel', e.target.value)}
            className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-700"
          >
            <option value="ALL">All Risk Tiers</option>
            <option value="LOW">Low (0–30)</option>
            <option value="MEDIUM">Medium (31–60)</option>
            <option value="HIGH">High (61–80)</option>
            <option value="CRITICAL">Critical (81–100)</option>
          </select>

          <select
            aria-label="Filter by Status"
            value={filters.status}
            onChange={(e) => updateFilter('status', e.target.value)}
            className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-700"
          >
            <option value="ALL">All Statuses</option>
            <option value="PROPOSED">Proposed</option>
            <option value="SCRUTINIZED">Scrutinized</option>
            <option value="SANCTIONED">Sanctioned</option>
            <option value="WORK_ORDERED">Work Ordered</option>
            <option value="IN_PROGRESS">In Progress</option>
            <option value="STALLED">Stalled</option>
            <option value="COMPLETED">Completed</option>
            <option value="REJECTED">Rejected</option>
          </select>
        </div>
      </div>

      {/* Data Source Notice */}
      <div className="bg-slate-50 px-4 py-2 border-b border-slate-200 flex items-center justify-between text-xs text-slate-600">
        <div className="flex items-center gap-2">
          <Info className="w-3.5 h-3.5 text-blue-600 shrink-0" />
          <span>
            {liveMode
              ? 'Connected to Live FastAPI /api/v1/projects gateway.'
              : 'Standalone Demo Mode: Displaying multi-state curated MPLADS dataset.'}
          </span>
        </div>
        <span className="hidden sm:inline text-[11px] text-slate-400">
          Click any row to inspect work summary
        </span>
      </div>

      {/* Table Element */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs text-slate-700">
          <thead className="bg-slate-100/75 text-slate-600 uppercase font-bold text-[10px] tracking-wider border-b border-slate-200">
            <tr>
              <th scope="col" className="px-4 py-3">Work Code & Title</th>
              <th scope="col" className="px-3 py-3">Location & Agency</th>
              <th scope="col" className="px-3 py-3">Sector / Quota</th>
              <th
                scope="col"
                onClick={() => toggleSort('estimated_cost')}
                className="px-3 py-3 cursor-pointer hover:text-slate-900 select-none"
              >
                <span className="inline-flex items-center gap-1">
                  Outlay <ArrowUpDown className="w-3 h-3" />
                </span>
              </th>
              <th
                scope="col"
                onClick={() => toggleSort('progress_percentage')}
                className="px-3 py-3 cursor-pointer hover:text-slate-900 select-none"
              >
                <span className="inline-flex items-center gap-1">
                  Progress <ArrowUpDown className="w-3 h-3" />
                </span>
              </th>
              <th scope="col" className="px-3 py-3">Status</th>
              <th
                scope="col"
                onClick={() => toggleSort('delay_risk_score')}
                className="px-4 py-3 text-right cursor-pointer hover:text-slate-900 select-none"
              >
                <span className="inline-flex items-center justify-end gap-1">
                  AI Risk Tier <ArrowUpDown className="w-3 h-3" />
                </span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {paginatedItems.length === 0 ? (
              <tr>
                <td colSpan={7} className="text-center py-10 text-slate-400">
                  No developmental works match the selected filter criteria.
                </td>
              </tr>
            ) : (
              paginatedItems.map((project) => (
                <tr
                  key={project.id}
                  onClick={() => setSelectedProject(project)}
                  className="hover:bg-blue-50/40 transition-colors cursor-pointer"
                >
                  {/* Code & Title */}
                  <td className="px-4 py-3 max-w-xs">
                    <div className="flex items-center gap-2 font-mono text-[10px] font-bold text-slate-500">
                      <span>{project.project_code}</span>
                      <span className="px-1 py-0.2 rounded bg-slate-100 text-slate-600">
                        FY {project.financial_year}
                      </span>
                    </div>
                    <div className="font-semibold text-slate-900 line-clamp-1 mt-0.5">
                      {project.title}
                    </div>
                    <div className="text-[11px] text-slate-400 line-clamp-1 mt-0.5">
                      {project.location_address}
                    </div>
                  </td>

                  {/* Location & Agency */}
                  <td className="px-3 py-3 whitespace-nowrap">
                    <div className="font-medium text-slate-800">
                      {project.district_name}, {project.state}
                    </div>
                    <div className="text-[11px] text-slate-400 max-w-[180px] truncate">
                      {project.agency_name}
                    </div>
                  </td>

                  {/* Sector & Quota */}
                  <td className="px-3 py-3 whitespace-nowrap">
                    <div className="font-medium text-slate-700 mb-1">
                      {project.category.replace(/_/g, ' ')}
                    </div>
                    {renderQuotaBadge(project.priority_quota)}
                  </td>

                  {/* Outlay */}
                  <td className="px-3 py-3 whitespace-nowrap font-mono">
                    <div className="font-bold text-slate-900">
                      {formatLakhs(project.sanctioned_cost || project.estimated_cost)}
                    </div>
                    <div className="text-[10px] text-slate-400">
                      Exp: {formatLakhs(project.actual_expenditure)}
                    </div>
                  </td>

                  {/* Progress */}
                  <td className="px-3 py-3 whitespace-nowrap">
                    <div className="flex items-center gap-2">
                      <div className="w-16 bg-slate-200 rounded-full h-1.5 overflow-hidden">
                        <div
                          className={`h-1.5 rounded-full ${
                            project.progress_percentage === 100
                              ? 'bg-emerald-500'
                              : 'bg-blue-600'
                          }`}
                          style={{ width: `${project.progress_percentage}%` }}
                        />
                      </div>
                      <span className="text-[11px] font-mono text-slate-600">
                        {project.progress_percentage}%
                      </span>
                    </div>
                  </td>

                  {/* Status */}
                  <td className="px-3 py-3 whitespace-nowrap">
                    {renderStatusBadge(project.status)}
                  </td>

                  {/* AI Risk */}
                  <td className="px-4 py-3 whitespace-nowrap text-right">
                    {renderRiskBadge(project)}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination Footer */}
      {totalPages > 1 && (
        <div className="px-4 py-3 border-t border-slate-200 bg-slate-50/70 flex items-center justify-between text-xs text-slate-600">
          <span>
            Showing {(safePage - 1) * pageSize + 1}–
            {Math.min(safePage * pageSize, filteredAndSorted.length)} of{' '}
            {filteredAndSorted.length}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={safePage <= 1}
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              className="p-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 disabled:opacity-40"
            >
              <ChevronLeft className="w-3.5 h-3.5" />
            </button>
            <span className="font-mono text-[11px] px-2">
              Page {safePage} / {totalPages}
            </span>
            <button
              type="button"
              disabled={safePage >= totalPages}
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              className="p-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 disabled:opacity-40"
            >
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* Quick Project Preview Modal */}
      {selectedProject && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-lg w-full overflow-hidden">
            <div className="bg-slate-900 text-white px-5 py-4 flex items-center justify-between">
              <div>
                <div className="text-[11px] font-mono text-amber-400">
                  {selectedProject.project_code} • FY {selectedProject.financial_year}
                </div>
                <h4 className="font-bold text-sm text-white mt-0.5">
                  {selectedProject.title}
                </h4>
              </div>
              <button
                type="button"
                onClick={() => setSelectedProject(null)}
                className="text-slate-400 hover:text-white p-1 rounded-lg"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-5 space-y-3 text-xs text-slate-700">
              {selectedProject.description && (
                <p className="text-slate-600 leading-relaxed">{selectedProject.description}</p>
              )}
              <div className="grid grid-cols-2 gap-3 bg-slate-50 p-3 rounded-xl border border-slate-100">
                <div>
                  <span className="text-[10px] text-slate-400 block">Constituency / State</span>
                  <span className="font-semibold">
                    {selectedProject.constituency_name}, {selectedProject.state}
                  </span>
                </div>
                <div>
                  <span className="text-[10px] text-slate-400 block">Implementing Agency</span>
                  <span className="font-semibold">{selectedProject.agency_name}</span>
                </div>
                <div>
                  <span className="text-[10px] text-slate-400 block">Sanctioned Outlay</span>
                  <span className="font-mono font-bold">
                    {formatLakhs(selectedProject.sanctioned_cost || selectedProject.estimated_cost)}
                  </span>
                </div>
                <div>
                  <span className="text-[10px] text-slate-400 block">Actual Expenditure</span>
                  <span className="font-mono font-bold text-emerald-700">
                    {formatLakhs(selectedProject.actual_expenditure)}
                  </span>
                </div>
              </div>
              <div className="flex items-center justify-between pt-2">
                <span className="inline-flex items-center gap-1 text-slate-500">
                  <MapPin className="w-3.5 h-3.5 text-blue-600" />
                  {selectedProject.latitude.toFixed(4)}° N, {selectedProject.longitude.toFixed(4)}° E
                </span>
                {renderRiskBadge(selectedProject)}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
