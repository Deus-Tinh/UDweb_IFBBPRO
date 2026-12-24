import { useCallback, useEffect, useState } from 'react';
import { HttpClientError } from '@/shared/services';
import { fetchTeacherTimesheets, submitTeacherTimesheetCheckIn } from '../services/timesheets';
import type {
  TeacherTimesheetsData,
  TimesheetAttendanceStatus,
  TimesheetWorkflowStatus,
} from '../types/timesheets';

const ATT_LABELS: Record<TimesheetAttendanceStatus, string> = {
  present: 'Có mặt',
  late: 'Đi trễ',
  absent: 'Vắng',
};

const STATUS_META: Record<TimesheetWorkflowStatus, { label: string; cls: string }> = {
  submitted: { label: 'Đã check-in (chờ GVụ)', cls: 'rp-status--warn' },
  confirmed: { label: 'GVụ xác nhận (chờ Admin)', cls: 'rp-status--info' },
  approved: { label: 'Đã duyệt chốt', cls: 'rp-status--ok' },
  rejected: { label: 'Bị từ chối', cls: 'rp-status--danger' },
};

export function TeacherTimesheetsPanel() {
  const [data, setData] = useState<TeacherTimesheetsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [submittingId, setSubmittingId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await fetchTeacherTimesheets());
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Không tải được bảng công cá nhân.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void fetchTeacherTimesheets()
      .then((res) => {
        if (!cancelled) {
          setData(res);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof HttpClientError ? err.message : 'Không tải được bảng công cá nhân.',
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
  }, []);

  const handleCheckIn = async (scheduleId: number) => {
    if (submittingId !== null) return;
    setNotice(null);
    setError(null);
    setSubmittingId(scheduleId);
    try {
      const msg = await submitTeacherTimesheetCheckIn(scheduleId);
      setNotice(msg);
      await load();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Check-in giảng dạy thất bại.');
    } finally {
      setSubmittingId(null);
    }
  };

  if (loading) {
    return (
      <div className="rp-card" role="status">
        Đang tải bảng chấm công cá nhân...
      </div>
    );
  }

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

      {data && (
        <div className="rp-three-col">
          <div className="rp-card">
            <div className="rp-muted">Giờ đã duyệt chốt</div>
            <strong style={{ fontSize: '1.35rem' }}>
              {data.summary.totalApprovedMinutes} phút
            </strong>
            <div className="rp-muted">{data.summary.countApproved} buổi đã duyệt</div>
          </div>
          <div className="rp-card">
            <div className="rp-muted">Chờ Admin duyệt</div>
            <strong style={{ fontSize: '1.35rem' }}>
              {data.summary.totalConfirmedMinutes} phút
            </strong>
          </div>
          <div className="rp-card">
            <div className="rp-muted">Đã check-in (chờ GVụ)</div>
            <strong style={{ fontSize: '1.35rem' }}>
              {data.summary.totalSubmittedMinutes} phút
            </strong>
            <div className="rp-muted">{data.summary.countPending} buổi đang chờ xử lý</div>
          </div>
        </div>
      )}

      <div className="rp-card rp-stack">
        <div className="rp-card__head" style={{ marginBottom: 0 }}>
          <div>
            <h2>Chấm công giảng dạy của tôi</h2>
            <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
              Check-in mở từ trước giờ học 30 phút. Sau khi gửi, Giáo vụ sẽ đối soát xác nhận và
              Admin duyệt chốt bảng công.
            </p>
          </div>
          <button
            type="button"
            className="rp-btn rp-btn--outline rp-btn--sm"
            onClick={() => void load()}
          >
            Tải lại
          </button>
        </div>

        {!data || data.sessions.length === 0 ? (
          <div className="rp-empty-box">Chưa có buổi dạy nào được phân công cho bạn.</div>
        ) : (
          <div className="rp-table-wrap">
            <table className="rp-table">
              <thead>
                <tr>
                  <th>Lớp</th>
                  <th>Buổi học</th>
                  <th>Ngày / Ca</th>
                  <th>Thời lượng</th>
                  <th>Điểm danh GV</th>
                  <th>Trạng thái công</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {data.sessions.map((row) => {
                  const statusMeta = row.timesheetStatus ? STATUS_META[row.timesheetStatus] : null;
                  return (
                    <tr key={row.scheduleId}>
                      <td>
                        <code>{row.classCode}</code>
                        {row.isSubstitute && <div className="rp-muted">Dạy thay</div>}
                      </td>
                      <td>
                        <div>{row.title}</div>
                        {row.decisionReason && (
                          <div className="rp-muted">Lý do từ chối: {row.decisionReason}</div>
                        )}
                      </td>
                      <td>
                        <strong>{row.eventDate}</strong> — {row.timeSlot}
                      </td>
                      <td>
                        {row.taughtMinutes !== null
                          ? `${row.taughtMinutes} phút`
                          : `${row.scheduledMinutes} phút (dự kiến)`}
                      </td>
                      <td>{row.attendanceStatus ? ATT_LABELS[row.attendanceStatus] : '—'}</td>
                      <td>
                        {statusMeta ? (
                          <span className={`rp-status ${statusMeta.cls}`}>{statusMeta.label}</span>
                        ) : (
                          <span className="rp-muted">Chưa check-in</span>
                        )}
                      </td>
                      <td>
                        {row.canCheckInTeaching ? (
                          <button
                            type="button"
                            className="rp-btn rp-btn--primary rp-btn--sm"
                            disabled={submittingId !== null}
                            onClick={() => void handleCheckIn(row.scheduleId)}
                          >
                            {submittingId === row.scheduleId
                              ? 'Đang gửi...'
                              : row.timesheetStatus === 'rejected'
                                ? 'Gửi lại check-in'
                                : 'Check-in giảng dạy'}
                          </button>
                        ) : (
                          <span className="rp-muted">
                            {row.timesheetStatus
                              ? 'Đã ghi nhận'
                              : row.sessionStatus === 'cancelled' ||
                                  row.sessionStatus === 'rescheduled'
                                ? 'Buổi hủy/dời'
                                : row.isLocked
                                  ? 'Đã khóa'
                                  : 'Chưa đến giờ'}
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
