export type ReserveStatus = 'active' | 'returned' | 'expired' | 'cancelled';

export interface EnrollmentReserveRow {
  id: number;
  studentId: number;
  studentCode: string;
  studentName: string;
  studentPhone: string;
  sourceEnrollmentId: number;
  sourceClassId: number;
  sourceClassCode: string;
  sourceCourseId: number;
  sourceCourseCode: string;
  sourceCourseTitle: string;
  sourceInvoiceId: number | null;
  sourceInvoiceCode: string | null;
  reservedAt: string;
  expiresAt: string;
  preservedBalance: number;
  creditConsumed: boolean;
  creditAppliedAmount: number;
  additionalDue: number;
  excessCredit: number;
  status: ReserveStatus;
  effectiveStatus: ReserveStatus;
  isExpired: boolean;
  daysRemaining: number;
  canReturn: boolean;
  returnedEnrollmentId: number | null;
  returnedClassId: number | null;
  returnedClassCode: string | null;
  returnedCourseCode: string | null;
  returnedCourseTitle: string | null;
  returnedInvoiceId: number | null;
  returnedInvoiceCode: string | null;
  returnedInvoiceStatus: string | null;
  returnedAt: string | null;
  reason: string;
  returnNote: string | null;
  createdByName: string | null;
  returnedByName: string | null;
  createdAt: string;
}

export interface ReserveSummary {
  total: number;
  active: number;
  expired: number;
  returned: number;
  cancelled: number;
}

export interface ReserveListResult {
  items: EnrollmentReserveRow[];
  summary: ReserveSummary;
}

export interface CreateReservePayload {
  enrollmentId: number;
  expiresAt?: string;
  reason: string;
}

export interface ReserveReturnPreview {
  reserveId: number;
  studentId: number;
  studentCode: string;
  studentName: string;
  sourceClassCode: string;
  expiresAt: string;
  isExpired: boolean;
  creditConsumed: boolean;
  targetClassId: number;
  targetClassCode: string;
  targetCourseTitle: string;
  targetOccupiedSeats: number;
  targetMaxStudents: number;
  targetSeatsRemaining: number;
  targetFee: number;
  preservedBalance: number;
  creditApplied: number;
  additionalDue: number;
  excessCredit: number;
  canReturn: boolean;
  blockReason: string | null;
}

export interface ReturnFromReservePayload {
  targetClassId: number;
  note?: string;
}

export interface ReturnFromReserveResult {
  reserve: EnrollmentReserveRow;
  returnedEnrollmentId: number;
  returnedInvoiceId: number;
  returnedInvoiceCode: string;
  creditApplied: number;
  additionalDue: number;
  excessCredit: number;
}
