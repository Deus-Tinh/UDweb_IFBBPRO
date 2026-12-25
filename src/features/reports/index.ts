export const REPORTS_FEATURE_KEY = 'reports' as const;

export { EnrollmentReportPanel } from './components/EnrollmentReportPanel';
export { LearningTeachingReportPanel } from './components/LearningTeachingReportPanel';
export { ReportExportPanel } from './components/ReportExportPanel';
export type { ReportExportPanelProps } from './components/ReportExportPanel';
export {
  downloadReportExport,
  fetchEnrollmentCapacityReport,
  fetchLearningTeachingReport,
} from './services/reportsApi';
export type {
  CapacityBand,
  EnrollmentClassReportRow,
  EnrollmentCourseReportRow,
  EnrollmentReportFilters,
  EnrollmentReportKpis,
  EnrollmentReportResult,
  LearningClassReportRow,
  LearningTeachingFilters,
  LearningTeachingKpis,
  LearningTeachingReportResult,
  ReportExportFormat,
  ReportExportParams,
  ReportExportType,
  TeachingTeacherReportRow,
} from './types/reports.types';
