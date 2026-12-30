import type {
  AdminOverviewData,
  AttendanceRecordRow,
  RefundCategory,
  StaffOverviewData,
  StudentDashboardData,
  TeacherClassDetailData,
  TeacherClassesData,
  UserRole,
} from '@/features/auth/types/auth.types';
import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';

// ---------------- Admin APIs (only role = admin) ----------------
export async function fetchAdminOverview(): Promise<AdminOverviewData> {
  const res = await httpRequest<ApiResponse<AdminOverviewData>>('/admin/overview');
  return res.data;
}

export interface UpdateUserRoleOptions {
  isActive?: boolean;
  teacherProfileId?: number;
  studentProfileId?: number;
}

export async function updateUserRole(
  userId: number,
  role: Exclude<UserRole, 'admin'>,
  isActiveOrOptions?: boolean | UpdateUserRoleOptions,
): Promise<void> {
  const options: UpdateUserRoleOptions =
    typeof isActiveOrOptions === 'boolean'
      ? { isActive: isActiveOrOptions }
      : (isActiveOrOptions ?? {});
  await httpRequest<ApiResponse<{ id: number; role: UserRole }>>(`/admin/users/${userId}/role`, {
    method: 'PATCH',
    body: {
      role,
      isActive: options.isActive,
      teacherProfileId: options.teacherProfileId,
      studentProfileId: options.studentProfileId,
    },
  });
}

export async function decideRefundRequest(
  refundId: number,
  decision: 'approved' | 'rejected',
): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number; status: string }>>(
    `/admin/refunds/${refundId}/decision`,
    {
      method: 'POST',
      body: { decision },
    },
  );
  return res.message ?? 'Đã cập nhật quyết định.';
}

export async function disburseRefundRequest(
  refundId: number,
  payload?: {
    paymentMethod?: 'cash' | 'bank_transfer' | 'card' | 'other';
    referenceCode?: string;
    note?: string;
  },
): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number; disbursementStatus: string }>>(
    `/admin/refunds/${refundId}/disburse`,
    {
      method: 'POST',
      body: payload ?? {},
    },
  );
  return res.message ?? 'Đã xác nhận chi tiền hoàn học phí.';
}

// ---------------- Staff APIs (role = staff | admin) ----------------
export async function fetchStaffOverview(): Promise<StaffOverviewData> {
  const res = await httpRequest<ApiResponse<StaffOverviewData>>('/staff/overview');
  return res.data;
}

export async function createStaffStudent(payload: {
  fullName: string;
  phone: string;
  email: string;
}): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number; studentCode: string }>>(
    '/staff/students',
    {
      method: 'POST',
      body: payload,
    },
  );
  return res.message ?? 'Đã tạo hồ sơ học viên.';
}

export async function createStaffClass(payload: {
  courseId: number;
  teacherId: number;
  classCode: string;
  room?: string;
  roomId?: number;
  maxStudents?: number;
  startDate: string;
}): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number; classCode: string }>>('/staff/classes', {
    method: 'POST',
    body: payload,
  });
  return res.message ?? 'Đã mở lớp mới.';
}

export async function createStaffSchedule(payload: {
  classId: number;
  title: string;
  eventDate: string;
  timeSlot: string;
  location: string;
}): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number }>>('/staff/schedules', {
    method: 'POST',
    body: payload,
  });
  return res.message ?? 'Đã xếp lịch học mới.';
}

export async function collectTuitionPayment(
  invoiceId: number,
  amount: number,
  expectedRemaining: number,
): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number }>>(
    `/staff/invoices/${invoiceId}/collect`,
    {
      method: 'POST',
      body: { amount, expectedRemaining },
    },
  );
  return res.message ?? 'Đã thu học phí.';
}

export async function createRefundRequest(payload: {
  invoiceId: number;
  amount: number;
  reason: string;
  refundCategory?: RefundCategory;
}): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number }>>('/staff/refunds', {
    method: 'POST',
    body: payload,
  });
  return res.message ?? 'Đã gửi yêu cầu hoàn tiền cho Admin duyệt.';
}

// ---------------- Teacher APIs (admin: full all, staff: read-only all, teacher: own classes) ----------------
export async function fetchTeacherClasses(): Promise<TeacherClassesData> {
  const res = await httpRequest<ApiResponse<TeacherClassesData>>('/teacher/classes');
  return res.data;
}

export async function fetchTeacherClassDetail(classId: number): Promise<TeacherClassDetailData> {
  const res = await httpRequest<ApiResponse<TeacherClassDetailData>>(`/teacher/classes/${classId}`);
  return res.data;
}

