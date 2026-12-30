import { useCallback, useEffect, useMemo, useState } from 'react';
import { TuitionDiscountsPanel } from '@/features/tuition';
import type { FormEvent } from 'react';
import {
  BookOpen,
  Buildings,
  CalendarBlank,
  CalendarCheck,
  CalendarDots,
  ChalkboardTeacher,
  ChartBar,
  Clock,
  CreditCard,
  Eye,
  GraduationCap,
  SlidersHorizontal,
  SquaresFour,
  UserCircle,
  UsersThree,
} from '@phosphor-icons/react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  collectTuitionPayment,
  createRefundRequest,
  createStaffClass,
  decideStaffEnrollment,
  fetchProfileRequest,
  fetchStaffOverview,
  formatInvoiceStatusLabel,
  formatRefundPayoutLabel,
  getDisbursedRefundAmount,
  getNetPaidAmount,
  getPendingPayoutAmount,
  getRefundableBalance,
  getRemainingBalance,
  hasAnyRole,
  markManualLogoutRedirect,
  ProfilePanel,
  ROLE_SHORT_LABELS,
  useAuth,
  usePermission,
  WORKSPACE_ROUTE_ROLES,
} from '@/features/auth';
import type {
  RefundCategory,
  StaffOverviewData,
  TuitionInvoiceRow,
  UserProfileData,
} from '@/features/auth';
import { StaffAttendanceAlertsPanel } from '@/features/attendance';
import { CertificatesPanel } from '@/features/certificates';
import { ClassLifecyclePanel } from '@/features/classes';
import { CourseCatalogPanel } from '@/features/courses';
import {
  ClassTransferPanel,
  PendingEnrollmentsCard,
  PlacementTestsPanel,
  ReserveReturnPanel,
  StaffOverviewView,
  WaitlistPanel,
} from '@/features/enrollments';
import { StaffTimesheetsPanel } from '@/features/teachers';
import {
  AffectedSessionsPanel,
  AiCoordinatorPanel,
  CalendarPanel,
  ClassRoomFields,
  FacilitiesPanel,
  draftLesson,
  ScheduleGenerator,
  ScheduleReviewPanel,
  ScheduleRulesPanel,
  ScheduleSlotField,
  SessionAdjustmentsTable,
  TermOptimizerPanel,
  TimetablePanel,
} from '@/features/schedules';
import { StudentDirectoryPanel } from '@/features/students';
import {
  EnrollmentReportPanel,
  LearningTeachingReportPanel,
  ReportExportPanel,
} from '@/features/reports';
import {
  TeacherActualHoursPanel,
  TeacherCatalogPanel,
  TeacherLeaveRequestsPanel,
} from '@/features/teachers';
import { RolePortalShell } from '@/layouts';
import type { RolePortalNavItem, RolePortalSwitchLink } from '@/layouts';
import { ROUTES } from '@/shared/constants';
import { HttpClientError } from '@/shared/services';

type StaffSection =
  | 'overview'
  | 'reports'
  | 'profile'
  | 'students'
  | 'teachers'
  | 'courses'
  | 'classes'
  | 'facilities'
  | 'calendar'
  | 'rules'
  | 'timetable'
  | 'schedules'
  | 'timesheets'
  | 'tuition';

const VALID_SECTIONS: StaffSection[] = [
  'overview',
  'reports',
  'profile',
  'students',
  'teachers',
  'courses',
  'classes',
  'facilities',
  'calendar',
  'rules',
  'timetable',
  'schedules',
  'timesheets',
  'tuition',
];

const SECTION_TITLES: Record<StaffSection, string> = {
  overview: 'Tổng quan',
  reports: 'Báo cáo vận hành',
  profile: 'Hồ sơ cá nhân',
  students: 'Hồ sơ học viên',
  teachers: 'Giảng viên phụ trách',
  courses: 'Khóa học & Đánh giá',
  classes: 'Mở lớp & Ghi danh',
  facilities: 'Cơ sở & phòng học',
  calendar: 'Ca học & ngày nghỉ',
  rules: 'Điều kiện xếp lịch',
  timetable: 'Thời khóa biểu',
  schedules: 'Xếp lịch học',
  timesheets: 'Chấm công giáo viên',
  tuition: 'Học phí, miễn giảm và hoàn tiền',
};

function parseStaffSection(raw: string | null): StaffSection {
  if (raw && (VALID_SECTIONS as string[]).includes(raw)) {
    return raw as StaffSection;
  }
  return 'overview';
}

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

function buildCollectDrafts(invoices: TuitionInvoiceRow[]): Record<number, string> {
  const next: Record<number, string> = {};
  invoices.forEach((inv) => {
    const remaining = getRemainingBalance(inv);
    if (remaining > 0) {
      next[inv.id] = String(remaining);
    }
  });
  return next;
}

