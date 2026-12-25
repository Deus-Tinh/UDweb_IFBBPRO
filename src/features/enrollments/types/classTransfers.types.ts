export type TransferSettlementType = 'no_invoice' | 'even' | 'additional_due' | 'credit_excess';

export interface EligibleTransferEnrollment {
  enrollmentId: number;
  studentId: number;
  studentCode: string;
  studentName: string;
  studentPhone: string;
  classId: number;
  classCode: string;
  courseId: number;
  courseCode: string;
  courseTitle: string;
  campus: string;
  room: string;
  classStatus: string;
  enrollmentStatus: 'confirmed' | 'pending';
  effectiveFee: number;
  invoiceId: number | null;
  invoiceCode: string | null;
  amountDue: number;
  amountPaid: number;
  paymentStatus: string | null;
  priorCreditIn: number;
}

export interface ClassTransferPreview {
  enrollmentId: number;
  studentId: number;
  studentCode: string;
  studentName: string;
  fromClassId: number;
  fromClassCode: string;
  fromCourseTitle: string;
  toClassId: number;
  toClassCode: string;
  toCourseTitle: string;
  targetOccupiedSeats: number;
  targetMaxStudents: number;
  targetSeatsRemaining: number;
  fromFee: number;
  toFee: number;
  feeDelta: number;
  transferableCredit: number;
  creditApplied: number;
  additionalDue: number;
  excessCredit: number;
  settlementType: TransferSettlementType;
  canTransfer: boolean;
  blockReason: string | null;
}

export interface ClassTransferRow {
  id: number;
  studentId: number;
  studentCode: string;
  studentName: string;
  studentPhone: string;
  fromEnrollmentId: number;
  toEnrollmentId: number;
  fromClassId: number;
  fromClassCode: string;
  fromCourseCode: string;
  fromCourseTitle: string;
  toClassId: number;
  toClassCode: string;
  toCourseCode: string;
  toCourseTitle: string;
  sourceInvoiceId: number | null;
  sourceInvoiceCode: string | null;
  targetInvoiceId: number | null;
  targetInvoiceCode: string | null;
  targetInvoiceStatus: string | null;
  excessRefundRequestId: number | null;
  excessRefundStatus: string | null;
  fromFee: number;
  toFee: number;
  feeDelta: number;
  transferableCredit: number;
  creditApplied: number;
  additionalDue: number;
  excessCredit: number;
  settlementType: TransferSettlementType;
  reason: string;
  transferredByName: string | null;
  createdAt: string;
}

export interface CreateClassTransferPayload {
  enrollmentId: number;
  targetClassId: number;
  reason: string;
  autoRequestExcessRefund?: boolean;
}

export interface CreateClassTransferResult {
  transfer: ClassTransferRow;
  fromClassOccupiedSeats: number;
  toClassOccupiedSeats: number;
}
