import type { TimetableHoliday, TimetableSession, TimetableView } from '../types/timetable';

interface YmdParts {
  year: number;
  month: number; // 1-12
  day: number; // 1-31
}

function pad2(value: number): string {
  return String(value).padStart(2, '0');
}

function parseYmd(dateStr: string): YmdParts {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dateStr.trim());
  if (!match) {
    throw new Error(`Ngày không hợp lệ (cần YYYY-MM-DD): ${dateStr}`);
  }
  return {
    year: Number(match[1]),
    month: Number(match[2]),
    day: Number(match[3]),
  };
}

function formatYmd(year: number, month: number, day: number): string {
  return `${year}-${pad2(month)}-${pad2(day)}`;
}

function daysInMonth(year: number, month: number): number {
  return new Date(Date.UTC(year, month, 0)).getUTCDate();
}

function addDaysUtc(dateStr: string, deltaDays: number): string {
  const { year, month, day } = parseYmd(dateStr);
  const dt = new Date(Date.UTC(year, month - 1, day + deltaDays));
  return formatYmd(dt.getUTCFullYear(), dt.getUTCMonth() + 1, dt.getUTCDate());
}

function addMonthsClamped(dateStr: string, deltaMonths: number): string {
  const { year, month, day } = parseYmd(dateStr);
  const totalMonths = year * 12 + (month - 1) + deltaMonths;
  const targetYear = Math.floor(totalMonths / 12);
  const targetMonth = (totalMonths % 12) + 1;
  const maxDay = daysInMonth(targetYear, targetMonth);
  const targetDay = Math.min(day, maxDay);
  return formatYmd(targetYear, targetMonth, targetDay);
}

export function shiftAnchorDate(dateStr: string, view: TimetableView, delta: number): string {
  if (delta === 0) return dateStr;
  switch (view) {
    case 'day':
      return addDaysUtc(dateStr, delta);
    case 'week':
      return addDaysUtc(dateStr, delta * 7);
    case 'month':
      return addMonthsClamped(dateStr, delta);
    case 'term':
      return addMonthsClamped(dateStr, delta * 3);
  }
}

export function buildWeekDays(fromDate: string): string[] {
  return Array.from({ length: 7 }, (_, index) => addDaysUtc(fromDate, index));
}

export interface MonthGridCell {
  date: string;
  inMonth: boolean;
}

export function buildMonthGrid(anchorDate: string): MonthGridCell[] {
  const { year, month } = parseYmd(anchorDate);
  const firstDay = new Date(Date.UTC(year, month - 1, 1));
  const startOffset = (firstDay.getUTCDay() + 6) % 7; // Monday = 0, Sunday = 6
  const totalInMonth = daysInMonth(year, month);
  const cellCount = Math.max(35, Math.ceil((startOffset + totalInMonth) / 7) * 7);
  const firstDateStr = formatYmd(year, month, 1);
  const gridStart = addDaysUtc(firstDateStr, -startOffset);
  const monthPrefix = `${year}-${pad2(month)}-`;

  return Array.from({ length: cellCount }, (_, index) => {
    const date = addDaysUtc(gridStart, index);
    return {
      date,
      inMonth: date.startsWith(monthPrefix),
    };
  });
}

export interface TermMonthItem {
  year: number;
  month: number;
  label: string;
  key: string; // YYYY-MM
}

export function buildTermMonths(fromDate: string): TermMonthItem[] {
  const { year, month } = parseYmd(fromDate);
  return Array.from({ length: 3 }, (_, index) => {
    const totalMonths = year * 12 + (month - 1) + index;
    const itemYear = Math.floor(totalMonths / 12);
    const itemMonth = (totalMonths % 12) + 1;
    const mm = pad2(itemMonth);
    return {
      year: itemYear,
      month: itemMonth,
      label: `Tháng ${mm}/${itemYear}`,
      key: `${itemYear}-${mm}`,
    };
  });
}

export function groupSessionsByDate(
  sessions: TimetableSession[],
): Record<string, TimetableSession[]> {
  const grouped: Record<string, TimetableSession[]> = {};
  for (const session of sessions) {
    const list = grouped[session.eventDate] ?? [];
    list.push(session);
    grouped[session.eventDate] = list;
  }
  for (const key of Object.keys(grouped)) {
    grouped[key].sort((a, b) => {
      const slotCmp = a.timeSlot.localeCompare(b.timeSlot);
      if (slotCmp !== 0) return slotCmp;
      return a.id - b.id;
    });
  }
  return grouped;
}

export function groupHolidaysByDate(
  holidays: TimetableHoliday[],
): Record<string, TimetableHoliday[]> {
  const grouped: Record<string, TimetableHoliday[]> = {};
  for (const holiday of holidays) {
    const list = grouped[holiday.holidayDate] ?? [];
    list.push(holiday);
    grouped[holiday.holidayDate] = list;
  }
  return grouped;
}

export function formatShortDateVi(dateStr: string): string {
  const { month, day } = parseYmd(dateStr);
  return `${pad2(day)}/${pad2(month)}`;
}

const WEEKDAY_SHORT_VI = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'] as const;
const WEEKDAY_LONG_VI = ['Chủ nhật', 'Thứ 2', 'Thứ 3', 'Thứ 4', 'Thứ 5', 'Thứ 6', 'Thứ 7'] as const;

export function weekdayShortVi(dateStr: string): string {
  const { year, month, day } = parseYmd(dateStr);
  const dow = new Date(Date.UTC(year, month - 1, day)).getUTCDay();
  return WEEKDAY_SHORT_VI[dow];
}

export function formatFullDateVi(dateStr: string): string {
  const { year, month, day } = parseYmd(dateStr);
  const dow = new Date(Date.UTC(year, month - 1, day)).getUTCDay();
  return `${WEEKDAY_LONG_VI[dow]}, ${pad2(day)}/${pad2(month)}/${year}`;
}

export function todayYmdLocal(): string {
  try {
    const formatted = new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Ho_Chi_Minh',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).format(new Date());
    if (/^\d{4}-\d{2}-\d{2}$/.test(formatted)) {
      return formatted;
    }
  } catch {
    // Fallback to local clock if Intl timeZone is unavailable
  }
  const now = new Date();
  return formatYmd(now.getFullYear(), now.getMonth() + 1, now.getDate());
}

export function formatAttendanceStatusVi(status: string): string {
  switch (status) {
    case 'present':
      return 'Có mặt';
    case 'late':
      return 'Đi trễ';
    case 'absent_excused':
      return 'Vắng có phép';
    case 'absent_unexcused':
      return 'Vắng không phép';
    default:
      return status;
  }
}
