import { useEffect, useState } from 'react';
import { HttpClientError } from '@/shared/services';
import { fetchStaffAttendanceAlerts } from '../services/attendanceAnalyticsApi';
import type { StaffAttendanceAlertsResponse } from '../types/attendanceAnalytics.types';

export function StaffAttendanceAlertsPanel() {
  const [level, setLevel] = useState<'all' | 'warning' | 'critical'>('all');
  const [data, setData] = useState<StaffAttendanceAlertsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchStaffAttendanceAlerts({ level })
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
            : 'Không tải được danh sách cảnh báo vắng toàn trung tâm.',
        );
      });
    return () => {
      cancelled = true;
    };
  }, [level]);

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
          <h2>Cảnh báo chuyên cần &amp; Vắng học toàn trung tâm (KQ03)</h2>
          <p className="rp-muted">
            Tổng hợp tự động các học viên dưới ngưỡng chuyên cần hoặc vắng nhiều buổi trên các lớp
            đang mở / đang học (đã loại buổi hủy).
          </p>
        </div>
        <select
          aria-label="Lọc mức cảnh báo vắng"
          className="rp-select-inline"
          value={level}
          onChange={(e) => setLevel(e.target.value as 'all' | 'warning' | 'critical')}
        >
          <option value="all">Tất cả mức cảnh báo</option>
          <option value="critical">Chỉ mức Nguy cơ không đạt</option>
          <option value="warning">Chỉ mức Cảnh báo sớm</option>
        </select>
      </div>

      {error && (
        <p className="rp-alert rp-alert--error" role="alert">
          {error}
        </p>
      )}

      {data && (
        <>
          <div className="rp-alert rp-alert--info" role="status">
            Tổng cảnh báo: <strong>{data.summary.totalAlerts}</strong> · Nguy cơ không đạt:{' '}
            <strong>{data.summary.criticalCount}</strong> · Cảnh báo sớm:{' '}
            <strong>{data.summary.warningCount}</strong>
          </div>

          {data.items.length === 0 ? (
            <p className="rp-muted">Hiện chưa có học viên nào thuộc diện cảnh báo vắng.</p>
          ) : (
            <div className="rp-table-wrap">
              <table className="rp-table">
                <thead>
                  <tr>
                    <th>Lớp / Khóa</th>
                    <th>Học viên &amp; Liên hệ</th>
                    <th>Tỷ lệ / Ngưỡng</th>
                    <th>Vắng (P / KP)</th>
                    <th>Mức cảnh báo &amp; Lý do</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((item) => (
                    <tr key={`${item.classId}-${item.enrollmentId}`}>
                      <td>
                        <code>{item.classCode}</code>
                        <div>{item.courseTitle}</div>
                      </td>
                      <td>
                        <strong>
                          {item.studentCode} — {item.fullName}
                        </strong>
                        <div className="rp-muted">{item.phone}</div>
                      </td>
                      <td>
                        <strong>
                          {item.attendanceRate !== null
                            ? `${item.attendanceRate.toFixed(1)}%`
                            : '—'}
                        </strong>{' '}
                        / {item.minAttendancePercent}%
                      </td>
                      <td>
                        {item.absentExcusedCount}P · {item.absentUnexcusedCount}KP
                      </td>
                      <td>
                        <span
                          className={`rp-status ${
                            item.warningLevel === 'critical'
                              ? 'rp-status--absent_unexcused'
                              : 'rp-status--late'
                          }`}
                        >
                          {item.warningLevel === 'critical' ? 'Nguy cơ không đạt' : 'Cảnh báo vắng'}
                        </span>
                        <div>{item.warningReasons.join(' ')}</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
