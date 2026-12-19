import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { AcademicCalendar } from '../types/calendar';

export async function fetchCalendar() {
  const response = await httpRequest<ApiResponse<AcademicCalendar>>('/staff/calendar');
  return response.data;
}

export function updateStudyDays(campusId: number, studyDays: number[]) {
  return httpRequest<ApiResponse<{ id: number }>>(`/admin/campuses/${campusId}/study-days`, {
    method: 'PATCH',
    body: { studyDays },
  });
}

export function deleteHoliday(id: number) {
  return httpRequest<ApiResponse<{ id: number }>>(`/admin/holidays/${id}`, { method: 'DELETE' });
}
