import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Buildings,
  CalendarBlank,
  CalendarDots,
  ChalkboardTeacher,
  ChartBar,
  Clock,
  CreditCard,
  FileText,
  GraduationCap,
  ListChecks,
  MagicWand,
  ShieldCheck,
  SlidersHorizontal,
  SquaresFour,
  UserCircle,
  UsersThree,
} from '@phosphor-icons/react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  AdminApplicationsPanel,
  AdminTeacherCvImportPanel,
  ASSIGNABLE_ROLES,
  canAdminConfirmDisbursement,
  decideRefundRequest,
  disburseRefundRequest,
  fetchAdminOverview,
  hasAnyRole,
  markManualLogoutRedirect,
  ProfilePanel,
  resolveRefundPayoutStatus,
  ROLE_SHORT_LABELS,
  updateUserRole,
  useAuth,
  WORKSPACE_ROUTE_ROLES,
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
import { PaymentVoidsPanel, TuitionDiscountsPanel } from '@/features/tuition';
import { StudentProfile360Panel, StudentProfile360TriggerButton } from '@/features/students';
import {
  EnrollmentReportPanel,
  LearningTeachingReportPanel,
  ReportExportPanel,
} from '@/features/reports';
import { RolePortalShell } from '@/layouts';
import type { RolePortalNavItem, RolePortalSwitchLink } from '@/layouts';
import { ROUTES } from '@/shared/constants';
import { HttpClientError } from '@/shared/services';

type AdminSection =
  | 'overview'
  | 'reports'
  | 'profile'
  | 'applications'
  | 'users'
  | 'teachers'
  | 'staff'
  | 'students'
  | 'refunds'
  | 'voids'
  | 'discounts'
  | 'timesheets'
  | 'classes'
  | 'timetable'
  | 'facilities'
  | 'calendar'
  | 'rules'
  | 'audit';

type AssignableRole = Exclude<UserRole, 'admin'>;

const VALID_SECTIONS: AdminSection[] = [
  'overview',
  'reports',
  'profile',
  'applications',
  'users',
  'teachers',
  'staff',
  'students',
  'refunds',
  'voids',
  'discounts',
  'timesheets',
  'classes',
  'timetable',
  'facilities',
  'calendar',
  'rules',
  'audit',
];

const SECTION_TITLES: Record<AdminSection, string> = {
  overview: 'Tổng quan',
  reports: 'Báo cáo vận hành',
  profile: 'Hồ sơ cá nhân',
  applications: 'Duyệt ứng tuyển',
  users: 'Tài khoản & Phân quyền',
  teachers: 'Hồ sơ Giáo viên',
  staff: 'Hồ sơ Giáo vụ',
  students: 'Hồ sơ Học viên',
  refunds: 'Phê duyệt hoàn tiền',
  voids: 'Hủy phiếu thu',
  discounts: 'Miễn giảm và học bổng',
  timesheets: 'Chấm công GV',
  classes: 'Tất cả lớp & lịch học',
  timetable: 'Thời khóa biểu',
  facilities: 'Cơ sở & phòng học',
  calendar: 'Ca học & ngày nghỉ',
  rules: 'Điều kiện xếp lịch',
  audit: 'Nhật ký hoạt động',
};

function parseAdminSection(raw: string | null): AdminSection {
  if (raw && (VALID_SECTIONS as string[]).includes(raw)) {
    return raw as AdminSection;
  }
  return 'overview';
}

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