export function StaffWorkspacePage() {
  const { user, logout } = useAuth();
  const { role, can } = usePermission();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeSection = parseStaffSection(searchParams.get('section'));
  const canRequestRefund = can('refunds:request');
  const isAdmin = role === 'admin';

  const [data, setData] = useState<StaffOverviewData | null>(null);
  const [profile, setProfile] = useState<UserProfileData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [collectDrafts, setCollectDrafts] = useState<Record<number, string>>({});
  const [collectingInvoiceId, setCollectingInvoiceId] = useState<number | null>(null);
  const [processingEnrollmentId, setProcessingEnrollmentId] = useState<number | null>(null);
  const [submittingRefund, setSubmittingRefund] = useState(false);

  const [classRefreshTick, setClassRefreshTick] = useState(0);
  const [classForm, setClassForm] = useState({
    courseId: 1,
    teacherId: 1,
    classCode: '',
    startDate: '2026-12-20',
  });
  const [scheduleMode, setScheduleMode] = useState<
    'manual' | 'automatic' | 'optimizer' | 'ai' | 'review' | 'affected'
  >('manual');
  const [affectedHoliday, setAffectedHoliday] = useState<number>();
  const [reviewClass, setReviewClass] = useState<number>();
  const [savingDraft, setSavingDraft] = useState(false);

  function showDraft(classId: number) {
    setReviewClass(classId);
    setScheduleMode('review');
    setNotice(null);
  }
  const [scheduleForm, setScheduleForm] = useState({
    classId: 1,
    title: '',
    eventDate: '2026-12-22',
    timeSlot: '18:30 - 20:30',
  });
  const [refundForm, setRefundForm] = useState<{
    invoiceId: number;
    amount: number;
    reason: string;
    refundCategory: RefundCategory;
  }>({ invoiceId: 1, amount: 200000, reason: '', refundCategory: 'reserve' });

  const selectSection = useCallback(
    (next: string) => {
      const target = parseStaffSection(next);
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

  const applyOverview = useCallback((overview: StaffOverviewData) => {
    setData(overview);
    setCollectDrafts(buildCollectDrafts(overview.invoices));
    setClassForm((prev) => ({
      ...prev,
      courseId: overview.courses.some((c) => c.id === prev.courseId)
        ? prev.courseId
        : (overview.courses[0]?.id ?? prev.courseId),
      teacherId: overview.teachers.some((t) => t.id === prev.teacherId)
        ? prev.teacherId
        : (overview.teachers[0]?.id ?? prev.teacherId),
    }));
    setScheduleForm((prev) => ({
      ...prev,
      classId: overview.classes.some((c) => c.id === prev.classId)
        ? prev.classId
        : (overview.classes[0]?.id ?? prev.classId),
    }));
    const refundableInvoices = overview.invoices.filter((inv) => getRefundableBalance(inv) > 0);
    setRefundForm((prev) => ({
      ...prev,
      invoiceId: refundableInvoices.some((inv) => inv.id === prev.invoiceId)
        ? prev.invoiceId
        : (refundableInvoices[0]?.id ?? overview.invoices[0]?.id ?? prev.invoiceId),
    }));
  }, []);

  const loadOverview = useCallback(async () => {
    setError(null);
    try {
      const overview = await fetchStaffOverview();
      applyOverview(overview);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu Giáo vụ.');
    }
  }, [applyOverview]);

  useEffect(() => {
    let cancelled = false;
    void Promise.allSettled([fetchStaffOverview(), fetchProfileRequest()])
      .then(([ovRes, profRes]) => {
        if (cancelled) return;
        if (ovRes.status === 'fulfilled') {
          applyOverview(ovRes.value);
          setError(null);
        } else {
          const err = ovRes.reason;
          setError(
            err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu Giáo vụ.',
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
  }, [applyOverview]);

  const handleLogout = async () => {
    markManualLogoutRedirect();
    await logout();
    navigate(ROUTES.HOME, { replace: true });
  };

  const handleCreateClass = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setNotice(null);
    setError(null);
    try {
      const fields = new FormData(e.currentTarget);
      const msg = await createStaffClass({
        ...classForm,
        maxStudents: Number(fields.get('maxStudents')),
        ...(fields.has('roomId')
          ? { roomId: Number(fields.get('roomId')) }
          : { room: String(fields.get('room')).trim() }),
      });
      setNotice(msg);
      setClassForm((prev) => ({ ...prev, classCode: '' }));
      setClassRefreshTick((t) => t + 1);
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Mở lớp thất bại.');
    }
  };

  const handleEnrollmentDecision = async (
    enrollmentId: number,
    decision: 'confirmed' | 'cancelled',
  ) => {
    if (processingEnrollmentId !== null) return;
    setNotice(null);
    setError(null);
    setProcessingEnrollmentId(enrollmentId);
    try {
      const msg = await decideStaffEnrollment(enrollmentId, decision);
      setNotice(msg);
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Xử lý đơn ghi danh thất bại.');
    } finally {
      setProcessingEnrollmentId(null);
    }
  };

  const handleCreateSchedule = async (e: FormEvent) => {
    e.preventDefault();
    setNotice(null);
    setError(null);
    if (savingDraft) return;
    try {
      setSavingDraft(true);
      await draftLesson(scheduleForm);
      showDraft(scheduleForm.classId);
      setScheduleForm((prev) => ({ ...prev, title: '' }));
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Không lưu được bản nháp.');
    } finally {
      setSavingDraft(false);
    }
  };

  const handleCollect = async (invoiceId: number, remaining: number) => {
    if (collectingInvoiceId !== null) return;
    setNotice(null);
    setError(null);

    const rawValue = (collectDrafts[invoiceId] ?? '').trim();
    const amount = Number(rawValue);

    if (rawValue === '' || !Number.isInteger(amount) || amount <= 0) {
      setError('Số tiền thu phải là số nguyên dương lớn hơn 0.');
      return;
    }
    if (amount > remaining) {
      setError(`Số tiền thu không được vượt quá công nợ còn lại (${formatMoney(remaining)}).`);
      return;
    }

    setCollectingInvoiceId(invoiceId);
    try {
      const msg = await collectTuitionPayment(invoiceId, amount);
      setNotice(msg);
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Thu học phí thất bại.');
    } finally {
      setCollectingInvoiceId(null);
    }
  };

  const handleCreateRefund = async (e: FormEvent) => {
    e.preventDefault();
    if (!canRequestRefund || submittingRefund) return;
    setNotice(null);
    setError(null);
    setSubmittingRefund(true);
    try {
      const msg = await createRefundRequest(refundForm);
      setNotice(msg);
      setRefundForm((prev) => ({ ...prev, reason: '' }));
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Lập đề nghị hoàn tiền thất bại.');
    } finally {
      setSubmittingRefund(false);
    }
  };

  const selectedRefundInvoice = data?.invoices.find((inv) => inv.id === refundForm.invoiceId);
  const maxRefundableAmount = selectedRefundInvoice
    ? getRefundableBalance(selectedRefundInvoice)
    : 0;
  const selectedClassTeacher = data?.teachers.find((t) => t.id === classForm.teacherId);
  const teacherMatchesCourse =
    !selectedClassTeacher ||
    !selectedClassTeacher.courseIds?.length ||
    selectedClassTeacher.courseIds.includes(classForm.courseId);

  const navItems: RolePortalNavItem[] = useMemo(
    () => [
      { id: 'overview', label: 'Tổng quan', icon: <SquaresFour size={17} weight="bold" /> },
      { id: 'profile', label: 'Hồ sơ cá nhân', icon: <UserCircle size={17} weight="bold" /> },
      {
        id: 'students',
        label: 'Hồ sơ học viên',
        icon: <GraduationCap size={17} weight="bold" />,
        badge: data?.students.length || undefined,
      },
      {
        id: 'teachers',
        label: 'Giảng viên phụ trách',
        icon: <UsersThree size={17} weight="bold" />,
        badge: data?.teachers.length || undefined,
      },
      {
        id: 'courses',
        label: 'Khóa học & Đánh giá',
        icon: <BookOpen size={17} weight="bold" />,
        badge: data?.courses.length || undefined,
      },
      {
        id: 'classes',
        label: 'Mở lớp & Ghi danh',
        icon: <ChalkboardTeacher size={17} weight="bold" />,
        badge: (data?.classes.length ?? 0) || undefined,
      },
      { id: 'facilities', label: 'Cơ sở & phòng học', icon: <Buildings size={17} weight="bold" /> },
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
        id: 'timetable',
        label: 'Thời khóa biểu',
        icon: <CalendarBlank size={17} weight="bold" />,
      },
      {
        id: 'schedules',
        label: 'Xếp lịch học',
        icon: <CalendarCheck size={17} weight="bold" />,
        badge: data?.schedules.length || undefined,
      },
      {
        id: 'timesheets',
        label: 'Chấm công giáo viên',
        icon: <Clock size={17} weight="bold" />,
      },
      {
        id: 'tuition',
        label: 'Học phí, miễn giảm và hoàn tiền',
        icon: <CreditCard size={17} weight="bold" />,
        badge: data?.invoices.length || undefined,
      },
      {
        id: 'reports',
        label: 'Báo cáo vận hành',
        icon: <ChartBar size={17} weight="bold" />,
      },
      {
        id: 'watch-teaching',
        label: 'Theo dõi giảng dạy',
        icon: <Eye size={17} weight="bold" />,
        href: ROUTES.TEACHER,
      },
    ],
    [data],
  );

  const switchLinks: RolePortalSwitchLink[] = useMemo(() => {
    if (!isAdmin) return [];
    const links: RolePortalSwitchLink[] = [];
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.admin)) {
      links.push({ label: 'Admin', to: ROUTES.ADMIN });
    }
    links.push({ label: 'Giáo vụ', to: ROUTES.STAFF, active: true });
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.teacher)) {
      links.push({ label: 'Giáo viên', to: ROUTES.TEACHER });
    }
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.student)) {
      links.push({ label: 'Học viên', to: ROUTES.STUDENT });
    }
    return links;
  }, [isAdmin, user?.role]);

  const portalSubtitle = isAdmin
    ? 'Admin • Vận hành học vụ'
    : profile?.department
      ? `Cổng giáo vụ • ${profile.department}`
      : 'Cổng giáo vụ • Phòng Học vụ';

  return (
    <RolePortalShell
      portalGroupLabel="GIÁO VỤ"
      portalSubtitle={portalSubtitle}
      roleBadgeLabel={isAdmin ? 'CẤP 4 — ADMIN (HỌC VỤ)' : 'CẤP 3 — GIÁO VỤ'}
      roleBadgeTone="navy"
      avatarTone={isAdmin ? 'admin' : 'staff'}
      userName={user?.fullName ?? 'Giáo vụ'}
      userRoleLabel={user ? ROLE_SHORT_LABELS[user.role] : 'Giáo vụ'}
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
        <ProfilePanel onProfileUpdated={setProfile} />
      ) : activeSection === 'timetable' ? (
        <TimetablePanel role="staff" />
      ) : loading || !data ? (
        <div className="rp-card" role="status">
          Đang tải dữ liệu phòng Giáo vụ...
        </div>
      ) : (
        <>
          {activeSection === 'overview' && (
            <StaffOverviewView
              staffName={user?.fullName ?? 'Giáo vụ'}
              isAdmin={isAdmin}
              data={data}
              profile={profile}
              onNavigate={selectSection}
            />
          )}

          {activeSection === 'facilities' && <FacilitiesPanel />}
          {activeSection === 'reports' && (
            <div className="rp-stack">
              <ReportExportPanel roleScope={isAdmin ? 'admin' : 'staff'} />
              <EnrollmentReportPanel />
              <LearningTeachingReportPanel />
            </div>
          )}
          {activeSection === 'calendar' && (
            <CalendarPanel
              onReviewHoliday={(id) => {
                setAffectedHoliday(id);
                setScheduleMode('affected');
                selectSection('schedules');
              }}
            />
          )}
          {activeSection === 'rules' && <ScheduleRulesPanel />}
          {activeSection === 'teachers' && (
            <div className="rp-stack">
              <TeacherActualHoursPanel mode="staff" onDataChanged={() => void loadOverview()} />
              <TeacherLeaveRequestsPanel mode="staff" onDataChanged={() => void loadOverview()} />
              <TeacherCatalogPanel onDataChanged={() => void loadOverview()} />
            </div>
          )}
          {activeSection === 'courses' && (
            <div className="rp-stack">
              <CourseCatalogPanel onDataChanged={() => void loadOverview()} />
              <CertificatesPanel
                mode="staff"
                isAdmin={isAdmin}
                classes={data.classes}
                onDataChanged={() => void loadOverview()}
              />
            </div>
          )}

          {activeSection === 'classes' && (
            <div className="rp-stack">
              <PendingEnrollmentsCard
                pendingEnrollments={data.pendingEnrollments ?? []}
                processingId={processingEnrollmentId}
                onDecision={handleEnrollmentDecision}
              />

              <div className="rp-two-col rp-two-col--weighted">
                <div className="rp-card rp-stack">
                  <h2>Mở lớp mới &amp; phân công giảng viên</h2>
                  <form className="rp-form" onSubmit={(e) => void handleCreateClass(e)}>
                    <div className="rp-field">
                      <label htmlFor="cls-code">Mã lớp</label>
                      <input
                        id="cls-code"
                        value={classForm.classCode}
                        onChange={(e) =>
                          setClassForm((prev) => ({ ...prev, classCode: e.target.value }))
                        }
                        placeholder="IEL65-27A"
                        required
                      />
                    </div>
                    <div className="rp-field">
                      <label htmlFor="cls-course">Khóa học</label>
                      <select
                        id="cls-course"
                        value={classForm.courseId}
                        onChange={(e) =>
                          setClassForm((prev) => ({ ...prev, courseId: Number(e.target.value) }))
                        }
                      >
                        {data.courses.map((co) => (
                          <option key={co.id} value={co.id}>
                            {co.courseCode} — {co.title}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="rp-field">
                      <label htmlFor="cls-teacher">Phân công giáo viên</label>
                      <select
                        id="cls-teacher"
                        value={classForm.teacherId}
                        onChange={(e) =>
                          setClassForm((prev) => ({ ...prev, teacherId: Number(e.target.value) }))
                        }
                      >
                        {data.teachers.map((t) => (
                          <option key={t.id} value={t.id}>
                            {t.teacherCode} — {t.fullName} ({t.specialization})
                          </option>
                        ))}
                      </select>
                      {selectedClassTeacher && (
                        <p
                          className={teacherMatchesCourse ? 'rp-muted' : 'rp-alert rp-alert--error'}
                          style={{ marginTop: '0.35rem', marginBottom: 0 }}
                        >
                          Chuyên môn: <strong>{selectedClassTeacher.specialization}</strong> • Khóa
                          được dạy:{' '}
                          {selectedClassTeacher.courseCodes?.length
                            ? selectedClassTeacher.courseCodes.join(', ')
                            : 'Theo phân công của lớp'}
                          {!teacherMatchesCourse &&
                            ' — Giáo viên này chưa được cấu hình phụ trách khóa học đang chọn.'}
                        </p>
                      )}
                    </div>
                    <div className="rp-form-grid">
                      <ClassRoomFields />
                      <div className="rp-field">
                        <label htmlFor="cls-start">Ngày khai giảng</label>
                        <input
                          id="cls-start"
                          type="date"
                          value={classForm.startDate}
                          onChange={(e) =>
                            setClassForm((prev) => ({ ...prev, startDate: e.target.value }))
                          }
                        />
                      </div>
                    </div>
                    <button type="submit" className="rp-btn rp-btn--primary">
                      Mở lớp mới
                    </button>
                  </form>
                </div>

                <ClassLifecyclePanel
                  refreshSignal={classRefreshTick}
                  onDataChanged={() => void loadOverview()}
                />
              </div>
              <PlacementTestsPanel
                students={data.students}
                onDataChanged={() => void loadOverview()}
              />
              <WaitlistPanel
                mode="staff"
                courses={data.courses}
                students={data.students}
                onDataChanged={() => void loadOverview()}
              />
              <ClassTransferPanel
                classes={data.classes}
                canAutoRequestRefund={canRequestRefund}
                onDataChanged={() => void loadOverview()}
              />
              <ReserveReturnPanel
                classes={data.classes}
                onDataChanged={() => void loadOverview()}
              />
            </div>
          )}

          {activeSection === 'teachers' && (
            <div className="rp-card rp-stack">
              <div className="rp-card__head" style={{ marginBottom: 0 }}>
                <div>
                  <h2>Danh sách giảng viên phụ trách ({data.teachers.length})</h2>
                  <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                    Chỉ hiển thị chuyên môn và khóa được phép dạy để phục vụ mở lớp, xếp lịch. Chứng
                    chỉ, hồ sơ ứng tuyển và thông tin cá nhân chỉ Admin có quyền xem.
                  </p>
                </div>
              </div>
              {data.teachers.length === 0 ? (
                <div className="rp-empty-box">Chưa có giáo viên nào đang hoạt động.</div>
              ) : (
                <div className="rp-table-wrap">
                  <table className="rp-table">
                    <thead>
                      <tr>
                        <th>Mã GV</th>
                        <th>Họ tên</th>
                        <th>Chuyên môn giảng dạy</th>
                        <th>Khóa được phép dạy</th>
                        <th>Lớp đang phụ trách</th>
                        <th>Trạng thái</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.teachers.map((t) => {
                        const assignedClasses = data.classes.filter((c) => c.teacherId === t.id);
                        return (
                          <tr key={t.id}>
                            <td>
                              <code>{t.teacherCode}</code>
                            </td>
                            <td>
                              <strong>{t.fullName}</strong>
                            </td>
                            <td>{t.specialization}</td>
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
                              {assignedClasses.length > 0 ? (
                                assignedClasses.map((c) => (
                                  <code key={c.id} style={{ marginRight: '0.35rem' }}>
                                    {c.classCode}
                                  </code>
                                ))
                              ) : (
                                <span className="rp-muted">Chưa gán lớp</span>
                              )}
                            </td>
                            <td>
                              <span className="rp-status rp-status--ok">Đang hoạt động</span>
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
            <div className="rp-stack">
              <StaffAttendanceAlertsPanel />
              <StudentDirectoryPanel onDataChanged={() => void loadOverview()} />
            </div>
          )}

          {activeSection === 'schedules' && (
            <div className="rp-stack">
              <div className="sg-mode" role="group" aria-label="Cách xếp lịch">
                {(
                  [
                    ['manual', 'Xếp từng buổi'],
                    ['automatic', 'Tạo lịch tự động'],
                    ['optimizer', 'Tối ưu cả kỳ (LH13)'],
                    ['ai', 'AI Điều phối (LH14)'],
                    ['review', 'Duyệt và công bố'],
                    ['affected', 'Xếp lại lịch'],
                  ] as const
                ).map(([mode, label]) => (
                  <button
                    key={mode}
                    className={`rp-btn rp-btn--${scheduleMode === mode ? 'navy' : 'outline'}`}
                    aria-pressed={scheduleMode === mode}
                    onClick={() => {
                      setScheduleMode(mode);
                      setAffectedHoliday(undefined);
                      setNotice(null);
                      setError(null);
                    }}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {scheduleMode === 'affected' ? (
                <AffectedSessionsPanel
                  initialHoliday={affectedHoliday}
                  schedules={data.schedules}
                  onUpdated={loadOverview}
                />
              ) : scheduleMode === 'review' ? (
                <ScheduleReviewPanel
                  classes={data.classes}
                  initialClassId={reviewClass}
                  onPublished={loadOverview}
                />
              ) : scheduleMode === 'automatic' ? (
                <ScheduleGenerator data={data} onSaved={showDraft} />
              ) : scheduleMode === 'optimizer' ? (
                <TermOptimizerPanel onAppliedDrafts={() => void loadOverview()} />
              ) : scheduleMode === 'ai' ? (
                <AiCoordinatorPanel
                  classes={data.classes.map((c) => ({
                    id: c.id,
                    classCode: c.classCode,
                    courseTitle: c.courseTitle,
                  }))}
                  schedules={data.schedules.map((s) => ({
                    id: s.id,
                    scheduleCode: s.scheduleCode ?? `SCH-${s.id}`,
                    classCode: s.classCode ?? '',
                    eventDate: s.eventDate,
                    timeSlot: s.timeSlot,
                    sessionStatus: s.sessionStatus ?? 'scheduled',
                  }))}
                  teachers={data.teachers.map((t) => ({
                    id: t.id,
                    fullName: t.fullName,
                  }))}
                  onDataChanged={() => void loadOverview()}
                />
              ) : (
                <div className="rp-stack">
                  <div className="rp-card rp-stack">
                    <h2>Xếp lịch buổi học mới</h2>
                    <form className="rp-form" onSubmit={(e) => void handleCreateSchedule(e)}>
                      <div className="rp-form-grid">
                        <div className="rp-field">
                          <label htmlFor="sch-class">Lớp học</label>
                          <select
                            id="sch-class"
                            value={scheduleForm.classId}
                            onChange={(e) =>
                              setScheduleForm((prev) => ({
                                ...prev,
                                classId: Number(e.target.value),
                                timeSlot: '',
                              }))
                            }
                          >
                            {data.classes.map((cls) => (
                              <option key={cls.id} value={cls.id}>
                                {cls.classCode} — {cls.courseTitle}
                                {cls.roomId && ` · ${cls.room} · ${cls.campus}`}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="rp-field">
                          <label htmlFor="sch-title">Nội dung buổi học</label>
                          <input
                            id="sch-title"
                            maxLength={180}
                            value={scheduleForm.title}
                            onChange={(e) =>
                              setScheduleForm((prev) => ({ ...prev, title: e.target.value }))
                            }
                            placeholder="Buổi 07: Reading Academic"
                            required
                          />
                        </div>
                      </div>
                      <div className="rp-form-grid">
                        <div className="rp-field">
                          <label htmlFor="sch-date">Ngày học</label>
                          <input
                            id="sch-date"
                            required
                            type="date"
                            value={scheduleForm.eventDate}
                            onChange={(e) =>
                              setScheduleForm((prev) => ({ ...prev, eventDate: e.target.value }))
                            }
                          />
                        </div>
                        <ScheduleSlotField
                          campusId={
                            data.classes.find((cls) => cls.id === scheduleForm.classId)?.campusId
                          }
                          date={scheduleForm.eventDate}
                          value={scheduleForm.timeSlot}
                          onChange={(timeSlot) =>
                            setScheduleForm((prev) => ({ ...prev, timeSlot }))
                          }
                        />
                      </div>
                      <div>
                        <button
                          type="submit"
                          className="rp-btn rp-btn--primary"
                          disabled={savingDraft}
                        >
                          {savingDraft ? 'Đang lưu…' : 'Lưu bản nháp'}
                        </button>
                      </div>
                    </form>
                  </div>

                  <SessionAdjustmentsTable data={data} onUpdated={loadOverview} />
                </div>
              )}
            </div>
          )}

          {activeSection === 'timesheets' && <StaffTimesheetsPanel canWrite={role === 'staff'} />}

          {activeSection === 'tuition' && (
            <div className="rp-stack">
              <div className="rp-card rp-stack">
                <h2>Phiếu thu học phí (thu theo công nợ thực tế)</h2>
                <div className="rp-table-wrap">
                  <table className="rp-table">
                    <thead>
                      <tr>
                        <th>Mã phiếu</th>
                        <th>Học viên / Lớp</th>
                        <th>Phải thu</th>
                        <th>Đã thu</th>
                        <th>Đã chi hoàn</th>
                        <th>Thực thu</th>
                        <th>Còn nợ</th>
                        <th>Trạng thái</th>
                        <th>Thu học phí</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.invoices.map((inv) => {
                        const remaining = getRemainingBalance(inv);
                        const disbursedAmount = getDisbursedRefundAmount(inv);
                        const pendingPayoutAmount = getPendingPayoutAmount(inv);
                        const netPaidAmount = getNetPaidAmount(inv);
                        const isOpen =
                          inv.paymentStatus !== 'paid' &&
                          inv.paymentStatus !== 'partially_refunded' &&
                          inv.paymentStatus !== 'refunded' &&
                          remaining > 0;
                        const isProcessingThis = collectingInvoiceId === inv.id;

                        return (
                          <tr key={inv.id}>
                            <td>
                              <code>{inv.invoiceCode}</code>
                            </td>
                            <td>
                              {inv.studentName} ({inv.classCode})
                            </td>
                            <td>{formatMoney(Number(inv.amountDue))}</td>
                            <td>{formatMoney(Number(inv.amountPaid))}</td>
                            <td>
                              {formatMoney(disbursedAmount)}
                              {pendingPayoutAmount > 0 && (
                                <div className="rp-muted">
                                  Chờ chi: {formatMoney(pendingPayoutAmount)}
                                </div>
                              )}
                            </td>
                            <td>
                              <strong>{formatMoney(netPaidAmount)}</strong>
                            </td>
                            <td>
                              <strong className={remaining > 0 ? 'rp-balance-due' : ''}>
                                {formatMoney(remaining)}
                              </strong>
                            </td>
                            <td>{formatInvoiceStatusLabel(inv, 'staff')}</td>
                            <td>
                              {isOpen ? (
                                <div className="rp-collect-group">
                                  <input
                                    type="number"
                                    min={1}
                                    max={remaining}
                                    step={1}
                                    aria-label={`Số tiền thu cho phiếu ${inv.invoiceCode}`}
                                    className="rp-input-sm rp-collect-input"
                                    value={collectDrafts[inv.id] ?? String(remaining)}
                                    disabled={collectingInvoiceId !== null}
                                    onChange={(e) => {
                                      const nextVal = e.target.value;
                                      if (nextVal === '') {
                                        setCollectDrafts((prev) => ({ ...prev, [inv.id]: '' }));
                                        return;
                                      }
                                      const numeric = Number(nextVal);
                                      const clamped =
                                        !Number.isNaN(numeric) && numeric > remaining
                                          ? String(remaining)
                                          : nextVal;
                                      setCollectDrafts((prev) => ({
                                        ...prev,
                                        [inv.id]: clamped,
                                      }));
                                    }}
                                  />
                                  <button
                                    type="button"
                                    className="rp-btn rp-btn--primary rp-btn--sm"
                                    disabled={collectingInvoiceId !== null}
                                    onClick={() => void handleCollect(inv.id, remaining)}
                                  >
                                    {isProcessingThis ? 'Đang xử lý...' : 'Thu học phí'}
                                  </button>
                                </div>
                              ) : (
                                <span className="rp-muted">
                                  {inv.paymentStatus === 'refunded'
                                    ? 'Đã hoàn đủ'
                                    : inv.paymentStatus === 'partially_refunded'
                                      ? 'Đã hoàn 1 phần'
                                      : 'Hoàn tất'}
                                </span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              {role === 'staff' && (
                <TuitionDiscountsPanel
                  mode="staff"
                  invoices={data.invoices}
                  refunds={data.refundRequests}
                  onDataChanged={loadOverview}
                />
              )}

              <div className="rp-two-col">
                {canRequestRefund ? (
                  <div className="rp-card rp-stack">
                    <h2>Lập đề nghị hoàn tiền (chuyển Admin duyệt)</h2>
                    <p className="rp-muted">
                      Tách biệt người lập phiếu và người duyệt tiền: Giáo vụ tạo đề nghị ở trạng
                      thái <code>pending</code>, chỉ Admin mới có quyền phê duyệt.
                    </p>
                    <form className="rp-form" onSubmit={(e) => void handleCreateRefund(e)}>
                      <div className="rp-field">
                        <label htmlFor="rf-inv">Phiếu thu</label>
                        <select
                          id="rf-inv"
                          value={refundForm.invoiceId}
                          onChange={(e) => {
                            const nextId = Number(e.target.value);
                            const targetInv = data.invoices.find((inv) => inv.id === nextId);
                            const refundable = targetInv ? getRefundableBalance(targetInv) : 0;
                            setRefundForm((prev) => ({
                              ...prev,
                              invoiceId: nextId,
                              amount:
                                refundable > 0 ? Math.min(prev.amount, refundable) : prev.amount,
                            }));
                          }}
                        >
                          {data.invoices
                            .filter((inv) => getRefundableBalance(inv) > 0)
                            .map((inv) => (
                              <option key={inv.id} value={inv.id}>
                                {inv.invoiceCode} — {inv.studentName} (Khả hoàn:{' '}
                                {formatMoney(getRefundableBalance(inv))})
                              </option>
                            ))}
                        </select>
                      </div>
                      <div className="rp-field">
                        <label htmlFor="rf-category">Phân loại lý do hoàn</label>
                        <select
                          id="rf-category"
                          value={refundForm.refundCategory}
                          onChange={(e) =>
                            setRefundForm((prev) => ({
                              ...prev,
                              refundCategory: e.target.value as RefundCategory,
                            }))
                          }
                        >
                          <option value="reserve">Bảo lưu học phần</option>
                          <option value="course_transfer">Chuyển lớp / Chuyển khóa</option>
                          <option value="overpayment">Hoàn tiền đóng dư</option>
                          <option value="withdrawal">Hủy lớp / Nghỉ học</option>
                          <option value="other">Lý do khác</option>
                        </select>
                      </div>
                      <div className="rp-field">
                        <label htmlFor="rf-amount">
                          Số tiền đề nghị hoàn (VNĐ)
                          {maxRefundableAmount > 0
                            ? ` — Tối đa ${formatMoney(maxRefundableAmount)}`
                            : ''}
                        </label>
                        <input
                          id="rf-amount"
                          type="number"
                          min={1}
                          max={maxRefundableAmount > 0 ? maxRefundableAmount : undefined}
                          step={1}
                          value={refundForm.amount}
                          onChange={(e) =>
                            setRefundForm((prev) => ({ ...prev, amount: Number(e.target.value) }))
                          }
                          required
                        />
                      </div>
                      <div className="rp-field">
                        <label htmlFor="rf-reason">Lý do hoàn tiền *</label>
                        <input
                          id="rf-reason"
                          value={refundForm.reason}
                          onChange={(e) =>
                            setRefundForm((prev) => ({ ...prev, reason: e.target.value }))
                          }
                          placeholder="Ví dụ: Chuyển lịch công tác, đề nghị hoàn phần học phí chưa học"
                          required
                        />
                      </div>
                      <button
                        type="submit"
                        className="rp-btn rp-btn--primary"
                        disabled={submittingRefund || maxRefundableAmount <= 0}
                      >
                        {submittingRefund ? 'Đang gửi yêu cầu...' : 'Gửi Admin phê duyệt'}
                      </button>
                    </form>
                  </div>
                ) : (
                  <div className="rp-card rp-card--tint rp-stack">
                    <h2>Phân tách quyền hoàn tiền (Maker-Checker)</h2>
                    <p className="rp-muted">
                      Theo quy tắc kiểm soát nội bộ, chỉ <strong>Giáo vụ</strong> mới được lập đề
                      nghị hoàn tiền. Tài khoản <strong>Admin</strong> chỉ thực hiện phê duyệt hoặc
                      từ chối yêu cầu do Giáo vụ gửi lên và không được tự lập để tự duyệt.
                    </p>
                    <div>
                      <Link to={ROUTES.ADMIN} className="rp-btn rp-btn--outline">
                        Sang trang Admin để duyệt hoàn tiền
                      </Link>
                    </div>
                  </div>
                )}

                <div className="rp-card rp-stack">
                  <h2>Đề nghị hoàn tiền đã gửi</h2>
                  <div className="rp-table-wrap">
                    <table className="rp-table">
                      <thead>
                        <tr>
                          <th>Phiếu</th>
                          <th>Số tiền</th>
                          <th>Trạng thái</th>
                          <th>Chi tiền</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.refundRequests.map((rf) => (
                          <tr key={rf.id}>
                            <td>
                              <code>{rf.invoiceCode}</code>
                            </td>
                            <td>{formatMoney(Number(rf.amount))}</td>
                            <td>
                              <span className={`rp-status rp-status--${rf.status}`}>
                                {rf.status}
                              </span>
                            </td>
                            <td>{formatRefundPayoutLabel(rf)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>

              {data.tuitionPayments && data.tuitionPayments.length > 0 && (
                <div className="rp-card rp-stack">
                  <h2>Lịch sử giao dịch thu &amp; hoàn học phí</h2>
                  <div className="rp-table-wrap">
                    <table className="rp-table">
                      <thead>
                        <tr>
                          <th>Thời điểm</th>
                          <th>Phiếu thu</th>
                          <th>Loại GD</th>
                          <th>Số tiền</th>
                          <th>Trạng thái</th>
                          <th>Mã tham chiếu</th>
                          <th>Người thực hiện</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.tuitionPayments.map((tp) => (
                          <tr key={tp.id}>
                            <td>{tp.transactedAt}</td>
                            <td>
                              <code>{tp.invoiceCode}</code>
                            </td>
                            <td>{tp.entryType === 'payment' ? 'Thu học phí' : 'Hoàn học phí'}</td>
                            <td>{formatMoney(Number(tp.amount))}</td>
                            <td>
                              {tp.disbursementStatus === 'recorded'
                                ? 'Đã ghi nhận'
                                : tp.disbursementStatus === 'pending_payout'
                                  ? 'Chờ chi'
                                  : 'Đã chi'}
                            </td>
                            <td>
                              <code>{tp.referenceCode ?? '—'}</code>
                            </td>
                            <td>{tp.actorName ?? 'Hệ thống'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </RolePortalShell>
  );
}
