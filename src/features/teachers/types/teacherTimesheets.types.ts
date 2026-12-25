export type TimesheetStatus = 'draft' | 'submitted' | 'approved' | 'rejected';

export interface TeacherTimesheetRow {
  id: number;
  scheduleId: number;
  scheduleCode: string;
  classId: number;
  classCode: string;
  courseTitle: string;
  sessionTitle: string;
  eventDate: string;
  timeSlot: string;
  sessionStatus: string;
  teacherId: number;
  teacherCode: string;
  teacherName: string;
  assignmentRole: 'primary' | 'substitute';
  checkInAt: string;
  checkOutAt: string;
  scheduledMinutes: number;
  taughtMinutes: number;
  status: TimesheetStatus;
  teacherNote: string | null;
  reviewedByUserId: number | null;
  reviewedByName: string | null;
  reviewedAt: string | null;
  reviewNote: string | null;
  hasSessionLog: boolean;
  sessionLogTopic: string | null;
  studentAttendanceCount: number;
  createdAt: string;
  updatedAt: string;
}

export interface TeacherTimesheetListResponse {
  items: TeacherTimesheetRow[];
  summary: {
    total: number;
    submittedCount: number;
    approvedCount: number;
    rejectedCount: number;
    totalApprovedMinutes: number;
  };
}

export interface TeacherHoursSummaryRow {
  teacherId: number;
  teacherCode: string;
  teacherName: string;
  approvedSessionsCount: number;
  pendingSessionsCount: number;
  primaryMinutes: number;
  substituteMinutes: number;
  totalApprovedMinutes: number;
  totalApprovedHours: number;
}

export interface TeacherHoursSummaryResponse {
  items: TeacherHoursSummaryRow[];
  totalApprovedMinutes: number;
  totalApprovedHours: number;
}

export interface SubmitTimesheetPayload {
  checkInAt: string;
  checkOutAt: string;
  teacherNote?: string;
}
