import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  BookOpenText,
  CalendarBlank,
  CalendarCheck,
  ChalkboardTeacher,
  CheckSquare,
  Clock,
  GraduationCap,
  SquaresFour,
  UserCircle,
} from '@phosphor-icons/react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  createTeacherSchedule,
  fetchProfileRequest,
  fetchTeacherClassDetail,
  fetchTeacherClasses,
  formatSessionStatusLabel,
  hasAnyRole,
  markManualLogoutRedirect,
  markStudentAttendance,
  pickDefaultAttendanceSchedule,
  ProfilePanel,
  ROLE_SHORT_LABELS,
  saveStudentGrade,
  toggleScheduleCheckin,
  useAuth,
  WORKSPACE_ROUTE_ROLES,
} from '@/features/auth';
import type {
  AttendanceRecordRow,
  ClassOverviewRow,
  ScheduleOverviewRow,
  TeacherClassDetailData,
  UserProfileData,
  UserRole,
} from '@/features/auth';
import { ClassAttendanceSummaryPanel, SessionLogsPanel } from '@/features/attendance';
import {
  TeacherActualHoursPanel,
  TeacherLeaveRequestsPanel,
  TeacherOverviewView,
  TeacherTimesheetsPanel,
} from '@/features/teachers';
import {
  formatEffectiveTeacher,
  formatSessionStatusVi,
  ScheduleNotices,
  TeachingAvailability,
  TimetablePanel,
} from '@/features/schedules';
import { RolePortalShell } from '@/layouts';
import { ReportExportPanel } from '@/features/reports';
import type { RolePortalNavItem, RolePortalSwitchLink } from '@/layouts';
import { ROUTES } from '@/shared/constants';
import { HttpClientError } from '@/shared/services';

type TeacherSection =
  | 'overview'
  | 'profile'
  | 'classes'
  | 'timetable'
  | 'schedules'
  | 'availability'
  | 'leaves'
  | 'timesheets'
  | 'actualHours'
  | 'attendance'
  | 'sessionLogs'
  | 'grades';

const VALID_SECTIONS: TeacherSection[] = [
  'overview',
  'profile',
  'classes',
  'timetable',
  'schedules',
  'availability',
  'leaves',
  'timesheets',
  'actualHours',
  'attendance',
  'sessionLogs',
  'grades',
];

const SECTION_TITLES: Record<TeacherSection, string> = {
  overview: 'Tổng quan',
  profile: 'Hồ sơ cá nhân',
  classes: 'Lớp giảng dạy',
  timetable: 'Thời khóa biểu',
  schedules: 'Lịch dạy & Check-in',
  availability: 'Giờ rảnh và bận',
  leaves: 'Xin nghỉ dạy (LH09)',
  timesheets: 'Chấm công của tôi',
  actualHours: 'Xác nhận giờ thực dạy (LH12)',
  attendance: 'Điểm danh lớp',
  sessionLogs: 'Sổ buổi học & Hạn sửa',
  grades: 'Nhập điểm',
};

function parseTeacherSection(raw: string | null): TeacherSection {
  if (raw && (VALID_SECTIONS as string[]).includes(raw)) {
    return raw as TeacherSection;
  }
  return 'overview';
}

function formatActorLabel(role: UserRole): string {
  switch (role) {
    case 'student':
      return 'HV tự check-in';
    case 'admin':
      return 'Admin (Quản trị)';
    case 'staff':
      return 'Giáo vụ';
    case 'teacher':
      return 'Giáo viên';
  }
}

type GradeDraft = { midterm: string; final: string; label: string };

function buildGradeDraft(student: TeacherClassDetailData['students'][number]): GradeDraft {
  return {
    midterm: student.midtermScore !== null ? String(student.midtermScore) : '',
    final: student.finalScore !== null ? String(student.finalScore) : '',
    label: student.resultLabel ?? 'Đang học',
  };
}

