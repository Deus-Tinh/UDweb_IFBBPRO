import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { Campus, Facilities, Room, RoomClosure } from '../types/facilities';

export async function fetchFacilities() {
  const response = await httpRequest<ApiResponse<Facilities>>('/staff/facilities');
  return response.data;
}

type FacilityRequest =
  | { resource: 'campuses'; body: Omit<Campus, 'id'> }
  | { resource: 'rooms'; body: Omit<Room, 'id'> }
  | { resource: 'room-closures'; body: Omit<RoomClosure, 'id'> };

export async function saveFacility({ resource, body }: FacilityRequest, id?: number) {
  const response = await httpRequest<ApiResponse<{ id: number }>>(
    `/admin/${resource}${id ? `/${id}` : ''}`,
    { method: id ? 'PATCH' : 'POST', body },
  );
  return response.data.id;
}

export function deleteRoomClosure(id: number) {
  return httpRequest<ApiResponse<{ id: number }>>(`/admin/room-closures/${id}`, {
    method: 'DELETE',
  });
}
