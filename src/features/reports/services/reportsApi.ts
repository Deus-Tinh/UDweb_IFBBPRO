import { httpDownload, httpRequest } from '@/shared/services';
import type { DownloadResult } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  EnrollmentReportFilters,
  EnrollmentReportResult,
  LearningTeachingFilters,
  LearningTeachingReportResult,
  ReportExportParams,
} from '../types/reports.types';

export async function fetchEnrollmentCapacityReport(
  filters: EnrollmentReportFilters = {},
): Promise<EnrollmentReportResult> {
  const qs = new URLSearchParams();
  if (filters.fromDate) qs.set('fromDate', filters.fromDate);
  if (filters.toDate) qs.set('toDate', filters.toDate);
  if (filters.courseId) qs.set('courseId', String(filters.courseId));
  if (filters.campusId) qs.set('campusId', String(filters.campusId));
  if (filters.status) qs.set('status', filters.status);
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  const res = await httpRequest<ApiResponse<EnrollmentReportResult>>(
    `/reports/enrollments${suffix}`,
  );
  return res.data;
}

export async function fetchLearningTeachingReport(
  filters: LearningTeachingFilters = {},
): Promise<LearningTeachingReportResult> {
  const qs = new URLSearchParams();
  if (filters.fromDate) qs.set('fromDate', filters.fromDate);
  if (filters.toDate) qs.set('toDate', filters.toDate);
  if (filters.courseId) qs.set('courseId', String(filters.courseId));
  if (filters.campusId) qs.set('campusId', String(filters.campusId));
  if (filters.teacherId) qs.set('teacherId', String(filters.teacherId));
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  const res = await httpRequest<ApiResponse<LearningTeachingReportResult>>(
    `/reports/learning-teaching${suffix}`,
  );
  return res.data;
}

export async function downloadReportExport(params: ReportExportParams): Promise<DownloadResult> {
  const qs = new URLSearchParams();
  qs.set('reportType', params.reportType);
  qs.set('format', params.format);
  if (params.fromDate) qs.set('fromDate', params.fromDate);
  if (params.toDate) qs.set('toDate', params.toDate);
  if (params.courseId) qs.set('courseId', String(params.courseId));
  if (params.campusId) qs.set('campusId', String(params.campusId));
  if (params.teacherId) qs.set('teacherId', String(params.teacherId));
  if (params.status) qs.set('status', params.status);
  return httpDownload(`/reports/export?${qs.toString()}`, { method: 'GET' });
}
