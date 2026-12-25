import { useCallback, useEffect, useState } from 'react';
import { HttpClientError } from '@/shared/services';
import { confirmStaffTimesheet, fetchStaffTimesheets } from '../services/timesheets';
import type {
  StaffTimesheetRow,
  StaffTimesheetsData,
  TimesheetAttendanceStatus,
  TimesheetWorkflowStatus,
} from '../types/timesheets';

const STATUS_META: Record<TimesheetWorkflowStatus, { label: string; cls: string }> = {
  submitted: { label: 'GV đã check-in', cls: 'rp-status--warn' },
  confirmed: { label: 'Đã xác nhận (chờ Admin)', cls: 'rp-status--info' },
  approved: { label: 'Đã duyệt chốt', cls: 'rp-status--ok' },
  rejected: { label: 'Bị từ chối', cls: 'rp-status--danger' },
};

type RowDraft = {
  attendanceStatus: TimesheetAttendanceStatus;
  taughtMinutes: string;
  note: string;
};

function buildDrafts(rows: StaffTimesheetRow[]): Record<number, RowDraft> {
  const next: Record<number, RowDraft> = {};
  for (const r of rows) {
    const isInactive = r.sessionStatus === 'cancelled' || r.sessionStatus === 'rescheduled';
    const att: TimesheetAttendanceStatus =
      r.attendanceStatus ?? (isInactive ? 'absent' : 'present');
    const mins =
      r.taughtMinutes !== null
        ? String(r.taughtMinutes)
        : String(isInactive || att === 'absent' ? 0 : r.scheduledMinutes);
    next[r.scheduleId] = {
      attendanceStatus: att,
      taughtMinutes: mins,
      note: r.note ?? '',
    };
  }
  return next;
}

