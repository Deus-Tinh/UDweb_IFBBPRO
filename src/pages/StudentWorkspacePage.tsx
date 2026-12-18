import { useCallback, useEffect, useState } from 'react';
import { CheckSquare } from '@phosphor-icons/react';
import {
  fetchStudentDashboard,
  formatCheckinClosedReason,
  formatInvoiceStatusLabel,
  getDisbursedRefundAmount,
  getNetPaidAmount,
  getPendingPayoutAmount,
  submitStudentCheckIn,
  useAuth,
} from '@/features/auth';
import type { StudentDashboardData, UserRole } from '@/features/auth';
import { HttpClientError } from '@/shared/services';

type StudentTab = 'schedules' | 'attendance' | 'grades' | 'tuition';

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

function formatCheckInMethod(role: UserRole): string {
  switch (role) {
    case 'student':
      return 'Tự check-in';
    case 'admin':
      return 'Admin điểm danh hộ';
    case 'staff':
      return 'Giáo vụ ghi nhận';
    case 'teacher':
      return 'Giáo viên chấm';
  }
}

export function StudentWorkspacePage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [data, setData] = useState<StudentDashboardData | null>(null);
  const [activeTab, setActiveTab] = useState<StudentTab>('schedules');
  const [loading, setLoading] = useState(true);
  const [isCheckingIn, setIsCheckingIn] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [adminOverrideReason, setAdminOverrideReason] = useState('');

  const loadDashboard = useCallback(async (studentId?: number) => {
    setLoading(true);
    setError(null);
    try {
      const dashboard = await fetchStudentDashboard(studentId);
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

  const handleSelectStudent = async (studentId: number) => {
    setAdminOverrideReason('');
    setNotice(null);
    await loadDashboard(studentId);
  };

  const handleCheckIn = async (scheduleId: number, requiresOverride = false) => {
    if (loading || isCheckingIn || !data || (isAdmin && data.activeStudentId === null)) return;
    setNotice(null);
    setError(null);
    const targetId = isAdmin ? (data.activeStudentId ?? undefined) : undefined;
    if (isAdmin && requiresOverride && adminOverrideReason.trim() === '') {
      setError('Admin check-in hộ ngoài khung giờ mở cổng bắt buộc nhập lý do.');
      return;
    }
    setIsCheckingIn(true);
    try {
      const msg = await submitStudentCheckIn(
        scheduleId,
        targetId,
        isAdmin && requiresOverride ? adminOverrideReason.trim() : undefined,
      );
      setNotice(msg);
      await loadDashboard(targetId);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Điểm danh thất bại.');
    } finally {
      setIsCheckingIn(false);
    }
  };

  return (
    <section className="rbac-page">
      <div className="rbac-page__header">
        <div>
          {isAdmin ? (
            <>
              <span className="rbac-tag">CẤP 4 — ADMIN (XEM &amp; THAO TÁC HỘ HỌC VIÊN)</span>
              <h1>Kiểm tra lịch học, điểm danh hộ, điểm số &amp; học phí học viên</h1>
              <p className="rbac-muted">
                Admin có thể chọn bất kỳ học viên nào trong trung tâm để kiểm tra thông tin học tập
                và điểm danh hộ khi cần thiết. Mọi thao tác đều được ghi vào Nhật ký hoạt động.
              </p>
            </>
          ) : (
            <>
              <span className="rbac-tag rbac-tag--navy">CẤP 1 — HỌC VIÊN</span>
              <h1>Lịch học, Tự điểm danh (Check-in), Điểm số &amp; Học phí</h1>
              <p className="rbac-muted">
                Học viên chỉ xem được thông tin lớp mình đã ghi danh và tự bấm điểm danh khi giảng
                viên mở cổng check-in buổi học.
              </p>
            </>
          )}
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

      {loading ? (
        <div className="rbac-card" role="status">
          Đang tải thông tin học tập...
        </div>
      ) : !data ? (
        <button type="button" className="rbac-btn" onClick={() => void loadDashboard()}>
          Tải lại thông tin học tập
        </button>
      ) : (
        <>
          {isAdmin && data.availableStudents.length > 0 && (
            <div className="rbac-selector-bar">
              <label htmlFor="admin-student-selector">
                Chọn học viên để kiểm tra &amp; điểm danh hộ:
              </label>
              <select
                id="admin-student-selector"
                className="rbac-select-inline"
                value={data.activeStudentId ?? ''}
                disabled={isCheckingIn}
                onChange={(e) => void handleSelectStudent(Number(e.target.value))}
              >
                {data.availableStudents.map((st) => (
                  <option key={st.id} value={st.id}>
                    {st.studentCode} — {st.fullName} ({st.phone})
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="rbac-kpi-grid">
            {data.classes.length === 0 ? (
              <div className="rbac-kpi-card">
                <span>Lớp đã ghi danh</span>
                <strong>0 lớp</strong>
                <span className="rbac-muted">Học viên hiện chưa ghi danh lớp học nào.</span>
              </div>
            ) : (
              data.classes.map((cls) => (
                <div key={cls.id} className="rbac-kpi-card">
                  <span>
                    Lớp đang học • <code>{cls.classCode}</code>
                  </span>
                  <strong>{cls.courseTitle}</strong>
                  <span className="rbac-muted">
                    GV: {cls.teacherName ?? 'Đang cập nhật'} • {cls.room}
                  </span>
                </div>
              ))
            )}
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
              <h2>
                {isAdmin
                  ? 'Lịch học của học viên & Điểm danh hộ (Admin)'
                  : 'Lịch học lớp đã đăng ký & Tự bấm điểm danh'}
              </h2>
              {isAdmin && (
                <div className="rbac-field" style={{ marginBottom: '0.85rem' }}>
                  <label htmlFor="admin-student-override-reason">
                    Lý do điểm danh hộ ngoài khung giờ (nếu buổi đã đóng hoặc quá hạn)
                  </label>
                  <input
                    id="admin-student-override-reason"
                    value={adminOverrideReason}
                    onChange={(e) => setAdminOverrideReason(e.target.value)}
                    placeholder="Ví dụ: Học viên gặp sự cố mạng trong giờ học"
                  />
                </div>
              )}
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
                          ) : isAdmin ? (
                            sch.sessionStatus === 'cancelled' ||
                            sch.sessionStatus === 'rescheduled' ? (
                              <span className="rbac-muted">
                                {formatCheckinClosedReason(sch.checkinClosedReason)}
                              </span>
                            ) : (
                              <button
                                type="button"
                                className="rbac-btn rbac-btn--primary rbac-btn--sm"
                                disabled={isCheckingIn}
                                onClick={() =>
                                  void handleCheckIn(sch.id, !sch.effectiveCheckinOpen)
                                }
                              >
                                <CheckSquare size={15} weight="bold" aria-hidden="true" />
                                <span>
                                  {sch.effectiveCheckinOpen
                                    ? 'Điểm danh hộ (Admin)'
                                    : 'Điểm danh hộ ngoại lệ'}
                                </span>
                              </button>
                            )
                          ) : sch.effectiveCheckinOpen ? (
                            <button
                              type="button"
                              className="rbac-btn rbac-btn--primary rbac-btn--sm"
                              disabled={isCheckingIn}
                              onClick={() => void handleCheckIn(sch.id, false)}
                            >
                              <CheckSquare size={15} weight="bold" aria-hidden="true" />
                              <span>Tự điểm danh (Check-in)</span>
                            </button>
                          ) : (
                            <span className="rbac-muted">
                              {formatCheckinClosedReason(sch.checkinClosedReason)}
                            </span>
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
              <h2>{isAdmin ? 'Lịch sử điểm danh học viên' : 'Lịch sử điểm danh của tôi'}</h2>
              <div className="rbac-table-wrap">
                <table className="rbac-table">
                  <thead>
                    <tr>
                      <th>Lớp</th>
                      <th>Ngày học</th>
                      <th>Buổi / Ca học</th>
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
                          {att.scheduleTitle ? (
                            <>
                              <strong>{att.scheduleTitle}</strong>
                              {att.timeSlot && <div className="rbac-muted">{att.timeSlot}</div>}
                            </>
                          ) : (
                            <span className="rbac-muted">Buổi #{att.scheduleId ?? '—'}</span>
                          )}
                        </td>
                        <td>
                          <span className={`rbac-status rbac-status--${att.status}`}>
                            {att.status}
                          </span>
                        </td>
                        <td>{formatCheckInMethod(att.markedByRole)}</td>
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
              <h2>{isAdmin ? 'Kết quả học tập học viên' : 'Kết quả học tập của tôi (chỉ xem)'}</h2>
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
              <h2>
                {isAdmin
                  ? 'Thông tin học phí & phiếu thu học viên'
                  : 'Thông tin học phí & phiếu thu của tôi (chỉ xem)'}
              </h2>
              <div className="rbac-table-wrap">
                <table className="rbac-table">
                  <thead>
                    <tr>
                      <th>Mã phiếu</th>
                      <th>Lớp</th>
                      <th>Tổng phải đóng</th>
                      <th>Đã đóng</th>
                      <th>Đã chi hoàn</th>
                      <th>Thực thu</th>
                      <th>Hạn đóng</th>
                      <th>Trạng thái</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.tuitionInvoices.map((inv) => {
                      const disbursed = getDisbursedRefundAmount(inv);
                      const pendingPayout = getPendingPayoutAmount(inv);
                      const netPaid = getNetPaidAmount(inv);
                      const statusText = formatInvoiceStatusLabel(inv, 'student');
                      return (
                        <tr key={inv.id}>
                          <td>
                            <code>{inv.invoiceCode}</code>
                          </td>
                          <td>{inv.classCode}</td>
                          <td>{formatMoney(Number(inv.amountDue))}</td>
                          <td>{formatMoney(Number(inv.amountPaid))}</td>
                          <td>
                            {formatMoney(disbursed)}
                            {pendingPayout > 0 && (
                              <div className="rbac-muted">
                                Chờ chi: {formatMoney(pendingPayout)}
                              </div>
                            )}
                          </td>
                          <td>
                            <strong>{formatMoney(netPaid)}</strong>
                          </td>
                          <td>{inv.dueDate}</td>
                          <td>{statusText}</td>
                        </tr>
                      );
                    })}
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
