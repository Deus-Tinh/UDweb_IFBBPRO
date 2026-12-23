import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { ClassSchedulePlan, GenerationRequest } from '../types/generation';

export async function requestClassSchedule(input: GenerationRequest, preview?: ClassSchedulePlan) {
  const response = await httpRequest<ApiResponse<ClassSchedulePlan>>(
    preview ? '/staff/schedules/generate' : '/staff/schedules/preview',
    {
      method: 'POST',
      body: preview
        ? {
            ...input,
            expectedDates: preview.sessions.map(({ eventDate }) => eventDate),
            expectedTimeSlot: preview.timeSlot,
          }
        : input,
    },
  );
  return response.data;
}
