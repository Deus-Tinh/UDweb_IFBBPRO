import { useState } from 'react';
import type { ScheduleOverviewRow } from '@/features/auth';
import { HttpClientError } from '@/shared/services';
import { useCatalog } from '../hooks/useCatalog';
import { approveChanges, previewChanges } from '../services/affected';
import { fetchCalendar } from '../services/calendar';
import type { AffectedScope, ChangePreview } from '../types/affected';
import { changeSummary, filterPublished } from '../utils/affected';
import { formatFullDateVi } from '../utils/timetable';
import { CatalogDialog } from './CatalogDialog';
import './affected.css';

function Comparison({ plan }: { plan: ChangePreview }) {
  const { moved, kept } = changeSummary(plan);
  return (
    <div className="rp-stack">
      <div className="sg-summary" role="status">
        <strong>
          {moved} buổi đề xuất dời · {kept} buổi giữ nguyên
        </strong>
        {moved > 0
          ? 'Xếp tiếp sau buổi cuối của lớp, giữ khung giờ, phòng và giáo viên thực dạy.'
          : 'Chưa có buổi phù hợp để dời.'}
      </div>
      <div className="sa-scroll">
        {plan.changes.map(({ id, title, classCode, original, teacherName, proposed, message }) => (
          <article key={id} className="sa-change">
            <div>
              <strong>
                {classCode} · {title}
              </strong>
              <div className="sa-muted">{teacherName ?? 'Chưa phân công'}</div>
            </div>
            <div>
              <span className="sa-label">Lịch cũ</span>
              {formatFullDateVi(original.eventDate)}
              <div className="sa-muted">
                {original.timeSlot} · {original.location}
              </div>
            </div>
            {proposed ? (
              <div className="sa-new">
                <span className="sa-label">Đề xuất</span>
                <strong>{formatFullDateVi(proposed.eventDate)}</strong>
                <div>
                  {proposed.timeSlot} · {proposed.location}
                </div>
              </div>
            ) : (
              <div className="sa-keep">
                <span className="sa-label">Giữ nguyên</span>
                {message}
              </div>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}

interface Props {
  schedules: ScheduleOverviewRow[];
  initialHoliday?: number;
  onUpdated: () => Promise<void>;
}

export function AffectedSessionsPanel({ schedules, initialHoliday, onUpdated }: Props) {
  const { data, error: calendarError, reload } = useCatalog(fetchCalendar);
  const [source, setSource] = useState(initialHoliday ? String(initialHoliday) : '');
  const [query, setQuery] = useState('');
  const [ids, setIds] = useState<number[]>([]);
  const [preview, setPreview] = useState<{ scope: AffectedScope; plan: ChangePreview }>();
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const holidays = data?.holidays.filter((h) => h.affectedSessions.length) ?? [];
  const manual = source === 'manual';
  const holiday = source
    ? holidays.find((h) => String(h.id) === source)
    : (holidays.find((h) => h.affectedSessions.some((s) => !s.isLocked)) ?? holidays[0]);
  const rows = manual ? filterPublished(schedules, query) : [];
  const moved = preview ? changeSummary(preview.plan).moved : 0;

  function reset() {
    setPreview(undefined);
    setNotice('');
    setError('');
  }

  async function compare() {
    if (busy) return;
    let scope: AffectedScope;
    if (manual) scope = { scheduleIds: ids };
    else if (holiday) scope = { holidayId: holiday.id };
    else return;
    reset();
    setBusy(true);
    try {
      setPreview({ scope, plan: await previewChanges(scope) });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được lịch đề xuất.');
      if (err instanceof HttpClientError && [404, 409].includes(err.status)) {
        setIds([]);
        reload();
        await onUpdated();
      }
    } finally {
      setBusy(false);
    }
  }

  async function approve(form: FormData) {
    if (!preview) return;
    setBusy(true);
    try {
      const result = await approveChanges(
        preview.scope,
        preview.plan,
        String(form.get('reason') ?? '').trim(),
      );
      setConfirming(false);
      setNotice(
        `Đã dời ${result.scheduleIds.length} buổi và tạo ${result.notificationCount} thông báo trong cổng cá nhân.`,
      );
      setPreview(undefined);
      setIds([]);
      setQuery('');
      setSource(manual ? 'manual' : '');
      reload();
      await onUpdated();
    } catch (err) {
      if (!(err instanceof HttpClientError) || ![404, 409].includes(err.status)) throw err;
      setConfirming(false);
      setPreview(undefined);
      setError(err.message);
      setIds([]);
      reload();
      await onUpdated();
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rp-card rp-stack sa-panel" aria-label="Xếp lại lịch bị ảnh hưởng">
      <h2>Xếp lại lịch bị ảnh hưởng</h2>
      <p className="sa-muted">
        Chọn ngày nghỉ hoặc các buổi cần dời. Lịch đang áp dụng chỉ thay đổi sau khi bạn duyệt.
      </p>
      {notice && (
        <div role="status" className="rp-alert rp-alert--success">
          {notice}
        </div>
      )}
      {calendarError && (
        <div className="rp-alert rp-alert--error" role="alert">
          {calendarError}{' '}
          <button className="rp-btn rp-btn--outline" onClick={reload}>
            Tải lại
          </button>
        </div>
      )}
      <fieldset className="sg-fields rp-stack" disabled={busy}>
        <div className="rp-field">
          <label htmlFor="sa-source">Phạm vi ảnh hưởng</label>
          <select
            id="sa-source"
            value={manual ? 'manual' : (holiday?.id ?? '')}
            onChange={(e) => {
              reset();
              setSource(e.target.value);
              setIds([]);
              setQuery('');
            }}
          >
            {!holiday && !manual && (
              <option value="" disabled>
                {!data
                  ? 'Đang tải ngày nghỉ…'
                  : holidays.length
                    ? 'Ngày nghỉ đã thay đổi, hãy chọn lại'
                    : 'Không có ngày nghỉ ảnh hưởng đến lịch'}
              </option>
            )}
            {holidays.map((h) => (
              <option key={h.id} value={h.id}>
                {formatFullDateVi(h.holidayDate)} · {h.title} ·{' '}
                {data?.campuses.find((c) => c.id === h.campusId)?.campusCode ?? 'Toàn trung tâm'} ·{' '}
                {h.affectedSessions.length} buổi
              </option>
            ))}
            <option value="manual">Chọn từng buổi đã công bố</option>
          </select>
        </div>
        {manual && !preview && (
          <>
            <div className="rp-field">
              <label htmlFor="sa-search">Tìm lớp, giáo viên, phòng hoặc ngày</label>
              <input
                id="sa-search"
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>
            <div className="sa-scroll sa-picker">
              {!rows.length && <p className="sa-muted">Không có buổi phù hợp.</p>}
              {rows.map((s) => (
                <label key={s.id}>
                  <input
                    type="checkbox"
                    checked={ids.includes(s.id)}
                    disabled={ids.length >= 100 && !ids.includes(s.id)}
                    onChange={(e) => {
                      reset();
                      setIds(e.target.checked ? [...ids, s.id] : ids.filter((id) => id !== s.id));
                    }}
                  />
                  <span>
                    <strong>
                      {s.classCode} · {s.title}
                    </strong>{' '}
                    {s.isLocked ? ' · Đã khóa' : ''}
                    <span className="sa-muted">
                      {formatFullDateVi(s.eventDate)} · {s.timeSlot} · {s.location} ·{' '}
                      {s.teacherName ?? 'Chưa phân công'}
                    </span>
                  </span>
                </label>
              ))}
            </div>
            <span className="sa-muted">
              Đã chọn {ids.length}/100 buổi, kể cả buổi ngoài kết quả tìm kiếm.
            </span>
          </>
        )}
        {error && (
          <p className="rp-alert rp-alert--error" role="alert">
            {error}
          </p>
        )}
        {preview && <Comparison plan={preview.plan} />}
        <div className="sg-mode">
          {preview && manual && (
            <button className="rp-btn rp-btn--outline" onClick={reset}>
              Chọn lại buổi
            </button>
          )}
          <button
            type="button"
            className={`rp-btn rp-btn--${preview ? 'outline' : 'primary'}`}
            disabled={manual ? !ids.length : !holiday}
            onClick={() => void compare()}
          >
            {busy && !confirming ? 'Đang kiểm tra…' : preview ? 'Kiểm tra lại' : 'Xem đề xuất'}
          </button>
          {moved > 0 && (
            <button
              type="button"
              className="rp-btn rp-btn--primary"
              onClick={() => setConfirming(true)}
            >
              Duyệt và dời {moved} buổi
            </button>
          )}
        </div>
      </fieldset>
      {confirming && preview && (
        <CatalogDialog
          title="Xác nhận dời lịch"
          submitLabel="Duyệt và thông báo"
          onCancel={() => setConfirming(false)}
          onSave={approve}
        >
          <p>
            Hệ thống sẽ dời {moved} buổi theo đề xuất, cập nhật ngày kết thúc và thông báo cho giáo
            viên thực dạy cùng học viên đã xác nhận ghi danh.
          </p>
          <div className="rbac-field">
            <label htmlFor="sa-reason">Lý do nội bộ</label>
            <input
              id="sa-reason"
              name="reason"
              required
              maxLength={180}
              defaultValue={preview.plan.holiday?.title ?? ''}
            />
          </div>
        </CatalogDialog>
      )}
    </section>
  );
}
