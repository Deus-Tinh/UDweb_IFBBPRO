export type CertificateStatus = 'issued' | 'revoked';

export interface CertificateEligibilityRow {
  enrollmentId: number;
  studentId: number;
  studentCode: string;
  studentName: string;
  classId: number;
  classCode: string;
  courseId: number;
  courseCode: string;
  courseTitle: string;
  markedSessions: number;
  excludedCancelledSessions: number;
  attendanceRate: number | null;
  minAttendancePercent: number;
  midtermWeight: number;
  finalWeight: number;
  midtermScore: number | null;
  finalScore: number | null;
  overallScore: number | null;
  passingScore: number;
  gradeClassification: string;
  alreadyIssued: boolean;
  certificateId: number | null;
  certificateCode: string | null;
  certificateStatus: CertificateStatus | null;
  eligible: boolean;
  blockingReasons: string[];
}

export interface CertificateEligibilityResult {
  classId: number;
  items: CertificateEligibilityRow[];
  summary: {
    total: number;
    eligible: number;
    alreadyIssued: number;
    ineligible: number;
  };
}

export interface CertificateRow {
  id: number;
  certificateCode: string;
  enrollmentId: number;
  studentId: number;
  studentCode: string;
  studentName: string;
  classId: number;
  classCode: string;
  courseId: number;
  courseCode: string;
  courseTitle: string;
  languageGroup: string;
  levelLabel: string;
  attendanceRate: number;
  minAttendancePercent: number;
  midtermScore: number | null;
  finalScore: number | null;
  overallScore: number;
  passingScore: number;
  gradeClassification: string;
  status: CertificateStatus;
  issuedAt: string;
  issuedByName: string | null;
  revokedAt: string | null;
  revokedByName: string | null;
  revokeReason: string | null;
  notes: string | null;
  createdAt: string;
}

export interface CertificateListResult {
  items: CertificateRow[];
  summary: {
    total: number;
    issued: number;
    revoked: number;
  };
}

export interface CertificateVerifyResult {
  valid: boolean;
  status: CertificateStatus;
  certificateCode: string;
  studentCode: string;
  studentName: string;
  courseCode: string;
  courseTitle: string;
  languageGroup: string;
  levelLabel: string;
  classCode: string;
  attendanceRate: number;
  overallScore: number;
  gradeClassification: string;
  issuedAt: string;
  revokedAt: string | null;
  revokeReason: string | null;
}
