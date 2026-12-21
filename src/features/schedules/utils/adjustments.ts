import type { ScheduleOverviewRow, SessionStatus } from '@/features/auth';

export interface EffectiveTeacherInput {
  teacherName?: string | null;
  primaryTeacherName?: string | null;
  isSubstitute?: boolean;
}

export function formatEffectiveTeacher(sch: EffectiveTeacherInput): string {
  if (sch.isSubstitute && sch.teacherName && sch.primaryTeacherName) {
    return `${sch.teacherName} (dạy thay ${sch.primaryTeacherName})`;
  }
  return sch.teacherName || sch.primaryTeacherName || 'Chưa phân công';
}

export function canRescheduleOrCancel(sch: ScheduleOverviewRow): boolean {
  return (
    (sch.sessionStatus === 'scheduled' || sch.sessionStatus === 'ongoing' || !sch.sessionStatus) &&
    !sch.isLocked
  );
}

export function canAssignSubstitute(sch: ScheduleOverviewRow): boolean {
  return canRescheduleOrCancel(sch);
}

export function canCreateMakeup(sch: ScheduleOverviewRow): boolean {
  return sch.sessionStatus === 'cancelled' && !sch.replacedByScheduleId && !sch.isLocked;
}

export function formatSessionStatusVi(status?: SessionStatus): string {
  switch (status) {
    case 'ongoing':
      return 'Đang học';
    case 'completed':
      return 'Hoàn tất';
    case 'cancelled':
      return 'Đã hủy';
    case 'rescheduled':
      return 'Đã dời';
    case 'scheduled':
    default:
      return 'Đã xếp';
  }
}
