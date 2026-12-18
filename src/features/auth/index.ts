export const AUTH_FEATURE_KEY = 'auth' as const;

export { AuthModal } from './components/AuthModal';
export { AuthProvider } from './components/AuthProvider';
export { LoginForm } from './components/LoginForm';
export { PermissionGate } from './components/PermissionGate';
export { PortalHeaderActions, PortalMobileActions } from './components/PortalAuthActions';
export { ProtectedRoute } from './components/ProtectedRoute';
export { RegisterForm } from './components/RegisterForm';

export { useAuth } from './hooks/useAuth';
export { usePermission } from './hooks/usePermission';

export {
  formatCheckinClosedReason,
  formatSessionStatusLabel,
  pickDefaultAttendanceSchedule,
} from './utils/scheduleSelection';

export {
  collectTuitionPayment,
  createRefundRequest,
  createStaffClass,
  createStaffSchedule,
  createStaffStudent,
  createTeacherSchedule,
  decideRefundRequest,
  disburseRefundRequest,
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
export type { UpdateUserRoleOptions } from './services/workspaceService';

export {
  buildAuthModalHref,
  clearManualLogoutRedirect,
  getRequiredRolesForPath,
  isManualLogoutPending,
  markManualLogoutRedirect,
  parseAuthModalMode,
  resolvePostAuthDestination,
  sanitizeInternalReturnPath,
} from './utils/authRedirect';
export type { AuthModalMode, PostAuthDestination, UrlPartsLike } from './utils/authRedirect';

export {
  normalizeVietnamesePhone,
  PASSWORD_MAX_LENGTH,
  REGISTER_PASSWORD_MIN_LENGTH,
  validateLoginInput,
  validateRegisterInput,
} from './utils/authValidation';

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
  WORKSPACE_ROUTE_ROLES,
} from './utils/permissions';

export {
  canAdminConfirmDisbursement,
  formatInvoiceStatusLabel,
  formatRefundPayoutLabel,
  getDisbursedRefundAmount,
  getLegacyUnreconciledRefundAmount,
  getNetPaidAmount,
  getPendingPayoutAmount,
  getRefundableBalance,
  getRemainingBalance,
  resolveRefundPayoutStatus,
} from './utils/tuitionAccounting';

export type {
  AccountStatus,
  AdminOverviewData,
  AdminUserRow,
  AttendanceRecordRow,
  AuditLogRow,
  AuthUser,
  ClassOverviewRow,
  LoginPayload,
  PermissionKey,
  RefundCategory,
  RefundPayoutStatus,
  RefundRequestRow,
  RegisterOutcome,
  RegisterPayload,
  RegisterResponseData,
  ScheduleOverviewRow,
  SessionStatus,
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
  TuitionPaymentRow,
  UserRole,
} from './types/auth.types';
