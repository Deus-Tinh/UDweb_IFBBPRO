import { httpDownloadBlob, httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';

export type ApplicationTargetRole = 'teacher' | 'staff';
export type ApplicationStatus = 'pending' | 'approved' | 'rejected';

export interface ApplicationCourseOption {
  id: number;
  courseCode: string;
  title: string;
}

export interface MyJobApplicationRow {
  id: number;
  targetRole: ApplicationTargetRole;
  specialization: string | null;
  qualification: string | null;
  desiredCourseIds: number[];
  desiredCourseCodes: string[];
  department: string | null;
  experienceNote: string | null;
  cvOriginalName: string;
  cvMimeType: string;
  cvSizeBytes: number;
  status: ApplicationStatus;
  decisionReason: string | null;
  reviewedAt: string | null;
  createdAt: string;
}

export interface AdminJobApplicationRow extends MyJobApplicationRow {
  userId: number;
  fullName: string;
  email: string;
  phone: string | null;
  currentRole: string;
  address: string | null;
  bio: string | null;
  createdTeacherId: number | null;
  reviewedByName: string | null;
}

export interface AdminApplicationsData {
  applications: AdminJobApplicationRow[];
  courses: ApplicationCourseOption[];
  summary: { pending: number; approved: number; rejected: number };
}

export async function fetchApplicationCourses(): Promise<ApplicationCourseOption[]> {
  const res =
    await httpRequest<ApiResponse<{ courses: ApplicationCourseOption[] }>>('/applications/courses');
  return res.data.courses;
}

export async function fetchMyApplications(): Promise<MyJobApplicationRow[]> {
  const res =
    await httpRequest<ApiResponse<{ applications: MyJobApplicationRow[] }>>('/applications/my');
  return res.data.applications;
}

export async function submitJobApplication(payload: {
  targetRole: ApplicationTargetRole;
  specialization?: string;
  qualification?: string;
  desiredCourseIds?: number[];
  department?: string;
  experienceNote?: string;
  cvFileName: string;
  cvContentBase64: string;
}): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number }>>('/applications', {
    method: 'POST',
    body: payload,
  });
  return res.message ?? 'Đã nộp hồ sơ ứng tuyển thành công.';
}

export async function fetchAdminApplications(status?: string): Promise<AdminApplicationsData> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : '';
  const res = await httpRequest<ApiResponse<AdminApplicationsData>>(`/admin/applications${qs}`);
  return res.data;
}

export async function downloadAdminApplicationCv(appId: number): Promise<Blob> {
  return httpDownloadBlob(`/admin/applications/${appId}/cv`);
}

export type CvExtractionMode = 'hybrid_ai' | 'local_regex';

export interface CvExtractedDraft {
  fullName: string;
  email: string;
  phone: string;
  specialization: string;
  qualification: string;
  address: string;
  bio: string;
  suggestedCourseIds: number[];
}

export interface CvMatchedUserHint {
  id: number;
  email: string;
  fullName: string;
  role: string;
  accountStatus: string;
  teacherId: number | null;
  teacherCode: string | null;
}

export interface CvMatchedTeacherHint {
  id: number;
  teacherCode: string;
  fullName: string;
  email: string;
  phone: string;
  userId: number | null;
}

export interface CvExtractionResult {
  extractionMode: CvExtractionMode;
  fileName: string;
  fileSizeBytes: number;
  draft: CvExtractedDraft;
  matchedUser: CvMatchedUserHint | null;
  matchedTeacher: CvMatchedTeacherHint | null;
  warnings: string[];
  rawTextPreview: string;
}

export interface ImportTeacherFromCvPayload {
  accountMode: 'link_existing' | 'create_new';
  userId?: number;
  initialPassword?: string;
  fullName: string;
  email?: string;
  phone: string;
  specialization: string;
  qualification?: string;
  address?: string;
  bio?: string;
  courseIds: number[];
}

export interface ImportTeacherFromCvResult {
  teacherId: number;
  teacherCode: string;
  userId: number;
  email: string;
  accountMode: 'link_existing' | 'create_new';
  courseIds: number[];
  generatedPassword: string | null;
}

export async function decideAdminApplication(
  appId: number,
  payload: {
    decision: 'approved' | 'rejected';
    reason?: string;
    courseIds?: number[];
    department?: string;
    fullName?: string;
    phone?: string;
    specialization?: string;
    qualification?: string;
    address?: string;
    bio?: string;
  },
): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number }>>(
    `/admin/applications/${appId}/decision`,
    {
      method: 'POST',
      body: payload,
    },
  );
  return res.message ?? 'Đã xử lý hồ sơ ứng tuyển.';
}

export async function extractApplicationCvDraft(appId: number): Promise<CvExtractionResult> {
  const res = await httpRequest<ApiResponse<CvExtractionResult>>(
    `/admin/applications/${appId}/extract-cv`,
    {
      method: 'POST',
      body: {},
    },
  );
  return res.data;
}

export async function extractTeacherCvDraft(payload: {
  cvFileName: string;
  cvContentBase64: string;
}): Promise<CvExtractionResult> {
  const res = await httpRequest<ApiResponse<CvExtractionResult>>('/admin/teachers/cv-extract', {
    method: 'POST',
    body: payload,
  });
  return res.data;
}

export async function importTeacherFromCv(
  payload: ImportTeacherFromCvPayload,
): Promise<{ data: ImportTeacherFromCvResult; message: string }> {
  const res = await httpRequest<ApiResponse<ImportTeacherFromCvResult>>(
    '/admin/teachers/import-from-cv',
    {
      method: 'POST',
      body: payload,
    },
  );
  return {
    data: res.data,
    message: res.message ?? 'Đã tạo hồ sơ và phân quyền Giáo viên thành công.',
  };
}
