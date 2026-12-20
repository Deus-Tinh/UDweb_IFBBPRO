import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { ScheduleRules, TeacherLimits, TeachingPeriod } from '../types/rules';

export async function fetchRules() {
  const res = await httpRequest<ApiResponse<ScheduleRules>>('/staff/schedule-rules');
  return res.data;
}

type RuleChange =
  | { resource: 'teachers'; body: TeacherLimits }
  | { resource: 'courses'; body: { requiredEquipment: string } }
  | { resource: 'campuses'; body: { travelMinutes: number } };

export function updateRule(id: number, { resource, body }: RuleChange) {
  return httpRequest<ApiResponse<{ id: number }>>(`/admin/schedule-rules/${resource}/${id}`, {
    method: 'PATCH',
    body,
  });
}

export async function fetchAvailability() {
  const res =
    await httpRequest<ApiResponse<{ availability: TeachingPeriod[] }>>('/teacher/availability');
  return res.data.availability;
}

export function savePeriod(body: Omit<TeachingPeriod, 'id'>, id?: number) {
  return httpRequest<ApiResponse<{ id: number }>>(`/teacher/availability${id ? `/${id}` : ''}`, {
    method: id ? 'PATCH' : 'POST',
    body,
  });
}

export function removePeriod(id: number) {
  return httpRequest<ApiResponse<{ id: number }>>(`/teacher/availability/${id}`, {
    method: 'DELETE',
  });
}
