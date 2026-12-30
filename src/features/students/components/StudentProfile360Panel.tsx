import { useCallback, useEffect, useState } from 'react';
import {
  CalendarCheck,
  ChartBar,
  Clock,
  CreditCard,
  GraduationCap,
  Medal,
  ShieldCheck,
  UserCircle,
} from '@phosphor-icons/react';
import { AnimatePresence, motion } from 'motion/react';
import { SHADCN_EASE, SHADCN_SPRING } from '@/shared/components';
import { HttpClientError } from '@/shared/services';
import { fetchStudentProfile360 } from '../services/studentProfile360Api';
import type { StudentStatus } from '../types/studentDirectory.types';
import type { StudentProfile360Data, TimelineFilterGroup } from '../types/studentProfile360.types';
import {
  filterTimelineByGroup,
  formatPercentLabel,
  formatSignedVnd,
  formatStudentVnd,
  getAttendanceStatusMeta,
  getEnrollmentStatusMeta,
  getTimelineCategoryMeta,
  summarizeProfile360TabCounts,
} from '../utils/studentProfile360';
import './studentProfile360.css';

type Profile360TabId = 'classes' | 'changes' | 'tuition' | 'attendance' | 'timeline';

const STUDENT_STATUS_META: Record<
  StudentStatus,
  { label: string; tone: 'success' | 'warning' | 'info' | 'neutral' }
> = {
  active: { label: 'Đang học', tone: 'success' },
  paused: { label: 'Bảo lưu', tone: 'warning' },
  completed: { label: 'Hoàn thành', tone: 'info' },
  inactive: { label: 'Ngưng học', tone: 'neutral' },
};

const MARKED_BY_LABELS: Record<string, string> = {
  student: 'Học viên tự check-in',
  teacher: 'Giảng viên chấm',
  staff: 'Giáo vụ ghi nhận',
  admin: 'Admin cập nhật',
};

const PAYMENT_METHOD_LABELS: Record<string, string> = {
  cash: 'Tiền mặt',
  bank_transfer: 'Chuyển khoản',
  card: 'Thẻ',
  other: 'Khác',
};

export interface StudentProfile360PanelProps {
  studentId: number;
  mode?: 'drawer' | 'embedded';
  onClose?: () => void;
}

