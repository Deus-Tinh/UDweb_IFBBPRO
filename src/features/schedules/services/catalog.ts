import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { Campus, Room, RoomClosure } from '../types/facilities';
import type { Holiday, TimeSlot } from '../types/calendar';

type CatalogRequest =
  | { resource: 'campuses'; body: Omit<Campus, 'id'> }
  | { resource: 'rooms'; body: Omit<Room, 'id'> }
  | { resource: 'room-closures'; body: Omit<RoomClosure, 'id'> }
  | { resource: 'time-slots'; body: Omit<TimeSlot, 'id'> }
  | { resource: 'holidays'; body: Omit<Holiday, 'id' | 'affectedSessions'> };

export async function saveCatalogItem({ resource, body }: CatalogRequest, id?: number) {
  const response = await httpRequest<ApiResponse<{ id: number }>>(
    `/admin/${resource}${id ? `/${id}` : ''}`,
    { method: id ? 'PATCH' : 'POST', body },
  );
  return response.data.id;
}
