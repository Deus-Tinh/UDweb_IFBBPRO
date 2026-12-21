import { useEffect, useMemo, useRef, useState } from 'react';
import type { ScheduleOverviewRow, SessionStatus, StaffOverviewData } from '@/features/auth';
import { useCatalog } from '../hooks/useCatalog';
import {
  assignSubstitute,
  cancelSession,
  createMakeupSession,
  fetchSessionHistory,
  rescheduleSession,
} from '../services/adjustments';
import { fetchFacilities } from '../services/facilities';
import type { SessionHistoryResponse } from '../types/adjustments';
import {
  canAssignSubstitute,
  canCreateMakeup,
  canRescheduleOrCancel,
  formatEffectiveTeacher,
  formatSessionStatusVi,
} from '../utils/adjustments';
import { selectableRooms } from '../utils/rooms';
import { CatalogDialog } from './CatalogDialog';
import { ScheduleSlotField } from './ScheduleSlotField';
import { SessionLockButton } from './SessionLockButton';
import './catalog.css';

interface Props {
  data: StaffOverviewData;
  onUpdated: () => Promise<void> | void;
}

type ModalAction =
  | { kind: 'reschedule'; schedule: ScheduleOverviewRow }
  | { kind: 'substitute'; schedule: ScheduleOverviewRow }
  | { kind: 'cancel'; schedule: ScheduleOverviewRow }
  | { kind: 'makeup'; schedule: ScheduleOverviewRow }
  | { kind: 'history'; schedule: ScheduleOverviewRow };

const STATUS_OPTIONS: { value: 'all' | SessionStatus; label: string }[] = [
  { value: 'all', label: 'Tất cả trạng thái' },
  { value: 'scheduled', label: 'Đã xếp' },
  { value: 'ongoing', label: 'Đang học' },
  { value: 'completed', label: 'Hoàn tất' },
  { value: 'cancelled', label: 'Đã hủy' },
  { value: 'rescheduled', label: 'Đã dời' },
];

const ASSIGNMENT_STATUS_LABELS: Record<'active' | 'replaced' | 'cancelled', string> = {
  active: 'Đang hiệu lực',
  replaced: 'Đã thay thế',
  cancelled: 'Đã hủy',
};

function statusClassName(status?: SessionStatus): string {
  switch (status) {
    case 'completed':
      return 'rp-status rp-status--ok';
    case 'ongoing':
      return 'rp-status rp-status--warn';
    case 'cancelled':
      return 'rp-status rp-status--cancelled';
    case 'rescheduled':
      return 'rp-status rp-status--info';
    case 'scheduled':
    default:
      return 'rp-status rp-status--info';
  }
}

