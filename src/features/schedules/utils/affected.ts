import type { ScheduleOverviewRow } from '@/features/auth';
import type { ChangePreview } from '../types/affected';

export function filterPublished(schedules: ScheduleOverviewRow[], query: string) {
  const text = query.trim().toLocaleLowerCase('vi');
  return schedules.filter((s) => {
    if (s.sessionStatus !== 'scheduled' && s.sessionStatus !== 'ongoing') return false;
    return [
      s.classCode,
      s.title,
      s.location,
      s.teacherName,
      s.eventDate,
      s.eventDate.split('-').reverse().join('/'),
    ].some((value) => value?.toLocaleLowerCase('vi').includes(text));
  });
}

export function changeSummary(plan: ChangePreview) {
  const moved = plan.changes.filter((item) => item.proposed).length;
  return { moved, kept: plan.changes.length - moved };
}
