import type { TimetableSession } from '../types/timetable';
import {
  buildMonthGrid,
  buildTermMonths,
  buildWeekDays,
  formatShortDateVi,
  groupSessionsByDate,
  shiftAnchorDate,
} from '../utils/timetable';

function assertEqual<T>(actual: T, expected: T, message: string): void {
  if (actual !== expected) {
    throw new Error(`${message} (nhận: ${String(actual)}, mong đợi: ${String(expected)})`);
  }
}

function makeSession(overrides: Partial<TimetableSession> & { id: number }): TimetableSession {
  return {
    scheduleCode: `SCH-${overrides.id}`,
    classId: 1,
    classCode: 'IEL-01',
    courseTitle: 'IELTS 6.5',
    title: `Buổi ${overrides.id}`,
    eventDate: '2027-01-10',
    timeSlot: '18:30 - 20:30',
    startAt: null,
    endAt: null,
    location: 'P.101',
    campusId: 1,
    campusName: 'Cơ sở 1',
    roomId: 1,
    roomCode: 'P.101',
    sessionStatus: 'scheduled',
    isLocked: false,
    primaryTeacherId: 1,
    primaryTeacherName: 'Nguyễn A',
    teacherId: 1,
    teacherName: 'Nguyễn A',
    assignmentRole: 'primary',
    isSubstitute: false,
    makeupForScheduleId: null,
    makeupForScheduleCode: null,
    replacedByScheduleId: null,
    replacedByScheduleCode: null,
    ...overrides,
  };
}

export function verifyTimetable(): void {
  // shiftAnchorDate: day & week
  assertEqual(shiftAnchorDate('2027-01-31', 'day', 1), '2027-02-01', 'Day +1 rollover failed');
  assertEqual(shiftAnchorDate('2027-02-01', 'day', -1), '2027-01-31', 'Day -1 rollover failed');
  assertEqual(shiftAnchorDate('2027-01-28', 'week', 1), '2027-02-04', 'Week +1 failed');
  assertEqual(shiftAnchorDate('2027-02-04', 'week', -1), '2027-01-28', 'Week -1 failed');

  // shiftAnchorDate: month clamping
  assertEqual(
    shiftAnchorDate('2027-01-31', 'month', 1),
    '2027-02-28',
    'Month +1 clamping (non-leap) failed',
  );
  assertEqual(
    shiftAnchorDate('2024-01-31', 'month', 1),
    '2024-02-29',
    'Month +1 clamping (leap year) failed',
  );
  assertEqual(shiftAnchorDate('2027-03-31', 'month', -1), '2027-02-28', 'Month -1 clamping failed');
  assertEqual(
    shiftAnchorDate('2026-12-15', 'month', 1),
    '2027-01-15',
    'Month year rollover failed',
  );

  // shiftAnchorDate: term (+3 months) clamping
  assertEqual(shiftAnchorDate('2027-01-15', 'term', 1), '2027-04-15', 'Term +1 failed');
  assertEqual(
    shiftAnchorDate('2026-11-30', 'term', 1),
    '2027-02-28',
    'Term +1 year rollover & clamping failed',
  );
  assertEqual(shiftAnchorDate('2027-05-31', 'term', -1), '2027-02-28', 'Term -1 clamping failed');

  // buildWeekDays
  const week = buildWeekDays('2027-01-28');
  assertEqual(week.length, 7, 'buildWeekDays must return 7 days');
  assertEqual(week[0], '2027-01-28', 'buildWeekDays start mismatch');
  assertEqual(week[6], '2027-02-03', 'buildWeekDays end mismatch');

  // buildMonthGrid
  const grid = buildMonthGrid('2027-01-15'); // Jan 2027 starts Fri (offset 4) -> 4+31=35
  assertEqual(grid.length, 35, 'Jan 2027 grid must have 35 cells');
  assertEqual(grid[0].date, '2026-12-28', 'Jan 2027 grid must start on Mon 2026-12-28');
  assertEqual(grid[0].inMonth, false, 'Leading cell must be outside month');
  assertEqual(grid[4].date, '2027-01-01', 'First day of Jan 2027 mismatch');
  assertEqual(grid[4].inMonth, true, 'First day of month must be inMonth');
  assertEqual(grid[34].date, '2027-01-31', 'Last cell of Jan 2027 grid mismatch');

  const grid42 = buildMonthGrid('2026-08-10'); // Aug 2026 starts Sat (offset 5) -> 5+31=36 -> 42
  assertEqual(grid42.length, 42, 'Aug 2026 grid must have 42 cells');
  assertEqual(grid42[0].date, '2026-07-27', 'Aug 2026 grid must start on Monday');
  assertEqual(grid42[41].date, '2026-09-06', 'Aug 2026 grid must end on Sunday');

  const febGrid = buildMonthGrid('2027-02-10'); // Feb 2027 starts Mon -> 28 -> padded to 35
  assertEqual(febGrid.length, 35, 'Feb 2027 grid must be 35 cells');

  // buildTermMonths
  const term = buildTermMonths('2026-11-10');
  assertEqual(term.length, 3, 'buildTermMonths must return 3 months');
  assertEqual(term[0].key, '2026-11', 'Term month 0 key mismatch');
  assertEqual(term[1].key, '2026-12', 'Term month 1 key mismatch');
  assertEqual(term[2].key, '2027-01', 'Term month 2 key mismatch');
  assertEqual(term[2].label, 'Tháng 01/2027', 'Term month 2 label mismatch');

  // groupSessionsByDate
  const grouped = groupSessionsByDate([
    makeSession({ id: 2, eventDate: '2027-01-10', timeSlot: '18:30 - 20:30' }),
    makeSession({ id: 1, eventDate: '2027-01-10', timeSlot: '08:00 - 09:30' }),
    makeSession({ id: 3, eventDate: '2027-01-11', timeSlot: '14:00 - 15:30' }),
  ]);
  assertEqual(grouped['2027-01-10'].length, 2, 'Grouped day count mismatch');
  assertEqual(grouped['2027-01-10'][0].id, 1, 'Grouped sessions must sort by timeSlot');
  assertEqual(grouped['2027-01-11'].length, 1, 'Second day count mismatch');

  // formatShortDateVi
  assertEqual(formatShortDateVi('2026-12-05'), '05/12', 'formatShortDateVi mismatch');
}
