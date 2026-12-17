export const AUTH_FEATURE_KEY = 'auth' as const;

export { AuthProvider } from './components/AuthProvider';
export { LoginForm } from './components/LoginForm';
export { PermissionGate } from './components/PermissionGate';
export { ProtectedRoute } from './components/ProtectedRoute';

export { useAuth } from './hooks/useAuth';
export { usePermission } from './hooks/usePermission';

export {
  collectTuitionPayment,
  createRefundRequest,
  createStaffClass,
  createStaffSchedule,
  createStaffStudent,
  createTeacherSchedule,
  decideRefundRequest,
  fetchAdminOverview,
  fetchStaffOverview,
  fetchStudentDashboard,
  fetchTeacherClassDetail,
  fetchTeacherClasses,
  markStudentAttendance,
  saveStudentGrade,
  submitStudentCheckIn,
  toggleScheduleCheckin,
  updateUserRole,
} from './services/workspaceService';

export {
  ASSIGNABLE_ROLES,
  canAccessClass,
  getDefaultRouteForRole,
  hasAnyRole,
  hasMinimumRole,
  hasPermission,
  ROLE_LABELS,
  ROLE_LEVELS,
  ROLE_PERMISSIONS,
  ROLE_SHORT_LABELS,
} from './utils/permissions';

export type {
  AdminOverviewData,
  AdminUserRow,
  AttendanceRecordRow,
  AuditLogRow,
  AuthUser,
  ClassOverviewRow,
  LoginPayload,
  PermissionKey,
  RefundRequestRow,
  ScheduleOverviewRow,
  StaffOverviewData,
  StudentDashboardData,
  StudentGradeRow,
  StudentScheduleRow,
  StudentSummaryRow,
  TeacherClassDetailData,
  TeacherClassesData,
  TeacherStudentRow,
  TeacherSummaryRow,
  TuitionInvoiceRow,
  UserRole,
} from './types/auth.types';
