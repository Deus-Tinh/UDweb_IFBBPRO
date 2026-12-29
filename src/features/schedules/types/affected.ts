import type { Holiday } from './calendar';

export type AffectedScope = { holidayId: number } | { scheduleIds: number[] };

interface SessionTime {
  eventDate: string;
  timeSlot: string;
  location: string;
}

export interface ChangePreview {
  holiday: Omit<Holiday, 'affectedSessions'> | null;
  changes: {
    id: number;
    title: string;
    classId: number;
    classCode: string;
    teacherId: number | null;
    teacherName: string | null;
    roomId: number | null;
    original: SessionTime;
    proposed: SessionTime | null;
    code: string | null;
    message: string | null;
  }[];
}

export interface ScheduleNotice extends SessionTime {
  id: number;
  scheduleId: number;
  title: string;
  classCode: string;
  oldDate: string;
  oldTimeSlot: string;
  createdAt: string;
}
