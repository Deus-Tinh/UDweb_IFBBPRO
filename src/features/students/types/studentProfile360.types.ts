import type { StudentStatus } from './studentDirectory.types';

export type EnrollmentLifecycleStatus =
  'pending' | 'confirmed' | 'transferred' | 'reserved' | 'cancelled';

export type AttendanceStatusType = 'present' | 'late' | 'absent_excused' | 'absent_unexcused';

export type AttendanceWarningLevel = 'none' | 'warning' | 'critical';

export type TimelineEventCategory =
  | 'placement_test'
  | 'waitlist'
  | 'enrollment'
  | 'transfer'
  | 'reserve'
  | 'reserve_return'
  | 'payment'
  | 'refund'
  | 'certificate'
  | 'attendance';

export type TimelineFilterGroup = 'all' | 'academic' | 'finance' | 'attendance';

export interface StudentProfile360Identity {
  id: number;
  userId: number | null;
  studentCode: string;
  fullName: string;
  phone: string;
  email: string | null;
  accountEmail: string | null;
  hasAccount: boolean;
  dateOfBirth: string | null;
  idCardNumber: string | null;
  address: string | null;
  guardianName: string | null;
  guardianPhone: string | null;
  notes: string | null;
  status: StudentStatus;
  createdAt: string;
}

export interface StudentProfile360Kpis {
  totalEnrollments: number;
  activeEnrollmentsCount: number;
  completedClassesCount: number;
  transferredEnrollmentsCount: number;
  reservedEnrollmentsCount: number;
  cancelledEnrollmentsCount: number;
  overallAttendanceRate: number | null;
  totalAttendedSessions: number;
  totalMarkedSessions: number;
  attendanceWarningCount: number;
  averageOverallScore: number | null;
  issuedCertificatesCount: number;
  totalAmountDue: number;
  totalAmountPaid: number;
  totalNetPaid: number;
  totalDisbursedRefund: number;
  totalDebt: number;
  activeReserveBalance: number;
}

export interface StudentProfile360AttendanceMetrics {
  eligibleOccurredSessions: number;
  markedSessions: number;
  unmarkedSessions: number;
  upcomingSessions: number;
  presentCount: number;
  lateCount: number;
  attendedCount: number;
  absentExcusedCount: number;
  absentUnexcusedCount: number;
  totalAbsentCount: number;
  attendanceRate: number | null;
  minAttendancePercent: number;
  meetsAttendanceRequirement: boolean;
  warningLevel: AttendanceWarningLevel;
  warningReasons: string[];
}

export interface StudentProfile360GradeInfo {
  midtermScore: number | null;
  finalScore: number | null;
  overallScore: number | null;
  resultLabel: string | null;
  updatedAt: string | null;
}

export interface StudentProfile360CertificateInfo {
  id: number;
  certificateCode: string;
  gradeClassification: string;
  overallScore: number;
  attendanceRate: number;
  status: 'issued' | 'revoked';
  issuedAt: string;
  revokedAt: string | null;
  revokeReason: string | null;
  notes: string | null;
}

export interface StudentProfile360EnrollmentItem {
  enrollmentId: number;
  classId: number;
  classCode: string;
  classStatus: string;
  courseId: number;
  courseCode: string;
  courseTitle: string;
  languageGroup: string;
  teacherName: string | null;
  campus: string | null;
  room: string | null;
  startDate: string | null;
  endDate: string | null;
  enrollmentStatus: EnrollmentLifecycleStatus;
  quotedFee: number | null;
  enrolledAt: string;
  attendance: StudentProfile360AttendanceMetrics;
  grade: StudentProfile360GradeInfo | null;
  certificate: StudentProfile360CertificateInfo | null;
}

export interface StudentProfile360TransferItem {
  id: number;
  fromEnrollmentId: number;
  toEnrollmentId: number;
  fromClassId: number;
  fromClassCode: string;
  toClassId: number;
  toClassCode: string;
  fromFee: number;
  toFee: number;
  feeDelta: number;
  transferableCredit: number;
  creditApplied: number;
  additionalDue: number;
  excessCredit: number;
  settlementType: 'no_invoice' | 'even' | 'additional_due' | 'credit_excess';
  reason: string;
  transferredByName: string | null;
  createdAt: string;
}

