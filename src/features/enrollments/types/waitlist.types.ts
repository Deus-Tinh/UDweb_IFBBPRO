export type WaitlistShift = 'morning' | 'afternoon' | 'evening' | 'weekend' | 'flexible';

export type WaitlistStatus = 'waiting' | 'notified' | 'enrolled' | 'cancelled';

export interface WaitlistEntryRow {
  id: number;
  studentId: number;
  studentCode: string;
  studentName: string;
  studentPhone: string;
  studentEmail: string | null;
  courseId: number;
  courseCode: string;
  courseTitle: string;
  languageGroup: string;
  levelLabel: string;
  coursePromoFee: number;
  campusId: number | null;
  campusCode: string | null;
  campusName: string | null;
  preferredTimeSlotId: number | null;
  preferredSlotCode: string | null;
  preferredSlotStart: string | null;
  preferredSlotEnd: string | null;
  preferredSlotLabel: string | null;
  preferredShift: WaitlistShift;
  preferredDays: string | null;
  status: WaitlistStatus;
  priorityOrder: number;
  queuePosition: number | null;
  seatHeld: boolean;
  invoiceCreated: boolean;
  notifiedAt: string | null;
  notifiedClassId: number | null;
  notifiedClassCode: string | null;
  enrolledClassId: number | null;
  enrolledClassCode: string | null;
  enrollmentId: number | null;
  enrollmentStatus: string | null;
  invoiceId: number | null;
  invoiceCode: string | null;
  notes: string | null;
  createdByName: string | null;
  updatedByName: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface WaitlistSummary {
  total: number;
  waiting: number;
  notified: number;
  enrolled: number;
  cancelled: number;
}

export interface WaitlistListResult {
  items: WaitlistEntryRow[];
  summary: WaitlistSummary;
}

export interface CreateWaitlistPayload {
  studentId?: number;
  courseId: number;
  campusId?: number;
  preferredTimeSlotId?: number;
  preferredShift: WaitlistShift;
  preferredDays?: string;
  priorityOrder?: number;
  notes?: string;
}

export interface UpdateWaitlistPayload {
  status?: 'waiting' | 'notified' | 'cancelled';
  campusId?: number | null;
  preferredTimeSlotId?: number | null;
  preferredShift?: WaitlistShift;
  preferredDays?: string;
  priorityOrder?: number;
  notifiedClassId?: number | null;
  notes?: string;
}

export interface WaitlistMatchingClass {
  classId: number;
  classCode: string;
  courseId: number;
  courseCode: string;
  courseTitle: string;
  tuitionFee: number;
  campus: string;
  campusId: number | null;
  room: string;
  startDate: string;
  maxStudents: number;
  occupiedSeats: number;
  seatsRemaining: number;
  isFull: boolean;
  matchesCampus: boolean;
  classStatus: string;
  teacherName: string | null;
}

export interface PromoteWaitlistPayload {
  classId: number;
  confirmImmediately?: boolean;
}

export interface PromoteWaitlistResult {
  entry: WaitlistEntryRow;
  enrollmentId: number;
  enrollmentStatus: 'confirmed' | 'pending';
  classId: number;
  classCode: string;
  invoiceId: number | null;
  invoiceCode: string | null;
  amountDue: number;
  dueDate: string | null;
  seatHeld: boolean;
  invoiceCreated: boolean;
}
