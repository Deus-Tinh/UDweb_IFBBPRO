export const STUDENTS_FEATURE_KEY = 'students' as const;

export { StudentDirectoryPanel } from './components/StudentDirectoryPanel';
export type { StudentDirectoryPanelProps } from './components/StudentDirectoryPanel';
export { StudentMockTestView } from './components/StudentMockTestView';
export { StudentOverviewView } from './components/StudentOverviewView';
export type { StudentOverviewViewProps } from './components/StudentOverviewView';
export { StudentPromoView } from './components/StudentPromoView';
export type { StudentPromoViewProps } from './components/StudentPromoView';
export { StudentRegisterView } from './components/StudentRegisterView';
export type { StudentRegisterViewProps } from './components/StudentRegisterView';
export {
  StudentProfile360Panel,
  StudentProfile360TriggerButton,
} from './components/StudentProfile360Panel';
export type {
  StudentProfile360PanelProps,
  StudentProfile360TriggerButtonProps,
} from './components/StudentProfile360Panel';
export { fetchStudentProfile360 } from './services/studentProfile360Api';
export type {
  StudentProfile360Data,
  StudentProfile360EnrollmentItem,
  StudentProfile360Identity,
  StudentProfile360InvoiceItem,
  StudentProfile360Kpis,
  StudentProfile360TimelineItem,
  TimelineEventCategory,
  TimelineFilterGroup,
} from './types/studentProfile360.types';

export {
  gradeMockTest,
  loadMockTestHistory,
  MOCK_TESTS,
  saveMockTestAttempt,
} from './utils/mockTests';
export type {
  MockTestAttempt,
  MockTestDefinition,
  MockTestGradeResult,
  MockTestQuestion,
} from './utils/mockTests';