export async function createTeacherSchedule(
  classId: number,
  payload: {
    title: string;
    eventDate: string;
    timeSlot: string;
    location: string;
    checkinOpen: boolean;
  },
): Promise<string> {
  const res = await httpRequest<ApiResponse<{ id: number }>>(
    `/teacher/classes/${classId}/schedules`,
    {
      method: 'POST',
      body: payload,
    },
  );
  return res.message ?? 'Đã thêm lịch học.';
}

export async function toggleScheduleCheckin(scheduleId: number): Promise<string> {
  const res = await httpRequest<ApiResponse<{ scheduleId: number; checkinOpen: boolean }>>(
    `/teacher/schedules/${scheduleId}/checkin-toggle`,
    {
      method: 'PATCH',
    },
  );
  return res.message ?? 'Đã cập nhật trạng thái điểm danh.';
}

export async function markStudentAttendance(
  classId: number,
  payload: {
    studentId: number;
    scheduleId: number;
    sessionDate?: string;
    status: AttendanceRecordRow['status'];
    note?: string;
    overrideReason?: string;
  },
): Promise<string> {
  const res = await httpRequest<ApiResponse<{ status: string }>>(
    `/teacher/classes/${classId}/attendance`,
    {
      method: 'POST',
      body: payload,
    },
  );
  return res.message ?? 'Đã cập nhật điểm danh.';
}

export async function saveStudentGrade(
  classId: number,
  payload: {
    enrollmentId: number;
    midtermScore: string;
    finalScore: string;
    resultLabel: string;
  },
): Promise<string> {
  const res = await httpRequest<ApiResponse<{ enrollmentId: number }>>(
    `/teacher/classes/${classId}/grades`,
    {
      method: 'POST',
      body: payload,
    },
  );
  return res.message ?? 'Đã lưu điểm học viên.';
}

// ---------------- Student APIs (admin: any student, student: own classes) ----------------
export async function fetchStudentDashboard(studentId?: number): Promise<StudentDashboardData> {
  const query = studentId !== undefined ? `?studentId=${studentId}` : '';
  const res = await httpRequest<ApiResponse<StudentDashboardData>>(`/student/dashboard${query}`);
  return res.data;
}

export async function submitStudentCheckIn(
  scheduleId: number,
  studentId?: number,
  overrideReason?: string,
): Promise<string> {
  const body: { scheduleId: number; studentId?: number; overrideReason?: string } = { scheduleId };
  if (studentId !== undefined) {
    body.studentId = studentId;
  }
  if (overrideReason !== undefined && overrideReason.trim() !== '') {
    body.overrideReason = overrideReason.trim();
  }
  const res = await httpRequest<ApiResponse<{ scheduleId: number; status: string }>>(
    '/student/attendance/check-in',
    {
      method: 'POST',
      body,
    },
  );
  return res.message ?? 'Điểm danh thành công.';
}

export async function submitStudentEnrollment(
  classId: number,
  studentId?: number,
): Promise<string> {
  const body: { classId: number; studentId?: number } = { classId };
  if (studentId !== undefined) {
    body.studentId = studentId;
  }
  const res = await httpRequest<
    ApiResponse<{ id: number; classId: number; status: string; quotedFee: number }>
  >('/student/enrollments', {
    method: 'POST',
    body,
  });
  return res.message ?? 'Đã gửi yêu cầu đăng ký lớp.';
}

export async function submitStudentExamRegistration(
  scheduleId: number,
  note?: string,
  studentId?: number,
): Promise<string> {
  const body: { scheduleId: number; note?: string; studentId?: number } = { scheduleId };
  if (note !== undefined && note.trim() !== '') {
    body.note = note.trim();
  }
  if (studentId !== undefined) {
    body.studentId = studentId;
  }
  const res = await httpRequest<ApiResponse<{ id: number; scheduleCode: string }>>(
    '/student/exam-registrations',
    {
      method: 'POST',
      body,
    },
  );
  return res.message ?? 'Đã gửi đăng ký kỳ thi.';
}

export async function decideStaffEnrollment(
  enrollmentId: number,
  decision: 'confirmed' | 'cancelled',
): Promise<string> {
  const res = await httpRequest<
    ApiResponse<{ id: number; status: string; idempotent: boolean; invoiceCode?: string }>
  >(`/staff/enrollments/${enrollmentId}/decision`, {
    method: 'POST',
    body: { decision },
  });
  return res.message ?? 'Đã cập nhật trạng thái ghi danh.';
}
