import { useState } from 'react';
import type { ScheduleOverviewRow } from '@/features/auth';
import { setSessionLock } from '../services/approval';
import { CatalogDialog } from './CatalogDialog';

interface Props {
  schedule: ScheduleOverviewRow;
  canUnlock?: boolean;
  onUpdated: () => Promise<void> | void;
}

export function SessionLockButton({ schedule, canUnlock, onUpdated }: Props) {
  const [open, setOpen] = useState(false);
  const locked = Boolean(schedule.isLocked);
  if (locked && !canUnlock) return null;
  if (
    !locked &&
    (schedule.sessionStatus === 'cancelled' || schedule.sessionStatus === 'rescheduled')
  )
    return null;
  const label = locked ? 'Mở khóa' : 'Khóa buổi';

  return (
    <>
      <button
        type="button"
        className={canUnlock ? 'rbac-btn rbac-btn--outline' : 'rp-btn rp-btn--outline rp-btn--sm'}
        onClick={() => setOpen(true)}
      >
        {label}
      </button>
      {open && (
        <CatalogDialog
          title={locked ? 'Mở khóa buổi học' : 'Khóa buổi học'}
          submitLabel={label}
          onCancel={() => setOpen(false)}
          onSave={async (form) => {
            await setSessionLock(schedule.id, !locked, String(form.get('reason')).trim());
            setOpen(false);
            await onUpdated();
          }}
        >
          <p>
            <strong>
              {schedule.classCode} · {schedule.title}
            </strong>
            <br />
            {schedule.eventDate} · {schedule.timeSlot}
          </p>
          <p>
            {locked
              ? 'Có thể điều chỉnh buổi học sau khi mở khóa. Cổng check-in vẫn đóng.'
              : 'Hệ thống sẽ đóng check-in, ngừng cho phép giáo viên điểm danh và chặn điều chỉnh buổi này. Chỉ Admin có thể mở khóa.'}
          </p>
          <div className="rbac-field">
            <label htmlFor="lock-reason">Lý do {locked ? 'mở khóa' : 'khóa buổi'}</label>
            <textarea id="lock-reason" name="reason" required maxLength={220} rows={3} />
          </div>
        </CatalogDialog>
      )}
    </>
  );
}
