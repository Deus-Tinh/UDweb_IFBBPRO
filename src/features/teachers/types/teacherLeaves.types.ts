export type TeacherLeaveType = 'personal' | 'sick' | 'annual' | 'emergency' | 'other';
export type TeacherLeaveStatus = 'pending' | 'approved' | 'rejected' | 'cancelled';

export interface LeaveAffectedSessionRow {
  scheduleId: number;
  scheduleCode: string;
  classId: number;
  classCode: string;
  courseTitle: string;
  title: string;
  eventDate: string;
  timeSlot: string;
  startAt: string | null;
  endAt: string | null;
  location: string;
  sessionStatus: string;
  isLocked: boolean;
  assignmentRole: string;
  actionRequired: 'requires_admin_unlock' | 'needs_substitute_or_makeup';
  actionNote: string;
}

export interface TeacherLeaveImpactSummary {
  totalAffected: number;
  lockedCount: number;
  unlockedCount: number;
  requiresAdminAttention: boolean;
}

export interface TeacherLeaveRequestRow {
  id: number;
  teacherId: number;
  teacherCode: string;
  teacherName: string;
  teacherPhone: string;
  leaveType: TeacherLeaveType;
  startAt: string;
  endAt: string;
  reason: string;
  status: TeacherLeaveStatus;
  reviewedByUserId: number | null;
  reviewedByName: string | null;
  reviewedAt: string | null;
  reviewNote: string | null;
  affectedSessionsCount: number;
  liveAffectedCount: number;
  lockedAffectedCount: number;
  requiresAdminAttention: boolean;
  affectedSessions: LeaveAffectedSessionRow[];
  createdAt: string;
  updatedAt: string;
}

export interface TeacherLeaveListResponse {
  items: TeacherLeaveRequestRow[];
  summary: {
    total: number;
    pendingCount: number;
    approvedCount: number;
    rejectedCount: number;
    cancelledCount: number;
  };
}

export interface CreateTeacherLeavePayload {
  teacherId?: number;
  leaveType: TeacherLeaveType;
  startAt: string;
  endAt: string;
  reason: string;
}

export interface TeacherLeaveDecisionResult {
  leave: TeacherLeaveRequestRow;
  affectedSessions: LeaveAffectedSessionRow[];
  impactSummary: TeacherLeaveImpactSummary;
}
