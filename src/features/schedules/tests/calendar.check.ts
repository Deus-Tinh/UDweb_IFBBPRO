import type { AcademicCalendar } from '../types/calendar';
import { campusCalendar, dayWarning, formatSlot } from '../utils/calendar';

export function verifyCalendar() {
  const data: AcademicCalendar = {
    campuses: [{ id: 1, campusCode: 'CS1', name: 'Cơ sở 1', active: true, studyDays: [1, 7] }],
    timeSlots: [
      { id: 1, campusId: 1, slotCode: 'S1', active: true, startTime: '08:00', endTime: '10:00' },
    ],
    holidays: [
      { id: 1, campusId: 1, holidayDate: '2027-01-04', title: 'Nghỉ nội bộ', affectedSessions: [] },
      {
        id: 2,
        campusId: null,
        holidayDate: '2027-01-10',
        title: 'Nghỉ chung',
        affectedSessions: [],
      },
    ],
  };
  const linked = campusCalendar(data, 1);
  const legacy = campusCalendar(data, null);
  if (legacy.timeSlots.length || formatSlot(linked.timeSlots[0]) !== '08:00 - 10:00')
    throw new Error('Sai ca theo cơ sở.');
  if (dayWarning(legacy, '2027-01-04') || !dayWarning(legacy, '2027-01-10'))
    throw new Error('Lớp cũ chỉ áp dụng ngày nghỉ chung.');
  if (
    !dayWarning(linked, '2027-01-04').includes('Nghỉ nội bộ') ||
    !dayWarning(linked, '2027-01-05') ||
    dayWarning(linked, '2027-01-03')
  )
    throw new Error('Sai ngày nghỉ hoặc thứ trong tuần.');
}
