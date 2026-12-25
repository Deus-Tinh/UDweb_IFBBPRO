import { useEffect, useState } from 'react';
import { HttpClientError } from '@/shared/services';
import { fetchStudentAttendanceSummary } from '../services/attendanceAnalyticsApi';
import type { StudentAttendanceSummaryResponse } from '../types/attendanceAnalytics.types';

export interface StudentAttendanceSummaryCardProps {
  studentId?: number | null;
  refreshSignal?: number;
}

export function StudentAttendanceSummaryCard({
  studentId,
  refreshSignal = 0,
}: StudentAttendanceSummaryCardProps) {
  const [data, setData] = useState<StudentAttendanceSummaryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchStudentAttendanceSummary(studentId)
      .then((res) => {
        if (cancelled) return;
        setData(res);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError ? err.message : 'Không tải được tỷ lệ chuyên cần của bạn.',
        );
      });
    return () => {
      cancelled = true;
    };
  }, [studentId, refreshSignal]);

  if (error) {
    return (
      <p className="rp-alert rp-alert--error" role="alert">
        {error}
      </p>
    );
  }

  if (!data || data.classes.length === 0) {
    return null;
  }

  return (
    <div className="rp-card rp-stack">
      <h3>Tỷ lệ chuyên cần &amp; Cảnh báo vắng của bạn (KQ03)</h3>
      <p className="rp-muted">
        Chỉ tính các buổi thực học trong thời gian ghi danh của bạn (tự động loại trừ buổi hủy/dời
        lịch).
      </p>
      <div className="rp-table-wrap">
        <table className="rp-table">
          <thead>
            <tr>
              <th>Lớp / Khóa học</th>
              <th>Buổi đã chấm</th>
              <th>Có mặt / Muộn</th>
              <th>Vắng</th>
              <th>Tỷ lệ chuyên cần</th>
              <th>Trạng thái</th>
            </tr>
          </thead>
          <tbody>
            {data.classes.map((cls) => (
              <tr key={cls.enrollmentId}>
                <td>
                  <code>{cls.classCode}</code> — <strong>{cls.courseTitle}</strong>
                </td>
                <td>
                  {cls.markedSessions}/{cls.eligibleOccurredSessions}
                </td>
                <td>
                  {cls.presentCount} có mặt · {cls.lateCount} muộn
                </td>
                <td>
                  {cls.absentExcusedCount}P · {cls.absentUnexcusedCount}KP
                </td>
                <td>
                  <strong>
                    {cls.attendanceRate !== null ? `${cls.attendanceRate.toFixed(1)}%` : '—'}
                  </strong>{' '}
                  <span className="rp-muted">(yêu cầu ≥ {cls.minAttendancePercent}%)</span>
                </td>
                <td>
                  <span
                    className={`rp-status ${
                      cls.warningLevel === 'none'
                        ? 'rp-status--ok'
                        : cls.warningLevel === 'warning'
                          ? 'rp-status--late'
                          : 'rp-status--absent_unexcused'
                    }`}
                  >
                    {cls.warningLevel === 'none'
                      ? 'Đạt chuyên cần'
                      : cls.warningLevel === 'warning'
                        ? 'Cảnh báo vắng'
                        : 'Nguy cơ không đạt'}
                  </span>
                  {cls.warningReasons.length > 0 && (
                    <div className="rp-muted">{cls.warningReasons.join(' ')}</div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
