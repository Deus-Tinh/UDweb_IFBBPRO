import type { AcademicCalendar, TimeSlot } from '../types/calendar';

export const weekdays = ['Thứ 2', 'Thứ 3', 'Thứ 4', 'Thứ 5', 'Thứ 6', 'Thứ 7', 'Chủ nhật'];

export function formatSlot(slot: TimeSlot) {
  return `${slot.startTime} - ${slot.endTime}`;
}

export function campusCalendar(data: AcademicCalendar, campusId?: number | null) {
  const campus = data.campuses.find((c) => c.id === campusId);
  const timeSlots = data.timeSlots.filter((s) => s.campusId === campus?.id);
  const holidays = data.holidays.filter((h) => h.campusId === null || h.campusId === campus?.id);
  return { campus, timeSlots, holidays };
}

export function dayWarning(calendar: ReturnType<typeof campusCalendar>, date: string) {
  if (!date) return '';
  const holiday = calendar.holidays.find((h) => h.holidayDate === date);
  if (holiday) return `Ngày nghỉ: ${holiday.title}. Vui lòng chọn ngày khác.`;
  const weekday = new Date(date + 'T00:00:00Z').getUTCDay() || 7;
  if (calendar.campus && !calendar.campus.studyDays.includes(weekday)) {
    return `${weekdays[weekday - 1]} không phải ngày học tại cơ sở này.`;
  }
  return '';
}
