import { useEffect, useState } from 'react';
import { HttpClientError } from '@/shared/services';
import { fetchEnrollmentCapacityReport } from '../services/reportsApi';
import type { CapacityBand, EnrollmentReportResult } from '../types/reports.types';

function bandBadgeClass(band: CapacityBand): string {
  switch (band) {
    case 'full':
      return 'rp-badge rp-badge--danger';
    case 'high':
      return 'rp-badge rp-badge--ok';
    case 'moderate':
      return 'rp-badge rp-badge--info';
    case 'low':
      return 'rp-badge rp-badge--warn';
  }
}

function bandLabel(band: CapacityBand): string {
  switch (band) {
    case 'full':
      return 'Đầy chỗ';
    case 'high':
      return 'Cao (≥80%)';
    case 'moderate':
      return 'Ổn định';
    case 'low':
      return 'Thấp (<50%)';
  }
}

export function EnrollmentReportPanel() {
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [courseId, setCourseId] = useState('');
  const [campusId, setCampusId] = useState('');
  const [status, setStatus] = useState('');
  const [report, setReport] = useState<EnrollmentReportResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchEnrollmentCapacityReport({
      fromDate: fromDate || undefined,
      toDate: toDate || undefined,
      courseId: courseId ? Number(courseId) : undefined,
      campusId: campusId ? Number(campusId) : undefined,
      status: status || undefined,
    })
      .then((res) => {
        if (!cancelled) {
          setReport(res);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof HttpClientError
              ? err.message
              : 'Không tải được báo cáo tuyển sinh và sĩ số.',
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [fromDate, toDate, courseId, campusId, status]);

  const kpis = report?.kpis;

  return (
    <div className="rp-card rp-stack">
      <div className="rp-card__head" style={{ marginBottom: 0 }}>
        <div>
          <h2>Báo cáo Tuyển sinh &amp; Sĩ số lớp (QT02)</h2>
          <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
            Tổng hợp trực tiếp từ dữ liệu nguồn (ghi danh, chuyển lớp, bảo lưu, danh sách chờ FIFO)
            và tỷ lệ lấp đầy thực tế theo từng khóa học và lớp học.
          </p>
        </div>
        {(fromDate || toDate || courseId || campusId || status) && (
          <button
            type="button"
            className="rp-btn"
            onClick={() => {
              setFromDate('');
              setToDate('');
              setCourseId('');
              setCampusId('');
              setStatus('');
            }}
          >
            Xóa bộ lọc
          </button>
        )}
      </div>

      {error && (
        <p className="rp-alert rp-alert--error" role="alert">
          {error}
        </p>
      )}

      <div className="rp-form-grid">
        <div className="rp-field">
          <label htmlFor="qt02-from">Từ ngày</label>
          <input
            id="qt02-from"
            type="date"
            value={fromDate}
            onChange={(e) => setFromDate(e.target.value)}
          />
        </div>
        <div className="rp-field">
          <label htmlFor="qt02-to">Đến ngày</label>
          <input
            id="qt02-to"
            type="date"
            value={toDate}
            onChange={(e) => setToDate(e.target.value)}
          />
        </div>
        <div className="rp-field">
          <label htmlFor="qt02-course">Khóa học</label>
          <select id="qt02-course" value={courseId} onChange={(e) => setCourseId(e.target.value)}>
            <option value="">Tất cả khóa học</option>
            {(report?.filterOptions.courses ?? []).map((co) => (
              <option key={co.id} value={co.id}>
                {co.courseCode} — {co.title}
              </option>
            ))}
          </select>
        </div>
        <div className="rp-field">
          <label htmlFor="qt02-campus">Cơ sở</label>
          <select id="qt02-campus" value={campusId} onChange={(e) => setCampusId(e.target.value)}>
            <option value="">Tất cả cơ sở</option>
            {(report?.filterOptions.campuses ?? []).map((cp) => (
              <option key={cp.id} value={cp.id}>
                {cp.campusCode} — {cp.name}
              </option>
            ))}
          </select>
        </div>
        <div className="rp-field">
          <label htmlFor="qt02-status">Trạng thái lớp</label>
          <select id="qt02-status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Tất cả</option>
            <option value="open">Đang mở tuyển sinh</option>
            <option value="ongoing">Đang học</option>
            <option value="completed">Đã hoàn thành</option>
            <option value="cancelled">Đã hủy</option>
          </select>
        </div>
      </div>

      {!report || !kpis ? (
        <div className="rp-empty-box">Đang tổng hợp số liệu tuyển sinh và sĩ số...</div>
      ) : (
        <>
          <div className="rp-three-col">
            <div className="rp-card" style={{ marginBottom: 0 }}>
              <div className="rp-muted">Tuyển mới trong kỳ</div>
              <strong style={{ fontSize: '1.45rem' }}>{kpis.newEnrollments} lượt</strong>
              <div className="rp-muted">
                Xác nhận: {kpis.confirmedNewEnrollments} • Chờ duyệt: {kpis.pendingNewEnrollments} •
                HV đang học: {kpis.activeStudentsCount}
              </div>
            </div>
            <div className="rp-card" style={{ marginBottom: 0 }}>
              <div className="rp-muted">Biến động &amp; Hàng chờ</div>
              <strong style={{ fontSize: '1.45rem' }}>
                {kpis.transfersCount} chuyển • {kpis.reservesCount} bảo lưu
              </strong>
              <div className="rp-muted">
                Quay lại sau bảo lưu: {kpis.reserveReturnsCount} • Đang chờ lớp (FIFO):{' '}
                {kpis.activeWaitlistCount}
              </div>
            </div>
            <div className="rp-card" style={{ marginBottom: 0 }}>
              <div className="rp-muted">Tỷ lệ lấp đầy toàn bộ lớp</div>
              <strong style={{ fontSize: '1.45rem' }}>
                {kpis.overallFillRatePercent.toFixed(1)}%
              </strong>
              <div className="rp-muted">
                {kpis.totalOccupiedSeats}/{kpis.totalCapacity} chỗ ({kpis.openOrOngoingClasses} lớp
                mở/đang học • {kpis.fullClassesCount} lớp đầy)
              </div>
            </div>
          </div>

          <div className="rp-stack">
            <h3>Thống kê theo Khóa học ({report.byCourse.length})</h3>
            {report.byCourse.length === 0 ? (
              <div className="rp-empty-box">Không có dữ liệu khóa học khớp bộ lọc.</div>
            ) : (
              <div className="rp-table-wrap">
                <table className="rp-table">
                  <thead>
                    <tr>
                      <th>Khóa học</th>
                      <th>Số lớp</th>
                      <th>Tuyển mới</th>
                      <th>Đang giữ chỗ</th>
                      <th>Chuyển đến / đi</th>
                      <th>Bảo lưu</th>
                      <th>Chờ FIFO</th>
                      <th>Lấp đầy</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.byCourse.map((row) => (
                      <tr key={row.courseId}>
                        <td>
                          <code>{row.courseCode}</code>
                          <div>
                            <strong>{row.courseTitle}</strong>
                          </div>
                        </td>
                        <td>{row.classesCount}</td>
                        <td>
                          <strong>{row.newEnrollments}</strong>
                        </td>
                        <td>
                          {row.occupiedSeats}/{row.totalCapacity}
                        </td>
                        <td>
                          +{row.transfersIn} / -{row.transfersOut}
                        </td>
                        <td>{row.reservesCount}</td>
                        <td>{row.activeWaitlist}</td>
                        <td>
                          <strong>{row.fillRatePercent.toFixed(1)}%</strong>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="rp-stack">
            <h3>Chi tiết sĩ số &amp; tỷ lệ lấp đầy theo Lớp ({report.byClass.length})</h3>
            {report.byClass.length === 0 ? (
              <div className="rp-empty-box">Không có lớp học nào khớp bộ lọc.</div>
            ) : (
              <div className="rp-table-wrap">
                <table className="rp-table">
                  <thead>
                    <tr>
                      <th>Mã lớp &amp; Khóa</th>
                      <th>Cơ sở / Phòng</th>
                      <th>Khai giảng</th>
                      <th>Trạng thái</th>
                      <th>Sĩ số (XN / Chờ)</th>
                      <th>Còn trống</th>
                      <th>Tỷ lệ lấp đầy</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.byClass.map((cl) => (
                      <tr key={cl.classId}>
                        <td>
                          <code>{cl.classCode}</code>
                          <div className="rp-muted">{cl.courseTitle}</div>
                        </td>
                        <td>
                          {cl.campusName}
                          <div className="rp-muted">{cl.room}</div>
                        </td>
                        <td>{cl.startDate}</td>
                        <td>
                          <code>{cl.status}</code>
                        </td>
                        <td>
                          <strong>
                            {cl.occupiedSeats}/{cl.maxStudents}
                          </strong>{' '}
                          <span className="rp-muted">
                            ({cl.confirmedCount} XN, {cl.pendingCount} chờ)
                          </span>
                        </td>
                        <td>{cl.seatsRemaining}</td>
                        <td>
                          <span className={bandBadgeClass(cl.capacityBand)}>
                            {cl.fillRatePercent.toFixed(1)}% • {bandLabel(cl.capacityBand)}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
