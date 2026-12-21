import { useState, type FormEvent } from 'react';
import type { StaffOverviewData } from '@/features/auth';
import { useCatalog } from '../hooks/useCatalog';
import { useGeneration } from '../hooks/useGeneration';
import { fetchCalendar } from '../services/calendar';
import { campusCalendar, formatSlot, weekdays } from '../utils/calendar';
import { describeDay, generationOptions, slotMinutes } from '../utils/generation';
import './generation.css';

interface Props {
  data: Pick<StaffOverviewData, 'classes' | 'schedules'>;
  onSaved: () => Promise<void>;
}

export function ScheduleGenerator({ data, onSaved }: Props) {
  const calendar = useCatalog(fetchCalendar);
  const generation = useGeneration(onSaved);
  const { busy, saved, plan, error, clearPreview } = generation;
  const options = generationOptions(data.classes, data.schedules);
  const [classId, setClassId] = useState(
    () => (options.find((option) => !option.reason) ?? options[0])?.cls.id,
  );
  const [slotId, setSlotId] = useState<number>();
  const current = options.find((option) => option.cls.id === classId);
  const cls = current?.cls;

  if (calendar.error)
    return (
      <div className="rp-alert rp-alert--error" role="alert">
        {calendar.error}{' '}
        <button className="rp-btn rp-btn--outline" onClick={calendar.reload}>
          Thử lại
        </button>
      </div>
    );
  if (!calendar.data)
    return (
      <p className="rp-card" role="status">
        Đang tải ca học…
      </p>
    );
  if (!cls) return <p className="rp-card">Hãy mở lớp và chọn phòng trước khi tạo lịch.</p>;

  const { campus, timeSlots } = campusCalendar(calendar.data, cls.campusId);
  const slots = timeSlots.filter((s) => s.active);
  const slot = slots.find((s) => s.id === slotId) ?? slots[0];
  const reason =
    current?.reason ||
    (!campus?.active
      ? 'Cơ sở không hoạt động.'
      : !slot
        ? 'Cơ sở chưa có ca học đang hoạt động.'
        : '');

  function preview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    void generation.preview({
      classId,
      startDate: String(fields.get('startDate')),
      sessionCount: Number(fields.get('count')),
      durationMinutes: Number(fields.get('duration')),
      weekdays: fields.getAll('weekday').map(Number),
      timeSlotId: slot.id,
    });
  }

  return (
    <section className="rp-two-col rp-two-col--weighted sg-layout">
      <div className="rp-card rp-stack">
        <h2>Tạo lịch cả khóa</h2>
        <div className="rp-field">
          <label htmlFor="sg-class">Lớp học</label>
          <select
            id="sg-class"
            value={classId}
            disabled={busy}
            onChange={(event) => {
              setClassId(Number(event.target.value));
              setSlotId(undefined);
              clearPreview();
            }}
          >
            {options.map(({ cls: item }) => (
              <option key={item.id} value={item.id}>
                {item.classCode} · {item.courseTitle}
              </option>
            ))}
          </select>
          <p className="rp-muted">
            {cls.teacherName ?? 'Chưa có giáo viên'} · {cls.room} · {cls.campus}
          </p>
        </div>
        {saved ? (
          <p className="rp-alert rp-alert--success" role="status">
            Đã lưu {plan?.sessions.length} buổi cho lớp {cls.classCode}.
          </p>
        ) : reason ? (
          <p className="rp-alert rp-alert--info">{reason}</p>
        ) : (
          <form key={classId} onSubmit={preview} onChange={clearPreview}>
            <fieldset className="rp-form sg-fields" disabled={busy}>
              <div className="rp-form-grid">
                <div className="rp-field">
                  <label htmlFor="sg-start">Ngày khai giảng</label>
                  <input
                    id="sg-start"
                    name="startDate"
                    type="date"
                    min="1000-01-01"
                    max="9999-12-31"
                    defaultValue={cls.startDate}
                    required
                  />
                </div>
                <div className="rp-field">
                  <label htmlFor="sg-count">Số buổi</label>
                  <input
                    id="sg-count"
                    name="count"
                    type="number"
                    min={1}
                    max={366}
                    defaultValue={cls.sessionsCount}
                    required
                  />
                </div>
              </div>
              <div className="rp-field">
                <label htmlFor="sg-slot">Ca học</label>
                <select
                  id="sg-slot"
                  value={slot.id}
                  onChange={(e) => setSlotId(Number(e.target.value))}
                >
                  {slots.map((s) => (
                    <option value={s.id} key={s.id}>
                      {s.slotCode} · {formatSlot(s)}
                    </option>
                  ))}
                </select>
              </div>
              <div className="rp-field">
                <label htmlFor="sg-duration">Thời lượng mỗi buổi (phút)</label>
                <input
                  key={slot.id}
                  id="sg-duration"
                  name="duration"
                  type="number"
                  min={1}
                  max={slotMinutes(slot)}
                  defaultValue={slotMinutes(slot)}
                  required
                />
              </div>
              <fieldset className="sg-fields">
                <legend>Ngày học hằng tuần</legend>
                <div className="sg-days">
                  {weekdays.map((day, index) => (
                    <label key={day}>
                      <input
                        type="checkbox"
                        name="weekday"
                        value={index + 1}
                        disabled={!campus?.studyDays.includes(index + 1)}
                      />
                      {day}
                    </label>
                  ))}
                </div>
              </fieldset>
              <button className="rp-btn rp-btn--primary" type="submit">
                {busy && !plan ? 'Đang tính lịch…' : 'Xem trước lịch'}
              </button>
            </fieldset>
          </form>
        )}
        {error && (
          <p role="alert" className="rp-alert rp-alert--error">
            {error}
          </p>
        )}
      </div>
      <div className="rp-card rp-stack" aria-live="polite">
        <h2>{saved ? 'Lịch đã lưu' : 'Lịch dự kiến'}</h2>
        {!plan ? (
          <p className="rp-muted">
            Chọn các thứ học và bấm Xem trước lịch. Ngày nghỉ và khoảng phòng ngừng sử dụng sẽ được
            bỏ qua đến khi đủ số buổi.
          </p>
        ) : (
          <>
            <div className="sg-summary">
              <strong>
                {plan.sessions.length} buổi · {plan.timeSlot}
              </strong>
              <span>{plan.location}</span>
              <span>Buổi đầu · {describeDay(plan.sessions[0].eventDate)}</span>
              <strong>Kết thúc · {describeDay(plan.endDate)}</strong>
            </div>
            {!!plan.skipped.length && (
              <details className="sg-skips">
                <summary>Bỏ qua {plan.skipped.length} ngày</summary>
                {plan.skipped.map((s) => (
                  <p key={s.eventDate}>
                    {describeDay(s.eventDate)} · {s.reason}
                  </p>
                ))}
              </details>
            )}
            <div className="rp-table-wrap sg-sessions">
              <table className="rp-table">
                <thead>
                  <tr>
                    <th>Buổi học</th>
                    <th>Ngày học</th>
                  </tr>
                </thead>
                <tbody>
                  {plan.sessions.map((s) => (
                    <tr key={s.eventDate}>
                      <td>{s.title}</td>
                      <td>{describeDay(s.eventDate)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {!saved && (
              <>
                <p className="rp-muted">
                  Lịch đã lưu sẽ hiển thị cho giáo viên và học viên đã ghi danh chính thức.
                </p>
                <button
                  className="rp-btn rp-btn--primary"
                  disabled={busy}
                  onClick={() => void generation.confirm()}
                >
                  {busy ? 'Đang lưu…' : `Xác nhận lưu ${plan.sessions.length} buổi`}
                </button>
              </>
            )}
          </>
        )}
      </div>
    </section>
  );
}
