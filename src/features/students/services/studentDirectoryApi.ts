import { httpDownload, httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  ApproveLinkRequestResult,
  CreateStudentPayload,
  LinkRequestStatus,
  StudentDirectoryRow,
  StudentDuplicateCheckResult,
  StudentImportPayload,
  StudentImportResult,
  StudentLinkRequestRow,
  StudentSpreadsheetFormat,
  StudentStatus,
  UpdateStudentPayload,
} from '../types/studentDirectory.types';

export interface StudentListFilters {
  q?: string;
  status?: StudentStatus | '';
  debtStatus?: 'has_debt' | 'settled' | '';
  classId?: number;
  courseId?: number;
}

export async function fetchStudentsDirectory(
  filters: StudentListFilters = {},
): Promise<StudentDirectoryRow[]> {
  const params = new URLSearchParams();
  if (filters.q?.trim()) params.set('q', filters.q.trim());
  if (filters.status) params.set('status', filters.status);
  if (filters.debtStatus) params.set('debtStatus', filters.debtStatus);
  if (filters.classId) params.set('classId', String(filters.classId));
  if (filters.courseId) params.set('courseId', String(filters.courseId));

  const query = params.toString();
  const res = await httpRequest<ApiResponse<{ items: StudentDirectoryRow[]; total: number }>>(
    `/students${query ? `?${query}` : ''}`,
  );
  return res.data.items;
}

export async function checkStudentDuplicateRequest(payload: {
  phone?: string;
  fullName?: string;
  dateOfBirth?: string;
  excludeStudentId?: number;
}): Promise<StudentDuplicateCheckResult> {
  const res = await httpRequest<ApiResponse<StudentDuplicateCheckResult>>(
    '/students/check-duplicate',
    {
      method: 'POST',
      body: payload,
    },
  );
  return res.data;
}

export async function createStudentRecord(
  payload: CreateStudentPayload,
): Promise<{ id: number; studentCode: string; fullName: string }> {
  const res = await httpRequest<ApiResponse<{ id: number; studentCode: string; fullName: string }>>(
    '/students',
    {
      method: 'POST',
      body: payload,
    },
  );
  return res.data;
}

export async function updateStudentRecord(
  studentId: number,
  payload: UpdateStudentPayload,
): Promise<StudentDirectoryRow> {
  const res = await httpRequest<ApiResponse<StudentDirectoryRow>>(`/students/${studentId}`, {
    method: 'PATCH',
    body: payload,
  });
  return res.data;
}

export async function fetchStudentLinkRequests(
  status: LinkRequestStatus | 'all' = 'pending',
): Promise<StudentLinkRequestRow[]> {
  const res = await httpRequest<ApiResponse<{ items: StudentLinkRequestRow[]; total: number }>>(
    `/staff/student-link-requests?status=${encodeURIComponent(status)}`,
  );
  return res.data.items;
}

export async function approveStudentLinkRequest(
  requestId: number,
  payload: { studentId?: number; note?: string } = {},
): Promise<ApproveLinkRequestResult> {
  const res = await httpRequest<ApiResponse<ApproveLinkRequestResult>>(
    `/staff/student-link-requests/${requestId}/approve`,
    {
      method: 'POST',
      body: payload,
    },
  );
  return res.data;
}

export async function rejectStudentLinkRequest(
  requestId: number,
  note: string,
): Promise<{ requestId: number; status: 'rejected' }> {
  const res = await httpRequest<ApiResponse<{ requestId: number; status: 'rejected' }>>(
    `/staff/student-link-requests/${requestId}/reject`,
    {
      method: 'POST',
      body: { note },
    },
  );
  return res.data;
}

function triggerBrowserDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export async function downloadStudentImportTemplate(
  format: StudentSpreadsheetFormat = 'xlsx',
): Promise<string> {
  const res = await httpDownload(`/students/import-template?format=${encodeURIComponent(format)}`);
  const filename = res.filename || `mau-nhap-hoc-vien-ifbbpro.${format}`;
  triggerBrowserDownload(res.blob, filename);
  return filename;
}

export async function exportStudentsSpreadsheet(
  filters: StudentListFilters = {},
  format: StudentSpreadsheetFormat = 'xlsx',
): Promise<string> {
  const params = new URLSearchParams();
  params.set('format', format);
  if (filters.q?.trim()) params.set('q', filters.q.trim());
  if (filters.status) params.set('status', filters.status);
  if (filters.debtStatus) params.set('debtStatus', filters.debtStatus);
  if (filters.classId) params.set('classId', String(filters.classId));
  if (filters.courseId) params.set('courseId', String(filters.courseId));

  const res = await httpDownload(`/students/export?${params.toString()}`);
  const filename = res.filename || `danh-sach-hoc-vien.${format}`;
  triggerBrowserDownload(res.blob, filename);
  return filename;
}

export async function importStudentsBatch(
  payload: StudentImportPayload,
): Promise<{ result: StudentImportResult; message: string }> {
  const res = await httpRequest<ApiResponse<StudentImportResult>>('/students/import', {
    method: 'POST',
    body: payload,
  });
  return {
    result: res.data,
    message: res.message || 'Đã xử lý nhập danh sách học viên.',
  };
}
