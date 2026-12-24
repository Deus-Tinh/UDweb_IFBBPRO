export const ATTENDANCE_FEATURE_KEY = 'attendance' as const;

export { ClassAttendanceSummaryPanel } from './components/ClassAttendanceSummaryPanel';
export type { ClassAttendanceSummaryPanelProps } from './components/ClassAttendanceSummaryPanel';
export { SessionLogsPanel } from './components/SessionLogsPanel';
export type { SessionLogsPanelProps } from './components/SessionLogsPanel';
export { StaffAttendanceAlertsPanel } from './components/StaffAttendanceAlertsPanel';
export { StudentAttendanceSummaryCard } from './components/StudentAttendanceSummaryCard';
export type { StudentAttendanceSummaryCardProps } from './components/StudentAttendanceSummaryCard';
export {
  fetchClassAttendanceSummary,
  fetchStaffAttendanceAlerts,
  fetchStudentAttendanceSummary,
} from './services/attendanceAnalyticsApi';
export {
  fetchClassSessionLogs,
  updateCourseSessionLogPolicy,
  upsertScheduleSessionLog,
} from './services/sessionLogsApi';
export type {
  AttendanceWarningLevel,
  ClassAttendanceSummaryResponse,
  StaffAttendanceAlertRow,
  StaffAttendanceAlertsResponse,
  StudentAttendanceMetricRow,
  StudentAttendanceSummaryResponse,
  StudentOwnClassAttendanceRow,
} from './types/attendanceAnalytics.types';
export type {
  ClassSessionLogsResponse,
  SessionLogRecord,
  SessionLogScheduleItem,
  UpsertSessionLogPayload,
} from './types/sessionLogs.types';