export interface StudentProfile360ReserveItem {
  id: number;
  sourceEnrollmentId: number;
  sourceClassId: number;
  sourceClassCode: string;
  reservedAt: string;
  expiresAt: string;
  preservedBalance: number;
  creditConsumed: boolean;
  creditAppliedAmount: number;
  additionalDue: number;
  excessCredit: number;
  status: 'active' | 'returned' | 'expired' | 'cancelled';
  returnedEnrollmentId: number | null;
  returnedClassId: number | null;
  returnedClassCode: string | null;
  returnedAt: string | null;
  reason: string;
  returnNote: string | null;
  createdByName: string | null;
  returnedByName: string | null;
}

export interface StudentProfile360PlacementTestItem {
  id: number;
  languageGroup: string;
  testDate: string;
  listeningScore: number | null;
  readingScore: number | null;
  writingScore: number | null;
  speakingScore: number | null;
  overallScore: number;
  recommendedLevel: string;
  recommendedCourseId: number | null;
  recommendedCourseCode: string | null;
  recommendedCourseTitle: string | null;
  evaluatedByName: string | null;
  notes: string | null;
  createdAt: string;
}

export interface StudentProfile360WaitlistItem {
  id: number;
  courseId: number;
  courseCode: string;
  courseTitle: string;
  campusName: string | null;
  preferredShift: 'morning' | 'afternoon' | 'evening' | 'weekend' | 'flexible';
  preferredDays: string | null;
  status: 'waiting' | 'notified' | 'enrolled' | 'cancelled';
  priorityOrder: number;
  notifiedAt: string | null;
  notifiedClassCode: string | null;
  enrolledClassCode: string | null;
  notes: string | null;
  createdAt: string;
}

export interface StudentProfile360InvoiceItem {
  id: number;
  enrollmentId: number;
  invoiceCode: string;
  classCode: string;
  courseTitle: string;
  amountDue: number;
  amountPaid: number;
  netPaid: number;
  amountRefunded: number;
  disbursedRefundAmount: number;
  pendingPayoutAmount: number;
  remainingBalance: number;
  refundableBalance: number;
  paymentStatus: string;
  effectivePaymentStatus: string;
  dueDate: string;
  paidAt: string | null;
}

export interface StudentProfile360PaymentItem {
  id: number;
  invoiceId: number;
  invoiceCode: string;
  classCode: string;
  refundRequestId: number | null;
  entryType: 'payment' | 'refund';
  voidedAt?: string | null;
  amount: number;
  paymentMethod: 'cash' | 'bank_transfer' | 'card' | 'other';
  disbursementStatus: 'recorded' | 'pending_payout' | 'disbursed';
  actorName: string | null;
  referenceCode: string | null;
  note: string | null;
  transactedAt: string;
}

export interface StudentProfile360RefundItem {
  id: number;
  invoiceId: number;
  invoiceCode: string;
  classCode: string;
  amount: number;
  reason: string;
  refundCategory: 'overpayment' | 'withdrawal' | 'course_transfer' | 'reserve' | 'other';
  status: 'pending' | 'approved' | 'rejected';
  payoutStatus: string | null;
  requestedByName: string | null;
  approvedByName: string | null;
  createdAt: string;
  decidedAt: string | null;
  disbursedAt: string | null;
}

export interface StudentProfile360AttendanceLogItem {
  id: number;
  classId: number;
  classCode: string;
  scheduleId: number;
  scheduleCode: string | null;
  scheduleTitle: string | null;
  timeSlot: string | null;
  sessionDate: string;
  status: AttendanceStatusType;
  markedByRole: 'admin' | 'staff' | 'teacher' | 'student';
  checkedInAt: string;
  note: string | null;
}

export interface StudentProfile360TimelineItem {
  id: string;
  category: TimelineEventCategory;
  occurredAt: string;
  title: string;
  detail: string;
  badgeLabel: string;
  tone: 'neutral' | 'success' | 'warning' | 'danger' | 'info';
}

export interface StudentProfile360Data {
  viewerRole: 'admin' | 'staff' | 'student';
  internalNotesRedacted: boolean;
  student: StudentProfile360Identity;
  kpis: StudentProfile360Kpis;
  enrollments: StudentProfile360EnrollmentItem[];
  academicChanges: {
    classTransfers: StudentProfile360TransferItem[];
    enrollmentReserves: StudentProfile360ReserveItem[];
    placementTests: StudentProfile360PlacementTestItem[];
    waitlistEntries: StudentProfile360WaitlistItem[];
  };
  tuition: {
    invoices: StudentProfile360InvoiceItem[];
    payments: StudentProfile360PaymentItem[];
    refundRequests: StudentProfile360RefundItem[];
  };
  recentAttendance: StudentProfile360AttendanceLogItem[];
  timeline: StudentProfile360TimelineItem[];
}
