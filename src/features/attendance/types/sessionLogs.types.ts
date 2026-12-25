export interface SessionLogRecord {
  id: number;
  scheduleId: number;
  teacherId: number | null;
  teacherName: string | null;
  lessonTopic: string;
  lessonSummary: string;
  homework: string;
  teacherNotes?: string;
  editDeadlineAt: string;
  submittedByName: string | null;
  updatedByName: string | null;
  overrideReason?: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface SessionLogScheduleItem {
  scheduleId: number;
  classId: number;
  scheduleCode: string;
  title: string;
  eventDate: string;
  timeSlot: string;
  startAt: string | null;
  endAt: string | null;
  location: string;
  sessionStatus: string;
  isLocked: boolean;
  effectiveTeacherId: number | null;
  effectiveTeacherName: string | null;
  isSubstitute: boolean;
  editWindowHours: number;
  editDeadlineAt: string;
  isEditExpired: boolean;
  isNotStarted: boolean;
  canEdit: boolean;
  requiresOverrideReason: boolean;
  editBlockedReason: string | null;
  log: SessionLogRecord | null;
}

export interface ClassSessionLogsResponse {
  classInfo: {
    id: number;
    classCode: string;
    courseId: number;
    courseCode: string;
    courseTitle: string;
    sessionLogEditHours: number;
  };
  items: SessionLogScheduleItem[];
  summary: {
    totalSessions: number;
    activeSessions: number;
    loggedCount: number;
    missingCount: number;
    expiredCount: number;
  };
  canConfigurePolicy: boolean;
}

export interface UpsertSessionLogPayload {
  lessonTopic: string;
  lessonSummary: string;
  homework?: string;
  teacherNotes?: string;
  overrideReason?: string;
}
