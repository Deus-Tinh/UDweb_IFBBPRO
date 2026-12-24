export const COURSES_FEATURE_KEY = 'courses' as const;

export { CourseCatalogPanel } from './components/CourseCatalogPanel';
export type { CourseCatalogPanelProps } from './components/CourseCatalogPanel';
export type {
  CourseCatalogRow,
  CourseEnrollmentStatus,
  CreateCoursePayload,
  UpdateCoursePayload,
} from './types/course.types';
