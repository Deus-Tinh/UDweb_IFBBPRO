import { useEffect, useState } from 'react';
import { HttpClientError } from '@/shared/services';
import { fetchClassAttendanceSummary } from '../services/attendanceAnalyticsApi';
import type {
  AttendanceWarningLevel,
  ClassAttendanceSummaryResponse,
} from '../types/attendanceAnalytics.types';

const WARNING_LABELS: Record<AttendanceWarningLevel, string> = {
  none: 'Đạt chuyên cần',
  warning: 'Cảnh báo vắng',
  critical: 'Nguy cơ không đạt',
};

export interface ClassAttendanceSummaryPanelProps {
  classId: number;
  refreshSignal?: number;
}

export function ClassAttendanceSummaryPanel({
  classId,
  refreshSignal = 0,
}: ClassAttendanceSummaryPanelProps) {
  const [data, setData] = useState<ClassAttendanceSummaryResponse | null>(null);
  const [warningOnly, setWarningOnly] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchClassAttendanceSummary(classId, warningOnly)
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
            : 'Không tải được báo cáo chuyên cần của lớp.',
        );
      });
    return () => {
      cancelled = true;
    };
  }, [classId, warningOnly, refreshSignal]);

  if (error) {
    return (
      <p className="rp-alert rp-alert--error" role="alert">
        {error}
      </p>
    );
  }

  if (!data) {
    return (
      <div className="rp-card" role="status">
        Đang tính tỷ lệ chuyên cần (KQ03)...
      </div>
    );
  }

  return (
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
            Tỷ lệ chuyên cần &amp; Cảnh báo vắng (KQ03) — Lớp{' '}
            <code>{data.classInfo.classCode}</code>
          </h2>
          <p className="rp-muted">
            Ngưỡng tối thiểu khóa học: <strong>{data.classInfo.minAttendancePercent}%</strong> ·
            Buổi thực học đã diễn ra: <strong>{data.sessionBreakdown.activeOccurred}</strong> · Sắp
            tới: <strong>{data.sessionBreakdown.upcoming}</strong> · Đã loại buổi hủy/dời:{' '}
            <strong>{data.sessionBreakdown.excludedCancelledOrRescheduled}</strong>
          </p>
        </div>

        <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <input
            type="checkbox"
            checked={warningOnly}
            onChange={(e) => setWarningOnly(e.target.checked)}
          />
          <span>Chỉ hiện học viên đang cảnh báo vắng</span>
        </label>
      </div>

      <div className="rp-alert rp-alert--info" role="status">
        Tổng HV chính thức: <strong>{data.summary.totalConfirmedStudents}</strong> · Chuyên cần TB:{' '}
        <strong>
          {data.summary.averageAttendanceRate !== null
            ? `${data.summary.averageAttendanceRate.toFixed(1)}%`
            : 'Chưa có dữ liệu'}
        </strong>{' '}
        · Đạt: <strong>{data.summary.okCount}</strong> · Cảnh báo:{' '}
        <strong>{data.summary.warningCount}</strong> · Nguy cơ không đạt:{' '}
        <strong>{data.summary.criticalCount}</strong>
      </div>

      {data.students.length === 0 ? (
        <p className="rp-muted">
          {warningOnly
            ? 'Không có học viên nào ở mức cảnh báo vắng trong lớp này.'
            : 'Chưa có học viên chính thức nào trong lớp.'}
        </p>
      ) : (
        <div className="rp-table-wrap">
          <table className="rp-table">
            <thead>
              <tr>
                <th>Học viên</th>
                <th>Buổi thực học (Đã chấm)</th>
                <th>Có mặt / Muộn</th>
                <th>Vắng (P / KP)</th>
                <th>Tỷ lệ chuyên cần</th>
                <th>Cảnh báo &amp; Chi tiết</th>
              </tr>
            </thead>
            <tbody>
              {data.students.map((st) => (
                <tr key={st.enrollmentId}>
                  <td>
                    <code>{st.studentCode}</code> — <strong>{st.fullName}</strong>
                    {st.excludedBeforeEnrollmentSessions > 0 && (
                      <div className="rp-muted">
                        Loại {st.excludedBeforeEnrollmentSessions} buổi trước ngày ghi danh
                      </div>
                    )}
                  </td>
                  <td>
                    {st.markedSessions}/{st.eligibleOccurredSessions}
                    {st.unmarkedSessions > 0 && (
                      <div className="rp-muted">({st.unmarkedSessions} chưa chấm)</div>
                    )}
                  </td>
                  <td>
                    {st.presentCount} có mặt · {st.lateCount} muộn
                  </td>
                  <td>
                    {st.absentExcusedCount} có phép · {st.absentUnexcusedCount} không phép
                    {st.consecutiveAbsences >= 2 && (
                      <div className="rp-muted">Vắng liên tiếp: {st.consecutiveAbsences} buổi</div>
                    )}
                  </td>
                  <td>
                    <strong>
                      {st.attendanceRate !== null ? `${st.attendanceRate.toFixed(1)}%` : '—'}
                    </strong>
                  </td>
                  <td>
                    <span
                      className={`rp-status ${
                        st.warningLevel === 'none'
                          ? 'rp-status--ok'
                          : st.warningLevel === 'warning'
                            ? 'rp-status--late'
                            : 'rp-status--absent_unexcused'
                      }`}
                    >
                      {WARNING_LABELS[st.warningLevel]}
                    </span>
                    {st.warningReasons.length > 0 && (
                      <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
                        {st.warningReasons.map((reason, idx) => (
                          <li key={idx}>{reason}</li>
                        ))}
                      </ul>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