function SessionHistoryDialog({
  schedule,
  onClose,
}: {
  schedule: ScheduleOverviewRow;
  onClose: () => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [history, setHistory] = useState<SessionHistoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const element = dialogRef.current!;
    element.showModal();
    return () => element.close();
  }, []);

  useEffect(() => {
    let cancelled = false;
    void fetchSessionHistory(schedule.id)
      .then((result) => {
        if (!cancelled) {
          setHistory(result);
          setError('');
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Không tải được lịch sử buổi học.');
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [schedule.id, revision]);

  function retry() {
    setLoading(true);
    setError('');
    setHistory(null);
    setRevision((prev) => prev + 1);
  }

  return (
    <dialog
      ref={dialogRef}
      className="rbac-card sc-dialog sc-dialog--wide"
      aria-labelledby="history-dialog-title"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <div className="rbac-form">
        <div className="sc-history-head">
          <div>
            <h2 id="history-dialog-title">Lịch sử buổi học</h2>
            <p className="rp-muted" style={{ margin: '0.15rem 0 0' }}>
              <code>{schedule.scheduleCode}</code> — {schedule.title}
            </p>
          </div>
          <button type="button" className="rbac-btn rbac-btn--outline" onClick={onClose}>
            Đóng
          </button>
        </div>

        {loading && (
          <p className="rp-muted" role="status">
            Đang tải lịch sử buổi học…
          </p>
        )}

        {error && (
          <div className="rbac-alert rbac-alert--error" role="alert">
            {error}{' '}
            <button type="button" className="rbac-btn rbac-btn--outline" onClick={retry}>
              Thử lại
            </button>
          </div>
        )}

        {history && (
          <>
            <section className="sc-history-section">
              <h3>Chuỗi buổi học ({history.chain.length})</h3>
              {history.chain.length === 0 ? (
                <p className="rp-muted">Chưa có dữ liệu chuỗi buổi học.</p>
              ) : (
                <ul className="sc-history-list">
                  {history.chain.map((node) => (
                    <li key={node.id} className="sc-history-item">
                      <div className="sc-history-item__row">
                        <div>
                          <code>{node.scheduleCode}</code> <strong>{node.title}</strong>
                        </div>
                        <span className={statusClassName(node.sessionStatus)}>
                          {formatSessionStatusVi(node.sessionStatus)}
                        </span>
                      </div>
                      <div className="rp-muted">
                        {node.eventDate} · {node.timeSlot} · {node.location}
                      </div>
                      <div>
                        Giáo viên: <strong>{formatEffectiveTeacher(node)}</strong>
                      </div>
                      <div className="sc-adj-badges">
                        {node.isSubstitute && (
                          <span className="sc-adj-badge sc-adj-badge--substitute">Dạy thay</span>
                        )}
                        {node.makeupForScheduleId !== null && (
                          <span className="sc-adj-badge sc-adj-badge--makeup">Học bù</span>
                        )}
                        {node.isLocked && (
                          <span className="sc-adj-badge sc-adj-badge--locked">Đã khóa</span>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="sc-history-section">
              <h3>Phân công giáo viên ({history.assignments.length})</h3>
              {history.assignments.length === 0 ? (
                <p className="rp-muted">Chưa có bản ghi phân công giáo viên.</p>
              ) : (
                <ul className="sc-history-list">
                  {history.assignments.map((item) => (
                    <li key={item.id} className="sc-history-item">
                      <div className="sc-history-item__row">
                        <div>
                          <code>{item.scheduleCode}</code> · <strong>{item.teacherName}</strong> (
                          {item.assignmentRole === 'substitute' ? 'Dạy thay' : 'Giáo viên chính'})
                        </div>
                        <span className="sc-adj-badge sc-adj-badge--locked">
                          {ASSIGNMENT_STATUS_LABELS[item.status]}
                        </span>
                      </div>
                      <div>Lý do: {item.reason || '—'}</div>
                      <div className="rp-muted">
                        Người phân công: {item.assignedByName ?? 'Hệ thống'} · {item.createdAt}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="sc-history-section">
              <h3>Nhật ký thao tác ({history.auditLogs.length})</h3>
              {history.auditLogs.length === 0 ? (
                <p className="rp-muted">Chưa có nhật ký điều chỉnh.</p>
              ) : (
                <ul className="sc-history-list">
                  {history.auditLogs.map((log) => (
                    <li key={log.id} className="sc-history-item">
                      <div className="sc-history-item__row">
                        <strong>{log.action}</strong>
                        <span className="rp-muted">{log.createdAt}</span>
                      </div>
                      <div>{log.detail}</div>
                      <div className="rp-muted">
                        Thực hiện: {log.actorName} ({log.actorRole})
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </>
        )}
      </div>
    </dialog>
  );
}

export function SessionAdjustmentsTable({ data, onUpdated }: Props) {
  const facilities = useCatalog(fetchFacilities);
  const rooms = useMemo(
    () => (facilities.data ? selectableRooms(facilities.data) : []),
    [facilities.data],
  );

  const [classFilter, setClassFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState<'all' | SessionStatus>('all');
  const [notice, setNotice] = useState('');
  const [modal, setModal] = useState<ModalAction | null>(null);

  const [dialogDate, setDialogDate] = useState('');
  const [dialogSlot, setDialogSlot] = useState('');
  const [dialogRoomId, setDialogRoomId] = useState('');

  const classMap = useMemo(() => new Map(data.classes.map((cls) => [cls.id, cls])), [data.classes]);

  const filteredSchedules = useMemo(
    () =>
      data.schedules.filter((sch) => {
        if (classFilter !== 'all' && String(sch.classId) !== classFilter) return false;
        if (statusFilter !== 'all' && (sch.sessionStatus ?? 'scheduled') !== statusFilter) {
          return false;
        }
        return true;
      }),
    [data.schedules, classFilter, statusFilter],
  );

  function openModal(action: ModalAction) {
    setNotice('');
    if (action.kind === 'reschedule' || action.kind === 'makeup') {
      setDialogDate(action.schedule.eventDate);
      setDialogSlot(action.schedule.timeSlot);
      setDialogRoomId(action.schedule.roomId ? String(action.schedule.roomId) : '');
    }
    setModal(action);
  }

  const activeCampusId = useMemo(() => {
    if (!modal) return null;
    if (dialogRoomId) {
      const matchedRoom = rooms.find((room) => String(room.id) === dialogRoomId);
      if (matchedRoom) return matchedRoom.campusId;
    }
    return modal.schedule.campusId ?? classMap.get(modal.schedule.classId)?.campusId ?? null;
  }, [modal, dialogRoomId, rooms, classMap]);

  async function handleSubmit(form: FormData) {
    if (!modal || modal.kind === 'history') return;
    const reason = String(form.get('reason') ?? '').trim();
    if (!reason) {
      throw new Error('Vui lòng nhập lý do thực hiện.');
    }

    if (modal.kind === 'reschedule') {
      const roomVal = dialogRoomId.trim();
      const teacherVal = String(form.get('teacherId') ?? '').trim();
      const titleVal = String(form.get('title') ?? '').trim();
      if (!dialogDate || !dialogSlot.trim()) {
        throw new Error('Vui lòng chọn ngày và ca học mới.');
      }
      const res = await rescheduleSession(modal.schedule.id, {
        eventDate: dialogDate,
        timeSlot: dialogSlot.trim(),
        roomId: roomVal ? Number(roomVal) : undefined,
        teacherId: teacherVal ? Number(teacherVal) : undefined,
        title: titleVal || undefined,
        reason,
      });
      setNotice(
        res.message ?? `Đã dời buổi ${modal.schedule.scheduleCode} sang ${res.data.scheduleCode}.`,
      );
    } else if (modal.kind === 'substitute') {
      const teacherVal = String(form.get('teacherId') ?? '').trim();
      if (!teacherVal) {
        throw new Error('Vui lòng chọn giáo viên dạy thay.');
      }
      const res = await assignSubstitute(modal.schedule.id, {
        teacherId: Number(teacherVal),
        reason,
      });
      setNotice(
        res.message ?? `Đã phân công giáo viên dạy thay cho ${modal.schedule.scheduleCode}.`,
      );
    } else if (modal.kind === 'cancel') {
      const res = await cancelSession(modal.schedule.id, { reason });
      setNotice(res.message ?? `Đã hủy buổi học ${modal.schedule.scheduleCode}.`);
    } else if (modal.kind === 'makeup') {
      const roomVal = dialogRoomId.trim();
      const teacherVal = String(form.get('teacherId') ?? '').trim();
      const titleVal = String(form.get('title') ?? '').trim();
      if (!dialogDate || !dialogSlot.trim()) {
        throw new Error('Vui lòng chọn ngày và ca học bù.');
      }
      const res = await createMakeupSession(modal.schedule.id, {
        eventDate: dialogDate,
        timeSlot: dialogSlot.trim(),
        roomId: roomVal ? Number(roomVal) : undefined,
        teacherId: teacherVal ? Number(teacherVal) : undefined,
        title: titleVal || undefined,
        reason,
      });
      setNotice(
        res.message ??
          `Đã xếp buổi học bù ${res.data.scheduleCode} cho ${modal.schedule.scheduleCode}.`,
      );
    }

    setModal(null);
    await onUpdated();
  }

  return (
    <div className="rp-card rp-stack">
      <div className="sc-toolbar">
        <h2>Lịch học đã xếp &amp; điều chỉnh buổi</h2>
        <span className="rp-muted">
          Hiển thị {filteredSchedules.length} / {data.schedules.length} buổi
        </span>
      </div>

      {notice && (
        <p className="rp-alert rp-alert--success" role="status">
          {notice}
        </p>
      )}

      <div className="sc-adj-filters">
        <div className="rp-field">
          <label htmlFor="adj-filter-class">Lọc theo lớp</label>
          <select
            id="adj-filter-class"
            value={classFilter}
            onChange={(e) => setClassFilter(e.target.value)}
          >
            <option value="all">Tất cả lớp</option>
            {data.classes.map((cls) => (
              <option key={cls.id} value={String(cls.id)}>
                {cls.classCode} — {cls.courseTitle}
              </option>
            ))}
          </select>
        </div>

        <div className="rp-field">
          <label htmlFor="adj-filter-status">Lọc theo trạng thái</label>
          <select
            id="adj-filter-status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as 'all' | SessionStatus)}
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="rp-table-wrap">
        <table className="rp-table">
          <thead>
            <tr>
              <th>Lớp</th>
              <th>Buổi học</th>
              <th>Ngày / Ca</th>
              <th>Phòng</th>
              <th>Giáo viên thực dạy</th>
              <th>Trạng thái</th>
              <th>Thao tác</th>
            </tr>
          </thead>
          <tbody>
            {filteredSchedules.length === 0 ? (
              <tr>
                <td colSpan={7} className="rp-muted">
                  Không có buổi học nào phù hợp bộ lọc.
                </td>
              </tr>
            ) : (
              filteredSchedules.map((sch) => {
                const cls = classMap.get(sch.classId);
                const allowEdit = canRescheduleOrCancel(sch);
                const allowSub = canAssignSubstitute(sch);
                const allowMakeup = canCreateMakeup(sch);
                const isMakeup = Boolean(sch.makeupForScheduleCode || sch.makeupForScheduleId);
                const isRescheduled = sch.sessionStatus === 'rescheduled';

                return (
                  <tr key={sch.id}>
                    <td>
                      <code>{sch.classCode ?? cls?.classCode ?? `#${sch.classId}`}</code>
                    </td>
                    <td>
                      <div>
                        <strong>{sch.title}</strong>
                      </div>
                      <code className="rp-muted">{sch.scheduleCode}</code>
                      {(sch.isSubstitute || isMakeup || isRescheduled || Boolean(sch.isLocked)) && (
                        <div className="sc-adj-badges">
                          {sch.isSubstitute && (
                            <span className="sc-adj-badge sc-adj-badge--substitute">Dạy thay</span>
                          )}
                          {isMakeup && (
                            <span className="sc-adj-badge sc-adj-badge--makeup">Học bù</span>
                          )}
                          {isRescheduled && (
                            <span className="sc-adj-badge sc-adj-badge--rescheduled">Đã dời</span>
                          )}
                          {Boolean(sch.isLocked) && (
                            <span className="sc-adj-badge sc-adj-badge--locked">Đã khóa</span>
                          )}
                        </div>
                      )}
                      {sch.makeupForScheduleCode && (
                        <span className="sc-adj-meta">Bù cho {sch.makeupForScheduleCode}</span>
                      )}
                      {sch.replacedByScheduleCode && (
                        <span className="sc-adj-meta">
                          Chuyển sang {sch.replacedByScheduleCode}
                        </span>
                      )}
                    </td>
                    <td>
                      <strong>{sch.eventDate}</strong>
                      <div className="rp-muted">{sch.timeSlot}</div>
                    </td>
                    <td>{sch.location}</td>
                    <td>{formatEffectiveTeacher(sch)}</td>
                    <td>
                      <span className={statusClassName(sch.sessionStatus)}>
                        {formatSessionStatusVi(sch.sessionStatus)}
                      </span>
                    </td>
                    <td>
                      <div className="sc-adj-actions">
                        <SessionLockButton schedule={sch} onUpdated={onUpdated} />
                        {allowEdit && (
                          <button
                            type="button"
                            className="rp-btn rp-btn--outline rp-btn--sm"
                            onClick={() => openModal({ kind: 'reschedule', schedule: sch })}
                          >
                            Dời buổi
                          </button>
                        )}
                        {allowSub && (
                          <button
                            type="button"
                            className="rp-btn rp-btn--outline rp-btn--sm"
                            onClick={() => openModal({ kind: 'substitute', schedule: sch })}
                          >
                            Dạy thay
                          </button>
                        )}
                        {allowEdit && (
                          <button
                            type="button"
                            className="rp-btn rp-btn--danger rp-btn--sm"
                            onClick={() => openModal({ kind: 'cancel', schedule: sch })}
                          >
                            Hủy buổi
                          </button>
                        )}
                        {allowMakeup && (
                          <button
                            type="button"
                            className="rp-btn rp-btn--primary rp-btn--sm"
                            onClick={() => openModal({ kind: 'makeup', schedule: sch })}
                          >
                            Xếp bù
                          </button>
                        )}
                        <button
                          type="button"
                          className="rp-btn rp-btn--outline rp-btn--sm"
                          onClick={() => openModal({ kind: 'history', schedule: sch })}
                        >
                          Lịch sử
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {modal && modal.kind === 'history' && (
        <SessionHistoryDialog schedule={modal.schedule} onClose={() => setModal(null)} />
      )}

      {modal && (modal.kind === 'reschedule' || modal.kind === 'makeup') && (
        <CatalogDialog
          title={modal.kind === 'reschedule' ? 'Dời buổi học' : 'Xếp buổi học bù'}
          onCancel={() => setModal(null)}
          onSave={handleSubmit}
        >
          <p className="rp-muted">
            <code>{modal.schedule.scheduleCode}</code> — {modal.schedule.title} (
            {modal.schedule.eventDate} · {modal.schedule.timeSlot})
          </p>

          <div className="rp-field">
            <label htmlFor="adj-date">
              {modal.kind === 'reschedule' ? 'Ngày học mới *' : 'Ngày học bù *'}
            </label>
            <input
              id="adj-date"
              name="eventDate"
              type="date"
              required
              value={dialogDate}
              onChange={(e) => setDialogDate(e.target.value)}
            />
          </div>

          <ScheduleSlotField
            campusId={activeCampusId}
            date={dialogDate}
            value={dialogSlot}
            onChange={setDialogSlot}
          />

          <div className="rp-field">
            <label htmlFor="adj-room">Phòng học (tùy chọn)</label>
            <select
              id="adj-room"
              name="roomId"
              value={dialogRoomId}
              onChange={(e) => setDialogRoomId(e.target.value)}
            >
              <option value="">Giữ nguyên phòng hiện tại ({modal.schedule.location})</option>
              {rooms.map((room) => (
                <option key={room.id} value={String(room.id)}>
                  {room.roomCode} · {room.campus.name}
                </option>
              ))}
            </select>
            {facilities.error && (
              <small className="rp-muted">Không tải được danh sách phòng học.</small>
            )}
          </div>

          <div className="rp-field">
            <label htmlFor="adj-teacher">Giáo viên (tùy chọn)</label>
            <select
              id="adj-teacher"
              name="teacherId"
              defaultValue={modal.schedule.teacherId ? String(modal.schedule.teacherId) : ''}
            >
              <option value="">Giữ nguyên giáo viên hiện tại</option>
              {data.teachers.map((teacher) => (
                <option key={teacher.id} value={String(teacher.id)}>
                  {teacher.teacherCode} — {teacher.fullName}
                </option>
              ))}
            </select>
          </div>

          <div className="rp-field">
            <label htmlFor="adj-title">Tiêu đề buổi học (tùy chọn)</label>
            <input
              id="adj-title"
              name="title"
              defaultValue={
                modal.kind === 'reschedule' ? modal.schedule.title : `Bù: ${modal.schedule.title}`
              }
              maxLength={200}
            />
          </div>

          <div className="rp-field">
            <label htmlFor="adj-reason">Lý do *</label>
            <textarea
              id="adj-reason"
              name="reason"
              rows={2}
              required
              placeholder="Ghi rõ lý do nội bộ (chỉ Giáo vụ/Admin xem được)"
            />
          </div>
        </CatalogDialog>
      )}

      {modal && modal.kind === 'substitute' && (
        <CatalogDialog
          title="Phân công giáo viên dạy thay"
          onCancel={() => setModal(null)}
          onSave={handleSubmit}
        >
          <p className="rp-muted">
            <code>{modal.schedule.scheduleCode}</code> — {modal.schedule.title} (
            {modal.schedule.eventDate} · {modal.schedule.timeSlot})
          </p>
          <p className="rp-muted">
            Giáo viên hiện tại: <strong>{formatEffectiveTeacher(modal.schedule)}</strong>
          </p>

          <div className="rp-field">
            <label htmlFor="adj-sub-teacher">Giáo viên dạy thay *</label>
            <select id="adj-sub-teacher" name="teacherId" required defaultValue="">
              <option value="">-- Chọn giáo viên --</option>
              {data.teachers.map((teacher) => (
                <option key={teacher.id} value={String(teacher.id)}>
                  {teacher.teacherCode} — {teacher.fullName}
                </option>
              ))}
            </select>
          </div>

          <div className="rp-field">
            <label htmlFor="adj-sub-reason">Lý do dạy thay *</label>
            <textarea
              id="adj-sub-reason"
              name="reason"
              rows={2}
              required
              placeholder="Lý do nội bộ (không hiển thị cho học viên/giáo viên khác)"
            />
          </div>
        </CatalogDialog>
      )}

      {modal && modal.kind === 'cancel' && (
        <CatalogDialog
          title="Xác nhận hủy buổi học"
          confirmLabel="Hủy buổi"
          onCancel={() => setModal(null)}
          onSave={handleSubmit}
        >
          <p>
            Bạn có chắc chắn muốn hủy buổi <code>{modal.schedule.scheduleCode}</code> —{' '}
            <strong>{modal.schedule.title}</strong> ({modal.schedule.eventDate} ·{' '}
            {modal.schedule.timeSlot})?
          </p>
          <div className="rp-field">
            <label htmlFor="adj-cancel-reason">Lý do hủy buổi *</label>
            <textarea
              id="adj-cancel-reason"
              name="reason"
              rows={2}
              required
              placeholder="Ví dụ: Giáo viên nghỉ ốm đột xuất, phòng bảo trì"
            />
          </div>
        </CatalogDialog>
      )}
    </div>
  );
}
