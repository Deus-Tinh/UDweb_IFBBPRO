export type CourseEnrollmentStatus = 'open' | 'upcoming' | 'closed';

export interface CourseCatalogRow {
  id: number;
  courseCode: string;
  languageGroup: string;
  title: string;
  summary: string;
  levelLabel: string;
  durationWeeks: number;
  sessionsCount: number;
  originalFee: number;
  promoFee: number;
  discountPercent: number;
  enrollmentStatus: CourseEnrollmentStatus;
  thumbnailUrl: string;
  isFeatured: boolean;
  requiredEquipment: string;
  minAttendancePercent: number;
  passingScore: number;
  midtermWeight: number;
  finalWeight: number;
  classCount: number;
}

export interface CreateCoursePayload {
  courseCode: string;
  languageGroup: string;
  title: string;
  summary?: string;
  levelLabel: string;
  durationWeeks: number;
  sessionsCount: number;
  originalFee: number;
  promoFee: number;
  enrollmentStatus?: CourseEnrollmentStatus;
  requiredEquipment?: string;
  minAttendancePercent: number;
  passingScore: number;
  midtermWeight: number;
  finalWeight: number;
}

export interface UpdateCoursePayload {
  title?: string;
  languageGroup?: string;
  levelLabel?: string;
  originalFee?: number;
  promoFee?: number;
  enrollmentStatus?: CourseEnrollmentStatus;
  minAttendancePercent?: number;
  passingScore?: number;
  midtermWeight?: number;
  finalWeight?: number;
}
