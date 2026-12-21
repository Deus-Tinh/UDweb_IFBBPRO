import type { Facilities } from '../types/facilities';

export function selectableRooms({ campuses, rooms }: Facilities) {
  const active = new Map(campuses.filter((campus) => campus.active).map((c) => [c.id, c]));
  return rooms.flatMap((room) => {
    const campus = active.get(room.campusId);
    return campus && room.active ? [{ ...room, campus }] : [];
  });
}

export function formatLocalMinute(value: string): string {
  const [date, time] = value.split(/[T ]/);
  return `${date.split('-').reverse().join('/')} ${time.slice(0, 5)}`;
}
