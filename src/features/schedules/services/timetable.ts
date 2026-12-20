import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { TimetableQuery, TimetableResponse } from '../types/timetable';

function appendPositiveInt(params: URLSearchParams, key: string, value?: number): void {
  if (typeof value === 'number' && Number.isInteger(value) && value > 0) {
    params.set(key, String(value));
  }
}

export async function fetchTimetable(query: TimetableQuery): Promise<TimetableResponse> {
  const params = new URLSearchParams();
  params.set('view', query.view);
  params.set('date', query.date);

  if (query.fromDate && query.toDate) {
    params.set('fromDate', query.fromDate);
    params.set('toDate', query.toDate);
  }

  appendPositiveInt(params, 'campusId', query.campusId);
  appendPositiveInt(params, 'roomId', query.roomId);
  appendPositiveInt(params, 'classId', query.classId);
  appendPositiveInt(params, 'teacherId', query.teacherId);

  if (query.status) {
    params.set('status', query.status);
  }

  const response = await httpRequest<ApiResponse<TimetableResponse>>(
    `/schedules/timetable?${params.toString()}`,
  );
  return response.data;
}
