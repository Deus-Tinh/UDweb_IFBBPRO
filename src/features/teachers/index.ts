export const TEACHERS_FEATURE_KEY = 'teachers' as const;

export { AdminTimesheetsPanel } from './components/AdminTimesheetsPanel';
export { StaffTimesheetsPanel } from './components/StaffTimesheetsPanel';
export { TeacherActualHoursPanel } from './components/TeacherActualHoursPanel';
export type {
  TeacherActualHoursPanelProps,
  TeacherTimesheetScheduleOption,
} from './components/TeacherActualHoursPanel';
export { TeacherCatalogPanel } from './components/TeacherCatalogPanel';
export type { TeacherCatalogPanelProps } from './components/TeacherCatalogPanel';
export { TeacherLeaveRequestsPanel } from './components/TeacherLeaveRequestsPanel';
export type { TeacherLeaveRequestsPanelProps } from './components/TeacherLeaveRequestsPanel';
export { TeacherOverviewView } from './components/TeacherOverviewView';
export type { TeacherOverviewViewProps } from './components/TeacherOverviewView';
export { TeacherTimesheetsPanel } from './components/TeacherTimesheetsPanel';
export {
  cancelTeacherLeave,
  createTeacherLeave,
  decideTeacherLeave,
  fetchTeacherLeaves,
} from './services/teacherLeavesApi';
export {
  decideTeacherTimesheet,
  fetchTeacherHoursSummary,
  fetchTeacherTimesheets,
  submitScheduleTimesheet,
} from './services/teacherTimesheetsApi';
export type {
  CreateTeacherLeavePayload,
  LeaveAffectedSessionRow,
  TeacherLeaveDecisionResult,
  TeacherLeaveImpactSummary,
  TeacherLeaveListResponse,
  TeacherLeaveRequestRow,
  TeacherLeaveStatus,
  TeacherLeaveType,
} from './types/teacherLeaves.types';
export type {
  SubmitTimesheetPayload,
  TeacherHoursSummaryResponse,
  TeacherHoursSummaryRow,
  TeacherTimesheetListResponse,
  TeacherTimesheetRow,
  TimesheetStatus,
} from './types/teacherTimesheets.types';
export type * from './types/timesheets';
