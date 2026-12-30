import type {
  AttendanceStatusType,
  EnrollmentLifecycleStatus,
  StudentProfile360Data,
  StudentProfile360TimelineItem,
  TimelineEventCategory,
  TimelineFilterGroup,
} from '../types/studentProfile360.types';

export type StatusTone = 'neutral' | 'success' | 'warning' | 'danger' | 'info';

export function formatStudentVnd(amount: number): string {
  const safe = Number.isFinite(amount) ? Math.round(amount) : 0;
  return `${new Intl.NumberFormat('vi-VN').format(safe)} đ`;
}

export function formatSignedVnd(amount: number): string {
  const safe = Number.isFinite(amount) ? Math.round(amount) : 0;
  if (safe === 0) return '0 đ';
  const absText = new Intl.NumberFormat('vi-VN').format(Math.abs(safe));
  return safe > 0 ? `+${absText} đ` : `-${absText} đ`;
}

export function formatPercentLabel(rate: number | null | undefined): string {
  if (rate === null || rate === undefined || Number.isNaN(rate)) {
    return 'Chưa có buổi chấm';
  }
  return `${rate.toFixed(1)}%`;
}

export function getEnrollmentStatusMeta(status: EnrollmentLifecycleStatus): {
  label: string;
  tone: StatusTone;
} {
  switch (status) {
    case 'confirmed':
      return { label: 'Đang học', tone: 'success' };
    case 'pending':
      return { label: 'Chờ xác nhận', tone: 'warning' };
    case 'transferred':
      return { label: 'Đã chuyển lớp', tone: 'info' };
    case 'reserved':
      return { label: 'Đang bảo lưu', tone: 'warning' };
    case 'cancelled':
      return { label: 'Đã hủy', tone: 'danger' };
  }
}

export function getAttendanceStatusMeta(status: AttendanceStatusType): {
  label: string;
  tone: StatusTone;
} {
  switch (status) {
    case 'present':
      return { label: 'Có mặt', tone: 'success' };
    case 'late':
      return { label: 'Đi trễ', tone: 'warning' };
    case 'absent_excused':
      return { label: 'Vắng có phép', tone: 'info' };
    case 'absent_unexcused':
      return { label: 'Vắng không phép', tone: 'danger' };
  }
}

export function getTimelineCategoryMeta(category: TimelineEventCategory): {
  label: string;
  group: Exclude<TimelineFilterGroup, 'all'>;
} {
  switch (category) {
    case 'placement_test':
      return { label: 'Thi xếp lớp', group: 'academic' };
    case 'waitlist':
      return { label: 'Danh sách chờ', group: 'academic' };
    case 'enrollment':
      return { label: 'Ghi danh lớp', group: 'academic' };
    case 'transfer':
      return { label: 'Chuyển lớp', group: 'academic' };
    case 'reserve':
      return { label: 'Bảo lưu', group: 'academic' };
    case 'reserve_return':
      return { label: 'Quay lại học', group: 'academic' };
    case 'certificate':
      return { label: 'Chứng chỉ', group: 'academic' };
    case 'payment':
      return { label: 'Thu học phí', group: 'finance' };
    case 'refund':
      return { label: 'Hoàn học phí', group: 'finance' };
    case 'attendance':
      return { label: 'Chuyên cần', group: 'attendance' };
  }
}

export function filterTimelineByGroup(
  items: StudentProfile360TimelineItem[],
  group: TimelineFilterGroup,
): StudentProfile360TimelineItem[] {
  if (group === 'all') return items;
  return items.filter((item) => getTimelineCategoryMeta(item.category).group === group);
}

export function summarizeProfile360TabCounts(profile: StudentProfile360Data): {
  classes: number;
  changes: number;
  tuition: number;
  attendance: number;
  timeline: number;
} {
  const { academicChanges, tuition } = profile;
  return {
    classes: profile.enrollments.length,
    changes:
      academicChanges.classTransfers.length +
      academicChanges.enrollmentReserves.length +
      academicChanges.placementTests.length +
      academicChanges.waitlistEntries.length,
    tuition: tuition.invoices.length + tuition.payments.length + tuition.refundRequests.length,
    attendance: profile.recentAttendance.length,
    timeline: profile.timeline.length,
  };
}
