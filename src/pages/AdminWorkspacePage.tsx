import { useCallback, useEffect, useState } from 'react';
import {
  decideRefundRequest,
  fetchAdminOverview,
  ROLE_SHORT_LABELS,
  updateUserRole,
} from '@/features/auth';
import type { AdminOverviewData, UserRole } from '@/features/auth';
import { HttpClientError } from '@/shared/services';

type AdminTab = 'users' | 'refunds' | 'classes' | 'people';

const ALL_ROLES: readonly UserRole[] = ['admin', 'staff', 'teacher', 'student'];

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

export function AdminWorkspacePage() {
  const [data, setData] = useState<AdminOverviewData | null>(null);
  const [activeTab, setActiveTab] = useState<AdminTab>('users');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const overview = await fetchAdminOverview();
      setData(overview);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu Admin.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void fetchAdminOverview()
      .then((overview) => {
        if (!cancelled) {
          setData(overview);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu Admin.');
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

  const handleRoleChange = async (userId: number, role: UserRole) => {
    setNotice(null);
    setError(null);
    try {
      await updateUserRole(userId, role);
      setNotice(`Đã cập nhật vai trò tài khoản #${userId} sang ${ROLE_SHORT_LABELS[role]}.`);
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Cập nhật phân quyền thất bại.');
    }
  };

  const handleRefundDecision = async (refundId: number, decision: 'approved' | 'rejected') => {
    setNotice(null);
    setError(null);
    try {
      const msg = await decideRefundRequest(refundId, decision);
      setNotice(msg);
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Xử lý phê duyệt thất bại.');
    }
  };

  return (
    <section className="rbac-page">
      <div className="rbac-page__header">
        <div>
          <span className="rbac-tag">CẤP 4 — QUẢN TRỊ VIÊN (ADMIN)</span>
          <h1>Quản trị hệ thống, phân quyền &amp; phê duyệt</h1>
          <p className="rbac-muted">
            Toàn quyền giám sát lớp học, giáo viên, học viên, lịch học, thay đổi phân quyền tài
            khoản và phê duyệt hoàn tiền (tách biệt với Giáo vụ lập phiếu).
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
        <div className="rbac-card">Đang tải dữ liệu từ MySQL XAMPP...</div>
      ) : (
        <>
          <div className="rbac-kpi-grid">
            <div className="rbac-kpi-card">
              <span>Tài khoản hệ thống</span>
              <strong>{data.summary.usersCount}</strong>
            </div>
            <div className="rbac-kpi-card">
              <span>Tổng số lớp học</span>
              <strong>{data.summary.classesCount}</strong>
            </div>
            <div className="rbac-kpi-card">
              <span>Giảng viên</span>
              <strong>{data.summary.teachersCount}</strong>
            </div>
            <div className="rbac-kpi-card">
              <span>Học viên</span>
              <strong>{data.summary.studentsCount}</strong>
            </div>
            <div className="rbac-kpi-card">
              <span>Buổi học đã xếp</span>
              <strong>{data.summary.schedulesCount}</strong>
            </div>
            <div className="rbac-kpi-card rbac-kpi-card--accent">
              <span>Hoàn tiền chờ duyệt</span>
              <strong>{data.summary.pendingRefundsCount}</strong>
            </div>
          </div>

          <div className="rbac-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'users'}
              className={`rbac-tab${activeTab === 'users' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('users')}
            >
              Phân quyền tài khoản ({data.users.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'refunds'}
              className={`rbac-tab${activeTab === 'refunds' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('refunds')}
            >
              Phê duyệt hoàn tiền ({data.refundRequests.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'classes'}
              className={`rbac-tab${activeTab === 'classes' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('classes')}
            >
              Tất cả lớp &amp; lịch học
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'people'}
              className={`rbac-tab${activeTab === 'people' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('people')}
            >
              Giáo viên &amp; Học viên
            </button>
          </div>

          {activeTab === 'users' && (
            <div className="rbac-card">
              <h2>
                Quản lý phân quyền 4 vai trò (bảng <code>users</code>)
              </h2>
              <div className="rbac-table-wrap">
                <table className="rbac-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Họ tên</th>
                      <th>Email</th>
                      <th>Vai trò hiện tại</th>
                      <th>Đổi phân quyền</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.users.map((u) => (
                      <tr key={u.id}>
                        <td>#{u.id}</td>
                        <td>{u.fullName}</td>
                        <td>
                          <code>{u.email}</code>
                        </td>
                        <td>
                          <span className={`rbac-role-chip rbac-role-chip--${u.role}`}>
                            {ROLE_SHORT_LABELS[u.role]}
                          </span>
                        </td>
                        <td>
                          <select
                            aria-label={`Chọn vai trò cho ${u.email}`}
                            value={u.role}
                            onChange={(e) =>
                              void handleRoleChange(u.id, e.target.value as UserRole)
                            }
                            className="rbac-select-inline"
                          >
                            {ALL_ROLES.map((r) => (
                              <option key={r} value={r}>
                                {ROLE_SHORT_LABELS[r]}
                              </option>
                            ))}
                          </select>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'refunds' && (
            <div className="rbac-card">
              <h2>Danh sách đề nghị hoàn tiền cần Admin phê duyệt</h2>
              <div className="rbac-table-wrap">
                <table className="rbac-table">
                  <thead>
                    <tr>
                      <th>Mã phiếu</th>
                      <th>Học viên / Lớp</th>
                      <th>Số tiền</th>
                      <th>Người lập (Giáo vụ)</th>
                      <th>Lý do</th>
                      <th>Trạng thái</th>
                      <th>Phê duyệt (chỉ Admin)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.refundRequests.map((rf) => (
                      <tr key={rf.id}>
                        <td>
                          <code>{rf.invoiceCode}</code>
                        </td>
                        <td>
                          {rf.studentName} — <strong>{rf.classCode}</strong>
                        </td>
                        <td>{formatMoney(Number(rf.amount))}</td>
                        <td>{rf.requestedByName}</td>
                        <td>{rf.reason}</td>
                        <td>
                          <span className={`rbac-status rbac-status--${rf.status}`}>
                            {rf.status}
                          </span>
                        </td>
                        <td>
                          {rf.status === 'pending' ? (
                            <div className="rbac-row-actions">
                              <button
                                type="button"
                                className="rbac-btn rbac-btn--primary rbac-btn--sm"
                                onClick={() => void handleRefundDecision(rf.id, 'approved')}
                              >
                                Duyệt
                              </button>
                              <button
                                type="button"
                                className="rbac-btn rbac-btn--danger rbac-btn--sm"
                                onClick={() => void handleRefundDecision(rf.id, 'rejected')}
                              >
                                Từ chối
                              </button>
                            </div>
                          ) : (
                            <span className="rbac-muted">{rf.approvedByName ?? 'Đã xử lý'}</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'classes' && (
            <div className="rbac-stack">
              <div className="rbac-card">
                <h2>Tất cả lớp học toàn trung tâm</h2>
                <div className="rbac-table-wrap">
                  <table className="rbac-table">
                    <thead>
                      <tr>
                        <th>Mã lớp</th>
                        <th>Khóa học</th>
                        <th>Giảng viên phụ trách</th>
                        <th>Phòng</th>
                        <th>Sĩ số</th>
                        <th>Trạng thái</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.classes.map((cls) => (
                        <tr key={cls.id}>
                          <td>
                            <code>{cls.classCode}</code>
                          </td>
                          <td>{cls.courseTitle}</td>
                          <td>{cls.teacherName ?? 'Chưa phân công'}</td>
                          <td>{cls.room}</td>
                          <td>{cls.studentCount}</td>
                          <td>{cls.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="rbac-card">
                <h2>Lịch học toàn trung tâm</h2>
                <div className="rbac-table-wrap">
                  <table className="rbac-table">
                    <thead>
                      <tr>
                        <th>Mã buổi</th>
                        <th>Lớp</th>
                        <th>Nội dung</th>
                        <th>Ngày</th>
                        <th>Khung giờ</th>
                        <th>Cổng Check-in</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.schedules.map((sch) => (
                        <tr key={sch.id}>
                          <td>
                            <code>{sch.scheduleCode}</code>
                          </td>
                          <td>{sch.classCode}</td>
                          <td>{sch.title}</td>
                          <td>{sch.eventDate}</td>
                          <td>{sch.timeSlot}</td>
                          <td>{sch.checkinOpen ? 'Đang mở' : 'Đóng'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'people' && (
            <div className="rbac-two-col">
              <div className="rbac-card">
                <h2>Danh sách Giáo viên</h2>
                <div className="rbac-table-wrap">
                  <table className="rbac-table">
                    <thead>
                      <tr>
                        <th>Mã GV</th>
                        <th>Họ tên</th>
                        <th>Chuyên môn</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.teachers.map((t) => (
                        <tr key={t.id}>
                          <td>
                            <code>{t.teacherCode}</code>
                          </td>
                          <td>{t.fullName}</td>
                          <td>{t.specialization}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="rbac-card">
                <h2>Danh sách Học viên</h2>
                <div className="rbac-table-wrap">
                  <table className="rbac-table">
                    <thead>
                      <tr>
                        <th>Mã HV</th>
                        <th>Họ tên</th>
                        <th>Điện thoại</th>
                        <th>Trạng thái</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.students.map((s) => (
                        <tr key={s.id}>
                          <td>
                            <code>{s.studentCode}</code>
                          </td>
                          <td>{s.fullName}</td>
                          <td>{s.phone}</td>
                          <td>{s.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
