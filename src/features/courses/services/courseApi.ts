import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  CourseCatalogRow,
  CourseEnrollmentStatus,
  CreateCoursePayload,
  UpdateCoursePayload,
} from '../types/course.types';

export async function fetchCoursesCatalog(
  filters: { languageGroup?: string; status?: CourseEnrollmentStatus | ''; q?: string } = {},
): Promise<CourseCatalogRow[]> {
  const params = new URLSearchParams();
  if (filters.languageGroup) params.set('languageGroup', filters.languageGroup);
  if (filters.status) params.set('status', filters.status);
  if (filters.q?.trim()) params.set('q', filters.q.trim());
  const query = params.toString();
  const res = await httpRequest<ApiResponse<{ items: CourseCatalogRow[]; total: number }>>(
    `/courses${query ? `?${query}` : ''}`,
  );
  return res.data.items;
}

export async function createCourseRecord(
  payload: CreateCoursePayload,
): Promise<{ id: number; courseCode: string; title: string }> {
  const res = await httpRequest<ApiResponse<{ id: number; courseCode: string; title: string }>>(
    '/courses',
    {
      method: 'POST',
      body: payload,
    },
  );
  return res.data;
}

export async function updateCourseRecord(
  courseId: number,
  payload: UpdateCoursePayload,
): Promise<CourseCatalogRow> {
  const res = await httpRequest<ApiResponse<CourseCatalogRow>>(`/courses/${courseId}`, {
    method: 'PATCH',
    body: payload,
  });
  return res.data;
}
