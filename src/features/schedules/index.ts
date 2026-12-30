// Public entry point for the schedules feature module.
export const SCHEDULES_FEATURE_KEY = 'schedules' as const;
export { FacilitiesPanel } from './components/FacilitiesPanel';
export { ClassRoomFields } from './components/ClassRoomFields';
export { AffectedSessionsPanel } from './components/AffectedSessionsPanel';
export { ScheduleNotices } from './components/ScheduleNotices';
export { CalendarPanel } from './components/CalendarPanel';
export { ScheduleSlotField } from './components/ScheduleSlotField';
export { ScheduleGenerator } from './components/ScheduleGenerator';
export { ScheduleRulesPanel } from './components/ScheduleRulesPanel';
export { TeachingAvailability } from './components/TeachingAvailability';
export { SessionAdjustmentsTable } from './components/SessionAdjustmentsTable';
export { TimetablePanel } from './components/TimetablePanel';
export { SessionLockButton } from './components/SessionLockButton';
export { ScheduleReviewPanel } from './components/ScheduleReviewPanel';
export { TermOptimizerPanel } from './components/TermOptimizerPanel';
export type { TermOptimizerPanelProps } from './components/TermOptimizerPanel';
export { AiCoordinatorPanel } from './components/AiCoordinatorPanel';
export type { AiCoordinatorPanelProps } from './components/AiCoordinatorPanel';
export {
  confirmAiProposalRequest,
  createAiProposalRequest,
  fetchAiProposalDetail,
  fetchAiProposals,
  rejectAiProposalRequest,
} from './services/aiCoordinatorApi';
export type {
  AiActionType,
  AiIntentType,
  AiProposalDetail,
  AiProposalOption,
  AiProposalStatus,
  AiProposalSummary,
  AiProposalsListResponse,
  ConfirmAiProposalResult,
  CreateAiProposalPayload,
  RejectAiProposalResult,
} from './types/aiCoordinator.types';
export {
  applyOptimizationJobAsDrafts,
  fetchOptimizationJobDetail,
  fetchOptimizationJobs,
  runTermOptimizationJob,
} from './services/optimizerApi';
export type {
  ApplyOptimizationJobResult,
  CreateOptimizationJobPayload,
  OptimizationJobSummary,
  OptimizedClassProposal,
  TeacherLoadItem,
  TermOptimizationResult,
  UnscheduledClassDiagnostic,
} from './types/optimizer.types';
export { draftLesson } from './services/approval';
export {
  canAssignSubstitute,
  canCreateMakeup,
  canRescheduleOrCancel,
  formatEffectiveTeacher,
  formatSessionStatusVi,
} from './utils/adjustments';
