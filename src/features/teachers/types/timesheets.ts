export type TimesheetAttendanceStatus = 'present' | 'late' | 'absent';
export type TimesheetWorkflowStatus = 'submitted' | 'confirmed' | 'approved' | 'rejected';

export interface TeacherTimesheetSessionRow {
  scheduleId: number;
  scheduleCode: string;
  classId: number;
  classCode: string;
  title: string;
  eventDate: string;
  timeSlot: string;
  location: string;
  sessionStatus: string;
  isLocked: number | boolean;
  isSubstitute: boolean;
  scheduledMinutes: number;
  canCheckInTeaching: boolean;
  timesheetId: number | null;
  attendanceStatus: TimesheetAttendanceStatus | null;
  taughtMinutes: number | null;
  timesheetStatus: TimesheetWorkflowStatus | null;
  note: string | null;
  decisionReason: string | null;
  submittedAt: string | null;
  confirmedAt: string | null;
  approvedAt: string | null;
}

export interface TeacherTimesheetsData {
  sessions: TeacherTimesheetSessionRow[];
  summary: {
    totalSubmittedMinutes: number;
    totalConfirmedMinutes: number;
    totalApprovedMinutes: number;
    countApproved: number;
    countPending: number;
  };
}

export interface StaffTimesheetRow {
  scheduleId: number;
  scheduleCode: string;
  classId: number;
  classCode: string;
  title: string;
  eventDate: string;
  timeSlot: string;
  location: string;
  sessionStatus: string;
  isLocked: number | boolean;
  primaryTeacherId: number | null;
  primaryTeacherName: string | null;
  teacherId: number | null;
  teacherCode: string | null;
  teacherName: string | null;
  isSubstitute: boolean;
  scheduledMinutes: number;
  timesheetId: number | null;
  attendanceStatus: TimesheetAttendanceStatus | null;
  taughtMinutes: number | null;
  timesheetStatus: TimesheetWorkflowStatus | null;
  note: string | null;
  decisionReason: string | null;
  submittedAt: string | null;
  confirmedAt: string | null;
  approvedAt: string | null;
  confirmedByName: string | null;
  approvedByName: string | null;
}

export interface StaffTimesheetsData {
  rows: StaffTimesheetRow[];
  teachers: Array<{ id: number; teacherCode: string; fullName: string }>;
  summary: {
    unrecorded: number;
    submitted: number;
    confirmed: number;
    approved: number;
    rejected: number;
  };
}

export interface AdminTimesheetRow {
  id: number;
  scheduleId: number;
  scheduleCode: string;
  classCode: string;
  title: string;
  eventDate: string;
  timeSlot: string;
  sessionStatus: string;
  teacherId: number;
  teacherCode: string;
  teacherName: string;
  attendanceStatus: TimesheetAttendanceStatus;
  taughtMinutes: number;
  status: TimesheetWorkflowStatus;
  note: string | null;
  decisionReason: string | null;
  submittedAt: string | null;
  confirmedAt: string | null;
  approvedAt: string | null;
  confirmedByName: string | null;
  approvedByName: string | null;
}

export interface AdminTeacherTimesheetTotal {
  teacherId: number;
  teacherCode: string;
  teacherName: string;
  approvedMinutes: number;
  confirmedMinutes: number;
  submittedMinutes: number;
  presentCount: number;
  lateCount: number;
  absentCount: number;
}

export interface AdminTimesheetsData {
  rows: AdminTimesheetRow[];
  teacherTotals: AdminTeacherTimesheetTotal[];
  summary: {
    submitted: number;
    confirmed: number;
    approved: number;
    rejected: number;
    approvedMinutes: number;
  };
}
