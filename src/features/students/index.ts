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
