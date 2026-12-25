export const ENROLLMENTS_FEATURE_KEY = 'enrollments' as const;

export { ClassTransferPanel } from './components/ClassTransferPanel';
export type { ClassTransferPanelProps, TransferClassOption } from './components/ClassTransferPanel';
export { PendingEnrollmentsCard } from './components/PendingEnrollmentsCard';
export type { PendingEnrollmentsCardProps } from './components/PendingEnrollmentsCard';
export { PlacementTestsPanel } from './components/PlacementTestsPanel';
export type {
  PlacementStudentOption,
  PlacementTestsPanelProps,
} from './components/PlacementTestsPanel';
export { ReserveReturnPanel } from './components/ReserveReturnPanel';
export type { ReserveReturnPanelProps } from './components/ReserveReturnPanel';
export { StaffOverviewView } from './components/StaffOverviewView';
export type { StaffOverviewViewProps } from './components/StaffOverviewView';
export { WaitlistPanel } from './components/WaitlistPanel';
export type {
  WaitlistCourseOption,
  WaitlistPanelProps,
  WaitlistStudentOption,
} from './components/WaitlistPanel';
export {
  createClassTransfer,
  fetchClassTransferPreview,
  fetchClassTransfers,
  fetchEligibleTransferEnrollments,
} from './services/classTransfersApi';
export {
  createPlacementTest,
  fetchPlacementRecommendations,
  fetchPlacementTests,
} from './services/placementTestsApi';
export {
  createReserve,
  fetchReserveReturnPreview,
  fetchReserves,
  returnFromReserve,
} from './services/reservesApi';
export {
  createWaitlistEntry,
  fetchWaitlistEntries,
  fetchWaitlistMatchingClasses,
  promoteWaitlistEntry,
  updateWaitlistEntry,
} from './services/waitlistApi';
export type { WaitlistFilterParams } from './services/waitlistApi';
export type {
  ClassTransferPreview,
  ClassTransferRow,
  CreateClassTransferPayload,
  CreateClassTransferResult,
  EligibleTransferEnrollment,
  TransferSettlementType,
} from './types/classTransfers.types';
export type {
  CreatePlacementTestPayload,
  PlacementRecommendationResult,
  PlacementTestRow,
  RecommendedClassItem,
  RecommendedCourseItem,
} from './types/placementTests.types';
export type {
  CreateReservePayload,
  EnrollmentReserveRow,
  ReserveListResult,
  ReserveReturnPreview,
  ReserveStatus,
  ReserveSummary,
  ReturnFromReservePayload,
  ReturnFromReserveResult,
} from './types/reserves.types';
export type {
  CreateWaitlistPayload,
  PromoteWaitlistPayload,
  PromoteWaitlistResult,
  UpdateWaitlistPayload,
  WaitlistEntryRow,
  WaitlistListResult,
  WaitlistMatchingClass,
  WaitlistShift,
  WaitlistStatus,
  WaitlistSummary,
} from './types/waitlist.types';
