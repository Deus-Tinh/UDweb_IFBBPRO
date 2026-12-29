import type {
  StudentProfile360Data,
  StudentProfile360TimelineItem,
} from '../types/studentProfile360.types';
import {
  filterTimelineByGroup,
  formatPercentLabel,
  formatSignedVnd,
  formatStudentVnd,
  getAttendanceStatusMeta,
  getEnrollmentStatusMeta,
  getTimelineCategoryMeta,
  summarizeProfile360TabCounts,
} from '../utils/studentProfile360';

export function verifyStudentProfile360Utils(): void {
  const assert = (cond: boolean, message: string) => {
    if (!cond) {
      throw new Error(`studentProfile360 assertion failed: ${message}`);
    }
  };

  assert(formatStudentVnd(4060000) === '4.060.000 đ', 'Should format positive VND cleanly');
  assert(formatStudentVnd(0) === '0 đ', 'Should format zero VND');
  assert(formatSignedVnd(925000) === '+925.000 đ', 'Should format positive signed VND');
  assert(formatSignedVnd(-500000) === '-500.000 đ', 'Should format negative signed VND');
  assert(formatSignedVnd(0) === '0 đ', 'Should format zero signed VND without sign');

  assert(formatPercentLabel(91.67) === '91.7%', 'Should format percentage with 1 decimal');
  assert(formatPercentLabel(100) === '100.0%', 'Should format 100.0%');
  assert(
    formatPercentLabel(null) === 'Chưa có buổi chấm',
    'Should handle null attendance rate gracefully',
  );

  const confirmedMeta = getEnrollmentStatusMeta('confirmed');
  assert(confirmedMeta.label === 'Đang học', 'Expected confirmed label');
  assert(confirmedMeta.tone === 'success', 'Expected confirmed success tone');

  const transferredMeta = getEnrollmentStatusMeta('transferred');
  assert(transferredMeta.label === 'Đã chuyển lớp', 'Expected transferred label');

  const absentUnexcusedMeta = getAttendanceStatusMeta('absent_unexcused');
  assert(absentUnexcusedMeta.tone === 'danger', 'Expected danger tone for unexcused absence');

  const transferCat = getTimelineCategoryMeta('transfer');
  assert(transferCat.group === 'academic', 'Transfer belongs to academic timeline group');
  const paymentCat = getTimelineCategoryMeta('payment');
  assert(paymentCat.group === 'finance', 'Payment belongs to finance timeline group');
  const attCat = getTimelineCategoryMeta('attendance');
  assert(attCat.group === 'attendance', 'Attendance belongs to attendance timeline group');

  const sampleTimeline: StudentProfile360TimelineItem[] = [
    {
      id: 'ev-1',
      category: 'transfer',
      occurredAt: '2026-12-20 10:00:00',
      title: 'Chuyển lớp',
      detail: 'IEL65-26T -> IEL65-26A',
      badgeLabel: 'TS05',
      tone: 'info',
    },
    {
      id: 'ev-2',
      category: 'payment',
      occurredAt: '2026-12-18 09:00:00',
      title: 'Thu học phí',
      detail: '+4.060.000 đ',
      badgeLabel: 'Thu phí',
      tone: 'success',
    },
    {
      id: 'ev-3',
      category: 'attendance',
      occurredAt: '2026-12-17 18:30:00',
      title: 'Điểm danh',
      detail: 'Có mặt',
      badgeLabel: 'Có mặt',
      tone: 'success',
    },
  ];

  assert(
    filterTimelineByGroup(sampleTimeline, 'all').length === 3,
    'Filter all returns every item',
  );
  assert(
    filterTimelineByGroup(sampleTimeline, 'academic').length === 1,
    'Filter academic returns 1',
  );
  assert(filterTimelineByGroup(sampleTimeline, 'finance').length === 1, 'Filter finance returns 1');
  assert(
    filterTimelineByGroup(sampleTimeline, 'attendance').length === 1,
    'Filter attendance returns 1',
  );

  const mockProfile = {
    enrollments: [{}, {}],
    academicChanges: {
      classTransfers: [{}],
      enrollmentReserves: [{}],
      placementTests: [{}],
      waitlistEntries: [],
    },
    tuition: {
      invoices: [{}],
      payments: [{}, {}],
      refundRequests: [{}],
    },
    recentAttendance: [{}, {}, {}],
    timeline: sampleTimeline,
  } as unknown as StudentProfile360Data;

  const counts = summarizeProfile360TabCounts(mockProfile);
  assert(counts.classes === 2, 'Expected 2 classes');
  assert(counts.changes === 3, 'Expected 3 academic change items');
  assert(counts.tuition === 4, 'Expected 4 tuition records (1 inv + 2 pay + 1 refund)');
  assert(counts.attendance === 3, 'Expected 3 attendance items');
  assert(counts.timeline === 3, 'Expected 3 timeline items');
}
