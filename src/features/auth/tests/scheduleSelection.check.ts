import type { ScheduleOverviewRow } from '@/features/auth/types/auth.types';
import { pickDefaultAttendanceSchedule } from '@/features/auth/utils/scheduleSelection';

function makeSchedule(overrides: Partial<ScheduleOverviewRow>): ScheduleOverviewRow {
  return {
    id: 1,
    scheduleCode: 'SCH-001',
    classId: 1,
    title: 'Buổi học mẫu',
    eventDate: '2026-12-18',
    timeSlot: '18:30 - 20:30',
    startAt: '2026-12-18 18:30:00',
    endAt: '2026-12-18 20:30:00',
    location: 'P.204 - Cơ sở 1',
    sessionStatus: 'scheduled',
    checkinOpen: 0,
    isLocked: 0,
    effectiveCheckinOpen: false,
    canTeacherMarkAttendance: false,
    canTeacherOpenCheckin: false,
    checkinClosedReason: 'CHECKIN_TOO_EARLY',
    ...overrides,
  };
}

export function verifyScheduleSelection(): void {
  const assert = (cond: boolean, message: string) => {
    if (!cond) {
      throw new Error(`ScheduleSelection assertion failed: ${message}`);
    }
  };

  const now = new Date('2026-12-18T14:30:00+07:00');

  // 1. Never auto-selects future sessions when only future sessions exist (BUG-02)
  const futureOnly = [
    makeSchedule({
      id: 10,
      eventDate: '2026-12-20',
      startAt: '2026-12-20 18:30:00',
      endAt: '2026-12-20 20:30:00',
    }),
    makeSchedule({
      id: 11,
      eventDate: '2026-12-25',
      startAt: '2026-12-25 18:30:00',
      endAt: '2026-12-25 20:30:00',
    }),
  ];
  assert(
    pickDefaultAttendanceSchedule(futureOnly, now) === null,
    'Must return null when only future sessions exist',
  );

  // 2. Picks ongoing session over past and future sessions
  const pastOngoingFuture = [
    makeSchedule({
      id: 1,
      eventDate: '2026-12-17',
      startAt: '2026-12-17 08:30:00',
      endAt: '2026-12-17 10:30:00',
      canTeacherMarkAttendance: true,
    }),
    makeSchedule({
      id: 2,
      eventDate: '2026-12-18',
      timeSlot: '13:30 - 15:30',
      startAt: '2026-12-18 13:30:00',
      endAt: '2026-12-18 15:30:00',
      canTeacherMarkAttendance: true,
    }),
    makeSchedule({
      id: 3,
      eventDate: '2026-12-22',
      startAt: '2026-12-22 18:30:00',
      endAt: '2026-12-22 20:30:00',
    }),
  ];
  const pickedOngoing = pickDefaultAttendanceSchedule(pastOngoingFuture, now);
  assert(
    pickedOngoing?.id === 2,
    'Must pick currently ongoing session #2 instead of last future session #3',
  );

  // 3. Distinguishes two sessions on the same day (morning vs afternoon)
  const twoSameDay = [
    makeSchedule({
      id: 21,
      title: 'Ca sáng',
      timeSlot: '08:30 - 10:30',
      startAt: '2026-12-18 08:30:00',
      endAt: '2026-12-18 10:30:00',
      canTeacherMarkAttendance: true,
    }),
    makeSchedule({
      id: 22,
      title: 'Ca chiều',
      timeSlot: '13:30 - 15:30',
      startAt: '2026-12-18 13:30:00',
      endAt: '2026-12-18 15:30:00',
      canTeacherMarkAttendance: true,
    }),
  ];
  const pickedAfternoon = pickDefaultAttendanceSchedule(twoSameDay, now);
  assert(pickedAfternoon?.id === 22, 'Must pick afternoon session #22 when current time is 14:30');

  // 4. Ignores cancelled sessions even if timestamps overlap now
  const cancelledAndPast = [
    makeSchedule({
      id: 31,
      eventDate: '2026-12-17',
      startAt: '2026-12-17 08:30:00',
      endAt: '2026-12-17 10:30:00',
      canTeacherMarkAttendance: true,
    }),
    makeSchedule({
      id: 32,
      eventDate: '2026-12-18',
      timeSlot: '13:30 - 15:30',
      startAt: '2026-12-18 13:30:00',
      endAt: '2026-12-18 15:30:00',
      sessionStatus: 'cancelled',
      canTeacherMarkAttendance: false,
    }),
  ];
  const pickedNonCancelled = pickDefaultAttendanceSchedule(cancelledAndPast, now);
  assert(
    pickedNonCancelled?.id === 31,
    'Must ignore cancelled session #32 and select eligible #31',
  );
}
