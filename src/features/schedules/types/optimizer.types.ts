export interface OptimizedClassProposal {
  classId: number;
  classCode: string;
  courseCode: string;
  courseTitle: string;
  campusId: number;
  campusName: string;
  roomId: number;
  roomCode: string;
  roomSwapped: boolean;
  teacherId: number;
  teacherCode: string;
  teacherName: string;
  timeSlotId: number;
  slotCode: string;
  timeSlot: string;
  weekdays: number[];
  sessionsCount: number;
  startDate: string;
  endDate: string;
  softScore: number;
}

export interface UnscheduledClassDiagnostic {
  classId: number;
  classCode: string;
  courseCode: string;
  courseTitle: string;
  sessionsCount: number;
  reasons: string[];
}

export interface TeacherLoadItem {
  teacherId: number;
  teacherCode: string;
  fullName: string;
  assignedMinutes: number;
  assignedHours: number;
  classesAssigned: number;
}

export interface TermOptimizationResult {
  totalClasses: number;
  scheduledClasses: number;
  unscheduledClasses: number;
  totalTargetSessions: number;
  scheduledSessions: number;
  durationMs: number;
  scheduled: OptimizedClassProposal[];
  unscheduled: UnscheduledClassDiagnostic[];
  teacherLoadSummary: TeacherLoadItem[];
}

export interface OptimizationJobSummary {
  id: number;
  jobCode: string;
  scopeType: 'term' | 'campus' | 'classes';
  termLabel: string;
  campusId: number | null;
  campusName: string | null;
  startDate: string;
  endDate: string | null;
  status: 'completed' | 'applied' | 'failed';
  totalClasses: number;
  scheduledClasses: number;
  unscheduledClasses: number;
  totalTargetSessions: number;
  scheduledSessions: number;
  durationMs: number;
  createdByName: string | null;
  appliedByName: string | null;
  appliedAt: string | null;
  createdAt: string;
  result?: TermOptimizationResult;
}

export interface CreateOptimizationJobPayload {
  termLabel: string;
  startDate: string;
  campusId?: number;
  classIds?: number[];
  durationMinutes?: number;
}

export interface ApplyOptimizationJobResult {
  jobId: number;
  jobCode: string;
  status: 'applied';
  draftsCreated: number;
}
