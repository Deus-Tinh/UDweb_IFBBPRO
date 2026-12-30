import { useEffect, useState } from 'react';
import { HttpClientError } from '@/shared/services';
import { fetchNotices, markNoticeRead } from '../services/affected';
import type { ScheduleNotice } from '../types/affected';
import { formatFullDateVi } from '../utils/timetable';
import './affected.css';

export function ScheduleNotices() {
  const [items, setItems] = useState<ScheduleNotice[]>([]);
  const [busy, setBusy] = useState<number>();
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let latest = 0;
    async function refresh() {
      const request = ++latest;
      try {
        const data = await fetchNotices();
        if (latest === request) {
          setItems(data);
          setError('');
        }
      } catch (err) {
        if (latest === request)
          setError(err instanceof Error ? err.message : 'Không tải được thay đổi lịch học.');
      }
    }
    void refresh();
    window.addEventListener('focus', refresh);
    return () => {
      latest++;
      window.removeEventListener('focus', refresh);
    };
  }, [revision]);

  async function dismiss(id: number) {
    setBusy(id);
    try {
      await markNoticeRead(id);
    } catch (err) {
      if (!(err instanceof HttpClientError && err.status === 404)) {
        setError('Chưa thể đánh dấu đã đọc. Vui lòng thử lại.');
        return;
      }
    } finally {
      setBusy(undefined);
    }
    setItems((prev) => prev.filter((item) => item.id !== id));
    setRevision((value) => value + 1);
  }

  if (!items.length && !error) return null;
  return (
    <section className="rp-card sa-notices" aria-label="Thông báo thay đổi lịch">
      <h2>Thay đổi lịch học {items.length > 0 && `(${items.length})`}</h2>
      {error && (
        <div className="rp-alert rp-alert--error" role="alert">
          {error}{' '}
          <button className="rp-btn rp-btn--outline" onClick={() => setRevision((v) => v + 1)}>
            Tải lại
          </button>
        </div>
      )}
      <div className="sa-scroll">
        {items.map((item) => (
          <div className="sa-notice" key={item.id}>
            <div>
              <strong>
                {item.classCode} · {item.title}
              </strong>
              <div className="sa-new">
                {formatFullDateVi(item.eventDate)} · {item.timeSlot} · {item.location}
              </div>
              <span className="sa-muted">
                Lịch cũ · {formatFullDateVi(item.oldDate)} · {item.oldTimeSlot}
              </span>
            </div>
            <button
              type="button"
              disabled={busy !== undefined}
              className="rp-btn rp-btn--outline"
              aria-label={`Đánh dấu đã đọc ${item.classCode} ${item.title}`}
              onClick={() => void dismiss(item.id)}
            >
              {busy === item.id ? 'Đang lưu…' : 'Đã đọc'}
            </button>
          </div>
        ))}
      </div>
    </section>
  );
}