export function StaffTimesheetsPanel({ canWrite }: { canWrite: boolean }) {
  const [data, setData] = useState<StaffTimesheetsData | null>(null);
  const [drafts, setDrafts] = useState<Record<number, RowDraft>>({});
  const [statusFilter, setStatusFilter] = useState('');
  const [teacherFilter, setTeacherFilter] = useState<number>(0);
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchStaffTimesheets({
        status: statusFilter || undefined,
        teacherId: teacherFilter || undefined,
      });
      setData(res);
      setDrafts(buildDrafts(res.rows));
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Không tải được bảng chấm công GV.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, teacherFilter]);

  useEffect(() => {
    let cancelled = false;
    void fetchStaffTimesheets({
      status: statusFilter || undefined,
      teacherId: teacherFilter || undefined,
    })
      .then((res) => {
        if (!cancelled) {
          setData(res);
          setDrafts(buildDrafts(res.rows));
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof HttpClientError ? err.message : 'Không tải được bảng chấm công GV.',
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [statusFilter, teacherFilter]);

  const handleConfirm = async (row: StaffTimesheetRow) => {
    if (!canWrite || savingId !== null) return;
    const draft = drafts[row.scheduleId];
    if (!draft) return;
    const minutes = draft.attendanceStatus === 'absent' ? 0 : Number(draft.taughtMinutes);
    if (!Number.isInteger(minutes) || minutes < 0 || minutes > 1440) {
      setError('Số phút thực dạy phải là số nguyên từ 0 đến 1440.');
      return;
    }
    setNotice(null);
    setError(null);
    setSavingId(row.scheduleId);
    try {
      const msg = await confirmStaffTimesheet({
        scheduleId: row.scheduleId,
        attendanceStatus: draft.attendanceStatus,
        taughtMinutes: minutes,
        note: draft.note,
      });
      setNotice(msg);
      await load();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Xác nhận công giáo viên thất bại.');
    } finally {
      setSavingId(null);
    }
  };

  return (
    <div className="rp-stack">
      {error && (
        <p className="rp-alert rp-alert--error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="rp-alert rp-alert--success" role="status">
          {notice}
        </p>
      )}

      <div className="rp-card rp-stack">
        <div className="rp-card__head" style={{ marginBottom: 0 }}>
          <div>
            <h2>Chấm công &amp; đối soát giáo viên</h2>
            <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
              {canWrite
                ? 'Giáo vụ xác nhận giáo viên thực dạy (có mặt / trễ / vắng) và số phút thực tế rồi gửi Admin duyệt chốt.'
                : 'Chế độ chỉ xem. Theo nguyên tắc Maker-Checker, chỉ Giáo vụ xác nhận công và Admin duyệt chốt tại cổng /admin.'}
            </p>
          </div>
          <div className="rp-row-actions">
            <select
              className="rp-select-inline"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="">Tất cả trạng thái</option>
              <option value="submitted">GV đã check-in</option>
              <option value="confirmed">Đã xác nhận (chờ Admin)</option>
              <option value="approved">Đã duyệt chốt</option>
              <option value="rejected">Bị từ chối</option>
            </select>
            <select
              className="rp-select-inline"
              value={teacherFilter}
              onChange={(e) => setTeacherFilter(Number(e.target.value))}
            >
              <option value={0}>Tất cả giáo viên</option>
              {data?.teachers.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.teacherCode} — {t.fullName}
                </option>
              ))}
            </select>
          </div>
        </div>

        {loading ? (
          <p className="rp-muted" role="status">
            Đang tải danh sách buổi dạy...
          </p>
        ) : !data || data.rows.length === 0 ? (
          <div className="rp-empty-box">Không có buổi học nào khớp bộ lọc.</div>
        ) : (
          <div className="rp-table-wrap">
            <table className="rp-table">
              <thead>
                <tr>
                  <th>Lớp / Buổi</th>
                  <th>Ngày / Ca</th>
                  <th>GV thực dạy</th>
                  <th>Điểm danh</th>
                  <th>Phút thực dạy</th>
                  <th>Ghi chú</th>
                  <th>Trạng thái</th>
                  {canWrite && <th>Xử lý</th>}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row) => {
                  const draft = drafts[row.scheduleId];
                  const isApproved = row.timesheetStatus === 'approved';
                  const isInactive =
                    row.sessionStatus === 'cancelled' || row.sessionStatus === 'rescheduled';
                  const statusMeta = row.timesheetStatus ? STATUS_META[row.timesheetStatus] : null;
                  return (
                    <tr key={row.scheduleId}>
                      <td>
                        <code>{row.classCode}</code>
                        <div>{row.title}</div>
                        {isInactive && <span className="rp-muted">Buổi hủy/dời (0 phút)</span>}
                      </td>
                      <td>
                        <strong>{row.eventDate}</strong>
                        <div className="rp-muted">{row.timeSlot}</div>
                      </td>
                      <td>
                        <strong>{row.teacherName ?? 'Chưa phân công'}</strong>
                        {row.isSubstitute && <div className="rp-muted">Dạy thay</div>}
                      </td>
                      <td>
                        <select
                          className="rp-select-inline"
                          disabled={!canWrite || isApproved || !draft}
                          value={draft?.attendanceStatus ?? 'present'}
                          onChange={(e) => {
                            const nextAtt = e.target.value as TimesheetAttendanceStatus;
                            setDrafts((prev) => ({
                              ...prev,
                              [row.scheduleId]: {
                                ...prev[row.scheduleId],
                                attendanceStatus: nextAtt,
                                taughtMinutes:
                                  nextAtt === 'absent'
                                    ? '0'
                                    : String(
                                        row.scheduledMinutes || prev[row.scheduleId].taughtMinutes,
                                      ),
                              },
                            }));
                          }}
                        >
                          <option value="present">Có mặt</option>
                          <option value="late">Đi trễ</option>
                          <option value="absent">Vắng</option>
                        </select>
                      </td>
                      <td>
                        <input
                          type="number"
                          min={0}
                          max={1440}
                          style={{ width: '84px' }}
                          disabled={
                            !canWrite ||
                            isApproved ||
                            isInactive ||
                            !draft ||
                            draft.attendanceStatus === 'absent'
                          }
                          value={draft?.taughtMinutes ?? '0'}
                          onChange={(e) =>
                            setDrafts((prev) => ({
                              ...prev,
                              [row.scheduleId]: {
                                ...prev[row.scheduleId],
                                taughtMinutes: e.target.value,
                              },
                            }))
                          }
                        />
                      </td>
                      <td>
                        <input
                          type="text"
                          maxLength={255}
                          placeholder="Ghi chú đối soát"
                          disabled={!canWrite || isApproved || !draft}
                          value={draft?.note ?? ''}
                          onChange={(e) =>
                            setDrafts((prev) => ({
                              ...prev,
                              [row.scheduleId]: {
                                ...prev[row.scheduleId],
                                note: e.target.value,
                              },
                            }))
                          }
                        />
                      </td>
                      <td>
                        {statusMeta ? (
                          <span className={`rp-status ${statusMeta.cls}`}>{statusMeta.label}</span>
                        ) : (
                          <span className="rp-muted">Chưa chấm</span>
                        )}
                        {row.decisionReason && (
                          <div className="rp-muted">Từ chối: {row.decisionReason}</div>
                        )}
                      </td>
                      {canWrite && (
                        <td>
                          {isApproved ? (
                            <span className="rp-muted">Đã chốt</span>
                          ) : (
                            <button
                              type="button"
                              className="rp-btn rp-btn--primary rp-btn--sm"
                              disabled={savingId !== null || row.teacherId === null}
                              onClick={() => void handleConfirm(row)}
                            >
                              {savingId === row.scheduleId ? 'Đang lưu...' : 'Xác nhận công'}
                            </button>
                          )}
                        </td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