export function AdminWorkspacePage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeSection = parseAdminSection(searchParams.get('section'));

  const [data, setData] = useState<AdminOverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [decidingRefundId, setDecidingRefundId] = useState<number | null>(null);
  const [roleDrafts, setRoleDrafts] = useState<
    Record<number, { role: AssignableRole; profileId: string }>
  >({});
  const [userSearch, setUserSearch] = useState('');
  const [userRoleFilter, setUserRoleFilter] = useState<'all' | UserRole>('all');
  const [showCvImporter, setShowCvImporter] = useState(false);
  const [cvImportUserId, setCvImportUserId] = useState<number | null>(null);
  const [profile360StudentId, setProfile360StudentId] = useState<number | null>(null);

  const selectSection = useCallback(
    (next: string) => {
      const target = parseAdminSection(next);
      setSearchParams(
        (prev) => {
          const updated = new URLSearchParams(prev);
          if (target === 'overview') updated.delete('section');
          else updated.set('section', target);
          return updated;
        },
        { replace: true },
      );
      setShowCvImporter(false);
      setCvImportUserId(null);
      setError(null);
      setNotice(null);
    },
    [setSearchParams],
  );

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

  const handleLogout = async () => {
    markManualLogoutRedirect();
    await logout();
    navigate(ROUTES.HOME, { replace: true });
  };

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
      setError(err instanceof HttpClientError ? err.message : 'Cập nhật vai trò thất bại.');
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
      setError(err instanceof HttpClientError ? err.message : 'Xử lý hoàn tiền thất bại.');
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
      setError(err instanceof HttpClientError ? err.message : 'Xác nhận chi hoàn tiền thất bại.');
    } finally {
      setDecidingRefundId(null);
    }
  };

  const staffUsers = useMemo(
    () => (data?.users ?? []).filter((u) => u.role === 'staff'),
    [data?.users],
  );

  const filteredUsers = useMemo(() => {
    const q = userSearch.trim().toLowerCase();
    return (data?.users ?? []).filter((u) => {
      if (userRoleFilter !== 'all' && u.role !== userRoleFilter) return false;
      if (!q) return true;
      return (
        u.fullName.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q) ||
        (u.teacherCode ?? '').toLowerCase().includes(q) ||
        (u.studentCode ?? '').toLowerCase().includes(q)
      );
    });
  }, [data?.users, userRoleFilter, userSearch]);

  const navItems: RolePortalNavItem[] = useMemo(
    () => [
      { id: 'overview', label: 'Tổng quan', icon: <SquaresFour size={17} weight="bold" /> },
      { id: 'profile', label: 'Hồ sơ cá nhân', icon: <UserCircle size={17} weight="bold" /> },
      {
        id: 'applications',
        label: 'Duyệt ứng tuyển',
        icon: <FileText size={17} weight="bold" />,
        badge: data?.summary.pendingApplicationsCount || undefined,
      },
      {
        id: 'users',
        label: 'Phân quyền tài khoản',
        icon: <ShieldCheck size={17} weight="bold" />,
        badge: data?.summary.usersCount || undefined,
      },
      {
        id: 'teachers',
        label: 'Hồ sơ Giáo viên',
        icon: <UsersThree size={17} weight="bold" />,
        badge: data?.teachers.length || undefined,
      },
      {
        id: 'staff',
        label: 'Hồ sơ Giáo vụ',
        icon: <UsersThree size={17} weight="bold" />,
        badge: staffUsers.length || undefined,
      },
      {
        id: 'students',
        label: 'Hồ sơ Học viên',
        icon: <GraduationCap size={17} weight="bold" />,
        badge: data?.students.length || undefined,
      },
      {
        id: 'refunds',
        label: 'Phê duyệt hoàn tiền',
        icon: <CreditCard size={17} weight="bold" />,
        badge: data?.summary.pendingRefundsCount || undefined,
      },
      {
        id: 'voids',
        label: 'Hủy phiếu thu',
        icon: <CreditCard size={17} weight="bold" />,
      },
      {
        id: 'discounts',
        label: 'Miễn giảm và học bổng',
        icon: <GraduationCap size={17} weight="bold" />,
      },
      {
        id: 'timesheets',
        label: 'Chấm công GV',
        icon: <Clock size={17} weight="bold" />,
      },
      {
        id: 'classes',
        label: 'Tất cả lớp & lịch học',
        icon: <ChalkboardTeacher size={17} weight="bold" />,
        badge: data?.classes.length || undefined,
      },
      {
        id: 'timetable',
        label: 'Thời khóa biểu',
        icon: <CalendarBlank size={17} weight="bold" />,
      },
      {
        id: 'facilities',
        label: 'Cơ sở & phòng học',
        icon: <Buildings size={17} weight="bold" />,
      },
      {
        id: 'calendar',
        label: 'Ca học & ngày nghỉ',
        icon: <CalendarDots size={17} weight="bold" />,
      },
      {
        id: 'rules',
        label: 'Điều kiện xếp lịch',
        icon: <SlidersHorizontal size={17} weight="bold" />,
      },
      {
        id: 'audit',
        label: 'Nhật ký hoạt động',
        icon: <ListChecks size={17} weight="bold" />,
      },
      {
        id: 'reports',
        label: 'Báo cáo vận hành',
        icon: <ChartBar size={17} weight="bold" />,
      },
    ],
    [data, staffUsers.length],
  );

  const switchLinks: RolePortalSwitchLink[] = useMemo(() => {
    const links: RolePortalSwitchLink[] = [{ label: 'Admin', to: ROUTES.ADMIN, active: true }];
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.staff)) {
      links.push({ label: 'Giáo vụ', to: ROUTES.STAFF });
    }
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.teacher)) {
      links.push({ label: 'Giáo viên', to: ROUTES.TEACHER });
    }
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.student)) {
      links.push({ label: 'Học viên', to: ROUTES.STUDENT });
    }
    return links;
  }, [user?.role]);

  return (
    <RolePortalShell
      portalGroupLabel="QUẢN TRỊ HỆ THỐNG"
      portalSubtitle="Admin • Toàn quyền trung tâm"
      roleBadgeLabel="CẤP 4 — ADMIN"
      roleBadgeTone="blue"
      avatarTone="admin"
      userName={user?.fullName ?? 'Quản trị viên'}
      userRoleLabel="Admin"
      activeSection={activeSection}
      activeSectionTitle={SECTION_TITLES[activeSection]}
      navItems={navItems}
      onSelectSection={selectSection}
      onOpenProfile={() => selectSection('profile')}
      switchLinks={switchLinks}
      homeHref={ROUTES.HOME}
      onLogout={() => void handleLogout()}
    >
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

      {activeSection === 'profile' ? (
        <ProfilePanel />
      ) : activeSection === 'applications' ? (
        <AdminApplicationsPanel onUpdated={loadOverview} />
      ) : activeSection === 'timesheets' ? (
        <AdminTimesheetsPanel />
      ) : activeSection === 'timetable' ? (
        <TimetablePanel role="admin" />
      ) : activeSection === 'facilities' ? (
        <FacilitiesPanel canEdit />
      ) : activeSection === 'calendar' ? (
        <CalendarPanel canEdit />
      ) : activeSection === 'rules' ? (
        <ScheduleRulesPanel canEdit />
      ) : activeSection === 'reports' ? (
        <div className="rp-stack">
          <ReportExportPanel roleScope="admin" />
          <EnrollmentReportPanel />
          <LearningTeachingReportPanel />
        </div>
      ) : loading ? (
        <div className="rp-card" role="status">
          Đang tải dữ liệu quản trị...
        </div>
      ) : !data ? (
        <div className="rp-card">
          <button
            type="button"
            className="rp-btn rp-btn--primary"
            onClick={() => void loadOverview()}
          >
            Tải lại dữ liệu Admin
          </button>
        </div>
      ) : (
        <>
          {activeSection === 'overview' && (
            <div className="rp-stack">
              <div className="rp-three-col">
                <div className="rp-card">
                  <div className="rp-muted">Tài khoản hệ thống</div>
                  <strong style={{ fontSize: '1.45rem' }}>{data.summary.usersCount}</strong>
                  <div className="rp-muted">
                    {data.teachers.length} GV • {staffUsers.length} Giáo vụ • {data.students.length}{' '}
                    HV
                  </div>
                </div>
                <div className="rp-card">
                  <div className="rp-muted">Ứng tuyển chờ duyệt</div>
                  <strong style={{ fontSize: '1.45rem' }}>
                    {data.summary.pendingApplicationsCount ?? 0}
                  </strong>
                  <button
                    type="button"
                    className="rp-btn rp-btn--outline rp-btn--sm"
                    style={{ marginTop: '0.45rem' }}
                    onClick={() => selectSection('applications')}
                  >
                    Mở hàng đợi CV
                  </button>
                </div>
                <div className="rp-card">
                  <div className="rp-muted">Hoàn tiền chờ duyệt</div>
                  <strong style={{ fontSize: '1.45rem' }}>
                    {data.summary.pendingRefundsCount}
                  </strong>
                  <button
                    type="button"
                    className="rp-btn rp-btn--outline rp-btn--sm"
                    style={{ marginTop: '0.45rem' }}
                    onClick={() => selectSection('refunds')}
                  >
                    Xem hoàn tiền
                  </button>
                </div>
              </div>
              <div className="rp-three-col">
                <div className="rp-card">
                  <div className="rp-muted">Tổng số lớp</div>
                  <strong style={{ fontSize: '1.35rem' }}>{data.summary.classesCount}</strong>
                </div>
                <div className="rp-card">
                  <div className="rp-muted">Tổng buổi học</div>
                  <strong style={{ fontSize: '1.35rem' }}>{data.summary.schedulesCount}</strong>
                </div>
                <div className="rp-card">
                  <div className="rp-muted">Nhật ký gần đây</div>
                  <strong style={{ fontSize: '1.35rem' }}>{data.summary.auditLogsCount}</strong>
                </div>
              </div>
            </div>
          )}

          {activeSection === 'users' &&
            (showCvImporter ? (
              <AdminTeacherCvImportPanel
                users={data.users}
                initialLinkUserId={cvImportUserId}
                onImported={loadOverview}
                onClose={() => {
                  setShowCvImporter(false);
                  setCvImportUserId(null);
                }}
              />
            ) : (
              <div className="rp-card rp-stack">
                <div className="rp-stack" style={{ gap: '0.75rem' }}>
                  <div>
                    <h2>Quản lý phân quyền tài khoản ({filteredUsers.length})</h2>
                    <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                      Hệ thống khóa cứng <strong>1 tài khoản Admin duy nhất</strong>. Với ứng viên
                      mới, hãy duyệt tại mục <strong>Duyệt ứng tuyển</strong> hoặc dùng{' '}
                      <strong>Import CV thiết lập GV</strong> để hệ thống trích xuất bản nháp, tự
                      tạo hồ sơ và cấp quyền.
                    </p>
                  </div>
                  <div className="rp-toolbar">
                    <input
                      type="search"
                      className="rp-search-input"
                      aria-label="Tìm tài khoản theo tên, email hoặc mã GV/HV"
                      placeholder="Tìm tên, email, mã GV/HV..."
                      value={userSearch}
                      onChange={(e) => setUserSearch(e.target.value)}
                    />
                    <select
                      className="rp-select-toolbar"
                      aria-label="Lọc theo vai trò"
                      value={userRoleFilter}
                      onChange={(e) => setUserRoleFilter(e.target.value as 'all' | UserRole)}
                    >
                      <option value="all">Tất cả vai trò</option>
                      <option value="admin">Admin</option>
                      <option value="staff">Giáo vụ</option>
                      <option value="teacher">Giáo viên</option>
                      <option value="student">Học viên</option>
                    </select>
                    <button
                      type="button"
                      className="rp-btn rp-btn--primary"
                      style={{ height: '38px' }}
                      onClick={() => {
                        setCvImportUserId(null);
                        setShowCvImporter((prev) => (cvImportUserId !== null ? true : !prev));
                      }}
                    >
                      <MagicWand size={15} weight="bold" aria-hidden="true" />
                      <span>Import CV thiết lập GV</span>
                    </button>
                  </div>
                </div>

                <div className="rp-table-wrap">
                  <table className="rp-table">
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
                      {filteredUsers.map((u) => {
                        const draft = roleDrafts[u.id];
                        const targetRole = draft?.role ?? (u.role === 'admin' ? 'staff' : u.role);
                        const needsTeacherLink = targetRole === 'teacher' && !u.teacherId;
                        const needsStudentLink = targetRole === 'student' && !u.studentId;
                        // Only offer unlinked ACTIVE teacher profiles
                        const unlinkedTeachers = data.teachers.filter(
                          (t) => !t.userId && (t.isActive === undefined || Boolean(t.isActive)),
                        );
                        const unlinkedStudents = data.students.filter((s) => !s.userId);
                        const needsProfilePicker = needsTeacherLink || needsStudentLink;
                        const isCurrentlyActive = Boolean(u.isActive);

                        return (
                          <tr key={u.id}>
                            <td>#{u.id}</td>
                            <td>
                              <div>{u.fullName}</div>
                              {!isCurrentlyActive && u.accountStatus !== 'pending_verification' && (
                                <span className="rp-muted">Đang tạm khóa</span>
                              )}
                            </td>
                            <td>
                              <code>{u.email}</code>
                            </td>
                            <td>
                              <span className={`rbac-role-chip rbac-role-chip--${u.role}`}>
                                {ROLE_SHORT_LABELS[u.role]}
                              </span>
                              <div className="rp-muted" style={{ marginTop: '0.25rem' }}>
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
                                <span className="rbac-locked-badge">
                                  Chờ Giáo vụ xác minh hồ sơ
                                </span>
                              ) : (
                                <div className="rp-stack" style={{ gap: '0.4rem' }}>
                                  <div className="rp-row-actions">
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
                                      className="rp-select-inline"
                                    >
                                      {ASSIGNABLE_ROLES.map((r) => (
                                        <option key={r} value={r}>
                                          {ROLE_SHORT_LABELS[r]}
                                        </option>
                                      ))}
                                    </select>
                                    <button
                                      type="button"
                                      className="rp-btn rp-btn--outline rp-btn--sm"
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
                                    <div className="rp-row-actions">
                                      <select
                                        aria-label={`Chọn hồ sơ gắn kết cho ${u.email}`}
                                        className="rp-select-inline"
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
                                            ? '-- Chọn hồ sơ GV đang hoạt động --'
                                            : '-- Chọn hồ sơ HV chưa gắn --'}
                                        </option>
                                        {(needsTeacherLink
                                          ? unlinkedTeachers
                                          : unlinkedStudents
                                        ).map((p) => (
                                          <option key={p.id} value={p.id}>
                                            {'teacherCode' in p ? p.teacherCode : p.studentCode} —{' '}
                                            {p.fullName}
                                          </option>
                                        ))}
                                      </select>
                                      <button
                                        type="button"
                                        className="rp-btn rp-btn--primary rp-btn--sm"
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
                                      {needsTeacherLink && (
                                        <button
                                          type="button"
                                          className="rp-btn rp-btn--outline rp-btn--sm"
                                          onClick={() => {
                                            setCvImportUserId(u.id);
                                            setShowCvImporter(true);
                                            window.scrollTo({ top: 0, behavior: 'smooth' });
                                          }}
                                        >
                                          Import CV tạo hồ sơ GV
                                        </button>
                                      )}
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
            ))}

          {activeSection === 'teachers' &&
            (showCvImporter ? (
              <AdminTeacherCvImportPanel
                users={data.users}
                initialLinkUserId={cvImportUserId}
                onImported={loadOverview}
                onClose={() => {
                  setShowCvImporter(false);
                  setCvImportUserId(null);
                }}
              />
            ) : (
              <div className="rp-card rp-stack">
                <div className="rp-card__head" style={{ marginBottom: 0 }}>
                  <div>
                    <h2>Hồ sơ Giáo viên (đầy đủ — chỉ Admin xem)</h2>
                    <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                      Chứng chỉ, địa chỉ, liên hệ cá nhân và giới thiệu chỉ hiển thị tại cổng Admin.
                    </p>
                  </div>
                  <button
                    type="button"
                    className="rp-btn rp-btn--primary"
                    style={{ height: '38px' }}
                    onClick={() => {
                      setCvImportUserId(null);
                      setShowCvImporter((prev) => (cvImportUserId !== null ? true : !prev));
                    }}
                  >
                    <MagicWand size={15} weight="bold" aria-hidden="true" />
                    <span>Import CV thiết lập GV</span>
                  </button>
                </div>
                <div className="rp-table-wrap">
                  <table className="rp-table">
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
                            <td>{t.qualification || <span className="rp-muted">—</span>}</td>
                            <td>
                              {t.courseCodes?.length ? (
                                t.courseCodes.map((code) => (
                                  <code key={code} style={{ marginRight: '0.35rem' }}>
                                    {code}
                                  </code>
                                ))
                              ) : (
                                <span className="rp-muted">Theo phân công của lớp</span>
                              )}
                            </td>
                            <td>
                              <div>{t.phone || '—'}</div>
                              {t.email && <div className="rp-muted">{t.email}</div>}
                              {t.address && <div className="rp-muted">{t.address}</div>}
                            </td>
                            <td>{t.bio || <span className="rp-muted">—</span>}</td>
                            <td>
                              <span
                                className={`rp-status ${isActive ? 'rp-status--ok' : 'rp-status--danger'}`}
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
            ))}

          {activeSection === 'staff' && (
            <div className="rp-card rp-stack">
              <div>
                <h2>Hồ sơ Giáo vụ (chỉ Admin xem)</h2>
                <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                  Tổng hợp thông tin liên hệ, bộ phận, địa chỉ và ghi chú của toàn bộ tài khoản Giáo
                  vụ.
                </p>
              </div>
              {staffUsers.length === 0 ? (
                <div className="rp-empty-box">Chưa có tài khoản Giáo vụ nào.</div>
              ) : (
                <div className="rp-table-wrap">
                  <table className="rp-table">
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Họ tên</th>
                        <th>Email</th>
                        <th>Bộ phận</th>
                        <th>SĐT</th>
                        <th>Địa chỉ</th>
                        <th>Ghi chú</th>
                        <th>Trạng thái</th>
                      </tr>
                    </thead>
                    <tbody>
                      {staffUsers.map((st) => {
                        const isActive = Boolean(st.isActive);
                        return (
                          <tr key={st.id}>
                            <td>#{st.id}</td>
                            <td>
                              <strong>{st.fullName}</strong>
                            </td>
                            <td>
                              <code>{st.email}</code>
                            </td>
                            <td>{st.department || <span className="rp-muted">—</span>}</td>
                            <td>{st.phone || <span className="rp-muted">—</span>}</td>
                            <td>{st.address || <span className="rp-muted">—</span>}</td>
                            <td>{st.bio || <span className="rp-muted">—</span>}</td>
                            <td>
                              <span
                                className={`rp-status ${isActive ? 'rp-status--ok' : 'rp-status--danger'}`}
                              >
                                {isActive ? 'Hoạt động' : 'Tạm khóa'}
                              </span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {activeSection === 'students' && (
            <div className="rp-card rp-stack">
              <h2>Danh sách Học viên ({data.students.length})</h2>
              <div className="rp-table-wrap">
                <table className="rp-table">
                  <thead>
                    <tr>
                      <th>Mã HV</th>
                      <th>Họ tên</th>
                      <th>Điện thoại</th>
                      <th>Email</th>
                      <th>Trạng thái</th>
                      <th>Hồ sơ 360°</th>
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
                        <td>{s.email || '—'}</td>
                        <td>{s.status}</td>
                        <td>
                          <StudentProfile360TriggerButton
                            onClick={() => setProfile360StudentId(s.id)}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {profile360StudentId !== null && (
                <StudentProfile360Panel
                  studentId={profile360StudentId}
                  mode="drawer"
                  onClose={() => setProfile360StudentId(null)}
                />
              )}
            </div>
          )}

          {activeSection === 'voids' && (
            <PaymentVoidsPanel mode="admin" onDataChanged={loadOverview} />
          )}

          {activeSection === 'discounts' && (
            <TuitionDiscountsPanel mode="admin" onDataChanged={loadOverview} />
          )}

          {activeSection === 'refunds' && (
            <div className="rp-card rp-stack">
              <h2>Danh sách đề nghị hoàn tiền cần Admin phê duyệt</h2>
              <div className="rp-table-wrap">
                <table className="rp-table">
                  <thead>
                    <tr>
                      <th>Mã phiếu</th>
                      <th>Học viên / Lớp</th>
                      <th>Số tiền</th>
                      <th>Người lập (Giáo vụ)</th>
                      <th>Lý do</th>
                      <th>Trạng thái</th>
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
                              <div className="rp-row-actions">
                                <button
                                  type="button"
                                  className="rp-btn rp-btn--primary rp-btn--sm"
                                  disabled={decidingRefundId !== null}
                                  onClick={() => void handleRefundDecision(rf.id, 'approved')}
                                >
                                  {decidingRefundId === rf.id ? 'Đang xử lý...' : 'Duyệt'}
                                </button>
                                <button
                                  type="button"
                                  className="rp-btn rp-btn--danger rp-btn--sm"
                                  disabled={decidingRefundId !== null}
                                  onClick={() => void handleRefundDecision(rf.id, 'rejected')}
                                >
                                  Từ chối
                                </button>
                              </div>
                            )
                          ) : rf.status === 'approved' ? (
                            resolveRefundPayoutStatus(rf) === 'disbursed' ? (
                              <span className="rp-muted">
                                Đã chi ({rf.payoutReferenceCode ?? rf.approvedByName ?? 'Admin'})
                              </span>
                            ) : canAdminConfirmDisbursement(rf) ? (
                              <div className="rp-row-actions">
                                <span className="rp-muted">Chờ chi tiền</span>
                                <button
                                  type="button"
                                  className="rp-btn rp-btn--primary rp-btn--sm"
                                  disabled={decidingRefundId !== null}
                                  onClick={() => void handleDisburseRefund(rf.id)}
                                >
                                  {decidingRefundId === rf.id
                                    ? 'Đang xử lý...'
                                    : 'Xác nhận đã chi tiền'}
                                </button>
                              </div>
                            ) : (
                              <span className="rp-muted">Chờ đối soát chứng từ</span>
                            )
                          ) : (
                            <span className="rp-muted">{rf.approvedByName ?? 'Đã từ chối'}</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeSection === 'classes' && (
            <div className="rp-stack">
              <div className="rp-card rp-stack">
                <h2>Tất cả lớp học toàn trung tâm</h2>
                <div className="rp-table-wrap">
                  <table className="rp-table">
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

              <div className="rp-card rp-stack">
                <h2>Lịch học toàn trung tâm</h2>
                <div className="rp-table-wrap">
                  <table className="rp-table">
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
                            {Boolean(sch.isLocked) && <span className="rp-tag">Đã khóa</span>}{' '}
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

          {activeSection === 'audit' && (
            <div className="rp-card rp-stack">
              <div>
                <h2>
                  Nhật ký hoạt động hệ thống (bảng <code>audit_logs</code>)
                </h2>
                <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                  Tự động ghi nhận mọi thao tác thay đổi dữ liệu của 4 vai trò (tối đa 100 bản ghi
                  gần nhất).
                </p>
              </div>
              {data.auditLogs.length === 0 ? (
                <div className="rp-empty-box">Chưa có bản ghi nhật ký hoạt động nào.</div>
              ) : (
                <div className="rp-table-wrap">
                  <table className="rp-table">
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
    </RolePortalShell>
  );
}
