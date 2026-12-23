import type { ClassOverviewRow, ScheduleOverviewRow } from '@/features/auth';
import { describeDay, generationOptions, slotMinutes } from '../utils/generation';

export function verifyGeneration() {
  const cls: ClassOverviewRow = {
    id: 1,
    classCode: 'EN01',
    status: 'open',
    courseTitle: 'Tiếng Anh',
    teacherName: 'An',
    roomId: 1,
    campusId: 1,
    teacherId: 1,
    room: 'A01',
    campus: 'A',
    startDate: '2027-01-04',
    studentCount: 0,
  };
  const session: ScheduleOverviewRow = {
    id: 1,
    classId: 1,
    scheduleCode: 'SCH-01',
    eventDate: cls.startDate,
    timeSlot: '18:30 - 20:00',
    title: 'Buổi 1',
    location: 'A01',
    checkinOpen: false,
    sessionStatus: 'cancelled',
  };
  if (
    generationOptions([cls], [session])[0].reason ||
    !generationOptions([cls], [{ ...session, isLocked: true }])[0].reason ||
    !generationOptions([cls], [{ ...session, sessionStatus: 'completed' }])[0].reason ||
    !generationOptions([{ ...cls, roomId: null }], [])[0].reason
  ) {
    throw new Error('Sai điều kiện xếp lịch cho lớp có buổi cũ hoặc thiếu phòng.');
  }
  if (
    describeDay('2027-01-03') !== 'Chủ nhật, 03/01/2027' ||
    slotMinutes({
      id: 1,
      campusId: 1,
      slotCode: 'T1',
      startTime: '18:30',
      endTime: '20:00',
      active: true,
    }) !== 90
  ) {
    throw new Error('Sai thứ hoặc thời lượng ca học.');
  }
}
