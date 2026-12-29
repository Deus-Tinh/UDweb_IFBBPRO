import { useState } from 'react';
import { useCatalog } from '../hooks/useCatalog';
import { fetchCalendar } from '../services/calendar';
import type { Holiday } from '../types/calendar';
import { campusCalendar, formatSlot, weekdays } from '../utils/calendar';
import { CalendarEditor, type CalendarEdit } from './CalendarEditor';
import './catalog.css';

function HolidayImpact({ holiday }: { holiday: Holiday }) {
  if (!holiday.affectedSessions.length)
    return <span className="rbac-muted">Không có buổi bị ảnh hưởng.</span>;
  return (
    <div className="sc-impact">
      <strong>{holiday.affectedSessions.length} buổi cần dời hoặc học bù</strong>
      <ul>
        {holiday.affectedSessions.map((session) => (
          <li key={session.id}>
            <strong>
              {session.classCode} · {session.timeSlot}
            </strong>{' '}
            · {session.location}
            {session.isLocked && <span className="rbac-tag rbac-tag--danger">Đã khóa</span>}
            <div>{session.title}</div>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function CalendarPanel({
  canEdit = false,
  onReviewHoliday,
}: {
  canEdit?: boolean;
  onReviewHoliday?: (id: number) => void;
}) {
  const { data, error, reload } = useCatalog(fetchCalendar);
  const [campusId, setCampusId] = useState<number>();
  const [edit, setEdit] = useState<CalendarEdit>();
  const [notice, setNotice] = useState<{ message: string; holidayId?: number }>();
  if (error)
    return (
      <div className="rbac-card" role="alert">
        {error}{' '}
        <button className="rbac-btn rbac-btn--outline" onClick={reload}>
          Thử lại
        </button>
      </div>
    );
  if (!data)
    return (
      <div className="rbac-card" role="status">
        Đang tải lịch…
      </div>
    );

  const { campus, timeSlots, holidays } = campusCalendar(data, campusId ?? data.campuses[0]?.id);
  const saved = holidays.find((h) => h.id === notice?.holidayId);
  const orderedHolidays = saved ? [saved, ...holidays.filter((h) => h.id !== saved.id)] : holidays;
  return (
    <section className="rbac-card sc-catalog">
      <div className="sc-toolbar">
        <h2>Ca học &amp; ngày nghỉ</h2>
        {campus && (
          <div className="rbac-field">
            <label htmlFor="calendar-campus">Cơ sở</label>
            <select
              id="calendar-campus"
              value={campus.id}
              onChange={(e) => {
                setCampusId(Number(e.target.value));
                setNotice(undefined);
              }}
            >
              {data.campuses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.campusCode} · {c.name}
                  {!c.active && ' (đã tắt)'}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>
      {notice && (
        <p role="status" className="rbac-alert rbac-alert--success">
          {notice.message}{' '}
          {saved &&
            `${saved.affectedSessions.length} buổi bị ảnh hưởng. Lịch đã xếp được giữ nguyên.`}
        </p>
      )}
      {campus ? (
        <>
          <div className="sc-toolbar">
            <div>
              <strong>Ngày học trong tuần</strong>
              <div className="sc-actions">
                {campus.studyDays.map((day) => (
                  <span className="rbac-tag" key={day}>
                    {weekdays[day - 1]}
                  </span>
                ))}
              </div>
            </div>
            {canEdit && (
              <button
                className="rbac-btn rbac-btn--outline"
                onClick={() => setEdit({ kind: 'days', campus })}
              >
                Sửa ngày học
              </button>
            )}
          </div>
          <div className="sc-toolbar sc-divider">
            <h2>Ca học</h2>
            {canEdit && (
              <button
                className="rbac-btn rbac-btn--primary"
                onClick={() => setEdit({ kind: 'slot', campus })}
              >
                Thêm ca học
              </button>
            )}
          </div>
          {!timeSlots.length && <p className="rbac-muted">Cơ sở này chưa khai báo ca học.</p>}
          {timeSlots.map((slot) => (
            <div key={slot.id} className="sc-toolbar">
              <div className="sc-actions">
                <strong>{slot.slotCode}</strong> {formatSlot(slot)}
                {!slot.active && <span className="rbac-tag rbac-tag--danger">Đã ẩn</span>}
              </div>
              {canEdit && (
                <button
                  className="rbac-btn rbac-btn--sm rbac-btn--outline"
                  onClick={() => setEdit({ kind: 'slot', campus, slot })}
                >
                  Sửa ca
                </button>
              )}
            </div>
          ))}
        </>
      ) : (
        <p className="rbac-muted">
          Cần thêm cơ sở trong mục Cơ sở &amp; phòng học để cấu hình ca và ngày học.
        </p>
      )}
      <div className="sc-toolbar sc-divider">
        <h2>Ngày nghỉ</h2>
        {canEdit && (
          <button
            className="rbac-btn rbac-btn--primary"
            onClick={() => setEdit({ kind: 'holiday', campus })}
          >
            Thêm ngày nghỉ
          </button>
        )}
      </div>
      {!holidays.length && <p className="rbac-muted">Chưa có ngày nghỉ áp dụng.</p>}
      {orderedHolidays.map((holiday) => (
        <article key={holiday.id} className="sc-holiday">
          <div className="sc-toolbar">
            <div className="sc-actions">
              <strong>
                {holiday.holidayDate.split('-').reverse().join('/')} · {holiday.title}
              </strong>
              <span className="rbac-tag rbac-tag--navy">
                {holiday.campusId === null ? 'Toàn trung tâm' : campus?.campusCode}
              </span>
            </div>
            {canEdit && (
              <div className="sc-actions">
                <button
                  className="rbac-btn rbac-btn--sm rbac-btn--outline"
                  onClick={() => setEdit({ kind: 'holiday', campus, holiday })}
                >
                  Sửa ngày nghỉ
                </button>
                <button
                  className="rbac-btn rbac-btn--sm rbac-btn--danger"
                  onClick={() => setEdit({ kind: 'delete', holiday })}
                >
                  Xóa ngày nghỉ
                </button>
              </div>
            )}
          </div>
          <HolidayImpact holiday={holiday} />
          {onReviewHoliday && holiday.affectedSessions.length > 0 && (
            <button
              type="button"
              className="rbac-btn rbac-btn--outline rbac-btn--sm"
              onClick={() => onReviewHoliday(holiday.id)}
            >
              Xếp lại lịch
            </button>
          )}
        </article>
      ))}
      {canEdit && edit && (
        <CalendarEditor
          edit={edit}
          onCancel={() => setEdit(undefined)}
          onSaved={(message, holidayId) => {
            setNotice({ message, holidayId });
            setEdit(undefined);
            reload();
          }}
        />
      )}
    </section>
  );
}
