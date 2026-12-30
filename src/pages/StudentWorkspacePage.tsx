import { TuitionDiscountsPanel } from '@/features/tuition';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Briefcase,
  CalendarBlank,
  CalendarCheck,
  ChartBar,
  CheckSquare,
  CreditCard,
  Desktop,
  Gift,
  Medal,
  NotePencil,
  SquaresFour,
  UserCircle,
} from '@phosphor-icons/react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  ApplyRolePanel,
  fetchProfileRequest,
  fetchStudentDashboard,
  formatCheckinClosedReason,
  formatInvoiceStatusLabel,
  getDisbursedRefundAmount,
  getNetPaidAmount,
  getPendingPayoutAmount,
  hasAnyRole,
  markManualLogoutRedirect,
  ProfilePanel,
  ROLE_SHORT_LABELS,
  submitStudentCheckIn,
  submitStudentEnrollment,
  submitStudentExamRegistration,
  useAuth,
  WORKSPACE_ROUTE_ROLES,
} from '@/features/auth';
import type { StudentDashboardData, UserProfileData, UserRole } from '@/features/auth';
import {
  StudentMockTestView,
  StudentOverviewView,
  StudentProfile360Panel,
  StudentPromoView,
  StudentRegisterView,
} from '@/features/students';
import { StudentAttendanceSummaryCard } from '@/features/attendance';
import { CertificatesPanel } from '@/features/certificates';
import { WaitlistPanel } from '@/features/enrollments';
import { formatEffectiveTeacher, ScheduleNotices, TimetablePanel } from '@/features/schedules';
import { RolePortalShell } from '@/layouts';
import type { RolePortalNavItem, RolePortalSwitchLink } from '@/layouts';
import { ROUTES } from '@/shared/constants';
import { HttpClientError } from '@/shared/services';

type StudentSection =
  | 'overview'
  | 'profile-360'
  | 'profile'
  | 'register'
  | 'mock-test'
  | 'tuition'
  | 'promotions'
  | 'timetable'
  | 'schedules'
  | 'attendance'
  | 'grades'
  | 'apply';

const VALID_SECTIONS: StudentSection[] = [
  'overview',
  'profile-360',
  'profile',
  'register',
  'mock-test',
  'tuition',
  'promotions',
  'timetable',
  'schedules',
  'attendance',
  'grades',
  'apply',
];

const SECTION_TITLES: Record<StudentSection, string> = {
  overview: 'Tổng quan',
  'profile-360': 'Hồ sơ học tập 360°',
  profile: 'Hồ sơ cá nhân',
  register: 'Đăng ký học/thi',
  'mock-test': 'Thi thử',
  tuition: 'Thanh toán',
  promotions: 'Ưu đãi học phí',
  timetable: 'Thời khóa biểu',
  schedules: 'Lịch học & thi',
  attendance: 'Chuyên cần',
  grades: 'Điểm số',
  apply: 'Ứng tuyển GV / Giáo vụ',
};

