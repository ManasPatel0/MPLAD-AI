/**
 * Client-side Report Export Suite (PDF Executive Briefings, Excel, CSV).
 * Member 5 — Subtask 5.5 | SIH 2026 Problem Statement ID: 26102
 */

import jsPDF from 'jspdf';
import autoTable from 'jspdf-autotable';
import * as XLSX from 'xlsx';
import { KpiSummary, ProjectFilterState, ProjectItem } from '../types';

function escapeCsvCell(value: string | number | boolean | null | undefined): string {
  const str = value === null || value === undefined ? '' : String(value);
  if (str.includes('"') || str.includes(',') || str.includes('\n') || str.includes('\r')) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

/**
 * Build RFC-4180 compliant CSV string for a list of projects.
 */
export function buildProjectsCsvContent(projects: ProjectItem[]): string {
  const headers = [
    'Project Code',
    'Title',
    'State',
    'District',
    'Constituency',
    'Financial Year',
    'Sector',
    'Priority Quota',
    'Implementing Agency',
    'Estimated Cost (INR)',
    'Sanctioned Cost (INR)',
    'Actual Expenditure (INR)',
    'Progress (%)',
    'Status',
    'Risk Score',
    'Risk Tier',
    'AI Anomaly Flag',
  ];

  const rows = projects.map((p) =>
    [
      p.project_code,
      p.title,
      p.state,
      p.district_name,
      p.constituency_name,
      p.financial_year,
      p.category,
      p.priority_quota,
      p.agency_name,
      p.estimated_cost,
      p.sanctioned_cost,
      p.actual_expenditure,
      p.progress_percentage,
      p.status,
      p.delay_risk_score,
      p.risk_level,
      p.is_anomaly ? 'YES' : 'NO',
    ]
      .map(escapeCsvCell)
      .join(',')
  );

  return '\uFEFF' + [headers.join(','), ...rows].join('\r\n');
}

function triggerBlobDownload(content: BlobPart, mimeType: string, filename: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

/**
 * Download filtered projects as CSV spreadsheet.
 */
export function exportProjectsCsv(
  projects: ProjectItem[],
  filename = `MPLADS_Audit_Projects_${new Date().toISOString().slice(0, 10)}.csv`
): void {
  const csv = buildProjectsCsvContent(projects);
  triggerBlobDownload(csv, 'text/csv;charset=utf-8;', filename);
}

/**
 * Download filtered projects + KPI summary as multi-sheet Excel (.xlsx) workbook.
 */
export function exportProjectsExcel(
  projects: ProjectItem[],
  kpis: KpiSummary,
  filename = `MPLADS_Audit_Workbook_${new Date().toISOString().slice(0, 10)}.xlsx`
): void {
  const summaryRows = [
    { Metric: 'Total Works', Value: kpis.total_works },
    { Metric: 'Sanctioned Outlay (INR Cr)', Value: kpis.sanctioned_amount_cr },
    { Metric: 'Actual Expenditure (INR Cr)', Value: kpis.expenditure_amount_cr },
    { Metric: 'Unspent Balance (INR Cr)', Value: kpis.unspent_balance_cr },
    { Metric: 'Completed Works', Value: kpis.completed_works },
    { Metric: 'In Progress Works', Value: kpis.in_progress_works },
    { Metric: 'Stalled Works', Value: kpis.stalled_works },
    { Metric: 'SC Quota Allocation (%)', Value: `${kpis.sc_quota_pct}% (Min 15%)` },
    { Metric: 'ST Quota Allocation (%)', Value: `${kpis.st_quota_pct}% (Min 7.5%)` },
    { Metric: 'AI Flagged Anomalies', Value: kpis.ai_flagged_count },
  ];

  const projectRows = projects.map((p) => ({
    'Project Code': p.project_code,
    Title: p.title,
    State: p.state,
    District: p.district_name,
    Constituency: p.constituency_name,
    'Financial Year': p.financial_year,
    Sector: p.category.replace(/_/g, ' '),
    Quota: p.priority_quota,
    Agency: p.agency_name,
    'Sanctioned (INR)': p.sanctioned_cost,
    'Expenditure (INR)': p.actual_expenditure,
    'Progress %': p.progress_percentage,
    Status: p.status,
    'Risk Score': p.delay_risk_score,
    'Risk Tier': p.risk_level,
    'AI Flagged': p.is_anomaly ? 'YES' : 'NO',
  }));

  const workbook = XLSX.utils.book_new();
  const summarySheet = XLSX.utils.json_to_sheet(summaryRows);
  const projectsSheet = XLSX.utils.json_to_sheet(projectRows);
  XLSX.utils.book_append_sheet(workbook, summarySheet, 'Executive Summary');
  XLSX.utils.book_append_sheet(workbook, projectsSheet, 'Projects Audit');
  XLSX.writeFile(workbook, filename);
}

/**
 * Generate and download MoSPI Executive Briefing PDF using jsPDF + autoTable.
 */
export function exportExecutivePdfBrief(
  projects: ProjectItem[],
  kpis: KpiSummary,
  filters?: ProjectFilterState,
  filename = `MPLADS_Executive_Brief_${new Date().toISOString().slice(0, 10)}.pdf`
): void {
  const doc = new jsPDF({ orientation: 'landscape', unit: 'pt', format: 'a4' });
  const generatedAt = new Date().toLocaleString('en-IN');

  // Header Banner
  doc.setFillColor(15, 23, 42); // gov-navy
  doc.rect(0, 0, doc.internal.pageSize.getWidth(), 64, 'F');
  doc.setTextColor(255, 255, 255);
  doc.setFontSize(16);
  doc.setFont('helvetica', 'bold');
  doc.text('MPLAD-AI | MoSPI Executive Monitoring & Audit Briefing', 36, 28);
  doc.setFontSize(9);
  doc.setFont('helvetica', 'normal');
  doc.text(
    `Government of India • SIH 2026 (PS 26102) • Generated: ${generatedAt}`,
    36,
    46
  );

  // KPI Summary Table
  doc.setTextColor(15, 23, 42);
  doc.setFontSize(11);
  doc.setFont('helvetica', 'bold');
  doc.text('1. Executive KPI & Statutory Quota Summary', 36, 90);

  autoTable(doc, {
    startY: 100,
    margin: { left: 36, right: 36 },
    head: [
      [
        'Total Works',
        'Sanctioned (Cr)',
        'Expenditure (Cr)',
        'Completed',
        'Stalled',
        'SC Mandate (Min 15%)',
        'ST Mandate (Min 7.5%)',
        'AI Flags',
      ],
    ],
    body: [
      [
        String(kpis.total_works),
        `INR ${kpis.sanctioned_amount_cr.toFixed(2)} Cr`,
        `INR ${kpis.expenditure_amount_cr.toFixed(2)} Cr`,
        String(kpis.completed_works),
        String(kpis.stalled_works),
        `${kpis.sc_quota_pct}% (${kpis.sc_quota_pct >= 15 ? 'COMPLIANT' : 'SHORTFALL'})`,
        `${kpis.st_quota_pct}% (${kpis.st_quota_pct >= 7.5 ? 'COMPLIANT' : 'SHORTFALL'})`,
        String(kpis.ai_flagged_count),
      ],
    ],
    styles: { fontSize: 8.5, cellPadding: 5 },
    headStyles: { fillColor: [30, 41, 59], textColor: [255, 255, 255] },
  });

  // Active Filter Metadata
  const afterKpiY = (doc as unknown as { lastAutoTable?: { finalY: number } }).lastAutoTable?.finalY || 155;
  const activeFilterChips = filters
    ? Object.entries(filters)
        .filter(([k, v]) => (k === 'search' ? v.trim() !== '' : v !== 'ALL'))
        .map(([k, v]) => `${k}=${v}`)
        .join(' | ')
    : '';

  doc.setFontSize(11);
  doc.setFont('helvetica', 'bold');
  doc.text(
    `2. Project Audit Ledger (${projects.length} works)${
      activeFilterChips ? ` — Filters: ${activeFilterChips}` : ''
    }`,
    36,
    afterKpiY + 24
  );

  autoTable(doc, {
    startY: afterKpiY + 34,
    margin: { left: 36, right: 36 },
    head: [
      [
        'Code',
        'Title',
        'District / State',
        'Sector',
        'Sanctioned (L)',
        'Exp (L)',
        'Progress',
        'Status',
        'Risk Tier',
      ],
    ],
    body: projects.slice(0, 40).map((p) => [
      p.project_code,
      p.title.slice(0, 42),
      `${p.district_name}, ${p.state}`,
      p.category.replace(/_/g, ' '),
      ((p.sanctioned_cost || p.estimated_cost) / 100000).toFixed(2),
      (p.actual_expenditure / 100000).toFixed(2),
      `${p.progress_percentage}%`,
      p.status,
      `${p.risk_level} (${p.delay_risk_score})`,
    ]),
    styles: { fontSize: 7.5, cellPadding: 4 },
    headStyles: { fillColor: [15, 23, 42], textColor: [255, 255, 255] },
    alternateRowStyles: { fillColor: [248, 250, 252] },
  });

  doc.save(filename);
}
