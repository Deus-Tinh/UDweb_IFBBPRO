export type CapacityBand = 'full' | 'high' | 'moderate' | 'low';

export interface EnrollmentReportFilters {
  fromDate?: string;
  toDate?: string;
  courseId?: number;
  campusId?: number;
  status?: string;
}

export interface EnrollmentReportKpis {
  newEnrollments: number;
  confirmedNewEnrollments: number;
  pendingNewEnrollments: number;
  cancelledNewEnrollments: number;
  activeStudentsCount: number;
  transfersCount: number;
  reservesCount: number;
  reserveReturnsCount: number;
  activeWaitlistCount: number;
  totalClasses: number;
  openOrOngoingClasses: number;
  fullClassesCount: number;
  totalCapacity: number;
  totalOccupiedSeats: number;
  totalConfirmedSeats: number;
  overallFillRatePercent: number;
}

export interface EnrollmentCourseReportRow {
  courseId: number;
  courseCode: string;
  courseTitle: string;
  languageGroup: string;
  classesCount: number;
  newEnrollments: number;
  confirmedEnrollments: number;
  pendingEnrollments: number;
  transfersIn: number;
  transfersOut: number;
  reservesCount: number;
  activeWaitlist: number;
  totalCapacity: number;
  occupiedSeats: number;
  fillRatePercent: number;
}

export interface EnrollmentClassReportRow {
  classId: number;
  classCode: string;
  courseId: number;
  courseCode: string;
  courseTitle: string;
  languageGroup: string;
  campusName: string;
  room: string;
  startDate: string;
  status: string;
  maxStudents: number;
  confirmedCount: number;
  pendingCount: number;
  occupiedSeats: number;
  seatsRemaining: number;
  reservedCount: number;
  transferredOutCount: number;
  fillRatePercent: number;
  capacityBand: CapacityBand;
}

export interface EnrollmentReportResult {
  filters: {
    fromDate: string | null;
    toDate: string | null;
    courseId: number | null;
    campusId: number | null;
    status: string | null;
  };
  kpis: EnrollmentReportKpis;
  byCourse: EnrollmentCourseReportRow[];
  byClass: EnrollmentClassReportRow[];
  filterOptions: {
    courses: Array<{ id: number; courseCode: string; title: string }>;
    campuses: Array<{ id: number; campusCode: string; name: string }>;
  };
}

export interface LearningTeachingFilters {
  fromDate?: string;
  toDate?: string;
  courseId?: number;
  campusId?: number;
  teacherId?: number;
}

export interface LearningTeachingKpis {
  totalEvaluatedEnrollments: number;
  passedCount: number;
  failedCount: number;
  incompleteGradesCount: number;
  passRatePercent: number | null;
  issuedCertificatesCount: number;
  averageAttendanceRatePercent: number | null;
  studentsAtRiskCount: number;
  approvedTeachingSessions: number;
  totalApprovedMinutes: number;
  totalApprovedHours: number;
  primaryApprovedMinutes: number;
  primaryApprovedHours: number;
  substituteApprovedMinutes: number;
  substituteApprovedHours: number;
}

export interface LearningClassReportRow {
  classId: number;
  classCode: string;
  courseCode: string;
  courseTitle: string;
  teacherName: string | null;
  status: string;
  confirmedStudents: number;
  averageAttendanceRatePercent: number | null;
  atRiskStudentsCount: number;
  gradedCount: number;
  passedCount: number;
  failedCount: number;
  incompleteCount: number;
  passRatePercent: number | null;
  issuedCertificatesCount: number;
}

export interface TeachingTeacherReportRow {
  teacherId: number;
  teacherCode: string;
  fullName: string;
  specialization: string;
  approvedSessionsCount: number;
  primarySessionsCount: number;
  substituteSessionsCount: number;
  primaryMinutes: number;
  substituteMinutes: number;
  totalMinutes: number;
  primaryHours: number;
  substituteHours: number;
  totalHours: number;
}

export interface LearningTeachingReportResult {
  filters: {
    fromDate: string | null;
    toDate: string | null;
    courseId: number | null;
    campusId: number | null;
    teacherId: number | null;
  };
  kpis: LearningTeachingKpis;
  learningByClass: LearningClassReportRow[];
  teachingByTeacher: TeachingTeacherReportRow[];
  filterOptions: {
    courses: Array<{ id: number; courseCode: string; title: string }>;
    campuses: Array<{ id: number; campusCode: string; name: string }>;
    teachers: Array<{ id: number; teacherCode: string; fullName: string }>;
  };
}

export type ReportExportType = 'enrollments' | 'learning' | 'teaching_hours' | 'tuition';

export type ReportExportFormat = 'xlsx' | 'csv' | 'pdf';

export interface ReportExportParams {
  reportType: ReportExportType;
  format: ReportExportFormat;
  fromDate?: string;
  toDate?: string;
  courseId?: number;
  campusId?: number;
  teacherId?: number;
  status?: string;
}
