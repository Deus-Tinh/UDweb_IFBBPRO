import type { ScheduleOverviewRow, SessionStatus } from '@/features/auth/types/auth.types';

function parseScheduleTimestamp(raw?: string | null): number | null {
  if (!raw) {
    return null;
  }
  const isoCandidate = raw.includes('T') ? raw : raw.replace(' ', 'T') + '+07:00';
  const ms = Date.parse(isoCandidate);
  return Number.isNaN(ms) ? null : ms;
}

function isInactiveSession(sch: ScheduleOverviewRow): boolean {
  return (
    sch.sessionStatus === 'cancelled' ||
    sch.sessionStatus === 'rescheduled' ||
    Boolean(sch.isLocked)
  );
}

/**
 * Chon mac dinh buoi hoc hop le de diem danh (BUG-02):
 * 1. Buoi dang dien ra (startAt <= now <= endAt), chua huy/khoa (uu tien buoi som nhat).
 * 2. Buoi dang mo check-in hop le (effectiveCheckinOpen === true).
 * 3. Buoi gan nhat co the diem danh (canTeacherMarkAttendance === true).
 * 4. Khong bao gio chon buoi o tuong lai khi chua co buoi hop le -> tra ve null.
 */
export function pickDefaultAttendanceSchedule(
  schedules: ScheduleOverviewRow[],
  now: Date = new Date(),
): ScheduleOverviewRow | null {
  if (schedules.length === 0) {
    return null;
  }

  const nowMs = now.getTime();
  const active = schedules.filter((sch) => !isInactiveSession(sch));

  const ongoing = active.filter((sch) => {
    const startMs = parseScheduleTimestamp(sch.startAt);
    const endMs = parseScheduleTimestamp(sch.endAt);
    if (startMs === null || endMs === null) {
      return false;
    }
    return nowMs >= startMs && nowMs <= endMs;
  });
  if (ongoing.length > 0) {
    return ongoing[0];
  }

  const openCheckin = active.filter((sch) => Boolean(sch.effectiveCheckinOpen));
  if (openCheckin.length > 0) {
    return openCheckin[0];
  }

  const eligible = active.filter((sch) => Boolean(sch.canTeacherMarkAttendance));
  if (eligible.length > 0) {
    return eligible[eligible.length - 1];
  }

  return null;
}

export function formatSessionStatusLabel(status?: SessionStatus): string {
  switch (status) {
    case 'ongoing':
      return 'Đang diễn ra';
    case 'completed':
      return 'Đã hoàn tất';
    case 'cancelled':
      return 'Đã hủy';
    case 'rescheduled':
      return 'Đã dời lịch';
    default:
      return 'Theo kế hoạch';
  }
}

export function formatCheckinClosedReason(reason?: string | null): string {
  switch (reason) {
    case 'SESSION_CANCELLED':
      return 'Buổi học đã hủy';
    case 'SESSION_RESCHEDULED':
      return 'Buổi học đã dời lịch';
    case 'SESSION_COMPLETED':
      return 'Buổi học đã hoàn tất';
    case 'SESSION_LOCKED':
      return 'Buổi học đã khóa';
    case 'SESSION_TIME_UNSET':
      return 'Chưa có khung giờ hợp lệ';
    case 'CHECKIN_TOO_EARLY':
      return 'Chưa tới giờ mở check-in';
    case 'CHECKIN_EXPIRED':
      return 'Đã hết thời hạn check-in';
    case 'CHECKIN_NOT_OPENED':
    default:
      return 'Chưa mở cổng điểm danh';
  }
}
