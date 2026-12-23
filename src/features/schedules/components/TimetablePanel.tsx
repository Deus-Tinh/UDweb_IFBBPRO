import { useEffect, useId, useMemo, useState } from 'react';
import {
  ArrowCounterClockwise,
  CalendarBlank,
  CaretLeft,
  CaretRight,
  ChalkboardTeacher,
  Clock,
  LockSimple,
  MapPin,
} from '@phosphor-icons/react';
import { HttpClientError } from '@/shared/services';
import { fetchTimetable } from '../services/timetable';
import type {
  TimetableHoliday,
  TimetableQuery,
  TimetableResponse,
  TimetableSession,
  TimetableStatusFilter,
  TimetableView,
} from '../types/timetable';
import { formatEffectiveTeacher, formatSessionStatusVi } from '../utils/adjustments';
import {
  buildMonthGrid,
  buildTermMonths,
  buildWeekDays,
  formatAttendanceStatusVi,
  formatFullDateVi,
  formatShortDateVi,
  groupHolidaysByDate,
  groupSessionsByDate,
  shiftAnchorDate,
  todayYmdLocal,
  weekdayShortVi,
} from '../utils/timetable';
import './timetable.css';

export interface TimetablePanelProps {
  role?: 'admin' | 'staff' | 'teacher' | 'student';
}

const VIEW_OPTIONS: { value: TimetableView; label: string }[] = [
  { value: 'day', label: 'Ngày' },
  { value: 'week', label: 'Tuần' },
  { value: 'month', label: 'Tháng' },
  { value: 'term', label: 'Kỳ' },
];

const STATUS_OPTIONS: { value: TimetableStatusFilter; label: string }[] = [
  { value: 'all', label: 'Tất cả trạng thái' },
  { value: 'active', label: 'Đang hiệu lực' },
  { value: 'scheduled', label: 'Đã xếp' },
  { value: 'ongoing', label: 'Đang học' },
  { value: 'completed', label: 'Hoàn tất' },
  { value: 'cancelled', label: 'Đã hủy' },
  { value: 'rescheduled', label: 'Đã dời' },
];

const MONTH_WEEKDAY_HEADERS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'] as const;

const ROLE_SUBTITLE: Record<NonNullable<TimetablePanelProps['role']>, string> = {
  admin: 'Toàn bộ lịch học, dạy thay, học bù và ngày nghỉ toàn trung tâm.',
  staff: 'Theo dõi thời khóa biểu toàn trung tâm theo cơ sở, phòng, lớp và giáo viên.',
  teacher: 'Các buổi học bạn phụ trách chính và các buổi được phân công dạy thay.',
  student: 'Lịch học các lớp đã xác nhận ghi danh và trạng thái điểm danh cá nhân.',
};

function isMakeupSession(session: TimetableSession): boolean {
  return Boolean(session.makeupForScheduleId || session.makeupForScheduleCode);
}

function getSessionStatusKey(session: TimetableSession): string {
  return session.sessionStatus || 'scheduled';
}

function formatLocationLabel(session: TimetableSession): string {
  if (session.roomCode && session.campusName) {
    return `${session.roomCode} · ${session.campusName}`;
  }
  return session.location || session.roomCode || session.campusName || 'Chưa gán phòng';
}