export function StudentProfile360Panel({
  studentId,
  mode = 'embedded',
  onClose,
}: StudentProfile360PanelProps) {
  const [profile, setProfile] = useState<StudentProfile360Data | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<Profile360TabId>('classes');
  const [timelineGroup, setTimelineGroup] = useState<TimelineFilterGroup>('all');
  const [reloadTick, setReloadTick] = useState(0);
  const [trackedStudentId, setTrackedStudentId] = useState(studentId);

  if (trackedStudentId !== studentId) {
    setTrackedStudentId(studentId);
    setProfile(null);
    setLoading(true);
    setError(null);
  }

  const triggerReload = useCallback(() => {
    setLoading(true);
    setError(null);
    setReloadTick((tick) => tick + 1);
  }, []);

  useEffect(() => {
    let cancelled = false;
    fetchStudentProfile360(studentId)
      .then((data) => {
        if (cancelled) return;
        setProfile(data);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError
            ? err.message
            : 'Không tải được hồ sơ học tập 360° của học viên.',
        );
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [studentId, reloadTick]);

  useEffect(() => {
    if (mode !== 'drawer' || !onClose) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [mode, onClose]);

  const counts = profile ? summarizeProfile360TabCounts(profile) : null;
  const filteredTimeline = profile ? filterTimelineByGroup(profile.timeline, timelineGroup) : [];

  const content = (
    <motion.div
      className="sp360-root"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.28, ease: SHADCN_EASE }}
    >
      {error && (
        <div className="rp-alert rp-alert--error" role="alert">
          <div>{error}</div>
          <div style={{ marginTop: 8, display: 'flex', gap: 8 }}>
            <button type="button" className="sp360-action-btn" onClick={triggerReload}>
              Thử tải lại
            </button>
            {mode === 'drawer' && onClose && (
              <button
                type="button"
                className="sp360-action-btn sp360-action-btn--close"
                onClick={onClose}
              >
                Đóng
              </button>
            )}
          </div>
        </div>
      )}

      {loading && !profile ? (
        <div className="sp360-header-card" role="status">
          Đang tổng hợp hồ sơ học tập 360° (lớp học, biến động học vụ, học phí, chuyên cần và kết
          quả)...
        </div>
      ) : profile ? (
        <>
          {/* Identity Header */}
          <div className="sp360-header-card">
            <div className="sp360-header-top">
              <div>
                <div className="sp360-title-row">
                  <span className="sp360-code-badge">{profile.student.studentCode}</span>
                  <h2 className="sp360-name">{profile.student.fullName}</h2>
                  <span
                    className={`sp360-badge sp360-badge--${STUDENT_STATUS_META[profile.student.status].tone}`}
                  >
                    {STUDENT_STATUS_META[profile.student.status].label}
                  </span>
                  <span
                    className={`sp360-badge ${profile.student.hasAccount ? 'sp360-badge--info' : 'sp360-badge--neutral'}`}
                  >
                    <UserCircle size={13} weight="bold" />
                    {profile.student.hasAccount
                      ? `Đã liên kết TK${profile.student.accountEmail ? `: ${profile.student.accountEmail}` : ''}`
                      : 'Chưa liên kết tài khoản'}
                  </span>
                </div>

                <div className="sp360-meta-row">
                  <span>
                    Điện thoại: <strong>{profile.student.phone}</strong>
                  </span>
                  {profile.student.email && (
                    <span>
                      Email hồ sơ: <strong>{profile.student.email}</strong>
                    </span>
                  )}
                  {profile.student.dateOfBirth && (
                    <span>
                      Ngày sinh: <strong>{profile.student.dateOfBirth}</strong>
                    </span>
                  )}
                  {profile.student.guardianName && (
                    <span>
                      Phụ huynh:{' '}
                      <strong>
                        {profile.student.guardianName}
                        {profile.student.guardianPhone ? ` (${profile.student.guardianPhone})` : ''}
                      </strong>
                    </span>
                  )}
                </div>
              </div>

              <div className="sp360-header-actions">
                <button
                  type="button"
                  className="sp360-action-btn"
                  disabled={loading}
                  onClick={triggerReload}
                >
                  {loading ? 'Đang đồng bộ...' : 'Làm mới 360°'}
                </button>
                {mode === 'drawer' && onClose && (
                  <button
                    type="button"
                    className="sp360-action-btn sp360-action-btn--close"
                    onClick={onClose}
                  >
                    Đóng hồ sơ [×]
                  </button>
                )}
              </div>
            </div>

            {!profile.internalNotesRedacted && profile.student.notes && (
              <div className="sp360-internal-note">
                <div className="sp360-internal-note__title">
                  Ghi chú học vụ nội bộ (Chỉ hiển thị cho Giáo vụ &amp; Admin)
                </div>
                <div>{profile.student.notes}</div>
              </div>
            )}
          </div>

          {/* 4 Staggered KPI Cards */}
          <motion.div
            className="sp360-kpi-grid"
            initial="hidden"
            animate="visible"
            variants={{
              hidden: {},
              visible: { transition: { staggerChildren: 0.055 } },
            }}
          >
            <motion.div
              className="sp360-kpi-card"
              variants={{
                hidden: { opacity: 0, y: 10 },
                visible: { opacity: 1, y: 0, transition: { duration: 0.28, ease: SHADCN_EASE } },
              }}
            >
              <div className="sp360-kpi-label">
                <span>Tổng lượt học / Lớp</span>
                <GraduationCap size={16} weight="bold" />
              </div>
              <div className="sp360-kpi-value">{profile.kpis.totalEnrollments} lượt học</div>
              <div className="sp360-kpi-sub">
                {profile.kpis.activeEnrollmentsCount} đang học ·{' '}
                {profile.kpis.transferredEnrollmentsCount} chuyển lớp ·{' '}
                {profile.kpis.reservedEnrollmentsCount} bảo lưu
              </div>
            </motion.div>

            <motion.div
              className="sp360-kpi-card"
              variants={{
                hidden: { opacity: 0, y: 10 },
                visible: { opacity: 1, y: 0, transition: { duration: 0.28, ease: SHADCN_EASE } },
              }}
            >
              <div className="sp360-kpi-label">
                <span>Chuyên cần tích lũy</span>
                <CalendarCheck size={16} weight="bold" />
              </div>
              <div
                className={`sp360-kpi-value ${
                  profile.kpis.attendanceWarningCount > 0
                    ? 'sp360-kpi-value--warning'
                    : 'sp360-kpi-value--success'
                }`}
              >
                {formatPercentLabel(profile.kpis.overallAttendanceRate)}
              </div>
              <div className="sp360-kpi-sub">
                {profile.kpis.totalAttendedSessions}/{profile.kpis.totalMarkedSessions} buổi có mặt
                ·{' '}
                {profile.kpis.attendanceWarningCount > 0
                  ? `${profile.kpis.attendanceWarningCount} lớp có cảnh báo vắng`
                  : 'Không có cảnh báo vắng'}
              </div>
            </motion.div>

            <motion.div
              className="sp360-kpi-card"
              variants={{
                hidden: { opacity: 0, y: 10 },
                visible: { opacity: 1, y: 0, transition: { duration: 0.28, ease: SHADCN_EASE } },
              }}
            >
              <div className="sp360-kpi-label">
                <span>Kết quả &amp; Chứng chỉ</span>
                <Medal size={16} weight="bold" />
              </div>
              <div className="sp360-kpi-value">
                {profile.kpis.averageOverallScore !== null
                  ? `${profile.kpis.averageOverallScore.toFixed(2)} / 10`
                  : 'Chưa có điểm'}
              </div>
              <div className="sp360-kpi-sub">
                {profile.kpis.issuedCertificatesCount} chứng chỉ đã cấp ·{' '}
                {profile.kpis.completedClassesCount} khóa hoàn thành
              </div>
            </motion.div>

            <motion.div
              className="sp360-kpi-card"
              variants={{
                hidden: { opacity: 0, y: 10 },
                visible: { opacity: 1, y: 0, transition: { duration: 0.28, ease: SHADCN_EASE } },
              }}
            >
              <div className="sp360-kpi-label">
                <span>Tài chính &amp; Bảo lưu</span>
                <CreditCard size={16} weight="bold" />
              </div>
              <div
                className={`sp360-kpi-value ${
                  profile.kpis.totalDebt > 0
                    ? 'sp360-kpi-value--warning'
                    : 'sp360-kpi-value--success'
                }`}
              >
                {profile.kpis.totalDebt > 0
                  ? `Nợ: ${formatStudentVnd(profile.kpis.totalDebt)}`
                  : 'Đã hoàn tất phí'}
              </div>
              <div className="sp360-kpi-sub">
                Thực đóng: {formatStudentVnd(profile.kpis.totalNetPaid)} · Bảo lưu:{' '}
                {formatStudentVnd(profile.kpis.activeReserveBalance)}
              </div>
            </motion.div>
          </motion.div>

          {/* Animated Tabs Container */}
          <div className="sp360-tabs-shell">
            <div className="sp360-tab-bar" role="tablist" aria-label="Các mục Hồ sơ học tập 360°">
              {(
                [
                  {
                    id: 'classes' as const,
                    label: '1. Lịch sử lớp & Kết quả',
                    count: counts?.classes ?? 0,
                    icon: <GraduationCap size={15} weight="bold" />,
                  },
                  {
                    id: 'changes' as const,
                    label: '2. Chuyển lớp, Bảo lưu & Xếp lớp',
                    count: counts?.changes ?? 0,
                    icon: <ShieldCheck size={15} weight="bold" />,
                  },
                  {
                    id: 'tuition' as const,
                    label: '3. Học phí & Sổ cái',
                    count: counts?.tuition ?? 0,
                    icon: <CreditCard size={15} weight="bold" />,
                  },
                  {
                    id: 'attendance' as const,
                    label: '4. Nhật ký Chuyên cần',
                    count: counts?.attendance ?? 0,
                    icon: <CalendarCheck size={15} weight="bold" />,
                  },
                  {
                    id: 'timeline' as const,
                    label: '5. Dòng thời gian 360°',
                    count: counts?.timeline ?? 0,
                    icon: <Clock size={15} weight="bold" />,
                  },
                ] as const
              ).map((tab) => {
                const isActive = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    className={`sp360-tab-btn${isActive ? ' is-active' : ''}`}
                    onClick={() => setActiveTab(tab.id)}
                  >
                    {tab.icon}
                    <span>{tab.label}</span>
                    <span className="sp360-tab-count">{tab.count}</span>
                    {isActive && (
                      <motion.span
                        layoutId={`sp360-tab-underline-${mode}-${studentId}`}
                        className="sp360-tab-indicator"
                        transition={SHADCN_SPRING}
                      />
                    )}
                  </button>
                );
              })}
            </div>

            <div className="sp360-tab-body">
              <AnimatePresence mode="wait">
                {activeTab === 'classes' && (
                  <motion.div
                    key="classes"
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.2, ease: SHADCN_EASE }}
                  >
                    {profile.enrollments.length === 0 ? (
                      <div className="sp360-empty">
                        Học viên chưa có lịch sử ghi danh lớp học nào.
                      </div>
                    ) : (
                      <div className="rp-table-wrap">
                        <table className="rp-table">
                          <thead>
                            <tr>
                              <th>Lớp / Khóa học</th>
                              <th>Giảng viên &amp; Phòng</th>
                              <th>Trạng thái lượt học</th>
                              <th>Chuyên cần (KQ03)</th>
                              <th>Điểm (GK / CK / TK)</th>
                              <th>Kết quả &amp; Chứng chỉ</th>
                            </tr>
                          </thead>
                          <tbody>
                            {profile.enrollments.map((enr) => {
                              const stMeta = getEnrollmentStatusMeta(enr.enrollmentStatus);
                              const attWarn = enr.attendance.warningLevel;
                              return (
                                <tr key={enr.enrollmentId}>
                                  <td>
                                    <code className="sp360-mono">{enr.classCode}</code>
                                    <div>
                                      <strong>{enr.courseTitle}</strong>
                                    </div>
                                    <div style={{ fontSize: 12, color: '#64748b' }}>
                                      Ghi danh: {enr.enrolledAt}
                                    </div>
                                  </td>
                                  <td>
                                    <div>{enr.teacherName || 'Chưa phân công'}</div>
                                    <div style={{ fontSize: 12, color: '#64748b' }}>
                                      {[enr.room, enr.campus].filter(Boolean).join(' · ') || '—'}
                                    </div>
                                  </td>
                                  <td>
                                    <span className={`sp360-badge sp360-badge--${stMeta.tone}`}>
                                      {stMeta.label}
                                    </span>
                                  </td>
                                  <td>
                                    <div className="sp360-mono">
                                      <strong>
                                        {formatPercentLabel(enr.attendance.attendanceRate)}
                                      </strong>{' '}
                                      ({enr.attendance.attendedCount}/
                                      {enr.attendance.markedSessions} buổi)
                                    </div>
                                    {attWarn !== 'none' && (
                                      <span
                                        className={`sp360-badge sp360-badge--${attWarn === 'critical' ? 'danger' : 'warning'}`}
                                      >
                                        {attWarn === 'critical'
                                          ? 'Cảnh báo nghiêm trọng'
                                          : 'Sắp chạm ngưỡng vắng'}
                                      </span>
                                    )}
                                  </td>
                                  <td className="sp360-mono">
                                    {enr.grade
                                      ? `${enr.grade.midtermScore ?? '—'} / ${enr.grade.finalScore ?? '—'} / ${enr.grade.overallScore ?? '—'}`
                                      : '— / — / —'}
                                  </td>
                                  <td>
                                    <div>{enr.grade?.resultLabel || 'Đang theo dõi'}</div>
                                    {enr.certificate && (
                                      <div style={{ marginTop: 4 }}>
                                        <span
                                          className={`sp360-badge sp360-badge--${enr.certificate.status === 'issued' ? 'success' : 'danger'}`}
                                        >
                                          {enr.certificate.certificateCode} ·{' '}
                                          {enr.certificate.gradeClassification}
                                        </span>
                                      </div>
                                    )}
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </motion.div>
                )}

                {activeTab === 'changes' && (
                  <motion.div
                    key="changes"
                    className="sp360-section-stack"
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.2, ease: SHADCN_EASE }}
                  >
                    <div>
                      <h3>Lịch sử Chuyển lớp ({profile.academicChanges.classTransfers.length})</h3>
                      {profile.academicChanges.classTransfers.length === 0 ? (
                        <div className="sp360-empty">Chưa phát sinh giao dịch chuyển lớp.</div>
                      ) : (
                        <div className="sp360-section-stack" style={{ marginTop: 8 }}>
                          {profile.academicChanges.classTransfers.map((tr) => (
                            <div key={tr.id} className="sp360-subcard">
                              <div className="sp360-subcard-head">
                                <strong>
                                  <code className="sp360-mono">{tr.fromClassCode}</code> →{' '}
                                  <code className="sp360-mono">{tr.toClassCode}</code>
                                </strong>
                                <span className="sp360-badge sp360-badge--info">
                                  TS05 · {tr.settlementType}
                                </span>
                              </div>
                              <div style={{ fontSize: 13 }}>
                                Phí lớp cũ: <strong>{formatStudentVnd(tr.fromFee)}</strong> · Phí
                                lớp mới: <strong>{formatStudentVnd(tr.toFee)}</strong> · Cấn trừ:{' '}
                                <strong>{formatStudentVnd(tr.creditApplied)}</strong> · Chênh lệch:{' '}
                                <strong>{formatSignedVnd(tr.feeDelta)}</strong>
                              </div>
                              <div style={{ fontSize: 12.5, color: '#4b5563' }}>
                                Lý do: {tr.reason} · Ngày xử lý: {tr.createdAt}
                                {tr.transferredByName
                                  ? ` · Người xử lý: ${tr.transferredByName}`
                                  : ''}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <div>
                      <h3>
                        Bảo lưu &amp; Quay lại học (
                        {profile.academicChanges.enrollmentReserves.length})
                      </h3>
                      {profile.academicChanges.enrollmentReserves.length === 0 ? (
                        <div className="sp360-empty">Chưa có hồ sơ bảo lưu học phần.</div>
                      ) : (
                        <div className="sp360-section-stack" style={{ marginTop: 8 }}>
                          {profile.academicChanges.enrollmentReserves.map((rs) => (
                            <div key={rs.id} className="sp360-subcard">
                              <div className="sp360-subcard-head">
                                <strong>
                                  Lớp bảo lưu:{' '}
                                  <code className="sp360-mono">{rs.sourceClassCode}</code>
                                  {rs.returnedClassCode
                                    ? ` → Quay lại: ${rs.returnedClassCode}`
                                    : ''}
                                </strong>
                                <span
                                  className={`sp360-badge sp360-badge--${
                                    rs.status === 'active'
                                      ? 'warning'
                                      : rs.status === 'returned'
                                        ? 'success'
                                        : 'neutral'
                                  }`}
                                >
                                  TS07 · {rs.status}
                                </span>
                              </div>
                              <div style={{ fontSize: 13 }}>
                                Số dư bảo lưu:{' '}
                                <strong>{formatStudentVnd(rs.preservedBalance)}</strong> · Đã cấn
                                trừ: <strong>{formatStudentVnd(rs.creditAppliedAmount)}</strong> ·
                                Hạn bảo lưu: <strong>{rs.expiresAt}</strong>
                              </div>
                              <div style={{ fontSize: 12.5, color: '#4b5563' }}>
                                Lý do: {rs.reason} · Ngày bảo lưu: {rs.reservedAt}
                                {rs.returnedAt ? ` · Ngày quay lại: ${rs.returnedAt}` : ''}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <div className="sp360-two-grid">
                      <div>
                        <h3>
                          Thi xếp lớp đầu vào ({profile.academicChanges.placementTests.length})
                        </h3>
                        {profile.academicChanges.placementTests.length === 0 ? (
                          <div className="sp360-empty" style={{ marginTop: 8 }}>
                            Chưa có kết quả kiểm tra đầu vào.
                          </div>
                        ) : (
                          <div className="sp360-section-stack" style={{ marginTop: 8 }}>
                            {profile.academicChanges.placementTests.map((pt) => (
                              <div key={pt.id} className="sp360-subcard">
                                <div className="sp360-subcard-head">
                                  <strong>
                                    {pt.languageGroup} · Tổng điểm{' '}
                                    <span className="sp360-mono">{pt.overallScore.toFixed(2)}</span>
                                  </strong>
                                  <span className="sp360-mono" style={{ fontSize: 12 }}>
                                    {pt.testDate}
                                  </span>
                                </div>
                                <div style={{ fontSize: 12.5 }}>
                                  L: {pt.listeningScore ?? '—'} · R: {pt.readingScore ?? '—'} · W:{' '}
                                  {pt.writingScore ?? '—'} · S: {pt.speakingScore ?? '—'}
                                </div>
                                <div style={{ fontSize: 12.5, color: '#4b5563' }}>
                                  Đề xuất: <strong>{pt.recommendedLevel}</strong>
                                  {pt.recommendedCourseCode ? ` (${pt.recommendedCourseCode})` : ''}
                                </div>
                                {!profile.internalNotesRedacted && pt.notes && (
                                  <div style={{ fontSize: 12, color: '#92400e' }}>
                                    Ghi chú nội bộ: {pt.notes}
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>

                      <div>
                        <h3>
                          Danh sách chờ xếp lớp ({profile.academicChanges.waitlistEntries.length})
                        </h3>
                        {profile.academicChanges.waitlistEntries.length === 0 ? (
                          <div className="sp360-empty" style={{ marginTop: 8 }}>
                            Chưa có lịch sử đăng ký danh sách chờ.
                          </div>
                        ) : (
                          <div className="sp360-section-stack" style={{ marginTop: 8 }}>
                            {profile.academicChanges.waitlistEntries.map((wl) => (
                              <div key={wl.id} className="sp360-subcard">
                                <div className="sp360-subcard-head">
                                  <strong>
                                    <code className="sp360-mono">{wl.courseCode}</code> —{' '}
                                    {wl.courseTitle}
                                  </strong>
                                  <span className="sp360-badge sp360-badge--neutral">
                                    {wl.status}
                                  </span>
                                </div>
                                <div style={{ fontSize: 12.5, color: '#4b5563' }}>
                                  Ca ưu tiên: {wl.preferredShift}
                                  {wl.preferredDays ? ` (${wl.preferredDays})` : ''} · Thứ tự ưu
                                  tiên #{wl.priorityOrder}
                                  {wl.enrolledClassCode
                                    ? ` · Đã xếp lớp: ${wl.enrolledClassCode}`
                                    : ''}
                                </div>
                                {!profile.internalNotesRedacted && wl.notes && (
                                  <div style={{ fontSize: 12, color: '#92400e' }}>
                                    Ghi chú nội bộ: {wl.notes}
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  </motion.div>
                )}

                {activeTab === 'tuition' && (
                  <motion.div
                    key="tuition"
                    className="sp360-section-stack"
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.2, ease: SHADCN_EASE }}
                  >
                    <div>
                      <h3>Hóa đơn học phí theo lượt học ({profile.tuition.invoices.length})</h3>
                      {profile.tuition.invoices.length === 0 ? (
                        <div className="sp360-empty" style={{ marginTop: 8 }}>
                          Chưa phát sinh hóa đơn học phí.
                        </div>
                      ) : (
                        <div className="rp-table-wrap" style={{ marginTop: 8 }}>
                          <table className="rp-table">
                            <thead>
                              <tr>
                                <th>Mã HĐ</th>
                                <th>Lớp / Khóa học</th>
                                <th>Phải thu</th>
                                <th>Thực thu ròng</th>
                                <th>Đã hoàn</th>
                                <th>Còn nợ</th>
                                <th>Hạn đóng &amp; Trạng thái</th>
                              </tr>
                            </thead>
                            <tbody>
                              {profile.tuition.invoices.map((inv) => (
                                <tr key={inv.id}>
                                  <td>
                                    <code className="sp360-mono">{inv.invoiceCode}</code>
                                  </td>
                                  <td>
                                    <strong>{inv.classCode}</strong>
                                    <div style={{ fontSize: 12, color: '#64748b' }}>
                                      {inv.courseTitle}
                                    </div>
                                  </td>
                                  <td className="sp360-mono">{formatStudentVnd(inv.amountDue)}</td>
                                  <td className="sp360-mono">{formatStudentVnd(inv.netPaid)}</td>
                                  <td className="sp360-mono">
                                    {formatStudentVnd(inv.disbursedRefundAmount)}
                                  </td>
                                  <td className="sp360-mono">
                                    <strong>{formatStudentVnd(inv.remainingBalance)}</strong>
                                  </td>
                                  <td>
                                    <div className="sp360-mono">{inv.dueDate}</div>
                                    <span
                                      className={`sp360-badge sp360-badge--${
                                        inv.remainingBalance > 0 ? 'warning' : 'success'
                                      }`}
                                    >
                                      {inv.effectivePaymentStatus}
                                    </span>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>

                    <div className="sp360-two-grid">
                      <div>
                        <h3>Sổ cái giao dịch thu / chi ({profile.tuition.payments.length})</h3>
                        {profile.tuition.payments.length === 0 ? (
                          <div className="sp360-empty" style={{ marginTop: 8 }}>
                            Chưa có bút toán giao dịch học phí.
                          </div>
                        ) : (
                          <div className="sp360-section-stack" style={{ marginTop: 8 }}>
                            {profile.tuition.payments.map((pm) => (
                              <div key={pm.id} className="sp360-subcard">
                                <div className="sp360-subcard-head">
                                  <strong className="sp360-mono">
                                    {pm.voidedAt ? (
                                      <del>{formatSignedVnd(pm.amount)}</del>
                                    ) : pm.entryType === 'payment' ? (
                                      formatSignedVnd(pm.amount)
                                    ) : (
                                      formatSignedVnd(-pm.amount)
                                    )}
                                  </strong>
                                  <span
                                    className={`sp360-badge sp360-badge--${
                                      pm.voidedAt
                                        ? 'danger'
                                        : pm.entryType === 'payment'
                                          ? 'success'
                                          : 'warning'
                                    }`}
                                  >
                                    {pm.voidedAt
                                      ? 'Đã hủy'
                                      : pm.entryType === 'payment'
                                        ? 'Phiếu thu'
                                        : 'Chi hoàn phí'}{' '}
                                    · {PAYMENT_METHOD_LABELS[pm.paymentMethod] || pm.paymentMethod}
                                  </span>
                                </div>
                                <div style={{ fontSize: 12.5, color: '#4b5563' }}>
                                  HĐ <code>{pm.invoiceCode}</code> ({pm.classCode}) ·{' '}
                                  {pm.transactedAt}
                                  {pm.referenceCode ? ` · Mã GD: ${pm.referenceCode}` : ''}
                                </div>
                                {pm.note && (
                                  <div style={{ fontSize: 12, color: '#64748b' }}>{pm.note}</div>
                                )}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>

                      <div>
                        <h3>Yêu cầu hoàn phí ({profile.tuition.refundRequests.length})</h3>
                        {profile.tuition.refundRequests.length === 0 ? (
                          <div className="sp360-empty" style={{ marginTop: 8 }}>
                            Chưa có yêu cầu hoàn phí nào.
                          </div>
                        ) : (
                          <div className="sp360-section-stack" style={{ marginTop: 8 }}>
                            {profile.tuition.refundRequests.map((rf) => (
                              <div key={rf.id} className="sp360-subcard">
                                <div className="sp360-subcard-head">
                                  <strong className="sp360-mono">
                                    {formatStudentVnd(rf.amount)}
                                  </strong>
                                  <span
                                    className={`sp360-badge sp360-badge--${
                                      rf.status === 'approved'
                                        ? 'success'
                                        : rf.status === 'pending'
                                          ? 'warning'
                                          : 'danger'
                                    }`}
                                  >
                                    {rf.status}
                                    {rf.payoutStatus ? ` (${rf.payoutStatus})` : ''}
                                  </span>
                                </div>
                                <div style={{ fontSize: 12.5, color: '#4b5563' }}>
                                  HĐ <code>{rf.invoiceCode}</code> ({rf.classCode}) · Danh mục:{' '}
                                  {rf.refundCategory}
                                </div>
                                <div style={{ fontSize: 12.5 }}>Lý do: {rf.reason}</div>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  </motion.div>
                )}

                {activeTab === 'attendance' && (
                  <motion.div
                    key="attendance"
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.2, ease: SHADCN_EASE }}
                  >
                    {profile.recentAttendance.length === 0 ? (
                      <div className="sp360-empty">Chưa có dữ liệu điểm danh buổi học nào.</div>
                    ) : (
                      <div className="rp-table-wrap">
                        <table className="rp-table">
                          <thead>
                            <tr>
                              <th>Ngày học</th>
                              <th>Lớp</th>
                              <th>Buổi học</th>
                              <th>Trạng thái</th>
                              <th>Kênh ghi nhận</th>
                              <th>Ghi chú</th>
                            </tr>
                          </thead>
                          <tbody>
                            {profile.recentAttendance.map((att) => {
                              const attMeta = getAttendanceStatusMeta(att.status);
                              return (
                                <tr key={att.id}>
                                  <td className="sp360-mono">{att.sessionDate}</td>
                                  <td>
                                    <code className="sp360-mono">{att.classCode}</code>
                                  </td>
                                  <td>
                                    <div>{att.scheduleTitle || att.scheduleCode || '—'}</div>
                                    {att.timeSlot && (
                                      <div style={{ fontSize: 12, color: '#64748b' }}>
                                        {att.timeSlot}
                                      </div>
                                    )}
                                  </td>
                                  <td>
                                    <span className={`sp360-badge sp360-badge--${attMeta.tone}`}>
                                      {attMeta.label}
                                    </span>
                                  </td>
                                  <td>{MARKED_BY_LABELS[att.markedByRole] || att.markedByRole}</td>
                                  <td>{att.note || '—'}</td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </motion.div>
                )}

                {activeTab === 'timeline' && (
                  <motion.div
                    key="timeline"
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.2, ease: SHADCN_EASE }}
                  >
                    <div className="sp360-filter-row">
                      {(
                        [
                          { id: 'all' as const, label: 'Tất cả sự kiện' },
                          { id: 'academic' as const, label: 'Học vụ & Lớp học' },
                          { id: 'finance' as const, label: 'Học phí & Hoàn phí' },
                          { id: 'attendance' as const, label: 'Điểm danh gần nhất' },
                        ] as const
                      ).map((grp) => (
                        <button
                          key={grp.id}
                          type="button"
                          className={`sp360-filter-pill${timelineGroup === grp.id ? ' is-active' : ''}`}
                          onClick={() => setTimelineGroup(grp.id)}
                        >
                          {grp.label}
                        </button>
                      ))}
                    </div>

                    {filteredTimeline.length === 0 ? (
                      <div className="sp360-empty">
                        Không có sự kiện nào trong nhóm bộ lọc hiện tại.
                      </div>
                    ) : (
                      <div className="sp360-timeline">
                        {filteredTimeline.map((item) => {
                          const catMeta = getTimelineCategoryMeta(item.category);
                          return (
                            <div key={item.id} className="sp360-timeline-item">
                              <div className="sp360-timeline-meta">
                                <span>
                                  {item.occurredAt} · {catMeta.label.toUpperCase()}
                                </span>
                                <span className={`sp360-badge sp360-badge--${item.tone}`}>
                                  {item.badgeLabel}
                                </span>
                              </div>
                              <div className="sp360-timeline-title">{item.title}</div>
                              <div className="sp360-timeline-detail">{item.detail}</div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </>
      ) : null}
    </motion.div>
  );

  if (mode === 'drawer') {
    return (
      <div
        className="sp360-overlay"
        role="dialog"
        aria-modal="true"
        aria-label="Hồ sơ học tập 360 độ của học viên"
        onClick={(e) => {
          if (e.target === e.currentTarget && onClose) {
            onClose();
          }
        }}
      >
        <motion.div
          className="sp360-drawer-card"
          initial={{ opacity: 0, y: 18, scale: 0.985 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.24, ease: SHADCN_EASE }}
        >
          {content}
        </motion.div>
      </div>
    );
  }

  return content;
}

export interface StudentProfile360TriggerButtonProps {
  onClick: () => void;
  label?: string;
}

export function StudentProfile360TriggerButton({
  onClick,
  label = 'Hồ sơ 360°',
}: StudentProfile360TriggerButtonProps) {
  return (
    <button type="button" className="sp360-trigger-btn" onClick={onClick}>
      <span className="sp360-trigger-btn__icon">
        <ChartBar size={14} weight="bold" />
      </span>
      <span>{label}</span>
    </button>
  );
}
