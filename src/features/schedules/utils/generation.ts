import type { ClassOverviewRow, ScheduleOverviewRow } from '@/features/auth';
import type { TimeSlot } from '../types/calendar';
import { weekdays } from './calendar';

export function slotMinutes(slot: TimeSlot) {
  const minutes = (time: string) => {
    const [hour, minute] = time.split(':').map(Number);
    return hour * 60 + minute;
  };
  return minutes(slot.endTime) - minutes(slot.startTime);
}

export function describeDay(date: string) {
  const index = (new Date(date + 'T00:00:00Z').getUTCDay() + 6) % 7;
  return `${weekdays[index]}, ${date.split('-').reverse().join('/')}`;
}

export function generationOptions(classes: ClassOverviewRow[], schedules: ScheduleOverviewRow[]) {
  const occupied = new Set(
    schedules
      .filter((s) => s.isLocked || !['rescheduled', 'cancelled'].includes(s.sessionStatus ?? ''))
      .map((s) => s.classId),
  );
  return classes.map((cls) => {
    let reason = '';
    if (!['open', 'ongoing'].includes(cls.status)) reason = 'Lớp đã kết thúc hoặc bị hủy.';
    else if (occupied.has(cls.id))
      reason = 'Lớp đã có lịch. Dùng chức năng xếp từng buổi nếu cần bổ sung.';
    else if (!cls.roomId || !cls.campusId)
      reason = 'Lớp cần được gắn phòng từ danh mục khi mở lớp.';
    else if (!cls.teacherId) reason = 'Lớp chưa phân công giáo viên.';
    return { cls, reason };
  });
}
