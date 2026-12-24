export type StudentStatus = 'active' | 'paused' | 'completed' | 'inactive';

export interface StudentDirectoryRow {
  id: number;
  userId: number | null;
  studentCode: string;
  fullName: string;
  phone: string;
  email: string | null;
  dateOfBirth: string | null;
  idCardNumber: string | null;
  address: string | null;
  guardianName: string | null;
  guardianPhone: string | null;
  notes: string | null;
  status: StudentStatus;
  createdAt: string;
  hasAccount: boolean;
  enrollmentsCount: number;
  activeEnrollmentsCount: number;
  classCodes: string;
  totalDebt: number;
}

export interface StudentDuplicateMatch {
  id: number;
  studentCode: string;
  fullName: string;
  phone: string;
  email: string | null;
  dateOfBirth: string | null;
  status: StudentStatus;
  matchReasons: Array<'phone' | 'name_dob'>;
}

export interface StudentDuplicateCheckResult {
  hasPotentialDuplicate: boolean;
  matches: StudentDuplicateMatch[];
}

export interface CreateStudentPayload {
  fullName: string;
  phone: string;
  email?: string;
  dateOfBirth?: string;
  address?: string;
  guardianName?: string;
  guardianPhone?: string;
  notes?: string;
  studentCode?: string;
}

export interface UpdateStudentPayload {
  fullName?: string;
  phone?: string;
  email?: string;
  dateOfBirth?: string;
  address?: string;
  guardianName?: string;
  guardianPhone?: string;
  notes?: string;
  status?: StudentStatus;
}

export type LinkRequestStatus = 'pending' | 'approved' | 'rejected' | 'expired';

export interface StudentLinkRequestRow {
  id: number;
  userId: number | null;
  requestedEmail: string;
  requestedFullName: string;
  requestedPhone: string;
  candidateStudentId: number | null;
  matchCase: 'unlinked_single' | 'multiple_or_linked';
  status: LinkRequestStatus;
  expiresAt: string;
  reviewedByUserId: number | null;
  reviewedByName: string | null;
  reviewedAt: string | null;
  note: string | null;
  createdAt: string;
  candidateStudentCode: string | null;
  candidateStudentName: string | null;
  candidateStudentPhone: string | null;
  candidateStudentEmail: string | null;
  candidateStudentUserId: number | null;
}

export interface ApproveLinkRequestResult {
  requestId: number;
  userId: number;
  studentId: number;
  studentCode: string;
  email: string;
  temporaryPassword: string;
}

export type StudentSpreadsheetFormat = 'xlsx' | 'csv';

export interface StudentImportRowError {
  rowNumber: number;
  field: string;
  message: string;
}

export interface StudentImportWarning {
  rowNumber: number;
  fullName: string;
  phone: string;
  reasons: Array<'phone' | 'name_dob'>;
  matchedStudentCodes: string[];
}

export interface StudentImportCreatedItem {
  id: number;
  rowNumber: number;
  studentCode: string;
  fullName: string;
  phone: string;
  status: StudentStatus;
}

export interface StudentImportResult {
  mode: 'dry_run' | 'commit';
  allowPartial?: boolean;
  fileName: string;
  totalRows: number;
  validCount: number;
  importedCount: number;
  failedCount: number;
  warningsCount: number;
  importedStudents: StudentImportCreatedItem[];
  rowErrors: StudentImportRowError[];
  warnings: StudentImportWarning[];
}

export interface StudentImportPayload {
  mode: 'dry_run' | 'commit';
  allowPartial?: boolean;
  fileName?: string;
  csvText?: string;
  xlsxBase64?: string;
}
