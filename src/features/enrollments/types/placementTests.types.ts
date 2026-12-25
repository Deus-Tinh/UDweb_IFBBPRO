export interface PlacementTestRow {
  id: number;
  studentId: number;
  studentCode: string;
  studentName: string;
  studentPhone: string;
  languageGroup: string;
  testDate: string;
  listeningScore: number | null;
  readingScore: number | null;
  writingScore: number | null;
  speakingScore: number | null;
  overallScore: number;
  recommendedLevel: string;
  recommendedCourseId: number | null;
  recommendedCourseCode: string | null;
  recommendedCourseTitle: string | null;
  evaluatedByUserId: number | null;
  evaluatedByName: string | null;
  notes: string | null;
  weakestSkill: string | null;
  strongestSkill: string | null;
  createdAt: string;
}

export interface RecommendedCourseItem {
  id: number;
  courseCode: string;
  languageGroup: string;
  title: string;
  levelLabel: string;
  durationWeeks: number;
  sessionsCount: number;
  originalFee: number;
  promoFee: number;
  enrollmentStatus: string;
  matchScore: number;
  matchReason: string;
}

export interface RecommendedClassItem {
  classId: number;
  classCode: string;
  courseId: number;
  courseCode: string;
  courseTitle: string;
  languageGroup: string;
  levelLabel: string;
  tuitionFee: number;
  campus: string;
  room: string;
  startDate: string;
  maxStudents: number;
  occupiedSeats: number;
  seatsRemaining: number;
  classStatus: string;
  teacherName: string | null;
  matchScore: number;
  matchReason: string;
}

export interface PlacementRecommendationResult {
  test: PlacementTestRow;
  recommendedTier: number;
  recommendedLevel: string;
  recommendedCourses: RecommendedCourseItem[];
  recommendedClasses: RecommendedClassItem[];
}

export interface CreatePlacementTestPayload {
  studentId: number;
  languageGroup: string;
  testDate?: string;
  listeningScore?: number | null;
  readingScore?: number | null;
  writingScore?: number | null;
  speakingScore?: number | null;
  notes?: string;
}
