import type { ScheduleOverviewRow } from '@/features/auth';
import type { ChangePreview } from '../types/affected';
import { changeSummary, filterPublished } from '../utils/affected';

export function verifyAffected() {
  const original = { eventDate: '2027-01-06', timeSlot: '08:00 - 09:30', location: 'Phòng 302' };
  const session: ScheduleOverviewRow = {
    id: 1,
    classId: 2,
    scheduleCode: 'SCH-A',
    classCode: 'EN-1',
    teacherName: 'Đào Anh',
    title: 'Buổi 02',
    sessionStatus: 'scheduled',
    checkinOpen: false,
    ...original,
  };
  const schedules: ScheduleOverviewRow[] = [
    session,
    { ...session, id: 2, isLocked: true },
    { ...session, id: 3, sessionStatus: 'ongoing' },
    { ...session, id: 4, sessionStatus: 'rescheduled' },
    { ...session, id: 5, sessionStatus: 'cancelled' },
    { ...session, id: 6, sessionStatus: 'completed' },
  ];
  for (const value of ['', '  en-1 ', 'đào', '06/01/2027', '2027-01', '302']) {
    const ids = filterPublished(schedules, value)
      .map((row) => row.id)
      .join(',');
    if (ids !== '1,2,3')
      throw new Error('Phải giữ buổi khóa trong danh sách và loại buổi không còn hiệu lực.');
  }
  if (filterPublished(schedules, 'không khớp').length) throw new Error('Tìm kiếm trả thừa buổi.');
  const ready = {
    id: 1,
    classId: 2,
    classCode: 'EN-1',
    teacherId: 1,
    teacherName: 'Đào Anh',
    title: 'Buổi 02',
    roomId: 3,
    original,
    proposed: { ...original, eventDate: '2027-01-13' },
    code: null,
    message: null,
  };
  const plan: ChangePreview = {
    holiday: null,
    changes: [
      ready,
      { ...ready, id: 2, proposed: null, code: 'SESSION_LOCKED' },
      { ...ready, id: 3, proposed: null, code: 'NO_SLOT' },
    ],
  };
  const result = changeSummary(plan);
  if (result.moved !== 1 || result.kept !== 2)
    throw new Error('Không duyệt buổi đã khóa hoặc thiếu ca.');
  if (changeSummary({ holiday: null, changes: [] }).moved !== 0)
    throw new Error('Danh sách trống vẫn cho duyệt.');
}

verifyAffected();
