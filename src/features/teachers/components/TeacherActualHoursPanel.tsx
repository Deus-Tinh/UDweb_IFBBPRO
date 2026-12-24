import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  decideTeacherTimesheet,
  fetchTeacherHoursSummary,
  fetchTeacherTimesheets,
  submitScheduleTimesheet,
} from '../services/teacherTimesheetsApi';
import type {
  TeacherHoursSummaryResponse,
  TeacherTimesheetListResponse,
  TimesheetStatus,
} from '../types/teacherTimesheets.types';

const STATUS_LABELS: Record<TimesheetStatus, string> = {
  draft: 'Nháp',
  submitted: 'Chờ duyệt công',
  approved: 'Đã duyệt công',
  rejected: 'Cần bổ sung',
};

export interface TeacherTimesheetScheduleOption {
  id: number;
  scheduleCode: string;
  title: string;
  eventDate: string;
  timeSlot: string;
  sessionStatus?: string;
}

export interface TeacherActualHoursPanelProps {
  mode: 'teacher' | 'staff';
  schedules?: TeacherTimesheetScheduleOption[];
  onDataChanged?: () => void;
}

export function TeacherActualHoursPanel({
  mode,
  schedules = [],
  onDataChanged,
}: TeacherActualHoursPanelProps) {
  const [statusFilter, setStatusFilter] = useState<TimesheetStatus | 'all'>('all');
  const [listData, setListData] = useState<TeacherTimesheetListResponse | null>(null);
  const [summaryData, setSummaryData] = useState<TeacherHoursSummaryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [reloadTick, setReloadTick] = useState(0);

  const [selectedScheduleId, setSelectedScheduleId] = useState<string>('');
  const [checkInAt, setCheckInAt] = useState('2026-12-23T18:00');
  const [checkOutAt, setCheckOutAt] = useState('2026-12-23T19:30');
  const [teacherNote, setTeacherNote] = useState('');
  const [reviewNotes, setReviewNotes] = useState<Record<number, string>>({});

  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchTeacherTimesheets({ status: statusFilter }), fetchTeacherHoursSummary()])
      .then(([tsRes, sumRes]) => {
        if (cancelled) return;
        setListData(tsRes);
        setSummaryData(sumRes);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError
            ? err.message
            : 'Không tải được dữ liệu chấm công giờ dạy.',
        );
      });
    return () => {
      cancelled = true;
    };
  }, [statusFilter, reloadTick]);

  const activeSchedules = schedules.filter(
    (s) => s.sessionStatus !== 'cancelled' && s.sessionStatus !== 'rescheduled',
  );

  const handleSubmitTimesheet = async (e: FormEvent) => {
    e.preventDefault();
    const sid = Number(selectedScheduleId);
    if (!sid) {
      setError('Vui lòng chọn buổi học để ghi giờ vào / ra.');
      return;
    }
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await submitScheduleTimesheet(sid, {
        checkInAt: checkInAt.replace('T', ' '),
        checkOutAt: checkOutAt.replace('T', ' '),
        teacherNote: teacherNote || undefined,
      });
      setNotice(res.message);
      setTeacherNote('');
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể ghi nhận giờ thực dạy.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDecision = async (timesheetId: number, decision: 'approved' | 'rejected') => {
    const note = (reviewNotes[timesheetId] ?? '').trim();
    if (decision === 'rejected' && note.length < 5) {
      setError('Vui lòng nhập lý do từ chối chấm công (tối thiểu 5 ký tự).');
      return;
    }
    setError(null);
    setNotice(null);
    try {
      const res = await decideTeacherTimesheet(timesheetId, {
        decision,
        reviewNote: note || undefined,
      });
      setNotice(res.message);
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể xử lý bản chấm công.');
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

      {mode === 'teacher' && (
        <div className="rp-card rp-stack">
          <h2>Ghi giờ vào / ra lớp thực tế (LH12)</h2>
          <p className="rp-muted">
            Chỉ giáo viên trực tiếp đứng lớp (GV chính hoặc GV dạy thay) ghi giờ vào/ra. Giáo vụ sẽ
            đối chiếu với Sổ đầu bài (KQ02) để duyệt công. Giờ dạy tách biệt hoàn toàn khỏi điểm
            danh học viên và nghỉ phép.
          </p>
          <form className="rp-form" onSubmit={(e) => void handleSubmitTimesheet(e)}>
            <div className="rp-field">
              <label htmlFor="lh12-schedule">Buổi học đã dạy *</label>
              <select
                id="lh12-schedule"
                value={selectedScheduleId}
                onChange={(e) => setSelectedScheduleId(e.target.value)}
                required
              >
                <option value="">-- Chọn buổi học thực dạy --</option>
                {activeSchedules.map((sch) => (
                  <option key={sch.id} value={sch.id}>
                    {sch.scheduleCode} • {sch.eventDate} ({sch.timeSlot}) — {sch.title}
                  </option>
                ))}
              </select>
            </div>
            <div className="rp-form-grid">
              <div className="rp-field">
                <label htmlFor="lh12-in">Giờ vào lớp thực tế *</label>
                <input
                  id="lh12-in"
                  type="datetime-local"
                  value={checkInAt}
                  onChange={(e) => setCheckInAt(e.target.value)}
                  required
                />
              </div>
              <div className="rp-field">
                <label htmlFor="lh12-out">Giờ ra lớp thực tế *</label>
                <input
                  id="lh12-out"
                  type="datetime-local"
                  value={checkOutAt}
                  onChange={(e) => setCheckOutAt(e.target.value)}
                  required
                />
              </div>
            </div>
            <div className="rp-field">
              <label htmlFor="lh12-note">Ghi chú chấm công</label>
              <input
                id="lh12-note"
                value={teacherNote}
                onChange={(e) => setTeacherNote(e.target.value)}
                placeholder="VD: Dạy thay cô Lan, hoàn thành đủ 90 phút và đã ghi sổ đầu bài"
              />
            </div>
            <button type="submit" className="rp-btn rp-btn--primary" disabled={submitting}>
              {submitting ? 'Đang gửi...' : 'Gửi chấm công giờ thực dạy'}
            </button>
          </form>
        </div>
      )}

      {summaryData && summaryData.items.length > 0 && (
        <div className="rp-card rp-stack">
          <h3>
            Tổng hợp giờ thực dạy đã duyệt (LH12) — Tổng:{' '}
            <code>{summaryData.totalApprovedMinutes} phút</code> ({summaryData.totalApprovedHours}{' '}
            giờ)
          </h3>
          <div className="rp-table-wrap">
            <table className="rp-table">
              <thead>
                <tr>
                  <th>Giảng viên</th>
                  <th>Buổi đã duyệt / Chờ duyệt</th>
                  <th>Giờ dạy chính (phút)</th>
                  <th>Giờ dạy thay (phút)</th>
                  <th>Tổng giờ thực dạy</th>
                </tr>
              </thead>
              <tbody>
                {summaryData.items.map((row) => (
                  <tr key={row.teacherId}>
                    <td>
                      <code>{row.teacherCode}</code> — <strong>{row.teacherName}</strong>
                    </td>
                    <td>
                      {row.approvedSessionsCount} duyệt · {row.pendingSessionsCount} chờ
                    </td>
                    <td>{row.primaryMinutes} phút</td>
                    <td>{row.substituteMinutes} phút</td>
                    <td>
                      <strong>
                        {row.totalApprovedMinutes} phút ({row.totalApprovedHours}h)
                      </strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="rp-card rp-stack">
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 12,
          }}
        >
          <div>
            <h2>
              {mode === 'staff'
                ? 'Đối chiếu & Duyệt công giảng dạy (LH12 · Quy tắc 14)'
                : 'Bảng chấm công các buổi đã gửi'}
            </h2>
            {listData && (
              <p className="rp-muted">
                Chờ duyệt: <strong>{listData.summary.submittedCount}</strong> · Đã duyệt:{' '}
                <strong>{listData.summary.approvedCount}</strong> · Từ chối:{' '}
                <strong>{listData.summary.rejectedCount}</strong> · Tổng phút đã duyệt:{' '}
                <strong>{listData.summary.totalApprovedMinutes} phút</strong>
              </p>
            )}
          </div>
          <select
            aria-label="Lọc trạng thái chấm công"
            className="rp-select-inline"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as TimesheetStatus | 'all')}
          >
            <option value="all">Tất cả trạng thái</option>
            <option value="submitted">Chờ duyệt công</option>
            <option value="approved">Đã duyệt công</option>
            <option value="rejected">Cần bổ sung</option>
          </select>
        </div>

        {!listData ? (
          <p className="rp-muted">Đang tải danh sách chấm công...</p>
        ) : listData.items.length === 0 ? (
          <p className="rp-muted">Chưa có bản chấm công nào theo bộ lọc hiện tại.</p>
        ) : (
          <div className="rp-table-wrap">
            <table className="rp-table">
              <thead>
                <tr>
                  <th>Buổi học &amp; Người thực dạy</th>
                  <th>Giờ vào / ra &amp; Phút dạy</th>
                  <th>Đối chiếu Sổ đầu bài (KQ02)</th>
                  <th>Trạng thái</th>
                  {mode === 'staff' && <th>Duyệt công</th>}
                </tr>
              </thead>
              <tbody>
                {listData.items.map((ts) => (
                  <tr key={ts.id}>
                    <td>
                      <code>{ts.classCode}</code> · <code>{ts.scheduleCode}</code>
                      <div>
                        <strong>{ts.teacherName}</strong> (
                        {ts.assignmentRole === 'substitute' ? 'Dạy thay' : 'GV chính'})
                      </div>
                      <div className="rp-muted">
                        {ts.eventDate} • {ts.timeSlot}
                      </div>
                    </td>
                    <td>
                      <div>
                        {ts.checkInAt} → {ts.checkOutAt}
                      </div>
                      <div>
                        <strong>{ts.taughtMinutes} phút</strong> (lịch: {ts.scheduledMinutes} phút)
                      </div>
                      {ts.teacherNote && <div className="rp-muted">{ts.teacherNote}</div>}
                    </td>
                    <td>
                      {ts.hasSessionLog ? (
                        <span className="rp-status rp-status--ok">
                          Có sổ đầu bài: {ts.sessionLogTopic}
                        </span>
                      ) : (
                        <span className="rp-status rp-status--absent_unexcused">
                          Thiếu sổ đầu bài (Chưa đủ điều kiện duyệt)
                        </span>
                      )}
                    </td>
                    <td>
                      <span
                        className={`rp-status ${
                          ts.status === 'approved'
                            ? 'rp-status--ok'
                            : ts.status === 'submitted'
                              ? 'rp-status--late'
                              : 'rp-status--absent_unexcused'
                        }`}
                      >
                        {STATUS_LABELS[ts.status]}
                      </span>
                      {ts.reviewNote && <div className="rp-muted">{ts.reviewNote}</div>}
                    </td>
                    {mode === 'staff' && (
                      <td>
                        {ts.status === 'submitted' ? (
                          <div className="rp-stack">
                            <input
                              type="text"
                              placeholder="Ghi chú duyệt / lý do từ chối..."
                              value={reviewNotes[ts.id] ?? ''}
                              onChange={(e) =>
                                setReviewNotes((prev) => ({ ...prev, [ts.id]: e.target.value }))
                              }
                            />
                            <button
                              type="button"
                              className="rp-btn rp-btn--primary rp-btn--sm"
                              onClick={() => void handleDecision(ts.id, 'approved')}
                            >
                              Duyệt công ({ts.taughtMinutes}p)
                            </button>
                            <button
                              type="button"
                              className="rp-btn rp-btn--danger rp-btn--sm"
                              onClick={() => void handleDecision(ts.id, 'rejected')}
                            >
                              Từ chối
                            </button>
                          </div>
                        ) : (
                          <span className="rp-muted">
                            {ts.reviewedByName ? `Đã xử lý bởi ${ts.reviewedByName}` : '—'}
                          </span>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
