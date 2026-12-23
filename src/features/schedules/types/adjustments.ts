import type { SessionStatus } from '@/features/auth';

export interface ReschedulePayload {
  eventDate: string;
  timeSlot: string;
  roomId?: number | null;
  teacherId?: number | null;
  title?: string;
  reason: string;
}

export interface RescheduleResponse {
  id: number;
  scheduleCode: string;
  originalScheduleId: number;
  sessionStatus: 'scheduled';
  eventDate: string;
  timeSlot: string;
  location: string;
  teacherId: number | null;
  teacherName: string | null;
  primaryTeacherId: number | null;
  primaryTeacherName: string | null;
  isSubstitute: boolean;
  endDate: string | null;
}

export interface SubstitutePayload {
  teacherId: number;
  reason: string;
}

export interface SubstituteResponse {
  scheduleId: number;
  assignmentId: number;
  teacherId: number;
  teacherName: string | null;
  primaryTeacherId: number | null;
  primaryTeacherName: string | null;
  assignmentRole: 'primary' | 'substitute';
  isSubstitute: boolean;
}

export interface CancelSessionPayload {
  reason: string;
}

export interface CancelSessionResponse {
  id: number;
  sessionStatus: 'cancelled';
  endDate: string | null;
}

export interface MakeupPayload {
  eventDate: string;
  timeSlot: string;
  roomId?: number | null;
  teacherId?: number | null;
  title?: string;
  reason: string;
}

export interface MakeupResponse {
  id: number;
  scheduleCode: string;
  makeupForScheduleId: number;
  sessionStatus: 'scheduled';
  eventDate: string;
  timeSlot: string;
  location: string;
  teacherId: number | null;
  teacherName: string | null;
  primaryTeacherId: number | null;
  primaryTeacherName: string | null;
  isSubstitute: boolean;
  endDate: string | null;
}

export interface SessionHistoryNode {
  id: number;
  scheduleCode: string;
  title: string;
  eventDate: string;
  timeSlot: string;
  location: string;
  sessionStatus: SessionStatus;
  isLocked: boolean;
  makeupForScheduleId: number | null;
  teacherId: number | null;
  teacherName: string | null;
  assignmentRole: 'primary' | 'substitute' | null;
  isSubstitute: boolean;
}

export interface SessionAssignmentHistory {
  id: number;
  scheduleId: number;
  scheduleCode: string;
  teacherId: number;
  teacherName: string;
  assignmentRole: 'primary' | 'substitute';
  status: 'active' | 'replaced' | 'cancelled';
  assignedByName: string | null;
  reason: string;
  createdAt: string;
  updatedAt: string;
}

export interface SessionHistoryAudit {
  id: number;
  actorName: string;
  actorRole: string;
  action: string;
  targetId: number;
  detail: string;
  createdAt: string;
}

export interface SessionHistoryResponse {
  chain: SessionHistoryNode[];
  assignments: SessionAssignmentHistory[];
  auditLogs: SessionHistoryAudit[];
}
