import { useCallback, useEffect, useState } from 'react';
import { CalendarDots } from '@phosphor-icons/react';
import {
  ASSIGNABLE_ROLES,
  canAdminConfirmDisbursement,
  decideRefundRequest,
  disburseRefundRequest,
  fetchAdminOverview,
  resolveRefundPayoutStatus,
  ROLE_SHORT_LABELS,
  updateUserRole,
  useAuth,
} from '@/features/auth';
import type { AdminOverviewData, UserRole } from '@/features/auth';
import {
  CalendarPanel,
  FacilitiesPanel,
  ScheduleRulesPanel,
  SessionLockButton,
  TimetablePanel,
} from '@/features/schedules';
import { AdminTimesheetsPanel } from '@/features/teachers';
import { HttpClientError } from '@/shared/services';

type AdminTab =
  | 'users'
  | 'refunds'
  | 'timesheets'
  | 'classes'
  | 'timetable'
  | 'facilities'
  | 'calendar'
  | 'rules'
  | 'people'
  | 'audit';
type AssignableRole = Exclude<UserRole, 'admin'>;

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

export function AdminWorkspacePage() {
  const { user } = useAuth();
  const [data, setData] = useState<AdminOverviewData | null>(null);
  const [activeTab, setActiveTab] = useState<AdminTab>('users');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [decidingRefundId, setDecidingRefundId] = useState<number | null>(null);
  const [roleDrafts, setRoleDrafts] = useState<
    Record<number, { role: AssignableRole; profileId: string }>
  >({});

  const loadOverview = useCallback(async () => {
    setError(null);
    try {
      const overview = await fetchAdminOverview();
      setData(overview);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu Admin.');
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

  const handleRoleChange = async (
    userId: number,
    role: AssignableRole,
    options?: { teacherProfileId?: number; studentProfileId?: number; isActive?: boolean },
  ) => {
    setNotice(null);
    setError(null);
    try {
      await updateUserRole(userId, role, options);
      setRoleDrafts((prev) => {
        const next = { ...prev };
        delete next[userId];
        return next;
      });
      setNotice(`Đã cập nhật vai trò tài khoản #${userId} sang ${ROLE_SHORT_LABELS[role]}.`);
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Cập nhật phân quyền thất bại.');
    }
  };

  const handleRefundDecision = async (refundId: number, decision: 'approved' | 'rejected') => {
    if (decidingRefundId !== null) return;
    setNotice(null);
    setError(null);
    setDecidingRefundId(refundId);
    try {
      const msg = await decideRefundRequest(refundId, decision);
      setNotice(msg);
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Xử lý phê duyệt thất bại.');
    } finally {
      setDecidingRefundId(null);
    }
  };

  const handleDisburseRefund = async (refundId: number) => {
    if (decidingRefundId !== null) return;
    setNotice(null);
    setError(null);
    setDecidingRefundId(refundId);
    try {
      const msg = await disburseRefundRequest(refundId);
      setNotice(msg);
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Xác nhận chi tiền thất bại.');
    } finally {
      setDecidingRefundId(null);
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
            <div className="rbac-kpi-card">
              <span>Nhật ký hoạt động</span>
              <strong>{data.summary.auditLogsCount}</strong>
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
              aria-selected={activeTab === 'timesheets'}
              className={`rbac-tab${activeTab === 'timesheets' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('timesheets')}
            >
              Chấm công GV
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
              aria-selected={activeTab === 'timetable'}
              className={`rbac-tab${activeTab === 'timetable' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('timetable')}
              style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}
            >
              <CalendarDots size={15} weight="bold" aria-hidden="true" />
              <span>Thời khóa biểu</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'facilities'}
              className={`rbac-tab${activeTab === 'facilities' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('facilities')}
            >
              Cơ sở &amp; phòng học
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'calendar'}
              className={`rbac-tab${activeTab === 'calendar' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('calendar')}
            >
              Ca học &amp; ngày nghỉ
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'rules'}
              className={`rbac-tab${activeTab === 'rules' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('rules')}
            >
              Điều kiện xếp lịch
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
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'audit'}
              className={`rbac-tab${activeTab === 'audit' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('audit')}
            >
              Nhật ký hoạt động ({data.auditLogs.length})
            </button>
          </div>

          {activeTab === 'users' && (
            <div className="rbac-card">
              <h2>
                Quản lý phân quyền 4 vai trò (bảng <code>users</code>)
              </h2>
              <p className="rbac-muted" style={{ marginBottom: '0.9rem' }}>
                Hệ thống khóa cứng <strong>1 tài khoản Admin duy nhất</strong>. Admin chỉ phân quyền
                vai trò <strong>Giáo vụ</strong>, <strong>Giáo viên</strong> hoặc{' '}
                <strong>Học viên</strong> cho các tài khoản còn lại.
              </p>
              <div className="rbac-table-wrap">
                <table className="rbac-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Họ tên</th>
                      <th>Email</th>
                      <th>Vai trò &amp; Hồ sơ gắn kết</th>
                      <th>Đổi phân quyền &amp; Đồng bộ hồ sơ</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.users.map((u) => {
                      const draft = roleDrafts[u.id];
                      const targetRole = draft?.role ?? (u.role === 'admin' ? 'staff' : u.role);
                      const needsTeacherLink = targetRole === 'teacher' && !u.teacherId;
                      const needsStudentLink = targetRole === 'student' && !u.studentId;
                      const unlinkedTeachers = data.teachers.filter((t) => !t.userId);
                      const unlinkedStudents = data.students.filter((s) => !s.userId);
                      const needsProfilePicker = needsTeacherLink || needsStudentLink;
                      const isCurrentlyActive = Boolean(u.isActive);

                      return (
                        <tr key={u.id}>
                          <td>#{u.id}</td>
                          <td>
                            <div>{u.fullName}</div>
                            {!isCurrentlyActive && u.accountStatus !== 'pending_verification' && (
                              <span className="rbac-muted">Đang tạm khóa</span>
                            )}
                          </td>
                          <td>
                            <code>{u.email}</code>
                          </td>
                          <td>
                            <div>
                              <span className={`rbac-role-chip rbac-role-chip--${u.role}`}>
                                {ROLE_SHORT_LABELS[u.role]}
                              </span>
                            </div>
                            <div className="rbac-muted" style={{ marginTop: '0.25rem' }}>
                              {u.teacherCode && `GV: ${u.teacherCode}`}
                              {u.teacherCode && u.studentCode && ' • '}
                              {u.studentCode && `HV: ${u.studentCode}`}
                              {!u.teacherCode && !u.studentCode && 'Chưa gắn hồ sơ GV/HV'}
                            </div>
                          </td>
                          <td>
                            {u.role === 'admin' ? (
                              <span className="rbac-locked-badge">Admin duy nhất (Đã khóa)</span>
                            ) : u.accountStatus === 'pending_verification' ? (
                              <span className="rbac-locked-badge">Chờ Giáo vụ xác minh hồ sơ</span>
                            ) : (
                              <div className="rbac-stack" style={{ gap: '0.4rem' }}>
                                <div className="rbac-row-actions">
                                  <select
                                    aria-label={`Chọn vai trò cho ${u.email}`}
                                    value={targetRole}
                                    onChange={(e) => {
                                      const nextRole = e.target.value as AssignableRole;
                                      const requiresPick =
                                        (nextRole === 'teacher' && !u.teacherId) ||
                                        (nextRole === 'student' && !u.studentId);
                                      if (requiresPick) {
                                        setRoleDrafts((prev) => ({
                                          ...prev,
                                          [u.id]: { role: nextRole, profileId: '' },
                                        }));
                                        return;
                                      }
                                      void handleRoleChange(u.id, nextRole);
                                    }}
                                    className="rbac-select-inline"
                                  >
                                    {ASSIGNABLE_ROLES.map((r) => (
                                      <option key={r} value={r}>
                                        {ROLE_SHORT_LABELS[r]}
                                      </option>
                                    ))}
                                  </select>
                                  <button
                                    type="button"
                                    className="rbac-btn rbac-btn--outline rbac-btn--sm"
                                    onClick={() =>
                                      void handleRoleChange(
                                        u.id,
                                        (u.role === 'admin' ? 'staff' : u.role) as AssignableRole,
                                        { isActive: !isCurrentlyActive },
                                      )
                                    }
                                  >
                                    {isCurrentlyActive ? 'Tạm khóa' : 'Kích hoạt'}
                                  </button>
                                </div>

                                {needsProfilePicker && (
                                  <div className="rbac-row-actions">
                                    <select
                                      aria-label={`Chọn hồ sơ gắn kết cho ${u.email}`}
                                      className="rbac-select-inline"
                                      value={draft?.profileId ?? ''}
                                      onChange={(e) =>
                                        setRoleDrafts((prev) => ({
                                          ...prev,
                                          [u.id]: { role: targetRole, profileId: e.target.value },
                                        }))
                                      }
                                    >
                                      <option value="">
                                        {needsTeacherLink
                                          ? '-- Chọn hồ sơ GV chưa gắn --'
                                          : '-- Chọn hồ sơ HV chưa gắn --'}
                                      </option>
                                      {(needsTeacherLink ? unlinkedTeachers : unlinkedStudents).map(
                                        (p) => (
                                          <option key={p.id} value={p.id}>
                                            {'teacherCode' in p ? p.teacherCode : p.studentCode} —{' '}
                                            {p.fullName}
                                          </option>
                                        ),
                                      )}
                                    </select>
                                    <button
                                      type="button"
                                      className="rbac-btn rbac-btn--primary rbac-btn--sm"
                                      disabled={!draft?.profileId}
                                      onClick={() => {
                                        const pickedId = Number(draft?.profileId ?? 0);
                                        if (!pickedId) return;
                                        void handleRoleChange(
                                          u.id,
                                          targetRole,
                                          needsTeacherLink
                                            ? { teacherProfileId: pickedId }
                                            : { studentProfileId: pickedId },
                                        );
                                      }}
                                    >
                                      Xác nhận
                                    </button>
                                  </div>
                                )}
                              </div>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'timesheets' && <AdminTimesheetsPanel />}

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
                      <th>Trạng thái duyệt</th>
                      <th>Chi tiền &amp; Phê duyệt (chỉ Admin)</th>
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
                            user && Number(rf.requestedByUserId) === user.id ? (
                              <span className="rbac-locked-badge">
                                Không được tự duyệt phiếu tự tạo
                              </span>
                            ) : (
                              <div className="rbac-row-actions">
                                <button
                                  type="button"
                                  className="rbac-btn rbac-btn--primary rbac-btn--sm"
                                  disabled={decidingRefundId !== null}
                                  onClick={() => void handleRefundDecision(rf.id, 'approved')}
                                >
                                  {decidingRefundId === rf.id ? 'Đang xử lý...' : 'Duyệt'}
                                </button>
                                <button
                                  type="button"
                                  className="rbac-btn rbac-btn--danger rbac-btn--sm"
                                  disabled={decidingRefundId !== null}
                                  onClick={() => void handleRefundDecision(rf.id, 'rejected')}
                                >
                                  Từ chối
                                </button>
                              </div>
                            )
                          ) : rf.status === 'approved' ? (
                            resolveRefundPayoutStatus(rf) === 'disbursed' ? (
                              <span className="rbac-muted">
                                Đã chi ({rf.payoutReferenceCode ?? rf.approvedByName ?? 'Admin'})
                              </span>
                            ) : canAdminConfirmDisbursement(rf) ? (
                              <div className="rbac-row-actions">
                                <span className="rbac-muted">Chờ chi tiền</span>
                                <button
                                  type="button"
                                  className="rbac-btn rbac-btn--primary rbac-btn--sm"
                                  disabled={decidingRefundId !== null}
                                  onClick={() => void handleDisburseRefund(rf.id)}
                                >
                                  {decidingRefundId === rf.id
                                    ? 'Đang xử lý...'
                                    : 'Xác nhận đã chi tiền'}
                                </button>
                              </div>
                            ) : (
                              <span className="rbac-muted">Chờ đối soát chứng từ</span>
                            )
                          ) : (
                            <span className="rbac-muted">{rf.approvedByName ?? 'Đã từ chối'}</span>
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
                        <th>Khóa lịch</th>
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
                          <td>{sch.effectiveCheckinOpen ? 'Đang mở' : 'Đóng'}</td>
                          <td>
                            {Boolean(sch.isLocked) && <span className="rbac-tag">Đã khóa</span>}{' '}
                            <SessionLockButton schedule={sch} canUnlock onUpdated={loadOverview} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'timetable' && <TimetablePanel role="admin" />}
          {activeTab === 'facilities' && <FacilitiesPanel canEdit />}
          {activeTab === 'calendar' && <CalendarPanel canEdit />}
          {activeTab === 'rules' && <ScheduleRulesPanel canEdit />}

          {activeTab === 'people' && (
            <div className="rbac-stack">
              <div className="rbac-card">
                <h2>Danh sách Giáo viên (Hồ sơ đầy đủ — chỉ Admin)</h2>
                <p className="rbac-muted" style={{ marginBottom: '0.85rem' }}>
                  Chứng chỉ, thông tin liên hệ, địa chỉ và giới thiệu cá nhân chỉ hiển thị tại cổng
                  Admin. Giáo vụ chỉ thấy chuyên môn và khóa được phép dạy để xếp lớp.
                </p>
                <div className="rbac-table-wrap">
                  <table className="rbac-table">
                    <thead>
                      <tr>
                        <th>Mã GV</th>
                        <th>Họ tên</th>
                        <th>Chuyên môn</th>
                        <th>Bằng cấp / chứng chỉ</th>
                        <th>Khóa được dạy</th>
                        <th>Liên hệ &amp; địa chỉ</th>
                        <th>Giới thiệu</th>
                        <th>Trạng thái</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.teachers.map((t) => {
                        const isActive = t.isActive === undefined || Boolean(t.isActive);
                        return (
                          <tr key={t.id}>
                            <td>
                              <code>{t.teacherCode}</code>
                            </td>
                            <td>
                              <strong>{t.fullName}</strong>
                            </td>
                            <td>{t.specialization}</td>
                            <td>{t.qualification || <span className="rbac-muted">—</span>}</td>
                            <td>
                              {t.courseCodes?.length ? (
                                t.courseCodes.map((code) => (
                                  <code key={code} style={{ marginRight: '0.35rem' }}>
                                    {code}
                                  </code>
                                ))
                              ) : (
                                <span className="rbac-muted">Theo phân công của lớp</span>
                              )}
                            </td>
                            <td>
                              <div>{t.phone || '—'}</div>
                              {t.email && <div className="rbac-muted">{t.email}</div>}
                              {t.address && <div className="rbac-muted">{t.address}</div>}
                            </td>
                            <td>{t.bio || <span className="rbac-muted">—</span>}</td>
                            <td>
                              <span
                                className={`rbac-status ${isActive ? 'rbac-status--approved' : 'rbac-status--rejected'}`}
                              >
                                {isActive ? 'Hoạt động' : 'Ngừng'}
                              </span>
                            </td>
                          </tr>
                        );
                      })}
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

          {activeTab === 'audit' && (
            <div className="rbac-card">
              <h2>
                Nhật ký hoạt động hệ thống (bảng <code>audit_logs</code>)
              </h2>
              <p className="rbac-muted" style={{ marginBottom: '0.9rem' }}>
                Tự động ghi nhận mọi thao tác thay đổi dữ liệu của Admin, Giáo vụ, Giáo viên và Học
                viên (hiển thị tối đa 100 bản ghi gần nhất).
              </p>
              {data.auditLogs.length === 0 ? (
                <p className="rbac-muted">Chưa có bản ghi nhật ký hoạt động nào.</p>
              ) : (
                <div className="rbac-table-wrap">
                  <table className="rbac-table">
                    <thead>
                      <tr>
                        <th>Thời gian</th>
                        <th>Người thực hiện</th>
                        <th>Vai trò</th>
                        <th>Hành động</th>
                        <th>Bảng</th>
                        <th>Chi tiết</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.auditLogs.map((log) => (
                        <tr key={log.id}>
                          <td>
                            <code>{log.createdAt}</code>
                          </td>
                          <td>{log.actorName}</td>
                          <td>
                            <span className={`rbac-role-chip rbac-role-chip--${log.actorRole}`}>
                              {ROLE_SHORT_LABELS[log.actorRole]}
                            </span>
                          </td>
                          <td>
                            <code>{log.action}</code>
                          </td>
                          <td>
                            <code>{log.targetTable}</code>
                          </td>
                          <td>{log.detail}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}