function parseStudentSection(raw: string | null): StudentSection {
  if (raw && (VALID_SECTIONS as string[]).includes(raw)) {
    return raw as StudentSection;
  }
  return 'overview';
}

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
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeSection = parseStudentSection(searchParams.get('section'));
  const isAdmin = user?.role === 'admin';

  const [data, setData] = useState<StudentDashboardData | null>(null);
  const [profile, setProfile] = useState<UserProfileData | null>(null);
  const [loading, setLoading] = useState(true);
  const [isCheckingIn, setIsCheckingIn] = useState(false);
  const [isSubmittingReg, setIsSubmittingReg] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [adminOverrideReason, setAdminOverrideReason] = useState('');

  const selectSection = useCallback(
    (next: string) => {
      const target = parseStudentSection(next);
      setSearchParams(
        (prev) => {
          const updated = new URLSearchParams(prev);
          if (target === 'overview') updated.delete('section');
          else updated.set('section', target);
          return updated;
        },
        { replace: true },
      );
      setError(null);
      setNotice(null);
    },
    [setSearchParams],
  );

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
    void Promise.allSettled([fetchStudentDashboard(), fetchProfileRequest()])
      .then(([dashRes, profRes]) => {
        if (cancelled) return;
        if (dashRes.status === 'fulfilled') {
          setData(dashRes.value);
          setError(null);
        } else {
          const err = dashRes.reason;
          setError(
            err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu học viên.',
          );
        }
        if (profRes.status === 'fulfilled') {
          setProfile(profRes.value);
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

  const handleEnrollClass = async (classId: number) => {
    if (isSubmittingReg || !data) return;
    setNotice(null);
    setError(null);
    setIsSubmittingReg(true);
    const targetId = isAdmin ? (data.activeStudentId ?? undefined) : undefined;
    try {
      const msg = await submitStudentEnrollment(classId, targetId);
      setNotice(msg);
      await loadDashboard(targetId);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Gửi đăng ký lớp thất bại.');
    } finally {
      setIsSubmittingReg(false);
    }
  };

  const handleRegisterExam = async (scheduleId: number, note?: string) => {
    if (isSubmittingReg || !data) return;
    setNotice(null);
    setError(null);
    setIsSubmittingReg(true);
    const targetId = isAdmin ? (data.activeStudentId ?? undefined) : undefined;
    try {
      const msg = await submitStudentExamRegistration(scheduleId, note, targetId);
      setNotice(msg);
      await loadDashboard(targetId);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Gửi đăng ký kỳ thi thất bại.');
    } finally {
      setIsSubmittingReg(false);
    }
  };

  const navItems: RolePortalNavItem[] = useMemo(
    () => [
      { id: 'overview', label: 'Tổng quan', icon: <SquaresFour size={17} weight="bold" /> },
      {
        id: 'profile-360',
        label: 'Hồ sơ 360°',
        icon: <ChartBar size={17} weight="bold" />,
      },
      { id: 'profile', label: 'Hồ sơ cá nhân', icon: <UserCircle size={17} weight="bold" /> },
      { id: 'register', label: 'Đăng ký học/thi', icon: <NotePencil size={17} weight="bold" /> },
      { id: 'mock-test', label: 'Thi thử', icon: <Desktop size={17} weight="bold" /> },
      {
        id: 'tuition',
        label: 'Thanh toán',
        icon: <CreditCard size={17} weight="bold" />,
        badge: data?.tuitionInvoices.length || undefined,
      },
      {
        id: 'promotions',
        label: 'Ưu đãi học phí',
        icon: <Gift size={17} weight="bold" />,
        badge: 'HOT',
        badgeTone: 'hot',
      },
      {
        id: 'timetable',
        label: 'Thời khóa biểu',
        icon: <CalendarBlank size={17} weight="bold" />,
      },
      {
        id: 'schedules',
        label: 'Lịch học & thi',
        icon: <CalendarCheck size={17} weight="bold" />,
        badge: data
          ? data.schedules.length + (data.catalog?.examRegistrations.length ?? 0) || undefined
          : undefined,
      },
      { id: 'attendance', label: 'Chuyên cần', icon: <CheckSquare size={17} weight="bold" /> },
      { id: 'grades', label: 'Điểm số', icon: <Medal size={17} weight="bold" /> },
      ...(!isAdmin
        ? [
            {
              id: 'apply',
              label: 'Ứng tuyển GV / Giáo vụ',
              icon: <Briefcase size={17} weight="bold" />,
            },
          ]
        : []),
    ],
    [data, isAdmin],
  );

  const switchLinks: RolePortalSwitchLink[] = useMemo(() => {
    if (!isAdmin) return [];
    const links: RolePortalSwitchLink[] = [];
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.admin)) {
      links.push({ label: 'Admin', to: ROUTES.ADMIN });
    }
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.staff)) {
      links.push({ label: 'Giáo vụ', to: ROUTES.STAFF });
    }
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.teacher)) {
      links.push({ label: 'Giáo viên', to: ROUTES.TEACHER });
    }
    links.push({ label: 'Học viên', to: ROUTES.STUDENT, active: true });
    return links;
  }, [isAdmin, user?.role]);

  const studentCode = profile?.studentProfile?.studentCode;
  const portalSubtitle = isAdmin
    ? 'Admin • Xem & thao tác hộ HV'
    : studentCode
      ? `Cổng học viên • ${studentCode}`
      : 'Cổng học viên';

  const activeStudentLabel = useMemo(() => {
    if (isAdmin && data?.activeStudentId !== null && data?.availableStudents.length) {
      const target = data.availableStudents.find((st) => st.id === data.activeStudentId);
      if (target) return target.fullName;
    }
    return user?.fullName ?? 'Học viên';
  }, [isAdmin, data, user?.fullName]);

  return (
    <RolePortalShell
      portalGroupLabel="HỌC VIÊN"
      portalSubtitle={portalSubtitle}
      roleBadgeLabel={isAdmin ? 'CẤP 4 — ADMIN (HỘ HV)' : 'CẤP 1 — HỌC VIÊN'}
      roleBadgeTone={isAdmin ? 'blue' : 'navy'}
      avatarTone={isAdmin ? 'admin' : 'student'}
      userName={user?.fullName ?? 'Học viên'}
      userRoleLabel={user ? ROLE_SHORT_LABELS[user.role] : 'Học viên'}
      activeSection={activeSection}
      activeSectionTitle={SECTION_TITLES[activeSection]}
      navItems={navItems}
      onSelectSection={selectSection}
      onOpenProfile={() => selectSection('profile')}
      switchLinks={switchLinks}
      homeHref={ROUTES.HOME}
      onLogout={() => void handleLogout()}
    >
      {user?.role === 'student' && user.studentId != null && <ScheduleNotices key={user.id} />}
      {user?.role === 'student' &&
        user.studentId != null &&
        data?.activeStudentId === user.studentId &&
        data.tuitionInvoices
          .filter((inv) => inv.reminderDue)
          .map((inv) => (
            <p className="rp-alert rp-alert--info" key={inv.id}>
              Học phí lớp {inv.classCode} đến hạn ngày {inv.dueDate}. Phiếu {inv.invoiceCode} còn
              phải đóng <strong>{formatMoney(Number(inv.remainingBalance))}</strong>.
            </p>
          ))}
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

      {isAdmin && data && data.availableStudents.length > 0 && activeSection !== 'profile' && (
        <div className="rp-selector-bar">
          <label htmlFor="admin-student-selector">
            Chọn học viên để kiểm tra &amp; điểm danh hộ:
          </label>
          <select
            id="admin-student-selector"
            className="rp-select-inline"
            value={data.activeStudentId ?? ''}
            disabled={isCheckingIn || isSubmittingReg}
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

      {activeSection === 'profile' ? (
        <ProfilePanel onProfileUpdated={setProfile} />
      ) : activeSection === 'apply' && !isAdmin ? (
        <ApplyRolePanel />
      ) : activeSection === 'mock-test' ? (
        <StudentMockTestView />
      ) : activeSection === 'timetable' ? (
        <TimetablePanel role="student" />
      ) : loading ? (
        <div className="rp-card" role="status">
          Đang tải thông tin học tập...
        </div>
      ) : !data ? (
        <div className="rp-card">
          <button
            type="button"
            className="rp-btn rp-btn--primary"
            onClick={() => void loadDashboard()}
          >
            Tải lại thông tin học tập
          </button>
        </div>
      ) : (
        <>
          {activeSection === 'overview' && (
            <StudentOverviewView
              studentName={activeStudentLabel}
              data={data}
              profile={profile}
              onNavigate={selectSection}
            />
          )}

          {activeSection === 'profile-360' &&
            (data.activeStudentId !== null ? (
              <StudentProfile360Panel studentId={data.activeStudentId} mode="embedded" />
            ) : (
              <div className="rp-card">
                Vui lòng chọn một hồ sơ học viên hợp lệ để xem Hồ sơ học tập 360°.
              </div>
            ))}

          {activeSection === 'register' && (
            <div className="rp-stack">
              <StudentRegisterView
                openClasses={data.catalog?.openClasses ?? []}
                examSchedules={data.catalog?.examSchedules ?? []}
                examRegistrations={data.catalog?.examRegistrations ?? []}
                isSubmitting={isSubmittingReg}
                onEnrollClass={handleEnrollClass}
                onRegisterExam={handleRegisterExam}
              />
              {!isAdmin && (
                <WaitlistPanel
                  mode="student"
                  courses={data.catalog?.promoCourses ?? []}
                  activeStudentId={data.activeStudentId}
                  onDataChanged={() => void loadDashboard(data.activeStudentId ?? undefined)}
                />
              )}
            </div>
          )}

          {activeSection === 'promotions' && (
            <StudentPromoView
              promoCourses={data.catalog?.promoCourses ?? []}
              onGoRegister={() => selectSection('register')}
            />
          )}

          {activeSection === 'schedules' && (
            <div className="rp-stack">
              <div className="rp-card rp-stack">
                <div className="rp-card__head" style={{ marginBottom: 0 }}>
                  <div>
                    <h2>
                      {isAdmin
                        ? 'Lịch học của học viên & Điểm danh hộ (Admin)'
                        : 'Lịch học lớp đã xác nhận & Tự bấm điểm danh'}
                    </h2>
                    <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                      Chỉ các lớp ở trạng thái <strong>Đã xác nhận (confirmed)</strong> mới hiển thị
                      lịch học và cho phép check-in.
                    </p>
                  </div>
                </div>

                {isAdmin && (
                  <div className="rp-field">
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

                {data.schedules.length === 0 ? (
                  <div className="rp-empty-box">
                    Chưa có buổi học nào thuộc lớp đã xác nhận ghi danh.
                  </div>
                ) : (
                  <div className="rp-table-wrap">
                    <table className="rp-table">
                      <thead>
                        <tr>
                          <th>Lớp</th>
                          <th>Buổi học</th>
                          <th>Ngày / Ca học</th>
                          <th>Phòng</th>
                          <th>Giáo viên</th>
                          <th>Điểm danh</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.schedules.map((sch) => {
                          const isMakeup = Boolean(
                            sch.makeupForScheduleCode || sch.makeupForScheduleId,
                          );
                          const isRescheduled = sch.sessionStatus === 'rescheduled';
                          return (
                            <tr key={sch.id}>
                              <td>
                                <code>{sch.classCode}</code>
                              </td>
                              <td>
                                <div>{sch.title}</div>
                                {(isMakeup || isRescheduled) && (
                                  <div className="sc-adj-badges">
                                    {isMakeup && (
                                      <span className="sc-adj-badge sc-adj-badge--makeup">
                                        Học bù
                                      </span>
                                    )}
                                    {isRescheduled && (
                                      <span className="sc-adj-badge sc-adj-badge--rescheduled">
                                        Đã dời
                                      </span>
                                    )}
                                  </div>
                                )}
                                {isRescheduled && sch.replacedByScheduleCode && (
                                  <span className="sc-adj-meta">
                                    → {sch.replacedByScheduleCode}
                                  </span>
                                )}
                              </td>
                              <td>
                                <strong>{sch.eventDate}</strong> — {sch.timeSlot}
                              </td>
                              <td>{sch.location}</td>
                              <td>{formatEffectiveTeacher(sch)}</td>
                              <td>
                                {sch.myAttendanceStatus ? (
                                  <span
                                    className={`rp-status rp-status--${sch.myAttendanceStatus}`}
                                  >
                                    Đã điểm danh ({sch.myAttendanceStatus})
                                  </span>
                                ) : isAdmin ? (
                                  sch.sessionStatus === 'cancelled' ||
                                  sch.sessionStatus === 'rescheduled' ? (
                                    <span className="rp-muted">
                                      {formatCheckinClosedReason(sch.checkinClosedReason)}
                                    </span>
                                  ) : (
                                    <button
                                      type="button"
                                      className="rp-btn rp-btn--primary rp-btn--sm"
                                      disabled={isCheckingIn}
                                      onClick={() =>
                                        void handleCheckIn(sch.id, !sch.effectiveCheckinOpen)
                                      }
                                    >
                                      <CheckSquare size={14} weight="bold" aria-hidden="true" />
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
                                    className="rp-btn rp-btn--primary rp-btn--sm"
                                    disabled={isCheckingIn}
                                    onClick={() => void handleCheckIn(sch.id, false)}
                                  >
                                    <CheckSquare size={14} weight="bold" aria-hidden="true" />
                                    <span>Tự điểm danh (Check-in)</span>
                                  </button>
                                ) : (
                                  <span className="rp-muted">
                                    {formatCheckinClosedReason(sch.checkinClosedReason)}
                                  </span>
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <StudentAttendanceSummaryCard
                studentId={isAdmin ? data.activeStudentId : undefined}
                refreshSignal={data.attendance.length}
              />

              {(data.catalog?.examRegistrations.length ?? 0) > 0 && (
                <div className="rp-card rp-stack">
                  <h3>Lịch thi đã gửi đăng ký</h3>
                  <div className="rp-list-card">
                    {data.catalog?.examRegistrations.map((reg) => (
                      <div key={reg.id} className="rp-list-row">
                        <div className="rp-list-row__main">
                          <div className="rp-list-row__title">
                            <code>{reg.scheduleCode}</code>
                            <span>{reg.title}</span>
                          </div>
                          <span className="rp-muted">
                            {reg.eventDate} • {reg.timeSlot} • {reg.location}
                          </span>
                        </div>
                        <span className="rp-status rp-status--info">Đã gửi đăng ký</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {activeSection === 'attendance' && (
            <div className="rp-card rp-stack">
              <h2>{isAdmin ? 'Lịch sử điểm danh học viên' : 'Lịch sử điểm danh của tôi'}</h2>
              {data.attendance.length === 0 ? (
                <div className="rp-empty-box">Chưa có bản ghi điểm danh nào.</div>
              ) : (
                <div className="rp-table-wrap">
                  <table className="rp-table">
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
                                {att.timeSlot && <div className="rp-muted">{att.timeSlot}</div>}
                              </>
                            ) : (
                              <span className="rp-muted">Buổi #{att.scheduleId ?? '—'}</span>
                            )}
                          </td>
                          <td>
                            <span className={`rp-status rp-status--${att.status}`}>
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
              )}
            </div>
          )}

          {activeSection === 'grades' && (
            <div className="rp-stack">
              <div className="rp-card rp-stack">
                <h2>
                  {isAdmin ? 'Kết quả học tập học viên' : 'Kết quả học tập của tôi (chỉ xem)'}
                </h2>
                {data.grades.length === 0 ? (
                  <div className="rp-empty-box">
                    Chưa có kết quả học tập nào (lớp chờ duyệt chưa có bảng điểm).
                  </div>
                ) : (
                  <div className="rp-table-wrap">
                    <table className="rp-table">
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
                )}
              </div>
              <CertificatesPanel mode="student" studentId={data.activeStudentId} />
            </div>
          )}

          {activeSection === 'tuition' && (
            <div className="rp-card rp-stack">
              <h2>
                {isAdmin
                  ? 'Thông tin học phí & phiếu thu học viên'
                  : 'Thông tin học phí & phiếu thu của tôi (chỉ xem)'}
              </h2>
              {data.tuitionInvoices.length === 0 ? (
                <div className="rp-empty-box">Hiện chưa có phiếu thu học phí nào.</div>
              ) : (
                <div className="rp-table-wrap">
                  <table className="rp-table">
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
                                <div className="rp-muted">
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
              )}
            </div>
          )}
          {activeSection === 'tuition' && user?.role === 'student' && (
            <TuitionDiscountsPanel key={user.id} mode="student" />
          )}
        </>
      )}
    </RolePortalShell>
  );
}
