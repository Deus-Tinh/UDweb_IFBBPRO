import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { Facilities } from '../types/facilities';

export async function fetchFacilities() {
  const response = await httpRequest<ApiResponse<Facilities>>('/staff/facilities');
  return response.data;
}

export function deleteRoomClosure(id: number) {
  return httpRequest<ApiResponse<{ id: number }>>(`/admin/room-closures/${id}`, {
    method: 'DELETE',
  });
}
