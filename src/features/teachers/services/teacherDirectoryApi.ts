import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  CreateTeacherPayload,
  TeacherDirectoryRow,
  UpdateTeacherPayload,
} from '../types/teacherDirectory.types';

export async function fetchTeachersDirectory(q = ''): Promise<TeacherDirectoryRow[]> {
  const params = new URLSearchParams();
  if (q.trim()) params.set('q', q.trim());
  const query = params.toString();
  const res = await httpRequest<ApiResponse<{ items: TeacherDirectoryRow[]; total: number }>>(
    `/teachers${query ? `?${query}` : ''}`,
  );
  return res.data.items;
}

export async function createTeacherRecord(
  payload: CreateTeacherPayload,
): Promise<{ id: number; teacherCode: string; fullName: string }> {
  const res = await httpRequest<ApiResponse<{ id: number; teacherCode: string; fullName: string }>>(
    '/teachers',
    {
      method: 'POST',
      body: payload,
    },
  );
  return res.data;
}

export async function updateTeacherRecord(
  teacherId: number,
  payload: UpdateTeacherPayload,
): Promise<TeacherDirectoryRow> {
  const res = await httpRequest<ApiResponse<TeacherDirectoryRow>>(`/teachers/${teacherId}`, {
    method: 'PATCH',
    body: payload,
  });
  return res.data;
}
