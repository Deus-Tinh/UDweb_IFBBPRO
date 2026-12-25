import { useEffect, useState } from 'react';
import { HttpClientError } from '@/shared/services';
import { fetchLearningTeachingReport } from '../services/reportsApi';
import type { LearningTeachingReportResult } from '../types/reports.types';

export function LearningTeachingReportPanel() {
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [courseId, setCourseId] = useState('');
  const [campusId, setCampusId] = useState('');
  const [teacherId, setTeacherId] = useState('');
  const [report, setReport] = useState<LearningTeachingReportResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchLearningTeachingReport({
      fromDate: fromDate || undefined,
      toDate: toDate || undefined,
      courseId: courseId ? Number(courseId) : undefined,
      campusId: campusId ? Number(campusId) : undefined,
      teacherId: teacherId ? Number(teacherId) : undefined,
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
              : 'Không tải được báo cáo kết quả học tập và giờ dạy.',
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [fromDate, toDate, courseId, campusId, teacherId]);

  const kpis = report?.kpis;

  return (
    <div className="rp-card rp-stack">
      <div className="rp-card__head" style={{ marginBottom: 0 }}>
        <div>
          <h2>Báo cáo Kết quả học tập &amp; Giờ thực dạy (QT03)</h2>
          <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
            Chuyên cần tính theo engine KQ03 (bỏ buổi hủy), tỷ lệ đạt theo ngưỡng từng khóa (Quy tắc
            07) và giờ thực dạy chỉ tổng hợp bản chấm công đã duyệt, tách rõ dạy chính và dạy thay
            (Quy tắc 14).
          </p>
        </div>
        {(fromDate || toDate || courseId || campusId || teacherId) && (
          <button
            type="button"
            className="rp-btn"
            onClick={() => {
              setFromDate('');
              setToDate('');
              setCourseId('');
              setCampusId('');
              setTeacherId('');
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
          <label htmlFor="qt03-from">Từ ngày (giờ dạy)</label>
          <input
            id="qt03-from"
            type="date"
            value={fromDate}
            onChange={(e) => setFromDate(e.target.value)}
          />
        </div>
        <div className="rp-field">
          <label htmlFor="qt03-to">Đến ngày (giờ dạy)</label>
          <input
            id="qt03-to"
            type="date"
            value={toDate}
            onChange={(e) => setToDate(e.target.value)}
          />
        </div>
        <div className="rp-field">
          <label htmlFor="qt03-course">Khóa học</label>
          <select id="qt03-course" value={courseId} onChange={(e) => setCourseId(e.target.value)}>
            <option value="">Tất cả khóa học</option>
            {(report?.filterOptions.courses ?? []).map((co) => (
              <option key={co.id} value={co.id}>
                {co.courseCode} — {co.title}
              </option>
            ))}
          </select>
        </div>
        <div className="rp-field">
          <label htmlFor="qt03-campus">Cơ sở</label>
          <select id="qt03-campus" value={campusId} onChange={(e) => setCampusId(e.target.value)}>
            <option value="">Tất cả cơ sở</option>
            {(report?.filterOptions.campuses ?? []).map((cp) => (
              <option key={cp.id} value={cp.id}>
                {cp.campusCode} — {cp.name}
              </option>
            ))}
          </select>
        </div>
        <div className="rp-field">
          <label htmlFor="qt03-teacher">Giáo viên</label>
          <select
            id="qt03-teacher"
            value={teacherId}
            onChange={(e) => setTeacherId(e.target.value)}
          >
            <option value="">Tất cả giáo viên</option>
            {(report?.filterOptions.teachers ?? []).map((t) => (
              <option key={t.id} value={t.id}>
                {t.teacherCode} — {t.fullName}
              </option>
            ))}
          </select>
        </div>
      </div>

      {!report || !kpis ? (
        <div className="rp-empty-box">Đang tổng hợp kết quả học tập và giờ dạy...</div>
      ) : (
        <>
          <div className="rp-three-col">
            <div className="rp-card" style={{ marginBottom: 0 }}>
              <div className="rp-muted">Tỷ lệ chuyên cần trung bình</div>
              <strong style={{ fontSize: '1.45rem' }}>
                {kpis.averageAttendanceRatePercent !== null
                  ? `${kpis.averageAttendanceRatePercent.toFixed(1)}%`
                  : '—'}
              </strong>
              <div className="rp-muted">Cảnh báo vắng (KQ03): {kpis.studentsAtRiskCount} HV</div>
            </div>
            <div className="rp-card" style={{ marginBottom: 0 }}>
              <div className="rp-muted">Tỷ lệ đạt &amp; Chứng chỉ</div>
              <strong style={{ fontSize: '1.45rem' }}>
                {kpis.passRatePercent !== null ? `${kpis.passRatePercent.toFixed(1)}%` : '—'}
              </strong>
              <div className="rp-muted">
                Đạt: {kpis.passedCount} • Chưa đạt: {kpis.failedCount} • Thiếu điểm:{' '}
                {kpis.incompleteGradesCount} • Chứng chỉ: {kpis.issuedCertificatesCount}
              </div>
            </div>
            <div className="rp-card" style={{ marginBottom: 0 }}>
              <div className="rp-muted">Tổng giờ thực dạy đã duyệt</div>
              <strong style={{ fontSize: '1.45rem' }}>
                {kpis.totalApprovedHours.toFixed(2)} giờ ({kpis.totalApprovedMinutes} phút)
              </strong>
              <div className="rp-muted">
                Dạy chính: {kpis.primaryApprovedHours.toFixed(2)}h • Dạy thay:{' '}
                {kpis.substituteApprovedHours.toFixed(2)}h ({kpis.approvedTeachingSessions} buổi)
              </div>
            </div>
          </div>

          <div className="rp-stack">
            <h3>Kết quả học tập &amp; Chuyên cần theo Lớp ({report.learningByClass.length})</h3>
            {report.learningByClass.length === 0 ? (
              <div className="rp-empty-box">Không có lớp học nào khớp bộ lọc.</div>
            ) : (
              <div className="rp-table-wrap">
                <table className="rp-table">
                  <thead>
                    <tr>
                      <th>Lớp &amp; Khóa</th>
                      <th>HV xác nhận</th>
                      <th>Chuyên cần TB</th>
                      <th>Cảnh báo KQ03</th>
                      <th>Đạt / Không đạt / Thiếu điểm</th>
                      <th>Tỷ lệ đạt</th>
                      <th>Chứng chỉ</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.learningByClass.map((cl) => (
                      <tr key={cl.classId}>
                        <td>
                          <code>{cl.classCode}</code>
                          <div className="rp-muted">{cl.courseTitle}</div>
                        </td>
                        <td>{cl.confirmedStudents}</td>
                        <td>
                          <strong>
                            {cl.averageAttendanceRatePercent !== null
                              ? `${cl.averageAttendanceRatePercent.toFixed(1)}%`
                              : '—'}
                          </strong>
                        </td>
                        <td>
                          {cl.atRiskStudentsCount > 0 ? (
                            <span className="rp-badge rp-badge--warn">
                              {cl.atRiskStudentsCount} HV
                            </span>
                          ) : (
                            <span className="rp-muted">0</span>
                          )}
                        </td>
                        <td>
                          <strong>{cl.passedCount}</strong> / {cl.failedCount} /{' '}
                          {cl.incompleteCount}
                        </td>
                        <td>
                          <strong>
                            {cl.passRatePercent !== null
                              ? `${cl.passRatePercent.toFixed(1)}%`
                              : '—'}
                          </strong>
                        </td>
                        <td>{cl.issuedCertificatesCount}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="rp-stack">
            <h3>Giờ thực dạy đã duyệt theo Giáo viên ({report.teachingByTeacher.length})</h3>
            {report.teachingByTeacher.length === 0 ? (
              <div className="rp-empty-box">Chưa có giáo viên hoặc bản chấm công đã duyệt nào.</div>
            ) : (
              <div className="rp-table-wrap">
                <table className="rp-table">
                  <thead>
                    <tr>
                      <th>Giáo viên</th>
                      <th>Số buổi duyệt (Chính / Thay)</th>
                      <th>Giờ dạy chính</th>
                      <th>Giờ dạy thay</th>
                      <th>Tổng thực dạy</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.teachingByTeacher.map((tRow) => (
                      <tr key={tRow.teacherId}>
                        <td>
                          <code>{tRow.teacherCode}</code>
                          <div>
                            <strong>{tRow.fullName}</strong>
                          </div>
                          <span className="rp-muted">{tRow.specialization}</span>
                        </td>
                        <td>
                          <strong>{tRow.approvedSessionsCount}</strong> ({tRow.primarySessionsCount}{' '}
                          / {tRow.substituteSessionsCount})
                        </td>
                        <td>
                          {tRow.primaryHours.toFixed(2)}h ({tRow.primaryMinutes}p)
                        </td>
                        <td>
                          {tRow.substituteHours.toFixed(2)}h ({tRow.substituteMinutes}p)
                        </td>
                        <td>
                          <strong>
                            {tRow.totalHours.toFixed(2)}h ({tRow.totalMinutes}p)
                          </strong>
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
