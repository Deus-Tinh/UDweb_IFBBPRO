import type { SessionStatus } from '@/features/auth';

export type TimetableView = 'day' | 'week' | 'month' | 'term';

export type TimetableStatusFilter =
  'all' | 'active' | 'scheduled' | 'ongoing' | 'completed' | 'cancelled' | 'rescheduled';

export interface TimetableSession {
  id: number;
  scheduleCode: string;
  classId: number;
  classCode: string;
  courseTitle: string;
  title: string;
  eventDate: string; // YYYY-MM-DD
  timeSlot: string; // e.g. '08:00 - 09:30'
  startAt: string | null;
  endAt: string | null;
  location: string;
  campusId: number | null;
  campusName: string;
  roomId: number | null;
  roomCode: string;
  sessionStatus: SessionStatus;
  isLocked: boolean;
  primaryTeacherId: number | null;
  primaryTeacherName: string | null;
  teacherId: number | null;
  teacherName: string | null;
  assignmentRole: 'primary' | 'substitute' | null;
  isSubstitute: boolean;
  makeupForScheduleId: number | null;
  makeupForScheduleCode: string | null;
  replacedByScheduleId: number | null;
  replacedByScheduleCode: string | null;
  myAttendanceStatus?: string | null;
}

export interface TimetableHoliday {
  id: number;
  campusId: number | null;
  holidayDate: string; // YYYY-MM-DD
  title: string;
}

export interface TimetableSummary {
  totalSessions: number;
  activeSessions: number;
  substituteSessions: number;
  makeupSessions: number;
  cancelledOrRescheduled: number;
}

export interface TimetableOptions {
  campuses: { id: number; campusCode: string; name: string }[];
  rooms: { id: number; campusId: number; roomCode: string; campusName: string }[];
  classes: { id: number; classCode: string; courseTitle: string; campusId: number | null }[];
  teachers: { id: number; teacherCode: string; fullName: string }[];
}

export interface TimetableResponse {
  view: TimetableView;
  anchorDate: string;
  fromDate: string;
  toDate: string;
  periodLabel: string;
  scope: 'all' | 'teacher' | 'student';
  summary: TimetableSummary;
  sessions: TimetableSession[];
  holidays: TimetableHoliday[];
  options: TimetableOptions;
}

export interface TimetableQuery {
  view: TimetableView;
  date: string;
  fromDate?: string;
  toDate?: string;
  campusId?: number;
  roomId?: number;
  classId?: number;
  teacherId?: number;
  status?: TimetableStatusFilter;
}
