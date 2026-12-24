import { useCallback, useEffect, useState } from 'react';
import { HttpClientError } from '@/shared/services';
import { decideAdminTimesheet, fetchAdminTimesheets } from '../services/timesheets';
import type {
  AdminTimesheetsData,
  TimesheetAttendanceStatus,
  TimesheetWorkflowStatus,
} from '../types/timesheets';

const ATT_LABELS: Record<TimesheetAttendanceStatus, string> = {
  present: 'Có mặt',
  late: 'Đi trễ',
  absent: 'Vắng',
};

const STATUS_META: Record<TimesheetWorkflowStatus, { label: string; cls: string }> = {
  submitted: { label: 'Chờ GVụ xác nhận', cls: 'rbac-status--pending' },
  confirmed: { label: 'Chờ Admin duyệt', cls: 'rbac-status--pending' },
  approved: { label: 'Đã duyệt chốt', cls: 'rbac-status--approved' },
  rejected: { label: 'Đã từ chối', cls: 'rbac-status--rejected' },
};

export function AdminTimesheetsPanel() {
  const [data, setData] = useState<AdminTimesheetsData | null>(null);
  const [reasonDrafts, setReasonDrafts] = useState<Record<number, string>>({});
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [decidingId, setDecidingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await fetchAdminTimesheets({ status: statusFilter || undefined }));
    } catch (err) {
      setError(
        err instanceof HttpClientError ? err.message : 'Không tải được bảng công giáo viên.',
      );
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    let cancelled = false;
    void fetchAdminTimesheets({ status: statusFilter || undefined })
      .then((res) => {
        if (!cancelled) {
          setData(res);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof HttpClientError ? err.message : 'Không tải được bảng công giáo viên.',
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
  }, [statusFilter]);

  const handleDecision = async (timesheetId: number, decision: 'approved' | 'rejected') => {
    if (decidingId !== null) return;
    const reason = (reasonDrafts[timesheetId] ?? '').trim();
    if (decision === 'rejected' && reason === '') {
      setError('Vui lòng nhập lý do trước khi từ chối bảng công.');
      return;
    }
    setNotice(null);
    setError(null);
    setDecidingId(timesheetId);
    try {
      const msg = await decideAdminTimesheet(timesheetId, decision, reason);
      setNotice(msg);
      await load();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Xử lý duyệt công thất bại.');
    } finally {
      setDecidingId(null);
    }
  };

  return (
    <div className="rbac-stack">
      {error && (
        <p className="rbac-alert rbac-alert--error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="rbac-alert rbac-alert--success" role="status">
          {notice}
        </p>
      )}

      {data && data.teacherTotals.length > 0 && (
        <div className="rbac-card">
          <h2>Tổng hợp giờ dạy theo giáo viên</h2>
          <div className="rbac-table-wrap">
            <table className="rbac-table">
              <thead>
                <tr>
                  <th>Mã GV</th>
                  <th>Giáo viên</th>
                  <th>Đã duyệt</th>
                  <th>Chờ duyệt</th>
                  <th>GV check-in</th>
                  <th>Có mặt / Trễ / Vắng</th>
                </tr>
              </thead>
              <tbody>
                {data.teacherTotals.map((t) => (
                  <tr key={t.teacherId}>
                    <td>
                      <code>{t.teacherCode}</code>
                    </td>
                    <td>{t.teacherName}</td>
                    <td>
                      <strong>{t.approvedMinutes} phút</strong>
                    </td>
                    <td>{t.confirmedMinutes} phút</td>
                    <td>{t.submittedMinutes} phút</td>
                    <td>
                      {t.presentCount} / {t.lateCount} / {t.absentCount}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="rbac-card">
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: '0.75rem',
            marginBottom: '0.75rem',
            flexWrap: 'wrap',
          }}
        >
          <h2>Duyệt bảng chấm công giáo viên</h2>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">Tất cả trạng thái</option>
            <option value="confirmed">Chờ Admin duyệt</option>
            <option value="submitted">Chờ Giáo vụ xác nhận</option>
            <option value="approved">Đã duyệt chốt</option>
            <option value="rejected">Đã từ chối</option>
          </select>
        </div>

        {loading ? (
          <p className="rbac-muted" role="status">
            Đang tải bảng chấm công...
          </p>
        ) : !data || data.rows.length === 0 ? (
          <p className="rbac-muted">Chưa có bản ghi chấm công giáo viên nào.</p>
        ) : (
          <div className="rbac-table-wrap">
            <table className="rbac-table">
              <thead>
                <tr>
                  <th>Lớp / Buổi</th>
                  <th>Ngày / Ca</th>
                  <th>Giáo viên</th>
                  <th>Điểm danh</th>
                  <th>Số phút</th>
                  <th>Trạng thái</th>
                  <th>Xử lý (Admin)</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row) => {
                  const meta = STATUS_META[row.status];
                  const canDecide = row.status === 'confirmed';
                  return (
                    <tr key={row.id}>
                      <td>
                        <code>{row.classCode}</code>
                        <div>{row.title}</div>
                      </td>
                      <td>
                        <strong>{row.eventDate}</strong>
                        <div className="rbac-muted">{row.timeSlot}</div>
                      </td>
                      <td>
                        <strong>{row.teacherName}</strong>
                        <div className="rbac-muted">{row.teacherCode}</div>
                      </td>
                      <td>{ATT_LABELS[row.attendanceStatus]}</td>
                      <td>
                        <strong>{row.taughtMinutes} phút</strong>
                      </td>
                      <td>
                        <span className={`rbac-status ${meta.cls}`}>{meta.label}</span>
                        {row.decisionReason && (
                          <div className="rbac-muted">Lý do: {row.decisionReason}</div>
                        )}
                      </td>
                      <td>
                        {canDecide ? (
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                            <input
                              type="text"
                              maxLength={255}
                              placeholder="Lý do (bắt buộc nếu từ chối)"
                              value={reasonDrafts[row.id] ?? ''}
                              onChange={(e) =>
                                setReasonDrafts((prev) => ({ ...prev, [row.id]: e.target.value }))
                              }
                            />
                            <div style={{ display: 'flex', gap: '0.35rem' }}>
                              <button
                                type="button"
                                className="rbac-btn rbac-btn--primary rbac-btn--sm"
                                disabled={decidingId !== null}
                                onClick={() => void handleDecision(row.id, 'approved')}
                              >
                                Duyệt chốt
                              </button>
                              <button
                                type="button"
                                className="rbac-btn rbac-btn--danger rbac-btn--sm"
                                disabled={decidingId !== null}
                                onClick={() => void handleDecision(row.id, 'rejected')}
                              >
                                Từ chối
                              </button>
                            </div>
                          </div>
                        ) : (
                          <span className="rbac-muted">
                            {row.status === 'approved'
                              ? `Chốt bởi ${row.approvedByName ?? 'Admin'}`
                              : '—'}
                          </span>
                        )}
                      </td>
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
