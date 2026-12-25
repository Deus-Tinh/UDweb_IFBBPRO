export const AUTH_FEATURE_KEY = 'auth' as const;

export { AdminApplicationsPanel } from './components/AdminApplicationsPanel';
export type { AdminApplicationsPanelProps } from './components/AdminApplicationsPanel';
export { AdminTeacherCvImportPanel } from './components/AdminTeacherCvImportPanel';
export type { AdminTeacherCvImportPanelProps } from './components/AdminTeacherCvImportPanel';
export { ApplyRolePanel } from './components/ApplyRolePanel';
export { AuthModal } from './components/AuthModal';
export { AuthProvider } from './components/AuthProvider';
export { LoginForm } from './components/LoginForm';
export { PermissionGate } from './components/PermissionGate';
export { PortalHeaderActions, PortalMobileActions } from './components/PortalAuthActions';
export { ProfilePanel } from './components/ProfilePanel';
export type { ProfilePanelProps } from './components/ProfilePanel';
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
  decideStaffEnrollment,
  disburseRefundRequest,
  fetchAdminOverview,
  fetchStaffOverview,
  fetchStudentDashboard,
  fetchTeacherClassDetail,
  fetchTeacherClasses,
  markStudentAttendance,
  saveStudentGrade,
  submitStudentCheckIn,
  submitStudentEnrollment,
  submitStudentExamRegistration,
  toggleScheduleCheckin,
  updateUserRole,
} from './services/workspaceService';
export type { UpdateUserRoleOptions } from './services/workspaceService';
export {
  changePasswordRequest,
  fetchProfileRequest,
  updateProfileRequest,
} from './services/authService';
export {
  computeLocalProfileCompletion,
  formatMissingFieldLabels,
  PROFILE_FIELD_LABELS,
} from './utils/profileCompletion';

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
  ChangePasswordPayload,
  ChangePasswordResponseData,
  ClassOverviewRow,
  ExamRegistrationRow,
  ExamScheduleRow,
  LoginPayload,
  OpenClassCatalogRow,
  PendingEnrollmentRow,
  PermissionKey,
  PromoCourseRow,
  RefundCategory,
  RefundPayoutStatus,
  RefundRequestRow,
  RegisterOutcome,
  RegisterPayload,
  RegisterResponseData,
  ScheduleOverviewRow,
  SessionStatus,
  StaffOverviewData,
  StudentCatalogData,
  StudentDashboardData,
  StudentGradeRow,
  StudentProfileDetails,
  StudentScheduleRow,
  StudentSummaryRow,
  TeacherClassDetailData,
  TeacherClassesData,
  TeacherProfileDetails,
  TeacherStudentRow,
  TeacherSummaryRow,
  TuitionInvoiceRow,
  TuitionPaymentRow,
  UpdateProfilePayload,
  UserProfileData,
  UserRole,
} from './types/auth.types';
