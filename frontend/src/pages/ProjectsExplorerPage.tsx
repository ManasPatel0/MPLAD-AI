import React, { useState, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Download, FileSpreadsheet, FileText, FolderSearch } from 'lucide-react';
import { ProjectTable } from '../components/ProjectTable';
import { ProjectFilterState, ProjectItem } from '../types';
import {
  computeKpisFromProjects,
  DEFAULT_FILTERS,
} from '../utils/projectNormalizer';
import {
  exportExecutivePdfBrief,
  exportProjectsCsv,
  exportProjectsExcel,
} from '../utils/exportReports';

export const ProjectsExplorerPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialRisk = searchParams.get('risk') || 'ALL';

  const [filteredProjects, setFilteredProjects] = useState<ProjectItem[]>([]);
  const [activeFilters, setActiveFilters] = useState<ProjectFilterState>(DEFAULT_FILTERS);

  const handleFilteredChange = useCallback(
    (items: ProjectItem[], filters: ProjectFilterState) => {
      setFilteredProjects(items);
      setActiveFilters(filters);
    },
    []
  );

  const filteredKpis = computeKpisFromProjects(filteredProjects);

  const exportButtons = (
    <div className="flex items-center gap-1.5">
      <button
        type="button"
        onClick={() => exportExecutivePdfBrief(filteredProjects, filteredKpis, activeFilters)}
        disabled={filteredProjects.length === 0}
        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-white border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-50 disabled:opacity-40"
      >
        <Download className="w-3 h-3" />
        PDF
      </button>
      <button
        type="button"
        onClick={() => exportProjectsExcel(filteredProjects, filteredKpis)}
        disabled={filteredProjects.length === 0}
        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-gov-navy text-white text-xs font-semibold hover:bg-gov-navy-light disabled:opacity-40"
      >
        <FileSpreadsheet className="w-3 h-3" />
        Excel
      </button>
      <button
        type="button"
        onClick={() => exportProjectsCsv(filteredProjects)}
        disabled={filteredProjects.length === 0}
        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-white border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-50 disabled:opacity-40"
      >
        <FileText className="w-3 h-3" />
        CSV
      </button>
    </div>
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold text-blue-700 mb-1">
            <FolderSearch className="w-4 h-4" />
            <span>Member 5 • Multi-Parametric Explorer</span>
          </div>
          <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900 tracking-tight">
            MPLADS Project Explorer
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 mt-1">
            Search, filter, and export developmental works across States, Districts, Constituencies, Financial Years, Sectors, Agencies, and AI Risk Tiers.
          </p>
        </div>

        <div className="text-xs text-slate-500 font-mono bg-white border border-slate-200 px-3 py-2 rounded-lg shadow-2xs">
          Active View: <strong className="text-slate-900">{filteredProjects.length}</strong> works
          {activeFilters.riskLevel !== 'ALL' ? ` • Risk: ${activeFilters.riskLevel}` : ''}
        </div>
      </div>

      <ProjectTable
        initialRiskFilter={initialRisk}
        pageSize={12}
        onFilteredChange={handleFilteredChange}
        toolbarActions={exportButtons}
      />
    </div>
  );
};
