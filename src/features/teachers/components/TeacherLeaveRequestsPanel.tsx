import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  cancelTeacherLeave,
  createTeacherLeave,
  decideTeacherLeave,
  fetchTeacherLeaves,
} from '../services/teacherLeavesApi';
import type {
  TeacherLeaveListResponse,
  TeacherLeaveStatus,
  TeacherLeaveType,
} from '../types/teacherLeaves.types';

const LEAVE_TYPE_LABELS: Record<TeacherLeaveType, string> = {
  personal: 'Việc cá nhân',
  sick: 'Nghỉ ốm',
  annual: 'Phép năm',
  emergency: 'Nghỉ đột xuất',
  other: 'Lý do khác',
};

const LEAVE_STATUS_LABELS: Record<TeacherLeaveStatus, string> = {
  pending: 'Chờ duyệt',
  approved: 'Đã duyệt',
  rejected: 'Đã từ chối',
  cancelled: 'Đã hủy',
};

export interface TeacherLeaveRequestsPanelProps {
  mode: 'teacher' | 'staff';
  onDataChanged?: () => void;
}

export function TeacherLeaveRequestsPanel({ mode, onDataChanged }: TeacherLeaveRequestsPanelProps) {
  const [statusFilter, setStatusFilter] = useState<TeacherLeaveStatus | 'all'>('all');
  const [data, setData] = useState<TeacherLeaveListResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [reloadTick, setReloadTick] = useState(0);

  const [form, setForm] = useState({
    leaveType: 'personal' as TeacherLeaveType,
    startAt: '2026-12-26T08:00',
    endAt: '2026-12-28T21:00',
    reason: '',
  });
  const [reviewNotes, setReviewNotes] = useState<Record<number, string>>({});

  useEffect(() => {
    let cancelled = false;
    fetchTeacherLeaves({ status: statusFilter })
      .then((res) => {
        if (cancelled) return;
        setData(res);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError
            ? err.message
            : 'Không tải được danh sách đơn xin nghỉ dạy.',
        );
      });
    return () => {
      cancelled = true;
    };
  }, [statusFilter, reloadTick]);

  const handleSubmitLeave = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await createTeacherLeave({
        leaveType: form.leaveType,
        startAt: form.startAt.replace('T', ' '),
        endAt: form.endAt.replace('T', ' '),
        reason: form.reason,
      });
      setNotice(
        `${res.message} Phát hiện ${res.data.impactSummary.totalAffected} buổi dạy bị ảnh hưởng` +
          (res.data.impactSummary.lockedCount > 0
            ? ` (gồm ${res.data.impactSummary.lockedCount} buổi đã khóa cần báo Admin).`
            : '.'),
      );
      setForm((prev) => ({ ...prev, reason: '' }));
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể gửi đơn xin nghỉ dạy.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDecision = async (leaveId: number, decision: 'approved' | 'rejected') => {
    const note = (reviewNotes[leaveId] ?? '').trim();
    if (decision === 'rejected' && note.length < 5) {
      setError('Vui lòng nhập lý do từ chối tối thiểu 5 ký tự.');
      return;
    }
    setError(null);
    setNotice(null);
    try {
      const res = await decideTeacherLeave(leaveId, { decision, reviewNote: note || undefined });
      setNotice(res.message);
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể xử lý đơn xin nghỉ dạy.');
    }
  };

  const handleCancel = async (leaveId: number) => {
    setError(null);
    setNotice(null);
    try {
      const res = await cancelTeacherLeave(leaveId, reviewNotes[leaveId]);
      setNotice(res.message);
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể hủy đơn xin nghỉ dạy.');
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
          <h2>Gửi đơn xin nghỉ dạy (LH09)</h2>
          <p className="rp-muted">
            Hệ thống sẽ tự động rà soát các buổi học bạn đang phụ trách trong khoảng nghỉ. Sau khi
            Giáo vụ duyệt, mọi phân công mới trùng thời gian nghỉ sẽ tự động bị chặn.
          </p>
          <form className="rp-form" onSubmit={(e) => void handleSubmitLeave(e)}>
            <div className="rp-form-grid">
              <div className="rp-field">
                <label htmlFor="lh09-type">Loại nghỉ dạy</label>
                <select
                  id="lh09-type"
                  value={form.leaveType}
                  onChange={(e) =>
                    setForm((prev) => ({
                      ...prev,
                      leaveType: e.target.value as TeacherLeaveType,
                    }))
                  }
                >
                  <option value="personal">Việc cá nhân</option>
                  <option value="sick">Nghỉ ốm</option>
                  <option value="annual">Phép năm</option>
                  <option value="emergency">Nghỉ đột xuất</option>
                  <option value="other">Lý do khác</option>
                </select>
              </div>
              <div className="rp-field">
                <label htmlFor="lh09-start">Từ ngày &amp; giờ *</label>
                <input
                  id="lh09-start"
                  type="datetime-local"
                  value={form.startAt}
                  onChange={(e) => setForm((prev) => ({ ...prev, startAt: e.target.value }))}
                  required
                />
              </div>
              <div className="rp-field">
                <label htmlFor="lh09-end">Đến ngày &amp; giờ *</label>
                <input
                  id="lh09-end"
                  type="datetime-local"
                  value={form.endAt}
                  onChange={(e) => setForm((prev) => ({ ...prev, endAt: e.target.value }))}
                  required
                />
              </div>
            </div>
            <div className="rp-field">
              <label htmlFor="lh09-reason">Lý do xin nghỉ dạy *</label>
              <textarea
                id="lh09-reason"
                rows={2}
                value={form.reason}
                onChange={(e) => setForm((prev) => ({ ...prev, reason: e.target.value }))}
                placeholder="Ghi rõ lý do nghỉ và đề xuất bàn giao giáo án (nếu có)..."
                required
              />
            </div>
            <button type="submit" className="rp-btn rp-btn--primary" disabled={submitting}>
              {submitting ? 'Đang gửi đơn...' : 'Gửi đơn xin nghỉ dạy'}
            </button>
          </form>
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
                ? 'Duyệt đơn xin nghỉ dạy & Buổi cần xử lý (LH09)'
                : 'Lịch sử đơn xin nghỉ dạy của tôi (LH09)'}
            </h2>
            {data && (
              <p className="rp-muted">
                Chờ duyệt: <strong>{data.summary.pendingCount}</strong> · Đã duyệt:{' '}
                <strong>{data.summary.approvedCount}</strong> · Từ chối:{' '}
                <strong>{data.summary.rejectedCount}</strong> · Đã hủy:{' '}
                <strong>{data.summary.cancelledCount}</strong>
              </p>
            )}
          </div>
          <select
            aria-label="Lọc trạng thái đơn xin nghỉ dạy"
            className="rp-select-inline"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as TeacherLeaveStatus | 'all')}
          >
            <option value="all">Tất cả trạng thái</option>
            <option value="pending">Chờ duyệt</option>
            <option value="approved">Đã duyệt</option>
            <option value="rejected">Đã từ chối</option>
            <option value="cancelled">Đã hủy</option>
          </select>
        </div>

        {!data ? (
          <p className="rp-muted">Đang tải danh sách đơn xin nghỉ dạy...</p>
        ) : data.items.length === 0 ? (
          <p className="rp-muted">Chưa có đơn xin nghỉ dạy nào theo bộ lọc hiện tại.</p>
        ) : (
          <div className="rp-table-wrap">
            <table className="rp-table">
              <thead>
                <tr>
                  <th>Giảng viên &amp; Thời gian nghỉ</th>
                  <th>Lý do</th>
                  <th>Buổi dạy bị ảnh hưởng (Quy tắc 11)</th>
                  <th>Trạng thái</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <code>{item.teacherCode}</code> — <strong>{item.teacherName}</strong>
                      <div>{LEAVE_TYPE_LABELS[item.leaveType]}</div>
                      <div className="rp-muted">
                        {item.startAt} → {item.endAt}
                      </div>
                    </td>
                    <td>
                      <div>{item.reason}</div>
                      {item.reviewNote && (
                        <div className="rp-muted">Phản hồi: {item.reviewNote}</div>
                      )}
                    </td>
                    <td>
                      <div>
                        <strong>{item.liveAffectedCount} buổi</strong> cần xử lý
                        {item.lockedAffectedCount > 0 && (
                          <span
                            className="rp-status rp-status--absent_unexcused"
                            style={{ marginLeft: 6 }}
                          >
                            {item.lockedAffectedCount} buổi đã khóa (Báo Admin)
                          </span>
                        )}
                      </div>
                      {item.affectedSessions.length > 0 && (
                        <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
                          {item.affectedSessions.map((s) => (
                            <li key={s.scheduleId}>
                              <code>{s.classCode}</code> · {s.eventDate} ({s.timeSlot}) —{' '}
                              {s.isLocked ? 'ĐÃ KHÓA (Cần Admin mở)' : 'Cần dạy thay / học bù'}
                            </li>
                          ))}
                        </ul>
                      )}
                    </td>
                    <td>
                      <span
                        className={`rp-status ${
                          item.status === 'approved'
                            ? 'rp-status--ok'
                            : item.status === 'pending'
                              ? 'rp-status--late'
                              : 'rp-status--absent_unexcused'
                        }`}
                      >
                        {LEAVE_STATUS_LABELS[item.status]}
                      </span>
                    </td>
                    <td>
                      <div className="rp-stack">
                        {mode === 'staff' && item.status === 'pending' && (
                          <>
                            <input
                              type="text"
                              placeholder="Ghi chú duyệt / lý do từ chối..."
                              value={reviewNotes[item.id] ?? ''}
                              onChange={(e) =>
                                setReviewNotes((prev) => ({ ...prev, [item.id]: e.target.value }))
                              }
                            />
                            <button
                              type="button"
                              className="rp-btn rp-btn--primary rp-btn--sm"
                              onClick={() => void handleDecision(item.id, 'approved')}
                            >
                              Duyệt nghỉ dạy
                            </button>
                            <button
                              type="button"
                              className="rp-btn rp-btn--danger rp-btn--sm"
                              onClick={() => void handleDecision(item.id, 'rejected')}
                            >
                              Từ chối
                            </button>
                          </>
                        )}
                        {((mode === 'teacher' && item.status === 'pending') ||
                          (mode === 'staff' &&
                            (item.status === 'pending' || item.status === 'approved'))) && (
                          <button
                            type="button"
                            className="rp-btn rp-btn--outline rp-btn--sm"
                            onClick={() => void handleCancel(item.id)}
                          >
                            {item.status === 'approved' ? 'Thu hồi lịch nghỉ' : 'Hủy đơn'}
                          </button>
                        )}
                      </div>
                    </td>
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
