import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  applyOptimizationJobAsDrafts,
  fetchOptimizationJobDetail,
  fetchOptimizationJobs,
  runTermOptimizationJob,
} from '../services/optimizerApi';
import type { OptimizationJobSummary } from '../types/optimizer.types';

function formatWeekdays(days: number[]): string {
  const labels: Record<number, string> = {
    1: 'T2',
    2: 'T3',
    3: 'T4',
    4: 'T5',
    5: 'T6',
    6: 'T7',
    7: 'CN',
  };
  return days.map((d) => labels[d] ?? `T${d}`).join('-');
}

export interface TermOptimizerPanelProps {
  onAppliedDrafts?: () => void;
}

export function TermOptimizerPanel({ onAppliedDrafts }: TermOptimizerPanelProps) {
  const [jobs, setJobs] = useState<OptimizationJobSummary[]>([]);
  const [activeJob, setActiveJob] = useState<OptimizationJobSummary | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const [termLabel, setTermLabel] = useState('Học kỳ mới 2027');
  const [startDate, setStartDate] = useState('2027-01-04');
  const [durationMinutes, setDurationMinutes] = useState('120');
  const [running, setRunning] = useState(false);
  const [applyingId, setApplyingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchOptimizationJobs()
      .then((rows) => {
        if (!cancelled) setJobs(rows);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof HttpClientError
              ? err.message
              : 'Không tải được lịch sử phiên tối ưu lịch.',
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [reloadTick]);

  const handleRun = async (e: FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    setNotice(null);
    try {
      const res = await runTermOptimizationJob({
        termLabel: termLabel.trim(),
        startDate,
        durationMinutes: Number(durationMinutes) || 120,
      });
      setActiveJob(res.data);
      setNotice(res.message ?? 'Đã hoàn tất tối ưu lịch kỳ.');
      setReloadTick((t) => t + 1);
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể chạy bộ tối ưu lịch.');
    } finally {
      setRunning(false);
    }
  };

  const handleInspect = async (jobId: number) => {
    setError(null);
    try {
      const detail = await fetchOptimizationJobDetail(jobId);
      setActiveJob(detail);
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không tải được chi tiết phiên.');
    }
  };

  const handleApply = async (jobId: number) => {
    setApplyingId(jobId);
    setError(null);
    setNotice(null);
    try {
      const res = await applyOptimizationJobAsDrafts(jobId);
      setNotice(res.message ?? 'Đã lưu các bản nháp LH07.');
      const refreshed = await fetchOptimizationJobDetail(jobId);
      setActiveJob(refreshed);
      setReloadTick((t) => t + 1);
      onAppliedDrafts?.();
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError
          ? err.message
          : 'Kiểm tra lại ràng buộc cứng thất bại; không thể lưu bản nháp.',
      );
    } finally {
      setApplyingId(null);
    }
  };

  const detail = activeJob?.result;

  return (
    <div className="rp-card rp-stack">
      <div className="rp-card__head" style={{ marginBottom: 0 }}>
        <div>
          <h2>Bộ tối ưu lịch cả kỳ (LH13 / Quy tắc 10)</h2>
          <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
            Thỏa mãn 100% ràng buộc cứng (phòng, sức chứa, thiết bị, chuyên môn, lịch rảnh, nghỉ
            phép LH09, ngày lễ, di chuyển cơ sở, giới hạn giờ dạy) trước khi tối ưu cân bằng tải
            giáo viên &amp; giảm đổi phòng. Chỉ lưu thành <strong>bản nháp LH07</strong>, không tự
            công bố.
          </p>
        </div>
      </div>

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

      <form className="rp-form" onSubmit={(e) => void handleRun(e)}>
        <div className="rp-form-grid">
          <div className="rp-field">
            <label htmlFor="lh13-term">Tên kỳ / đợt tối ưu *</label>
            <input
              id="lh13-term"
              value={termLabel}
              onChange={(e) => setTermLabel(e.target.value)}
              maxLength={120}
              required
            />
          </div>
          <div className="rp-field">
            <label htmlFor="lh13-start">Ngày bắt đầu kỳ *</label>
            <input
              id="lh13-start"
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              required
            />
          </div>
          <div className="rp-field">
            <label htmlFor="lh13-dur">Thời lượng buổi (phút)</label>
            <input
              id="lh13-dur"
              type="number"
              min={30}
              max={360}
              value={durationMinutes}
              onChange={(e) => setDurationMinutes(e.target.value)}
            />
          </div>
        </div>
        <button type="submit" className="rp-btn rp-btn--primary" disabled={running}>
          {running ? 'Đang tối ưu lịch kỳ...' : 'Chạy bộ tối ưu lịch (LH13)'}
        </button>
      </form>

      {activeJob && detail && (
        <div className="rp-stack">
          <div className="rp-card__head" style={{ marginBottom: 0 }}>
            <div>
              <h3>
                Kết quả phiên <code>{activeJob.jobCode}</code> — {activeJob.termLabel}
              </h3>
              <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                Thời gian chạy: <strong>{detail.durationMs} ms</strong> • Xếp được:{' '}
                <strong>
                  {detail.scheduledClasses}/{detail.totalClasses} lớp
                </strong>{' '}
                (
                <strong>
                  {detail.scheduledSessions}/{detail.totalTargetSessions} buổi
                </strong>
                ) • Chưa xếp được: <strong>{detail.unscheduledClasses} lớp</strong>
              </p>
            </div>
            {activeJob.status === 'completed' && detail.scheduledClasses > 0 && (
              <button
                type="button"
                className="rp-btn rp-btn--primary"
                disabled={applyingId === activeJob.id}
                onClick={() => void handleApply(activeJob.id)}
              >
                {applyingId === activeJob.id
                  ? 'Đang kiểm tra & lưu nháp...'
                  : 'Lưu thành bản nháp LH07 để duyệt'}
              </button>
            )}
            {activeJob.status === 'applied' && (
              <span className="rp-badge rp-badge--ok">Đã lưu bản nháp LH07</span>
            )}
          </div>

          {detail.unscheduled.length > 0 && (
            <div className="rp-alert rp-alert--error">
              <strong>Danh sách lớp chưa xếp được ({detail.unscheduled.length} lớp):</strong>
              <ul style={{ margin: '0.4rem 0 0 1.2rem' }}>
                {detail.unscheduled.map((u) => (
                  <li key={u.classId}>
                    <code>{u.classCode}</code> ({u.courseTitle}): {u.reasons.join(' ')}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {detail.scheduled.length > 0 && (
            <div className="rp-table-wrap">
              <table className="rp-table">
                <thead>
                  <tr>
                    <th>Lớp &amp; Khóa</th>
                    <th>Phòng / Cơ sở</th>
                    <th>Giáo viên</th>
                    <th>Thứ &amp; Ca học</th>
                    <th>Số buổi &amp; Thời gian</th>
                    <th>Điểm tối ưu</th>
                  </tr>
                </thead>
                <tbody>
                  {detail.scheduled.map((s) => (
                    <tr key={s.classId}>
                      <td>
                        <code>{s.classCode}</code>
                        <div className="rp-muted">{s.courseTitle}</div>
                      </td>
                      <td>
                        <strong>{s.roomCode}</strong>
                        <div className="rp-muted">
                          {s.campusName} {s.roomSwapped ? '(đã điều chuyển phòng)' : '(giữ phòng)'}
                        </div>
                      </td>
                      <td>
                        <code>{s.teacherCode}</code>
                        <div>{s.teacherName}</div>
                      </td>
                      <td>
                        <strong>{formatWeekdays(s.weekdays)}</strong>
                        <div className="rp-muted">{s.timeSlot}</div>
                      </td>
                      <td>
                        <strong>{s.sessionsCount} buổi</strong>
                        <div className="rp-muted">
                          {s.startDate} → {s.endDate}
                        </div>
                      </td>
                      <td>{s.softScore}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {jobs.length > 0 && (
        <div className="rp-stack">
          <h3>Lịch sử các phiên tối ưu gần đây ({jobs.length})</h3>
          <div className="rp-table-wrap">
            <table className="rp-table">
              <thead>
                <tr>
                  <th>Mã phiên</th>
                  <th>Kỳ / Đợt</th>
                  <th>Kết quả lớp / buổi</th>
                  <th>Thời gian chạy</th>
                  <th>Trạng thái</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((j) => (
                  <tr key={j.id}>
                    <td>
                      <code>{j.jobCode}</code>
                    </td>
                    <td>
                      <strong>{j.termLabel}</strong>
                      <div className="rp-muted">Bắt đầu: {j.startDate}</div>
                    </td>
                    <td>
                      {j.scheduledClasses}/{j.totalClasses} lớp ({j.scheduledSessions}/
                      {j.totalTargetSessions} buổi)
                    </td>
                    <td>{j.durationMs} ms</td>
                    <td>
                      <span
                        className={
                          j.status === 'applied'
                            ? 'rp-badge rp-badge--ok'
                            : 'rp-badge rp-badge--info'
                        }
                      >
                        {j.status === 'applied' ? 'Đã lưu nháp LH07' : 'Đã tính xong'}
                      </span>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="rp-btn"
                        onClick={() => void handleInspect(j.id)}
                      >
                        Xem chi tiết
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
