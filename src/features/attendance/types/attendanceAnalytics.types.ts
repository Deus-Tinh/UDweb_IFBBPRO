export type AttendanceWarningLevel = 'none' | 'warning' | 'critical';

export interface StudentAttendanceMetricRow {
  enrollmentId: number;
  studentId: number;
  studentCode: string;
  fullName: string;
  phone: string;
  email: string | null;
  enrolledAt: string;
  eligibleOccurredSessions: number;
  markedSessions: number;
  unmarkedSessions: number;
  upcomingSessions: number;
  excludedCancelledSessions: number;
  excludedBeforeEnrollmentSessions: number;
  presentCount: number;
  lateCount: number;
  attendedCount: number;
  absentExcusedCount: number;
  absentUnexcusedCount: number;
  totalAbsentCount: number;
  consecutiveAbsences: number;
  maxConsecutiveAbsences: number;
  attendanceRate: number | null;
  minAttendancePercent: number;
  meetsAttendanceRequirement: boolean;
  warningLevel: AttendanceWarningLevel;
  warningReasons: string[];
}

export interface ClassAttendanceSummaryResponse {
  classInfo: {
    id: number;
    classCode: string;
    classStatus: string;
    courseId: number;
    courseCode: string;
    courseTitle: string;
    minAttendancePercent: number;
    teacherName: string | null;
  };
  sessionBreakdown: {
    totalScheduled: number;
    activeOccurred: number;
    upcoming: number;
    excludedCancelledOrRescheduled: number;
  };
  summary: {
    totalConfirmedStudents: number;
    averageAttendanceRate: number | null;
    okCount: number;
    warningCount: number;
    criticalCount: number;
  };
  students: StudentAttendanceMetricRow[];
}

export interface StaffAttendanceAlertRow extends StudentAttendanceMetricRow {
  classId: number;
  classCode: string;
  courseId: number;
  courseTitle: string;
  teacherName: string | null;
}

export interface StaffAttendanceAlertsResponse {
  items: StaffAttendanceAlertRow[];
  summary: {
    totalAlerts: number;
    criticalCount: number;
    warningCount: number;
  };
}

export interface StudentOwnClassAttendanceRow extends StudentAttendanceMetricRow {
  classId: number;
  classCode: string;
  classStatus: string;
  courseId: number;
  courseTitle: string;
}

export interface StudentAttendanceSummaryResponse {
  studentId: number | null;
  summary: {
    totalClasses: number;
    warningCount: number;
    criticalCount: number;
  };
  classes: StudentOwnClassAttendanceRow[];
}
