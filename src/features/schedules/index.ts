// Public entry point for the schedules feature module.
export const SCHEDULES_FEATURE_KEY = 'schedules' as const;
export { FacilitiesPanel } from './components/FacilitiesPanel';
export { ClassRoomFields } from './components/ClassRoomFields';
export { CalendarPanel } from './components/CalendarPanel';
export { ScheduleSlotField } from './components/ScheduleSlotField';
export { ScheduleGenerator } from './components/ScheduleGenerator';
export { ScheduleRulesPanel } from './components/ScheduleRulesPanel';
export { TeachingAvailability } from './components/TeachingAvailability';
export { SessionAdjustmentsTable } from './components/SessionAdjustmentsTable';
export { TimetablePanel } from './components/TimetablePanel';
export { SessionLockButton } from './components/SessionLockButton';
export { ScheduleReviewPanel } from './components/ScheduleReviewPanel';
export { draftLesson } from './services/approval';
export {
  canAssignSubstitute,
  canCreateMakeup,
  canRescheduleOrCancel,
  formatEffectiveTeacher,
  formatSessionStatusVi,
} from './utils/adjustments';
