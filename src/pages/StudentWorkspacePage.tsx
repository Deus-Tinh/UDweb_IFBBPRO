import { useCallback, useEffect, useState } from 'react';
import { CheckSquare } from '@phosphor-icons/react';
import { fetchStudentDashboard, submitStudentCheckIn } from '@/features/auth';
import type { StudentDashboardData } from '@/features/auth';
import { HttpClientError } from '@/shared/services';

type StudentTab = 'schedules' | 'attendance' | 'grades' | 'tuition';

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

export function StudentWorkspacePage() {
  const [data, setData] = useState<StudentDashboardData | null>(null);
  const [activeTab, setActiveTab] = useState<StudentTab>('schedules');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const dashboard = await fetchStudentDashboard();
      setData(dashboard);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu học viên.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void fetchStudentDashboard()
      .then((dashboard) => {
        if (!cancelled) {
          setData(dashboard);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu học viên.',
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
    setNotice(null);
    setError(null);
    try {
      const msg = await submitStudentCheckIn(scheduleId);
      setNotice(msg);
      await loadDashboard();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Điểm danh thất bại.');
    }
  };

  return (
    <section className="rbac-page">
      <div className="rbac-page__header">
        <div>
          <span className="rbac-tag rbac-tag--navy">CẤP 1 — HỌC VIÊN</span>
          <h1>Lịch học, Tự điểm danh (Check-in), Điểm số &amp; Học phí</h1>
          <p className="rbac-muted">
            Học viên chỉ xem được thông tin lớp mình đã ghi danh và tự bấm điểm danh khi giảng viên
            mở cổng check-in buổi học. Không thể truy cập vùng Admin, Giáo vụ hoặc Giáo viên.
          </p>
        </div>
      </div>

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

      {loading || !data ? (
        <div className="rbac-card">Đang tải thông tin học tập của bạn...</div>
      ) : (
        <>
          <div className="rbac-kpi-grid">
            {data.classes.map((cls) => (
              <div key={cls.id} className="rbac-kpi-card">
                <span>
                  Lớp đang học • <code>{cls.classCode}</code>
                </span>
                <strong>{cls.courseTitle}</strong>
                <span className="rbac-muted">
                  GV: {cls.teacherName ?? 'Đang cập nhật'} • {cls.room}
                </span>
              </div>
            ))}
          </div>

          <div className="rbac-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'schedules'}
              className={`rbac-tab${activeTab === 'schedules' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('schedules')}
            >
              Lịch học &amp; Điểm danh ({data.schedules.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'attendance'}
              className={`rbac-tab${activeTab === 'attendance' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('attendance')}
            >
              Lịch sử điểm danh ({data.attendance.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'grades'}
              className={`rbac-tab${activeTab === 'grades' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('grades')}
            >
              Điểm số ({data.grades.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'tuition'}
              className={`rbac-tab${activeTab === 'tuition' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('tuition')}
            >
              Học phí ({data.tuitionInvoices.length})
            </button>
          </div>

          {activeTab === 'schedules' && (
            <div className="rbac-card">
              <h2>Lịch học lớp đã đăng ký &amp; Tự bấm điểm danh</h2>
              <div className="rbac-table-wrap">
                <table className="rbac-table">
                  <thead>
                    <tr>
                      <th>Lớp</th>
                      <th>Buổi học</th>
                      <th>Ngày / Ca học</th>
                      <th>Phòng</th>
                      <th>Điểm danh</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.schedules.map((sch) => (
                      <tr key={sch.id}>
                        <td>
                          <code>{sch.classCode}</code>
                        </td>
                        <td>{sch.title}</td>
                        <td>
                          <strong>{sch.eventDate}</strong> — {sch.timeSlot}
                        </td>
                        <td>{sch.location}</td>
                        <td>
                          {sch.myAttendanceStatus ? (
                            <span className={`rbac-status rbac-status--${sch.myAttendanceStatus}`}>
                              Đã điểm danh ({sch.myAttendanceStatus})
                            </span>
                          ) : sch.checkinOpen ? (
                            <button
                              type="button"
                              className="rbac-btn rbac-btn--primary rbac-btn--sm"
                              onClick={() => void handleCheckIn(sch.id)}
                            >
                              <CheckSquare size={15} weight="bold" aria-hidden="true" />
                              <span>Tự điểm danh (Check-in)</span>
                            </button>
                          ) : (
                            <span className="rbac-muted">Chưa mở điểm danh</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'attendance' && (
            <div className="rbac-card">
              <h2>Lịch sử điểm danh của tôi</h2>
              <div className="rbac-table-wrap">
                <table className="rbac-table">
                  <thead>
                    <tr>
                      <th>Lớp</th>
                      <th>Ngày học</th>
                      <th>Trạng thái</th>
                      <th>Hình thức</th>
                      <th>Thời điểm ghi nhận</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.attendance.map((att) => (
                      <tr key={att.id}>
                        <td>
                          <code>{att.classCode}</code>
                        </td>
                        <td>{att.sessionDate}</td>
                        <td>
                          <span className={`rbac-status rbac-status--${att.status}`}>
                            {att.status}
                          </span>
                        </td>
                        <td>{att.markedByRole === 'student' ? 'Tự check-in' : 'Giáo viên chấm'}</td>
                        <td>{att.checkedInAt}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'grades' && (
            <div className="rbac-card">
              <h2>Kết quả học tập của tôi (chỉ xem)</h2>
              <div className="rbac-table-wrap">
                <table className="rbac-table">
                  <thead>
                    <tr>
                      <th>Lớp</th>
                      <th>Khóa học</th>
                      <th>Giữa kỳ</th>
                      <th>Cuối kỳ</th>
                      <th>Tổng kết</th>
                      <th>Kết quả</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.grades.map((g) => (
                      <tr key={g.classCode}>
                        <td>
                          <code>{g.classCode}</code>
                        </td>
                        <td>{g.courseTitle}</td>
                        <td>{g.midtermScore ?? '—'}</td>
                        <td>{g.finalScore ?? '—'}</td>
                        <td>
                          <strong>{g.overallScore ?? '—'}</strong>
                        </td>
                        <td>{g.resultLabel ?? 'Đang học'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'tuition' && (
            <div className="rbac-card">
              <h2>Thông tin học phí &amp; phiếu thu của tôi (chỉ xem)</h2>
              <div className="rbac-table-wrap">
                <table className="rbac-table">
                  <thead>
                    <tr>
                      <th>Mã phiếu</th>
                      <th>Lớp</th>
                      <th>Tổng phải đóng</th>
                      <th>Đã đóng</th>
                      <th>Hạn đóng</th>
                      <th>Trạng thái</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.tuitionInvoices.map((inv) => (
                      <tr key={inv.id}>
                        <td>
                          <code>{inv.invoiceCode}</code>
                        </td>
                        <td>{inv.classCode}</td>
                        <td>{formatMoney(Number(inv.amountDue))}</td>
                        <td>{formatMoney(Number(inv.amountPaid))}</td>
                        <td>{inv.dueDate}</td>
                        <td>{inv.paymentStatus}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
