export type UserRole = 'admin' | 'staff' | 'teacher' | 'student';

export type AccountStatus = 'active' | 'pending_verification' | 'disabled';

export type SessionStatus = 'scheduled' | 'ongoing' | 'completed' | 'cancelled' | 'rescheduled';

export type RefundCategory = 'overpayment' | 'withdrawal' | 'course_transfer' | 'reserve' | 'other';

export type RefundPayoutStatus = 'pending_payout' | 'disbursed' | 'legacy_unreconciled';

export type PermissionKey =
  | 'system:manage_roles'
  | 'audit:view'
  | 'refunds:approve'
  | 'refunds:request'
  | 'classes:manage_all'
  | 'classes:view_all_teaching'
  | 'classes:view_own'
  | 'teachers:manage_all'
  | 'students:manage_all'
  | 'schedules:manage_all'
  | 'schedules:manage_own'
  | 'schedules:view_own'
  | 'tuition:collect'
  | 'tuition:view_own'
  | 'attendance:manage_own'
  | 'attendance:self_checkin'
  | 'attendance:view_own'
  | 'grades:manage_own'
  | 'grades:view_own'
  | 'student:view_any'
  | 'student:checkin_any';

export interface AuthUser {
  id: number;
  email: string;
  fullName: string;
  role: UserRole;
  isActive: boolean;
  teacherId: number | null;
  studentId: number | null;
  assignedClassIds: number[];
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface LoginResponseData {
  token: string;
  user: AuthUser;
}

export interface RegisterPayload {
  fullName: string;
  email: string;
  phone: string;
  password: string;
  passwordConfirm: string;
}

export type RegisterResponseData =
  | {
      status: 'ACTIVE';
      token: string;
      user: AuthUser;
    }
  | {
      status: 'PENDING_VERIFICATION';
      expiresAt: string;
      token: null;
      user: null;
    };

export interface RegisterOutcome {
  status: 'ACTIVE' | 'PENDING_VERIFICATION';
  user: AuthUser | null;
  expiresAt: string | null;
  message: string;
}

export interface AdminUserRow {
  id: number;
  email: string;
  fullName: string;
  role: UserRole;
  isActive: number | boolean;
  accountStatus?: AccountStatus;
  verificationExpiresAt?: string | null;
  sessionVersion?: number;
  teacherId?: number | null;
  teacherCode?: string | null;
  studentId?: number | null;
  studentCode?: string | null;
  phone?: string | null;
  department?: string | null;
  address?: string | null;
  bio?: string | null;
  createdAt: string;
}

export interface StudentProfileDetails {
  id: number;
  studentCode: string;
  phone: string;
  dateOfBirth: string | null;
  idCardNumber: string | null;
  address: string | null;
  status: string;
}

export interface TeacherProfileDetails {
  id: number;
  teacherCode: string;
  phone: string;
  specialization: string;
  qualification: string | null;
  address: string | null;
  bio: string | null;
  isActive: boolean;
}

export interface UserProfileData {
  id: number;
  email: string;
  fullName: string;
  role: UserRole;
  isActive: boolean;
  phone: string | null;
  department: string | null;
  address: string | null;
  bio: string | null;
  studentProfile: StudentProfileDetails | null;
  teacherProfile: TeacherProfileDetails | null;
  createdAt: string;
  completionPercent: number;
  missingFields: string[];
}

export interface UpdateProfilePayload {
  fullName?: string;
  phone?: string | null;
  department?: string | null;
  address?: string | null;
  bio?: string | null;
  dateOfBirth?: string | null;
  idCardNumber?: string | null;
  specialization?: string;
  qualification?: string | null;
}

export interface ChangePasswordPayload {
  currentPassword: string;
  newPassword: string;
  newPasswordConfirm: string;
}

export interface ChangePasswordResponseData {
  token: string;
  user: AuthUser;
}

export interface OpenClassCatalogRow {
  id: number;
  classCode: string;
  courseId: number;
  courseCode: string;
  courseTitle: string;
  languageGroup: string;
  levelLabel: string;
  durationWeeks: number;
  sessionsCount: number;
  originalFee: number;
  promoFee: number;
  discountPercent: number;
  teacherName: string | null;
  teacherSpecialization?: string | null;
  room: string;
  campus: string;
  startDate: string;
  maxStudents: number;
  studentCount: number;
  seatsRemaining: number;
  status: string;
  canEnroll: boolean;
  myEnrollmentStatus: string | null;
}

export interface PromoCourseRow {
  id: number;
  courseCode: string;
  languageGroup: string;
  title: string;
  summary: string;
  levelLabel: string;
  durationWeeks: number;
  sessionsCount: number;
  originalFee: number;
  promoFee: number;
  discountPercent: number;
  thumbnailUrl: string;
}

export interface ExamScheduleRow {
  id: number;
  scheduleCode: string;
  scheduleType: 'exam';
  title: string;
  eventDate: string;
  timeSlot: string;
  startAt: string | null;
  endAt: string | null;
  location: string;
  registrationStatus: 'open' | 'closing_soon' | 'closed';
  sessionStatus: SessionStatus;
  summary: string;
  alreadyRegistered: boolean;
  registrationId: number | null;
  registrationRecordStatus: string | null;
}

export interface ExamRegistrationRow {
  id: number;
  scheduleId: number;
  scheduleCode: string;
  title: string;
  eventDate: string;
  timeSlot: string;
  location: string;
  status: string;
  note: string | null;
  createdAt: string;
}

export interface StudentCatalogData {
  openClasses: OpenClassCatalogRow[];
  promoCourses: PromoCourseRow[];
  examSchedules: ExamScheduleRow[];
  examRegistrations: ExamRegistrationRow[];
}

export interface PendingEnrollmentRow {
  id: number;
  studentId: number;
  studentCode: string;
  studentName: string;
  studentPhone: string;
  classId: number;
  classCode: string;
  courseTitle: string;
  quotedFee: number | null;
  promoFee: number;
  status: 'pending' | 'confirmed' | 'cancelled';
  enrolledAt: string;
}

export interface ClassOverviewRow {
  id: number;
  teacherId?: number | null;
  sessionsCount?: number;
  endDate?: string | null;
  roomId?: number | null;
  campusId?: number | null;
  classCode: string;
  courseTitle: string;
  teacherName: string | null;
  teacherSpecialization?: string | null;
  room: string;
  campus: string;
  startDate: string;
  status: string;
  maxStudents?: number;
  studentCount: number;
  confirmedStudentCount?: number;
  accessScope?: 'primary' | 'substitute' | 'readonly';
}

export interface TeacherSummaryRow {
  id: number;
  userId?: number | null;
  teacherCode: string;
  fullName: string;
  email?: string;
  phone?: string;
  specialization: string;
  qualification?: string | null;
  address?: string | null;
  bio?: string | null;
  courseIds?: number[];
  courseCodes?: string[];
  isActive?: number | boolean;
}

export interface StudentSummaryRow {
  id: number;
  userId?: number | null;
  studentCode: string;
  fullName: string;
  phone: string;
  email: string | null;
  status: string;
}

export interface ScheduleOverviewRow {
  id: number;
  scheduleCode: string;
  classId: number;
  classCode?: string;
  title: string;
  eventDate: string;
  timeSlot: string;
  startAt?: string | null;
  endAt?: string | null;
  location: string;
  sessionStatus?: SessionStatus;
  checkinOpen: number | boolean;
  isLocked?: number | boolean;
  effectiveCheckinOpen?: boolean;
  canTeacherMarkAttendance?: boolean;
  canTeacherOpenCheckin?: boolean;
  checkinClosedReason?: string | null;
  summary?: string;
  roomId?: number | null;
  campusId?: number | null;
  primaryTeacherId?: number | null;
  primaryTeacherName?: string | null;
  teacherId?: number | null;
  teacherName?: string | null;
  assignmentRole?: 'primary' | 'substitute' | null;
  isSubstitute?: boolean;
  makeupForScheduleId?: number | null;
  makeupForScheduleCode?: string | null;
  replacedByScheduleId?: number | null;
  replacedByScheduleCode?: string | null;
  canManageSession?: boolean;
}

export interface RefundRequestRow {
  id: number;
  invoiceId: number;
  invoiceCode: string;
  studentName?: string;
  classCode?: string;
  amount: number;
  reason: string;
  refundCategory?: RefundCategory;
  status: 'pending' | 'approved' | 'rejected';
  createdAt: string;
  decidedAt?: string | null;
  disbursedAt?: string | null;
  disbursementStatus?: 'recorded' | 'pending_payout' | 'disbursed' | null;
  payoutStatus?: RefundPayoutStatus | null;
  payoutReferenceCode?: string | null;
  invoiceAmountPaid?: number;
  invoiceAmountRefunded?: number;
  invoiceDisbursedRefundAmount?: number;
  invoicePendingPayoutAmount?: number;
  invoiceNetPaid?: number;
  requestedByUserId?: number;
  requestedByName?: string;
  approvedByName?: string | null;
}

export interface TuitionInvoiceRow {
  id: number;
  invoiceCode: string;
  enrollmentId?: number;
  studentCode?: string;
  studentName?: string;
  classCode: string;
  courseTitle?: string;
  amountDue: number;
  amountPaid: number;
  amountRefunded?: number;
  approvedRefundAmount?: number;
  pendingPayoutAmount?: number;
  disbursedRefundAmount?: number;
  legacyUnreconciledRefundAmount?: number;
  hasLegacyUnreconciledRefund?: boolean;
  netPaid?: number;
  reminderDue?: boolean;
  remainingBalance?: number;
  refundableBalance?: number;
  paymentStatus: 'unpaid' | 'partial' | 'paid' | 'partially_refunded' | 'refunded';
  dueDate: string;
  paidAt: string | null;
}

export interface TuitionPaymentRow {
  id: number;
  invoiceId: number;
  invoiceCode: string;
  refundRequestId: number | null;
  entryType: 'payment' | 'refund';
  voidStatus?: 'pending' | 'approved' | null;
  amount: number;
  paymentMethod: 'cash' | 'bank_transfer' | 'card' | 'other';
  disbursementStatus: 'recorded' | 'pending_payout' | 'disbursed';
  referenceCode: string | null;
  note: string | null;
  transactedAt: string;
  actorName: string | null;
}

export interface AuditLogRow {
  id: number;
  actorUserId: number;
  actorName: string;
  actorRole: UserRole;
  action: string;
  targetTable: string;
  targetId: number | null;
  detail: string;
  createdAt: string;
}

export interface AdminOverviewData {
  summary: {
    usersCount: number;
    classesCount: number;
    teachersCount: number;
    studentsCount: number;
    schedulesCount: number;
    pendingRefundsCount: number;
    pendingApplicationsCount?: number;
    auditLogsCount: number;
  };
  users: AdminUserRow[];
  classes: ClassOverviewRow[];
  teachers: TeacherSummaryRow[];
  students: StudentSummaryRow[];
  schedules: ScheduleOverviewRow[];
  refundRequests: RefundRequestRow[];
  auditLogs: AuditLogRow[];
}

export interface StaffOverviewData {
  courses: { id: number; courseCode: string; title: string; promoFee: number }[];
  teachers: TeacherSummaryRow[];
  students: StudentSummaryRow[];
  classes: ClassOverviewRow[];
  schedules: ScheduleOverviewRow[];
  invoices: TuitionInvoiceRow[];
  refundRequests: RefundRequestRow[];
  tuitionPayments?: TuitionPaymentRow[];
  pendingEnrollments?: PendingEnrollmentRow[];
}

export interface TeacherStudentRow {
  enrollmentId: number;
  studentId: number;
  studentCode: string;
  fullName: string;
  phone: string;
  email: string | null;
  midtermScore: string | number | null;
  finalScore: string | number | null;
  overallScore: string | number | null;
  resultLabel: string | null;
}

export interface AttendanceRecordRow {
  id: number;
  classId?: number;
  classCode?: string;
  scheduleId?: number | null;
  scheduleTitle?: string | null;
  timeSlot?: string | null;
  studentId?: number;
  studentCode?: string;
  fullName?: string;
  sessionDate: string;
  status: 'present' | 'late' | 'absent_excused' | 'absent_unexcused';
  markedByRole: UserRole;
  checkedInAt: string;
  note: string | null;
}

export interface TeacherClassesData {
  classes: ClassOverviewRow[];
  canWrite: boolean;
}

export interface TeacherClassDetailData {
  classInfo: ClassOverviewRow;
  schedules: ScheduleOverviewRow[];
  students: TeacherStudentRow[];
  attendance: AttendanceRecordRow[];
  canWrite: boolean;
  accessScope?: 'primary' | 'substitute' | 'readonly';
  canManageGrades?: boolean;
  canAddSchedules?: boolean;
}

export interface StudentScheduleRow extends ScheduleOverviewRow {
  myAttendanceStatus: AttendanceRecordRow['status'] | null;
  myMarkedByRole: UserRole | null;
  myCheckedInAt: string | null;
}

export interface StudentGradeRow {
  classCode: string;
  courseTitle: string;
  midtermScore: string | number | null;
  finalScore: string | number | null;
  overallScore: string | number | null;
  resultLabel: string | null;
}

export interface StudentDashboardData {
  activeStudentId: number | null;
  availableStudents: StudentSummaryRow[];
  classes: {
    id: number;
    classCode: string;
    courseTitle: string;
    room: string;
    campus: string;
    teacherName: string | null;
    enrollmentId?: number;
    enrollmentStatus: string;
    quotedFee?: number | null;
    enrolledAt?: string;
  }[];
  schedules: StudentScheduleRow[];
  attendance: AttendanceRecordRow[];
  grades: StudentGradeRow[];
  tuitionInvoices: TuitionInvoiceRow[];
  catalog?: StudentCatalogData;
}