export function TimetablePanel({ role }: TimetablePanelProps) {
  const baseId = useId();
  const [view, setView] = useState<TimetableView>('week');
  const [anchorDate, setAnchorDate] = useState<string>(() => todayYmdLocal());
  const [campusId, setCampusId] = useState<string>('');
  const [roomId, setRoomId] = useState<string>('');
  const [classId, setClassId] = useState<string>('');
  const [teacherId, setTeacherId] = useState<string>('');
  const [status, setStatus] = useState<TimetableStatusFilter>('all');
  const [reloadTick, setReloadTick] = useState(0);

  const [state, setState] = useState<{
    resolvedKey: string;
    data: TimetableResponse | null;
    error: string | null;
  }>({ resolvedKey: '', data: null, error: null });

  const today = useMemo(() => todayYmdLocal(), []);

  const requestKey = `${view}|${anchorDate}|${campusId}|${roomId}|${classId}|${teacherId}|${status}|${reloadTick}`;

  useEffect(() => {
    let cancelled = false;

    const query: TimetableQuery = {
      view,
      date: anchorDate,
      status,
    };
    if (campusId) query.campusId = Number(campusId);
    if (roomId) query.roomId = Number(roomId);
    if (classId) query.classId = Number(classId);
    if (teacherId) query.teacherId = Number(teacherId);

    void fetchTimetable(query)
      .then((response) => {
        if (!cancelled) {
          setState({ resolvedKey: requestKey, data: response, error: null });
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setState((prev) => ({
            resolvedKey: requestKey,
            data: prev.data,
            error:
              err instanceof HttpClientError
                ? err.message
                : 'Không tải được dữ liệu thời khóa biểu.',
          }));
        }
      });

    return () => {
      cancelled = true;
    };
  }, [anchorDate, campusId, classId, requestKey, roomId, status, teacherId, view]);

  const data = state.data;
  const loading = state.resolvedKey !== requestKey;
  const error = state.resolvedKey === requestKey ? state.error : null;

  const effectiveScope = data?.scope ?? (role === 'admin' || role === 'staff' ? 'all' : role);
  const showTeacherFilter = effectiveScope === 'all';
  const showAttendance = effectiveScope === 'student';

  const availableRooms = useMemo(() => {
    const rooms = data?.options.rooms ?? [];
    if (!campusId) return rooms;
    const selectedCampusId = Number(campusId);
    return rooms.filter((r) => r.campusId === selectedCampusId);
  }, [campusId, data?.options.rooms]);

  const availableClasses = useMemo(() => {
    const classes = data?.options.classes ?? [];
    if (!campusId) return classes;
    const selectedCampusId = Number(campusId);
    return classes.filter((c) => c.campusId === null || c.campusId === selectedCampusId);
  }, [campusId, data?.options.classes]);

  const hasActiveFilters = Boolean(
    campusId || roomId || classId || (showTeacherFilter && teacherId) || status !== 'all',
  );

  const handleCampusChange = (nextCampusId: string) => {
    setCampusId(nextCampusId);
    if (nextCampusId && roomId && data) {
      const room = data.options.rooms.find((r) => r.id === Number(roomId));
      if (room && room.campusId !== Number(nextCampusId)) {
        setRoomId('');
      }
    }
    if (nextCampusId && classId && data) {
      const cls = data.options.classes.find((c) => c.id === Number(classId));
      if (cls && cls.campusId !== null && cls.campusId !== Number(nextCampusId)) {
        setClassId('');
      }
    }
  };

  const handleResetFilters = () => {
    setCampusId('');
    setRoomId('');
    setClassId('');
    setTeacherId('');
    setStatus('all');
  };

  const drillDownToDay = (dateStr: string) => {
    setAnchorDate(dateStr);
    setView('day');
  };

  const drillDownToMonth = (year: number, month: number) => {
    setAnchorDate(`${year}-${String(month).padStart(2, '0')}-01`);
    setView('month');
  };

  const sessionsByDate = useMemo(() => groupSessionsByDate(data?.sessions ?? []), [data?.sessions]);
  const holidaysByDate = useMemo(() => groupHolidaysByDate(data?.holidays ?? []), [data?.holidays]);

  const weekDays = useMemo(
    () => (data && data.view === 'week' ? buildWeekDays(data.fromDate) : []),
    [data],
  );

  const monthCells = useMemo(
    () => (data && data.view === 'month' ? buildMonthGrid(data.anchorDate) : []),
    [data],
  );

  const termMonths = useMemo(
    () => (data && data.view === 'term' ? buildTermMonths(data.fromDate) : []),
    [data],
  );

  const renderHolidayTags = (list: TimetableHoliday[] | undefined) => {
    if (!list || list.length === 0) return null;
    return list.map((holiday) => (
      <span key={holiday.id} className="tt-holiday-tag" title={holiday.title}>
        Nghỉ lễ: {holiday.title}
      </span>
    ));
  };

  const renderSessionBadges = (session: TimetableSession) => {
    const statusKey = getSessionStatusKey(session);
    const makeup = isMakeupSession(session);
    return (
      <div className="tt-badges">
        <span className={`tt-badge tt-badge--${statusKey}`}>
          {formatSessionStatusVi(session.sessionStatus)}
        </span>
        {session.isSubstitute && <span className="tt-badge tt-badge--substitute">Dạy thay</span>}
        {makeup && <span className="tt-badge tt-badge--makeup">Học bù</span>}
        {session.isLocked && (
          <span className="tt-badge tt-badge--locked">
            <LockSimple size={11} weight="bold" aria-hidden="true" />
            Đã khóa
          </span>
        )}
        {showAttendance && session.myAttendanceStatus && (
          <span className={`tt-badge tt-badge--att-${session.myAttendanceStatus}`}>
            {formatAttendanceStatusVi(session.myAttendanceStatus)}
          </span>
        )}
      </div>
    );
  };

  const activeCardClass = role === 'admin' ? 'rbac-card' : 'rp-card';

  return (
    <section className={`${activeCardClass} tt-panel`} aria-label="Thời khóa biểu trực quan">
      <div className="tt-head">
        <div className="tt-head__title">
          <h2>Thời khóa biểu</h2>
          <p className="tt-head__sub">
            {role ? ROLE_SUBTITLE[role] : 'Tra cứu lịch học trực quan theo ngày, tuần, tháng, kỳ.'}
          </p>
        </div>

        <div className="tt-view-switch" role="group" aria-label="Chế độ xem thời khóa biểu">
          {VIEW_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              aria-pressed={view === opt.value}
              className={`tt-view-btn${view === opt.value ? ' is-active' : ''}`}
              onClick={() => setView(opt.value)}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      <div className="tt-nav">
        <div className="tt-nav__controls">
          <button
            type="button"
            className="tt-nav__btn"
            onClick={() => setAnchorDate((prev) => shiftAnchorDate(prev, view, -1))}
            aria-label="Kỳ trước"
          >
            <CaretLeft size={14} weight="bold" aria-hidden="true" />
            Trước
          </button>
          <button type="button" className="tt-nav__btn" onClick={() => setAnchorDate(today)}>
            Hôm nay
          </button>
          <button
            type="button"
            className="tt-nav__btn"
            onClick={() => setAnchorDate((prev) => shiftAnchorDate(prev, view, 1))}
            aria-label="Kỳ sau"
          >
            Sau
            <CaretRight size={14} weight="bold" aria-hidden="true" />
          </button>
          <input
            type="date"
            aria-label="Chọn ngày mốc"
            className="tt-date-input"
            value={anchorDate}
            onChange={(e) => {
              if (/^\d{4}-\d{2}-\d{2}$/.test(e.target.value)) {
                setAnchorDate(e.target.value);
              }
            }}
          />
        </div>

        <div className="tt-period-label">
          <CalendarBlank size={16} weight="bold" aria-hidden="true" />
          <span>{data?.periodLabel ?? formatFullDateVi(anchorDate)}</span>
          {loading && data && (
            <span className="tt-loading-pill" role="status">
              Đang cập nhật…
            </span>
          )}
        </div>
      </div>

      <div className="tt-filters">
        <div className="tt-filter-field">
          <label htmlFor={`${baseId}-campus`}>Cơ sở</label>
          <select
            id={`${baseId}-campus`}
            value={campusId}
            onChange={(e) => handleCampusChange(e.target.value)}
          >
            <option value="">Tất cả cơ sở</option>
            {(data?.options.campuses ?? []).map((campus) => (
              <option key={campus.id} value={String(campus.id)}>
                {campus.name}
              </option>
            ))}
          </select>
        </div>

        <div className="tt-filter-field">
          <label htmlFor={`${baseId}-room`}>Phòng học</label>
          <select id={`${baseId}-room`} value={roomId} onChange={(e) => setRoomId(e.target.value)}>
            <option value="">Tất cả phòng</option>
            {availableRooms.map((room) => (
              <option key={room.id} value={String(room.id)}>
                {room.roomCode} — {room.campusName}
              </option>
            ))}
          </select>
        </div>

        <div className="tt-filter-field">
          <label htmlFor={`${baseId}-class`}>Lớp học</label>
          <select
            id={`${baseId}-class`}
            value={classId}
            onChange={(e) => setClassId(e.target.value)}
          >
            <option value="">Tất cả lớp</option>
            {availableClasses.map((cls) => (
              <option key={cls.id} value={String(cls.id)}>
                {cls.classCode} — {cls.courseTitle}
              </option>
            ))}
          </select>
        </div>

        {showTeacherFilter && (
          <div className="tt-filter-field">
            <label htmlFor={`${baseId}-teacher`}>Giáo viên</label>
            <select
              id={`${baseId}-teacher`}
              value={teacherId}
              onChange={(e) => setTeacherId(e.target.value)}
            >
              <option value="">Tất cả giáo viên</option>
              {(data?.options.teachers ?? []).map((teacher) => (
                <option key={teacher.id} value={String(teacher.id)}>
                  {teacher.teacherCode} — {teacher.fullName}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="tt-filter-field">
          <label htmlFor={`${baseId}-status`}>Trạng thái</label>
          <select
            id={`${baseId}-status`}
            value={status}
            onChange={(e) => setStatus(e.target.value as TimetableStatusFilter)}
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        {hasActiveFilters && (
          <button type="button" className="tt-filter-reset" onClick={handleResetFilters}>
            <ArrowCounterClockwise size={14} weight="bold" aria-hidden="true" />
            Xóa lọc
          </button>
        )}
      </div>

      {error && (
        <div className="tt-error" role="alert">
          <span>{error}</span>
          <button
            type="button"
            className="tt-nav__btn"
            onClick={() => setReloadTick((prev) => prev + 1)}
          >
            Thử lại
          </button>
        </div>
      )}

      {!data && loading && (
        <div className="tt-empty" role="status">
          Đang tải thời khóa biểu…
        </div>
      )}

      {data && (
        <>
          <div className="tt-kpi-strip" aria-label="Thống kê nhanh thời khóa biểu">
            <div className="tt-kpi">
              <span>Tổng buổi</span>
              <strong>{data.summary.totalSessions}</strong>
            </div>
            <div className="tt-kpi tt-kpi--active">
              <span>Đang hiệu lực</span>
              <strong>{data.summary.activeSessions}</strong>
            </div>
            <div className="tt-kpi tt-kpi--substitute">
              <span>Dạy thay</span>
              <strong>{data.summary.substituteSessions}</strong>
            </div>
            <div className="tt-kpi tt-kpi--makeup">
              <span>Học bù</span>
              <strong>{data.summary.makeupSessions}</strong>
            </div>
            <div className="tt-kpi tt-kpi--cancelled">
              <span>Hủy / Đã dời</span>
              <strong>{data.summary.cancelledOrRescheduled}</strong>
            </div>
          </div>

          {data.view === 'day' && (
            <div className="tt-day-list">
              {(holidaysByDate[data.anchorDate] ?? []).length > 0 && (
                <div className="tt-holiday-banner" role="note">
                  <strong>Ngày nghỉ lễ ({formatFullDateVi(data.anchorDate)}):</strong>
                  {(holidaysByDate[data.anchorDate] ?? []).map((holiday) => (
                    <span key={holiday.id}>{holiday.title}</span>
                  ))}
                </div>
              )}

              {(sessionsByDate[data.anchorDate] ?? []).length === 0 ? (
                <div className="tt-empty">
                  Không có buổi học nào vào {formatFullDateVi(data.anchorDate)}.
                </div>
              ) : (
                (sessionsByDate[data.anchorDate] ?? []).map((session) => {
                  const statusKey = getSessionStatusKey(session);
                  return (
                    <article key={session.id} className={`tt-day-card tt-day-card--${statusKey}`}>
                      <div className="tt-day-card__time">
                        <span className="tt-day-card__slot">
                          <Clock size={14} weight="bold" aria-hidden="true" />
                          {session.timeSlot}
                        </span>
                        <span className="tt-day-card__code">{session.scheduleCode}</span>
                      </div>
                      <div className="tt-day-card__body">
                        <div className="tt-day-card__top">
                          <div>
                            <h3 className="tt-day-card__title">{session.title}</h3>
                            <div className="tt-day-card__course">
                              <code>{session.classCode}</code>
                              <span>{session.courseTitle}</span>
                            </div>
                          </div>
                          {renderSessionBadges(session)}
                        </div>
                        <div className="tt-day-card__meta">
                          <span className="tt-meta-item">
                            <MapPin size={14} weight="bold" aria-hidden="true" />
                            {formatLocationLabel(session)}
                          </span>
                          <span className="tt-meta-item">
                            <ChalkboardTeacher size={14} weight="bold" aria-hidden="true" />
                            {formatEffectiveTeacher(session)}
                          </span>
                        </div>
                        {(session.makeupForScheduleCode || session.replacedByScheduleCode) && (
                          <div className="tt-day-card__link-note">
                            {session.makeupForScheduleCode && (
                              <span>Học bù cho buổi {session.makeupForScheduleCode}. </span>
                            )}
                            {session.replacedByScheduleCode && (
                              <span>
                                Đã được thay thế bởi buổi {session.replacedByScheduleCode}.
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                    </article>
                  );
                })
              )}
            </div>
          )}

          {data.view === 'week' && (
            <div className="tt-week-scroll">
              <div className="tt-week-grid">
                {weekDays.map((dateStr) => {
                  const daySessions = sessionsByDate[dateStr] ?? [];
                  const dayHolidays = holidaysByDate[dateStr];
                  const isToday = dateStr === today;
                  return (
                    <div key={dateStr} className={`tt-week-col${isToday ? ' is-today' : ''}`}>
                      <button
                        type="button"
                        className="tt-week-col__head"
                        onClick={() => drillDownToDay(dateStr)}
                        title={`Xem chi tiết ${formatFullDateVi(dateStr)}`}
                      >
                        <span className="tt-week-col__dow">{weekdayShortVi(dateStr)}</span>
                        <span className="tt-week-col__date">{formatShortDateVi(dateStr)}</span>
                      </button>
                      <div className="tt-week-col__body">
                        {renderHolidayTags(dayHolidays)}
                        {daySessions.length === 0 ? (
                          <span className="tt-week-empty">—</span>
                        ) : (
                          daySessions.map((session) => {
                            const statusKey = getSessionStatusKey(session);
                            return (
                              <div
                                key={session.id}
                                className={`tt-week-card tt-week-card--${statusKey}`}
                              >
                                <span className="tt-week-card__time">{session.timeSlot}</span>
                                <span className="tt-week-card__class">{session.classCode}</span>
                                <span className="tt-week-card__meta">
                                  {session.roomCode || session.location}
                                </span>
                                <span className="tt-week-card__meta">
                                  {formatEffectiveTeacher(session)}
                                </span>
                                {renderSessionBadges(session)}
                              </div>
                            );
                          })
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {data.view === 'month' && (
            <div className="tt-month-wrap">
              <div className="tt-month-weekdays" aria-hidden="true">
                {MONTH_WEEKDAY_HEADERS.map((label) => (
                  <div key={label} className="tt-month-weekday">
                    {label}
                  </div>
                ))}
              </div>
              <div className="tt-month-grid">
                {monthCells.map((cell) => {
                  const daySessions = sessionsByDate[cell.date] ?? [];
                  const dayHolidays = holidaysByDate[cell.date];
                  const isToday = cell.date === today;
                  const visibleSessions = daySessions.slice(0, 3);
                  const hiddenCount = daySessions.length - visibleSessions.length;
                  const dayNumber = Number(cell.date.slice(8, 10));

                  return (
                    <button
                      key={cell.date}
                      type="button"
                      className={`tt-month-cell${cell.inMonth ? '' : ' is-outside'}${isToday ? ' is-today' : ''}`}
                      onClick={() => drillDownToDay(cell.date)}
                      title={`Xem chi tiết ngày ${formatShortDateVi(cell.date)}`}
                    >
                      <div className="tt-month-cell__head">
                        <span className="tt-month-cell__num">{dayNumber}</span>
                        {daySessions.length > 0 && (
                          <span className="tt-month-cell__count">{daySessions.length} buổi</span>
                        )}
                      </div>
                      {renderHolidayTags(dayHolidays)}
                      {visibleSessions.map((session) => {
                        const statusKey = getSessionStatusKey(session);
                        return (
                          <span
                            key={session.id}
                            className={`tt-month-pill tt-month-pill--${statusKey}`}
                            title={`${session.timeSlot} • ${session.classCode} • ${session.title}`}
                          >
                            {session.timeSlot.slice(0, 5)} {session.classCode}
                          </span>
                        );
                      })}
                      {hiddenCount > 0 && (
                        <span className="tt-month-more">+{hiddenCount} buổi</span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {data.view === 'term' && (
            <div className="tt-term-grid">
              {termMonths.map((item) => {
                const monthSessions = data.sessions.filter((s) =>
                  s.eventDate.startsWith(`${item.key}-`),
                );
                const monthHolidays = data.holidays.filter((h) =>
                  h.holidayDate.startsWith(`${item.key}-`),
                );
                const activeCount = monthSessions.filter(
                  (s) => s.sessionStatus !== 'cancelled' && s.sessionStatus !== 'rescheduled',
                ).length;
                const subCount = monthSessions.filter((s) => s.isSubstitute).length;
                const makeupCount = monthSessions.filter(isMakeupSession).length;
                const cancelledCount = monthSessions.filter(
                  (s) => s.sessionStatus === 'cancelled' || s.sessionStatus === 'rescheduled',
                ).length;

                return (
                  <article key={item.key} className="tt-term-card">
                    <div className="tt-term-card__head">
                      <h3>{item.label}</h3>
                      <span className="tt-term-card__total">{monthSessions.length} buổi</span>
                    </div>

                    <div className="tt-term-stats">
                      <div className="tt-term-stat">
                        <span>Đang hiệu lực</span>
                        <strong>{activeCount}</strong>
                      </div>
                      <div className="tt-term-stat">
                        <span>Dạy thay</span>
                        <strong>{subCount}</strong>
                      </div>
                      <div className="tt-term-stat">
                        <span>Học bù</span>
                        <strong>{makeupCount}</strong>
                      </div>
                      <div className="tt-term-stat">
                        <span>Hủy / Đã dời</span>
                        <strong>{cancelledCount}</strong>
                      </div>
                    </div>

                    <div className="tt-term-holidays">
                      <span className="tt-term-holidays__title">
                        Ngày nghỉ lễ ({monthHolidays.length})
                      </span>
                      {monthHolidays.length === 0 ? (
                        <span className="tt-week-empty" style={{ textAlign: 'left', padding: 0 }}>
                          Không có ngày nghỉ lễ
                        </span>
                      ) : (
                        <ul>
                          {monthHolidays.map((holiday) => (
                            <li key={holiday.id}>
                              <strong>{formatShortDateVi(holiday.holidayDate)}</strong> —{' '}
                              {holiday.title}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>

                    <div className="tt-term-card__foot">
                      <button
                        type="button"
                        className="tt-term-btn"
                        onClick={() => drillDownToMonth(item.year, item.month)}
                      >
                        Xem tháng
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </>
      )}
    </section>
  );
}
