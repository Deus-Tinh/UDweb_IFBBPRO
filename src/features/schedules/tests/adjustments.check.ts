import type { ScheduleOverviewRow } from '@/features/auth';
import {
  canAssignSubstitute,
  canCreateMakeup,
  canRescheduleOrCancel,
  formatEffectiveTeacher,
  formatSessionStatusVi,
} from '../utils/adjustments';

export function verifyAdjustments() {
  if (
    formatEffectiveTeacher({
      teacherName: 'Nguyễn B',
      primaryTeacherName: 'Trần A',
      isSubstitute: true,
    }) !== 'Nguyễn B (dạy thay Trần A)' ||
    formatEffectiveTeacher({
      teacherName: 'Trần A',
      primaryTeacherName: 'Trần A',
      isSubstitute: false,
    }) !== 'Trần A' ||
    formatEffectiveTeacher({
      teacherName: null,
      primaryTeacherName: 'Trần A',
      isSubstitute: false,
    }) !== 'Trần A' ||
    formatEffectiveTeacher({
      teacherName: null,
      primaryTeacherName: null,
      isSubstitute: false,
    }) !== 'Chưa phân công'
  ) {
    throw new Error('Sai định dạng hiển thị giáo viên thực dạy.');
  }

  const base: ScheduleOverviewRow = {
    id: 1,
    scheduleCode: 'SCH-01',
    classId: 1,
    title: 'Buổi 1',
    eventDate: '2026-12-22',
    timeSlot: '18:30 - 20:30',
    location: 'P.101',
    checkinOpen: false,
    sessionStatus: 'scheduled',
    isLocked: false,
  };

  if (
    !canRescheduleOrCancel(base) ||
    !canRescheduleOrCancel({ ...base, sessionStatus: 'ongoing' }) ||
    !canRescheduleOrCancel({ ...base, sessionStatus: undefined }) ||
    canRescheduleOrCancel({ ...base, isLocked: true }) ||
    canRescheduleOrCancel({ ...base, sessionStatus: 'completed' }) ||
    canRescheduleOrCancel({ ...base, sessionStatus: 'cancelled' }) ||
    canRescheduleOrCancel({ ...base, sessionStatus: 'rescheduled' })
  ) {
    throw new Error('Sai điều kiện dời buổi hoặc hủy buổi.');
  }

  if (
    !canAssignSubstitute(base) ||
    canAssignSubstitute({ ...base, isLocked: true }) ||
    canAssignSubstitute({ ...base, sessionStatus: 'cancelled' })
  ) {
    throw new Error('Sai điều kiện phân công dạy thay.');
  }

  if (
    !canCreateMakeup({ ...base, sessionStatus: 'cancelled', replacedByScheduleId: null }) ||
    canCreateMakeup({ ...base, sessionStatus: 'cancelled', replacedByScheduleId: 2 }) ||
    canCreateMakeup({ ...base, sessionStatus: 'cancelled', isLocked: true }) ||
    canCreateMakeup({ ...base, sessionStatus: 'scheduled' }) ||
    canCreateMakeup({ ...base, sessionStatus: 'rescheduled' })
  ) {
    throw new Error('Sai điều kiện xếp buổi học bù.');
  }

  if (
    formatSessionStatusVi('scheduled') !== 'Đã xếp' ||
    formatSessionStatusVi('ongoing') !== 'Đang học' ||
    formatSessionStatusVi('completed') !== 'Hoàn tất' ||
    formatSessionStatusVi('cancelled') !== 'Đã hủy' ||
    formatSessionStatusVi('rescheduled') !== 'Đã dời' ||
    formatSessionStatusVi(undefined) !== 'Đã xếp'
  ) {
    throw new Error('Sai nhãn tiếng Việt cho trạng thái buổi học.');
  }
}