export function TeacherWorkspacePage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedSection = parseTeacherSection(searchParams.get('section'));
  const activeSection =
    (requestedSection === 'availability' || requestedSection === 'timesheets') &&
    user?.role !== 'teacher'
      ? 'overview'
      : requestedSection;

  const [classes, setClasses] = useState<ClassOverviewRow[]>([]);
  const [profile, setProfile] = useState<UserProfileData | null>(null);
  const [selectedClassId, setSelectedClassId] = useState<number | null>(null);
  const activeClassId = useRef<number | null>(null);
  const detailRequest = useRef(0);
  const [selectedScheduleId, setSelectedScheduleId] = useState<number | null>(null);
  const [detail, setDetail] = useState<TeacherClassDetailData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [adminOverrideReason, setAdminOverrideReason] = useState('');

  const [newSchedule, setNewSchedule] = useState({
    title: '',
    eventDate: '2026-12-21',
    timeSlot: '18:30 - 20:30',
    location: 'P.204 - Cơ sở 1',
    checkinOpen: false,
  });

  const [gradeDrafts, setGradeDrafts] = useState<Partial<Record<number, GradeDraft>>>({});

  const canWrite = detail?.canWrite ?? false;
  const isSubstituteScope = detail?.accessScope === 'substitute';
  const canManageGrades = detail ? (detail.canManageGrades ?? canWrite) : false;
  const canAddSchedules = detail ? (detail.canAddSchedules ?? canWrite) : false;
  const isAdmin = user?.role === 'admin';
  const isStaff = user?.role === 'staff';

  const selectSection = useCallback(
    (next: string) => {
      const target = parseTeacherSection(next);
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

  const applyClassDetail = useCallback(
    (classDetail: TeacherClassDetailData, preferredScheduleId?: number | null) => {
      setDetail(classDetail);
      setSelectedScheduleId((prevId) => {
        const candidateId = preferredScheduleId !== undefined ? preferredScheduleId : prevId;
        if (candidateId !== null && classDetail.schedules.some((sch) => sch.id === candidateId)) {
          return candidateId;
        }
        return pickDefaultAttendanceSchedule(classDetail.schedules)?.id ?? null;
      });
    },
    [],
  );

  const loadClassDetail = useCallback(
    async (classId: number, preferredScheduleId?: number | null) => {
      if (activeClassId.current !== classId) return false;
      const request = ++detailRequest.current;
      setError(null);
      try {
        const classDetail = await fetchTeacherClassDetail(classId);
        if (request === detailRequest.current) {
          applyClassDetail(classDetail, preferredScheduleId);
          return true;
        }
      } catch (err) {
        if (request === detailRequest.current) {
          setError(err instanceof HttpClientError ? err.message : 'Không tải được chi tiết lớp.');
        }
      }
      return false;
    },
    [applyClassDetail],
  );

  useEffect(() => {
    let cancelled = false;
    void Promise.allSettled([fetchTeacherClasses(), fetchProfileRequest()])
      .then(async ([clsRes, profRes]) => {
        if (cancelled) return;
        if (profRes.status === 'fulfilled') {
          setProfile(profRes.value);
        }
        if (clsRes.status === 'fulfilled') {
          setClasses(clsRes.value.classes);
          if (clsRes.value.classes.length > 0) {
            const firstId = clsRes.value.classes[0].id;
            activeClassId.current = firstId;
            setSelectedClassId(firstId);
            await loadClassDetail(firstId, null);
          }
        } else {
          const err = clsRes.reason;
          setError(
            err instanceof HttpClientError
              ? err.message
              : 'Không tải được danh sách lớp giảng dạy.',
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
      activeClassId.current = null;
      detailRequest.current += 1;
    };
  }, [loadClassDetail]);

  const handleLogout = async () => {
    markManualLogoutRedirect();
    await logout();
    navigate(ROUTES.HOME, { replace: true });
  };

  const handleSelectClass = async (classId: number) => {
    if (activeClassId.current === classId && detail) return;
    activeClassId.current = classId;
    setSelectedClassId(classId);
    setDetail(null);
    setGradeDrafts({});
    setSelectedScheduleId(null);
    setAdminOverrideReason('');
    setNotice(null);
    await loadClassDetail(classId, null);
  };

  const handleCreateSchedule = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedClassId || !canAddSchedules) return;
    setNotice(null);
    setError(null);
    try {
      const msg = await createTeacherSchedule(selectedClassId, newSchedule);
      if (activeClassId.current !== selectedClassId) return;
      setNotice(msg);
      setNewSchedule((prev) => ({ ...prev, title: '' }));
      await loadClassDetail(selectedClassId);
    } catch (err) {
      if (activeClassId.current !== selectedClassId) return;
      setError(err instanceof HttpClientError ? err.message : 'Thêm lịch học thất bại.');
    }
  };

  const handleToggleCheckin = async (schedule: ScheduleOverviewRow) => {
    if (!selectedClassId || !canWrite || schedule.canManageSession === false) return;
    setNotice(null);
    setError(null);
    try {
      const msg = await toggleScheduleCheckin(schedule.id);
      if (activeClassId.current !== selectedClassId) return;
      setNotice(msg);
      await loadClassDetail(selectedClassId);
    } catch (err) {
      if (activeClassId.current !== selectedClassId) return;
      setError(err instanceof HttpClientError ? err.message : 'Cập nhật cổng điểm danh thất bại.');
    }
  };

  const selectedSchedule: ScheduleOverviewRow | null =
    detail?.schedules.find((sch) => sch.id === selectedScheduleId) ?? null;

  const isSelectedInactive =
    selectedSchedule?.sessionStatus === 'cancelled' ||
    selectedSchedule?.sessionStatus === 'rescheduled';

  const requiresAdminOverride = Boolean(
    isAdmin &&
    selectedSchedule &&
    !isSelectedInactive &&
    (Boolean(selectedSchedule.isLocked) || !selectedSchedule.canTeacherMarkAttendance),
  );

  const canMarkSelectedSchedule = Boolean(
    canWrite &&
    selectedSchedule &&
    selectedSchedule.canManageSession !== false &&
    !isSelectedInactive &&
    (selectedSchedule.canTeacherMarkAttendance || isAdmin),
  );

  const handleMarkAttendance = async (studentId: number, status: AttendanceRecordRow['status']) => {
    if (!selectedClassId || !canWrite) return;
    if (!selectedSchedule) {
      setError('Vui lòng chọn buổi học hợp lệ trước khi chấm điểm danh.');
      return;
    }
    if (selectedSchedule.canManageSession === false) {
      setError('Buổi học này không thuộc phạm vi phân công dạy của bạn.');
      return;
    }
    if (requiresAdminOverride && adminOverrideReason.trim() === '') {
      setError(
        'Buổi học đang khóa hoặc chưa tới giờ điểm danh. Admin vui lòng nhập lý do ngoại lệ.',
      );
      return;
    }
    setNotice(null);
    setError(null);
    try {
      const msg = await markStudentAttendance(selectedClassId, {
        studentId,
        scheduleId: selectedSchedule.id,
        sessionDate: selectedSchedule.eventDate,
        status,
        overrideReason: requiresAdminOverride ? adminOverrideReason.trim() : undefined,
      });
      if (activeClassId.current !== selectedClassId) return;
      setNotice(msg);
      await loadClassDetail(selectedClassId, selectedSchedule.id);
    } catch (err) {
      if (activeClassId.current !== selectedClassId) return;
      setError(err instanceof HttpClientError ? err.message : 'Chấm điểm danh thất bại.');
    }
  };

  const handleSaveGrade = async (enrollmentId: number, draft: GradeDraft) => {
    if (!selectedClassId || !canManageGrades) return;
    setNotice(null);
    setError(null);
    try {
      const msg = await saveStudentGrade(selectedClassId, {
        enrollmentId,
        midtermScore: draft.midterm,
        finalScore: draft.final,
        resultLabel: draft.label,
      });
      if (activeClassId.current !== selectedClassId) return;
      setNotice(msg);
      if (await loadClassDetail(selectedClassId)) {
        setGradeDrafts((prev) => {
          if (prev[enrollmentId] !== draft) return prev;
          const remaining = { ...prev };
          delete remaining[enrollmentId];
          return remaining;
        });
      }
    } catch (err) {
      if (activeClassId.current !== selectedClassId) return;
      setError(err instanceof HttpClientError ? err.message : 'Lưu điểm số thất bại.');
    }
  };

  const navItems: RolePortalNavItem[] = useMemo(
    () => [
      { id: 'overview', label: 'Tổng quan', icon: <SquaresFour size={17} weight="bold" /> },
      { id: 'profile', label: 'Hồ sơ cá nhân', icon: <UserCircle size={17} weight="bold" /> },
      {
        id: 'classes',
        label: 'Lớp giảng dạy',
        icon: <ChalkboardTeacher size={17} weight="bold" />,
        badge: classes.length || undefined,
      },
      {
        id: 'timetable',
        label: 'Thời khóa biểu',
        icon: <CalendarBlank size={17} weight="bold" />,
      },
      {
        id: 'schedules',
        label: isStaff ? 'Lịch học lớp' : 'Lịch dạy & Check-in',
        icon: <CalendarCheck size={17} weight="bold" />,
        badge: detail?.schedules.length || undefined,
      },
      ...(user?.role === 'teacher'
        ? [
            {
              id: 'availability',
              label: 'Giờ rảnh và bận',
              icon: <Clock size={17} weight="bold" />,
            },
            {
              id: 'timesheets',
              label: 'Chấm công của tôi',
              icon: <CheckSquare size={17} weight="bold" />,
            },
          ]
        : []),
      {
        id: 'leaves',
        label: isStaff || isAdmin ? 'Đơn nghỉ dạy (LH09)' : 'Xin nghỉ dạy (LH09)',
        icon: <CalendarBlank size={17} weight="bold" />,
      },
      {
        id: 'actualHours',
        label: isStaff || isAdmin ? 'Duyệt giờ dạy (LH12)' : 'Giờ thực dạy (LH12)',
        icon: <Clock size={17} weight="bold" />,
      },
      {
        id: 'attendance',
        label: isStaff ? 'Tình hình điểm danh' : 'Điểm danh lớp',
        icon: <CheckSquare size={17} weight="bold" />,
      },
      {
        id: 'sessionLogs',
        label: 'Sổ buổi học (KQ02)',
        icon: <BookOpenText size={17} weight="bold" />,
      },
      {
        id: 'grades',
        label: isStaff ? 'Bảng điểm lớp' : 'Nhập điểm',
        icon: <GraduationCap size={17} weight="bold" />,
      },
    ],
    [classes.length, detail?.schedules.length, isAdmin, isStaff, user?.role],
  );

  const switchLinks: RolePortalSwitchLink[] = useMemo(() => {
    const links: RolePortalSwitchLink[] = [];
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.admin)) {
      links.push({ label: 'Admin', to: ROUTES.ADMIN });
    }
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.staff)) {
      links.push({ label: 'Giáo vụ', to: ROUTES.STAFF });
    }
    if (isAdmin || isStaff) {
      links.push({
        label: isStaff ? 'Giảng dạy (Chỉ xem)' : 'Giáo viên',
        to: ROUTES.TEACHER,
        active: true,
      });
    }
    if (hasAnyRole(user?.role, WORKSPACE_ROUTE_ROLES.student)) {
      links.push({ label: 'Học viên', to: ROUTES.STUDENT });
    }
    return isAdmin || isStaff ? links : [];
  }, [isAdmin, isStaff, user?.role]);

  const teacherCode = profile?.teacherProfile?.teacherCode;
  const portalSubtitle = isAdmin
    ? 'Admin • Toàn quyền giảng dạy'
    : isStaff
      ? 'Giáo vụ • Chế độ chỉ xem'
      : teacherCode
        ? `Cổng giảng viên • ${teacherCode}`
        : 'Cổng giảng viên';

  return (
    <RolePortalShell
      portalGroupLabel="GIÁO VIÊN"
      portalSubtitle={portalSubtitle}
      roleBadgeLabel={
        isAdmin
          ? 'CẤP 4 — ADMIN (GIẢNG DẠY)'
          : isStaff
            ? 'CẤP 3 — GIÁO VỤ (CHỈ XEM)'
            : 'CẤP 2 — GIÁO VIÊN'
      }
      roleBadgeTone={isStaff ? 'navy' : 'blue'}
      avatarTone={isAdmin ? 'admin' : isStaff ? 'staff' : 'teacher'}
      userName={user?.fullName ?? 'Giảng viên'}
      userRoleLabel={user ? ROLE_SHORT_LABELS[user.role] : 'Giáo viên'}
      activeSection={activeSection}
      activeSectionTitle={SECTION_TITLES[activeSection]}
      navItems={navItems}
      onSelectSection={selectSection}
      onOpenProfile={() => selectSection('profile')}
      switchLinks={switchLinks}
      homeHref={ROUTES.HOME}
      onLogout={() => void handleLogout()}
    >
      {user?.role === 'teacher' && user.teacherId != null && <ScheduleNotices key={user.id} />}
      {isStaff && activeSection !== 'profile' && (
        <p className="rp-alert rp-alert--info" role="status">
          Chế độ Chỉ xem (Read-only): Bạn đang theo dõi dữ liệu giảng dạy của tất cả các lớp. Giáo
          vụ không thể sửa lịch dạy, bật/tắt check-in, chấm điểm danh hay sửa điểm.
        </p>
      )}
      {isSubstituteScope && activeSection !== 'profile' && (
        <p className="rp-alert rp-alert--info" role="status">
          Phạm vi dạy thay: Bạn chỉ được phân công dạy thay một số buổi cụ thể trong lớp này nên
          không thể thêm buổi học mới hoặc chỉnh sửa bảng điểm của lớp.
        </p>
      )}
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
      ) : activeSection === 'availability' ? (
        <TeachingAvailability />
      ) : activeSection === 'leaves' ? (
        <TeacherLeaveRequestsPanel mode={isAdmin || isStaff ? 'staff' : 'teacher'} />
      ) : activeSection === 'timesheets' ? (
        <div className="rp-stack">
          <TeacherTimesheetsPanel />
          <ReportExportPanel roleScope={isAdmin ? 'admin' : isStaff ? 'staff' : 'teacher'} />
        </div>
      ) : activeSection === 'timetable' ? (
        <TimetablePanel role="teacher" />
      ) : loading ? (
        <div className="rp-card" role="status">
          Đang tải danh sách lớp giảng dạy...
        </div>
      ) : classes.length === 0 ? (
        <div className="rp-card">Hiện chưa có lớp học nào trong phạm vi hiển thị.</div>
      ) : (
        <>
          {activeSection !== 'overview' && (
            <div className="rp-class-strip">
              {classes.map((cls) => (
                <button
                  key={cls.id}
                  type="button"
                  className={`rp-class-btn${selectedClassId === cls.id ? ' is-active' : ''}`}
                  onClick={() => void handleSelectClass(cls.id)}
                >
                  <code>{cls.classCode}</code>
                  <strong>{cls.courseTitle}</strong>
                  <span>
                    {cls.room} • {cls.confirmedStudentCount ?? cls.studentCount} HV chính thức
                    {(isAdmin || isStaff) && ` • GV: ${cls.teacherName ?? 'Chưa phân công'}`}
                  </span>
                </button>
              ))}
            </div>
          )}

          {activeSection === 'overview' && (
            <TeacherOverviewView
              teacherName={user?.fullName ?? 'Giảng viên'}
              isAdmin={isAdmin}
              isStaff={isStaff}
              classes={classes}
              selectedDetail={detail}
              profile={profile}
              onNavigate={selectSection}
            />
          )}

          {activeSection === 'classes' && (
            <div className="rp-card rp-stack">
              <h2>Danh sách lớp học ({classes.length})</h2>
              <div className="rp-three-col">
                {classes.map((cls) => (
                  <div key={cls.id} className="rp-course-card">
                    <div className="rp-stack" style={{ gap: '0.4rem' }}>
                      <div className="rp-course-card__head">
                        <code>{cls.classCode}</code>
                        <div className="sc-adj-badges" style={{ marginTop: 0 }}>
                          {cls.accessScope === 'substitute' && (
                            <span className="sc-adj-badge sc-adj-badge--substitute">Dạy thay</span>
                          )}
                          <span className="rp-status rp-status--ok">{cls.status}</span>
                        </div>
                      </div>
                      <h3>{cls.courseTitle}</h3>
                      <p className="rp-muted">
                        Phòng: {cls.room} • {cls.campus}
                      </p>
                      <p className="rp-muted">
                        Khai giảng: {cls.startDate} • GV: {cls.teacherName ?? 'Chưa phân công'}
                      </p>
                      <p className="rp-muted">
                        Sĩ số giữ chỗ: <strong>{cls.studentCount}</strong> • Đã xác nhận:{' '}
                        <strong>{cls.confirmedStudentCount ?? cls.studentCount}</strong>
                      </p>
                    </div>
                    <div className="rp-course-card__foot">
                      <button
                        type="button"
                        className="rp-btn rp-btn--primary rp-btn--sm"
                        onClick={() => {
                          void handleSelectClass(cls.id);
                          selectSection('attendance');
                        }}
                      >
                        Mở điểm danh
                      </button>
                      <button
                        type="button"
                        className="rp-btn rp-btn--outline rp-btn--sm"
                        onClick={() => {
                          void handleSelectClass(cls.id);
                          selectSection('grades');
                        }}
                      >
                        Bảng điểm
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeSection !== 'overview' && activeSection !== 'classes' && !detail && !error && (
            <div className="rp-card" role="status">
              Đang tải chi tiết lớp...
            </div>
          )}

          {detail && activeSection === 'attendance' && (
            <div className="rp-stack">
              <div className="rp-card rp-stack">
                <h2>
                  {canWrite ? 'Chấm điểm danh theo buổi học' : 'Danh sách học viên'} — Lớp{' '}
                  <code>{detail.classInfo.classCode}</code>
                </h2>

                <div className="rp-selector-bar">
                  <label htmlFor="teacher-schedule-selector">Chọn buổi học điểm danh:</label>
                  <select
                    id="teacher-schedule-selector"
                    className="rp-select-inline"
                    value={selectedScheduleId ?? ''}
                    onChange={(e) => {
                      const nextVal = e.target.value;
                      setSelectedScheduleId(nextVal ? Number(nextVal) : null);
                    }}
                  >
                    <option value="">-- Chọn buổi học cụ thể --</option>
                    {detail.schedules.map((sch) => (
                      <option key={sch.id} value={sch.id}>
                        {sch.eventDate} • {sch.timeSlot} • {sch.title} ({sch.location}) •{' '}
                        {formatEffectiveTeacher(sch)} [{formatSessionStatusLabel(sch.sessionStatus)}
                        ]{sch.isSubstitute ? ' [Dạy thay]' : ''}
                        {sch.makeupForScheduleCode || sch.makeupForScheduleId ? ' [Học bù]' : ''}
                      </option>
                    ))}
                  </select>
                </div>

                {selectedSchedule ? (
                  <p className="rp-alert rp-alert--info" role="status">
                    <strong>Buổi đang chọn:</strong> {selectedSchedule.eventDate} (
                    {selectedSchedule.timeSlot}) — {selectedSchedule.location} • GV thực dạy:{' '}
                    <strong>{formatEffectiveTeacher(selectedSchedule)}</strong> • Trạng thái:{' '}
                    <strong>{formatSessionStatusLabel(selectedSchedule.sessionStatus)}</strong>
                    {selectedSchedule.canManageSession === false &&
                      ' • Buổi này không thuộc phân công dạy của bạn'}
                    {selectedSchedule.canManageSession !== false &&
                      !selectedSchedule.canTeacherMarkAttendance &&
                      !isSelectedInactive &&
                      ' • Chưa tới thời gian điểm danh hoặc buổi đã khóa'}
                  </p>
                ) : (
                  <p className="rp-muted">
                    {detail.schedules.length === 0
                      ? 'Lớp chưa có buổi học nào.'
                      : 'Chưa có buổi học nào đang diễn ra hoặc hợp lệ để chọn tự động. Vui lòng chọn đúng buổi học trong danh sách phía trên.'}
                  </p>
                )}

                {requiresAdminOverride && (
                  <div className="rp-field">
                    <label htmlFor="admin-att-override-reason">
                      Lý do ngoại lệ của Admin (bắt buộc khi buổi khóa hoặc chưa tới giờ) *
                    </label>
                    <input
                      id="admin-att-override-reason"
                      value={adminOverrideReason}
                      onChange={(e) => setAdminOverrideReason(e.target.value)}
                      placeholder="Ví dụ: Học viên kiểm tra bù hoặc nhập sổ điểm danh giấy"
                    />
                  </div>
                )}

                <div className="rp-table-wrap">
                  <table className="rp-table">
                    <thead>
                      <tr>
                        <th>Mã HV</th>
                        <th>Họ tên</th>
                        <th>Liên hệ</th>
                        <th>Trạng thái buổi đã chọn</th>
                        {canWrite && <th>Cập nhật điểm danh</th>}
                      </tr>
                    </thead>
                    <tbody>
                      {detail.students.map((st) => {
                        const sessionAtt = selectedSchedule
                          ? detail.attendance.find(
                              (att) =>
                                att.studentId === st.studentId &&
                                att.scheduleId === selectedSchedule.id,
                            )
                          : undefined;
                        return (
                          <tr key={st.studentId}>
                            <td>
                              <code>{st.studentCode}</code>
                            </td>
                            <td>{st.fullName}</td>
                            <td>{st.phone}</td>
                            <td>
                              {sessionAtt ? (
                                <span className={`rp-status rp-status--${sessionAtt.status}`}>
                                  {sessionAtt.status}
                                </span>
                              ) : (
                                <span className="rp-muted">Chưa ghi nhận</span>
                              )}
                            </td>
                            {canWrite && (
                              <td>
                                <div className="rp-row-actions">
                                  <button
                                    type="button"
                                    className="rp-btn rp-btn--primary rp-btn--sm"
                                    disabled={!canMarkSelectedSchedule}
                                    onClick={() =>
                                      void handleMarkAttendance(st.studentId, 'present')
                                    }
                                  >
                                    Có mặt
                                  </button>
                                  <button
                                    type="button"
                                    className="rp-btn rp-btn--outline rp-btn--sm"
                                    disabled={!canMarkSelectedSchedule}
                                    onClick={() => void handleMarkAttendance(st.studentId, 'late')}
                                  >
                                    Đi trễ
                                  </button>
                                  <button
                                    type="button"
                                    className="rp-btn rp-btn--danger rp-btn--sm"
                                    disabled={!canMarkSelectedSchedule}
                                    onClick={() =>
                                      void handleMarkAttendance(st.studentId, 'absent_unexcused')
                                    }
                                  >
                                    Vắng
                                  </button>
                                </div>
                              </td>
                            )}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="rp-card rp-stack">
                <h2>Lịch sử điểm danh lớp {detail.classInfo.classCode}</h2>
                <div className="rp-table-wrap">
                  <table className="rp-table">
                    <thead>
                      <tr>
                        <th>Ngày</th>
                        <th>Buổi / Ca học</th>
                        <th>Học viên</th>
                        <th>Trạng thái</th>
                        <th>Nguồn ghi nhận</th>
                        <th>Thời điểm</th>
                      </tr>
                    </thead>
                    <tbody>
                      {detail.attendance.map((att) => (
                        <tr key={att.id}>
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
                            {att.studentCode} — {att.fullName}
                          </td>
                          <td>
                            <span className={`rp-status rp-status--${att.status}`}>
                              {att.status}
                            </span>
                          </td>
                          <td>{formatActorLabel(att.markedByRole)}</td>
                          <td>{att.checkedInAt}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {!isSubstituteScope && (
                <ClassAttendanceSummaryPanel
                  classId={detail.classInfo.id}
                  refreshSignal={detail.attendance.length}
                />
              )}
            </div>
          )}

          {detail && activeSection === 'schedules' && (
            <div className={canAddSchedules ? 'rp-two-col rp-two-col--weighted' : 'rp-stack'}>
              {canAddSchedules && (
                <div className="rp-card rp-stack">
                  <h2>Thêm buổi học cho lớp {detail.classInfo.classCode}</h2>
                  <form className="rp-form" onSubmit={(e) => void handleCreateSchedule(e)}>
                    <div className="rp-field">
                      <label htmlFor="t-sch-title">Nội dung buổi học *</label>
                      <input
                        id="t-sch-title"
                        value={newSchedule.title}
                        onChange={(e) =>
                          setNewSchedule((prev) => ({ ...prev, title: e.target.value }))
                        }
                        placeholder="Buổi 08: Luyện Speaking & Sửa lỗi phát âm"
                        required
                      />
                    </div>
                    <div className="rp-form-grid">
                      <div className="rp-field">
                        <label htmlFor="t-sch-date">Ngày học</label>
                        <input
                          id="t-sch-date"
                          type="date"
                          value={newSchedule.eventDate}
                          onChange={(e) =>
                            setNewSchedule((prev) => ({ ...prev, eventDate: e.target.value }))
                          }
                        />
                      </div>
                      <div className="rp-field">
                        <label htmlFor="t-sch-slot">Ca học</label>
                        <input
                          id="t-sch-slot"
                          value={newSchedule.timeSlot}
                          onChange={(e) =>
                            setNewSchedule((prev) => ({ ...prev, timeSlot: e.target.value }))
                          }
                        />
                      </div>
                    </div>
                    <label className="rp-checkbox">
                      <input
                        type="checkbox"
                        checked={newSchedule.checkinOpen}
                        onChange={(e) =>
                          setNewSchedule((prev) => ({ ...prev, checkinOpen: e.target.checked }))
                        }
                      />
                      <span>Mở ngay cổng cho học viên tự điểm danh (check-in)</span>
                    </label>
                    <button type="submit" className="rp-btn rp-btn--primary">
                      Thêm lịch buổi học
                    </button>
                  </form>
                </div>
              )}

              <div className="rp-card rp-stack">
                <h2>
                  {canWrite
                    ? 'Danh sách buổi học & bật/tắt check-in'
                    : `Danh sách buổi học lớp ${detail.classInfo.classCode}`}
                </h2>
                <div className="rp-table-wrap">
                  <table className="rp-table">
                    <thead>
                      <tr>
                        <th>Ngày / Giờ</th>
                        <th>Nội dung</th>
                        <th>Giáo viên thực dạy</th>
                        <th>Trạng thái</th>
                        <th>Cổng HV check-in</th>
                      </tr>
                    </thead>
                    <tbody>
                      {detail.schedules.map((sch) => {
                        const isMakeup = Boolean(
                          sch.makeupForScheduleCode || sch.makeupForScheduleId,
                        );
                        const isRescheduled = sch.sessionStatus === 'rescheduled';
                        const canManageThisSession = sch.canManageSession !== false;
                        return (
                          <tr key={sch.id}>
                            <td>
                              <strong>{sch.eventDate}</strong>
                              <div className="rp-muted">{sch.timeSlot}</div>
                            </td>
                            <td>
                              <div>{sch.title}</div>
                              {(sch.isSubstitute || isMakeup || isRescheduled) && (
                                <div className="sc-adj-badges">
                                  {sch.isSubstitute && (
                                    <span className="sc-adj-badge sc-adj-badge--substitute">
                                      Dạy thay
                                    </span>
                                  )}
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
                                <span className="sc-adj-meta">→ {sch.replacedByScheduleCode}</span>
                              )}
                            </td>
                            <td>{formatEffectiveTeacher(sch)}</td>
                            <td>
                              <span
                                className={`rp-status ${
                                  sch.sessionStatus === 'completed'
                                    ? 'rp-status--ok'
                                    : sch.sessionStatus === 'ongoing'
                                      ? 'rp-status--warn'
                                      : sch.sessionStatus === 'cancelled'
                                        ? 'rp-status--cancelled'
                                        : 'rp-status--info'
                                }`}
                              >
                                {formatSessionStatusVi(sch.sessionStatus)}
                              </span>
                            </td>
                            <td>
                              {canWrite ? (
                                <button
                                  type="button"
                                  className={`rp-btn rp-btn--sm ${
                                    sch.checkinOpen && canManageThisSession
                                      ? 'rp-btn--primary'
                                      : 'rp-btn--outline'
                                  }`}
                                  disabled={
                                    !canManageThisSession ||
                                    (!sch.checkinOpen && !sch.canTeacherOpenCheckin)
                                  }
                                  onClick={() => void handleToggleCheckin(sch)}
                                >
                                  {!canManageThisSession
                                    ? 'Ngoài phân công'
                                    : sch.checkinOpen
                                      ? sch.effectiveCheckinOpen
                                        ? 'Đang mở — Nhấn để đóng'
                                        : 'Đã quá hạn — Nhấn để đóng'
                                      : sch.canTeacherOpenCheckin
                                        ? 'Đang đóng — Mở ngay'
                                        : 'Ngoài khung giờ mở'}
                                </button>
                              ) : (
                                <span
                                  className={`rp-status ${
                                    sch.effectiveCheckinOpen ? 'rp-status--ok' : 'rp-status--warn'
                                  }`}
                                >
                                  {sch.effectiveCheckinOpen ? 'Đang mở' : 'Đang đóng'}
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
            </div>
          )}

          {detail && activeSection === 'actualHours' && (
            <TeacherActualHoursPanel
              mode={isAdmin || isStaff ? 'staff' : 'teacher'}
              schedules={detail.schedules}
            />
          )}

          {detail && activeSection === 'sessionLogs' && (
            <SessionLogsPanel classId={detail.classInfo.id} />
          )}

          {detail && activeSection === 'grades' && (
            <div className="rp-card rp-stack">
              <h2>
                {canManageGrades ? 'Nhập điểm học viên' : 'Bảng điểm học viên'} — Lớp{' '}
                {detail.classInfo.classCode}
              </h2>
              {isSubstituteScope && !canManageGrades && (
                <p className="rp-alert rp-alert--info" role="status">
                  Chế độ chỉ xem: Giáo viên dạy thay không có quyền nhập hoặc chỉnh sửa bảng điểm
                  của lớp.
                </p>
              )}
              <div className="rp-table-wrap">
                <table className="rp-table">
                  <thead>
                    <tr>
                      <th>Học viên</th>
                      <th>Giữa kỳ (40%)</th>
                      <th>Cuối kỳ (60%)</th>
                      <th>Tổng kết</th>
                      <th>Xếp loại</th>
                      {canManageGrades && <th>Lưu</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {detail.students.map((st) => {
                      const draft = gradeDrafts[st.enrollmentId] ?? buildGradeDraft(st);
                      return (
                        <tr key={st.enrollmentId}>
                          <td>
                            <code>{st.studentCode}</code> — {st.fullName}
                          </td>
                          <td>
                            {canManageGrades ? (
                              <input
                                aria-label={`Điểm giữa kỳ ${st.fullName}`}
                                type="number"
                                step="0.1"
                                min="0"
                                max="10"
                                className="rp-input-sm"
                                value={draft.midterm}
                                onChange={(e) =>
                                  setGradeDrafts((prev) => ({
                                    ...prev,
                                    [st.enrollmentId]: { ...draft, midterm: e.target.value },
                                  }))
                                }
                              />
                            ) : (
                              (st.midtermScore ?? '—')
                            )}
                          </td>
                          <td>
                            {canManageGrades ? (
                              <input
                                aria-label={`Điểm cuối kỳ ${st.fullName}`}
                                type="number"
                                step="0.1"
                                min="0"
                                max="10"
                                className="rp-input-sm"
                                value={draft.final}
                                onChange={(e) =>
                                  setGradeDrafts((prev) => ({
                                    ...prev,
                                    [st.enrollmentId]: { ...draft, final: e.target.value },
                                  }))
                                }
                              />
                            ) : (
                              (st.finalScore ?? '—')
                            )}
                          </td>
                          <td>
                            <strong>{st.overallScore ?? '—'}</strong>
                          </td>
                          <td>
                            {canManageGrades ? (
                              <input
                                aria-label={`Kết quả ${st.fullName}`}
                                className="rp-input-sm"
                                maxLength={32}
                                value={draft.label}
                                onChange={(e) =>
                                  setGradeDrafts((prev) => ({
                                    ...prev,
                                    [st.enrollmentId]: { ...draft, label: e.target.value },
                                  }))
                                }
                              />
                            ) : (
                              (st.resultLabel ?? 'Đang học')
                            )}
                          </td>
                          {canManageGrades && (
                            <td>
                              <button
                                type="button"
                                className="rp-btn rp-btn--primary rp-btn--sm"
                                onClick={() => void handleSaveGrade(st.enrollmentId, draft)}
                              >
                                Lưu điểm
                              </button>
                            </td>
                          )}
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
    </RolePortalShell>
  );
}
