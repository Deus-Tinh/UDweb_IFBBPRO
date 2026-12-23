import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  createTeacherSchedule,
  fetchTeacherClassDetail,
  fetchTeacherClasses,
  formatSessionStatusLabel,
  markStudentAttendance,
  pickDefaultAttendanceSchedule,
  saveStudentGrade,
  toggleScheduleCheckin,
  useAuth,
} from '@/features/auth';
import type {
  AttendanceRecordRow,
  ClassOverviewRow,
  ScheduleOverviewRow,
  TeacherClassDetailData,
  UserRole,
} from '@/features/auth';
import { HttpClientError } from '@/shared/services';

type TeacherTab = 'schedules' | 'attendance' | 'grades';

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
  const { user } = useAuth();
  const [classes, setClasses] = useState<ClassOverviewRow[]>([]);
  const [selectedClassId, setSelectedClassId] = useState<number | null>(null);
  const activeClassId = useRef<number | null>(null);
  const detailRequest = useRef(0);
  const [selectedScheduleId, setSelectedScheduleId] = useState<number | null>(null);
  const [detail, setDetail] = useState<TeacherClassDetailData | null>(null);
  const [activeTab, setActiveTab] = useState<TeacherTab>('attendance');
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
  const isAdmin = user?.role === 'admin';
  const isStaff = user?.role === 'staff';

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
      if (activeClassId.current !== classId) return;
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
    void fetchTeacherClasses()
      .then(async (res) => {
        if (cancelled) return;
        setClasses(res.classes);
        if (res.classes.length > 0) {
          const firstId = res.classes[0].id;
          activeClassId.current = firstId;
          setSelectedClassId(firstId);
          await loadClassDetail(firstId, null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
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
    if (!selectedClassId || !canWrite) return;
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

  const handleToggleCheckin = async (scheduleId: number) => {
    if (!selectedClassId || !canWrite) return;
    setNotice(null);
    setError(null);
    try {
      const msg = await toggleScheduleCheckin(scheduleId);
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
    !isSelectedInactive &&
    (selectedSchedule.canTeacherMarkAttendance || isAdmin),
  );

  const handleMarkAttendance = async (studentId: number, status: AttendanceRecordRow['status']) => {
    if (!selectedClassId || !canWrite) return;
    if (!selectedSchedule) {
      setError('Vui lòng chọn buổi học hợp lệ trước khi chấm điểm danh.');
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
    if (!selectedClassId || !canWrite) return;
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

  return (
    <section className="rbac-page">
      <div className="rbac-page__header">
        <div>
          {isAdmin ? (
            <>
              <span className="rbac-tag">CẤP 4 — ADMIN (TOÀN QUYỀN LỚP &amp; GIẢNG DẠY)</span>
              <h1>Quản lý lịch dạy, điểm danh &amp; nhập điểm toàn trung tâm</h1>
              <p className="rbac-muted">
                Admin có toàn quyền theo dõi và chỉnh sửa lịch học, điểm danh, nhập điểm cho mọi lớp
                học của trung tâm. Mọi thao tác ghi đều được lưu vào Nhật ký hoạt động.
              </p>
            </>
          ) : isStaff ? (
            <>
              <span className="rbac-tag rbac-tag--navy">CẤP 3 — GIÁO VỤ (CHẾ ĐỘ CHỈ XEM)</span>
              <h1>Theo dõi lịch dạy, điểm danh &amp; bảng điểm toàn trung tâm</h1>
              <p className="rbac-muted">
                Giáo vụ được xem lịch dạy, tình hình điểm danh và điểm số tất cả các lớp để phối hợp
                học vụ. Các thao tác chỉnh sửa chỉ mở cho Admin và Giáo viên phụ trách lớp.
              </p>
            </>
          ) : (
            <>
              <span className="rbac-tag">CẤP 2 — GIÁO VIÊN (CHỈ LỚP PHỤ TRÁCH)</span>
              <h1>Quản lý lịch dạy, điểm danh &amp; nhập điểm lớp của tôi</h1>
              <p className="rbac-muted">
                Giáo viên chỉ nhìn thấy và thao tác trên đúng lớp được phân công. Mọi yêu cầu trỏ
                sang lớp giáo viên khác hoặc khu vực không được cấp quyền đều bị máy chủ từ chối.
              </p>
            </>
          )}
        </div>
      </div>

      {isStaff && (
        <p className="rbac-alert rbac-alert--info" role="status">
          Chế độ Chỉ xem (Read-only): Bạn đang theo dõi dữ liệu giảng dạy của tất cả các lớp. Giáo
          vụ không thể sửa lịch dạy, bật/tắt check-in, chấm điểm danh hay sửa điểm.
        </p>
      )}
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
        <div className="rbac-card">Đang tải danh sách lớp giảng dạy...</div>
      ) : classes.length === 0 ? (
        <div className="rbac-card">Hiện chưa có lớp học nào trong phạm vi hiển thị.</div>
      ) : (
        <>
          <div className="rbac-class-strip">
            {classes.map((cls) => (
              <button
                key={cls.id}
                type="button"
                className={`rbac-class-btn${selectedClassId === cls.id ? ' is-active' : ''}`}
                onClick={() => void handleSelectClass(cls.id)}
              >
                <code>{cls.classCode}</code>
                <strong>{cls.courseTitle}</strong>
                <span>
                  {cls.room} • {cls.studentCount} học viên
                  {(isAdmin || isStaff) && ` • GV: ${cls.teacherName ?? 'Chưa phân công'}`}
                </span>
              </button>
            ))}
          </div>

          {!detail && !error && (
            <div className="rbac-card" role="status">
              Đang tải chi tiết lớp...
            </div>
          )}
          {detail && (
            <>
              <div className="rbac-tabs" role="tablist">
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'attendance'}
                  className={`rbac-tab${activeTab === 'attendance' ? ' is-active' : ''}`}
                  onClick={() => setActiveTab('attendance')}
                >
                  {canWrite ? 'Điểm danh học viên' : 'Tình hình điểm danh'} (
                  {detail.students.length})
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'schedules'}
                  className={`rbac-tab${activeTab === 'schedules' ? ' is-active' : ''}`}
                  onClick={() => setActiveTab('schedules')}
                >
                  {canWrite ? 'Lịch học & Mở check-in' : 'Lịch học lớp'} ({detail.schedules.length})
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'grades'}
                  className={`rbac-tab${activeTab === 'grades' ? ' is-active' : ''}`}
                  onClick={() => setActiveTab('grades')}
                >
                  {canWrite ? 'Nhập điểm lớp' : 'Bảng điểm lớp'} ({detail.students.length})
                </button>
              </div>

              {activeTab === 'attendance' && (
                <div className="rbac-stack">
                  <div className="rbac-card">
                    <h2>
                      {canWrite ? 'Chấm điểm danh theo buổi học' : 'Danh sách học viên'} — Lớp{' '}
                      <code>{detail.classInfo.classCode}</code>
                    </h2>

                    <div className="rbac-selector-bar">
                      <label htmlFor="teacher-schedule-selector">Chọn buổi học điểm danh:</label>
                      <select
                        id="teacher-schedule-selector"
                        className="rbac-select-inline"
                        value={selectedScheduleId ?? ''}
                        onChange={(e) => {
                          const nextVal = e.target.value;
                          setSelectedScheduleId(nextVal ? Number(nextVal) : null);
                        }}
                      >
                        <option value="">-- Chọn buổi học cụ thể --</option>
                        {detail.schedules.map((sch) => (
                          <option key={sch.id} value={sch.id}>
                            {sch.eventDate} • {sch.timeSlot} • {sch.title} ({sch.location}) [
                            {formatSessionStatusLabel(sch.sessionStatus)}]
                          </option>
                        ))}
                      </select>
                    </div>

                    {selectedSchedule ? (
                      <p className="rbac-alert rbac-alert--info" role="status">
                        <strong>Buổi đang chọn:</strong> {selectedSchedule.eventDate} (
                        {selectedSchedule.timeSlot}) — {selectedSchedule.location} • Trạng thái:{' '}
                        <strong>{formatSessionStatusLabel(selectedSchedule.sessionStatus)}</strong>
                        {!selectedSchedule.canTeacherMarkAttendance &&
                          !isSelectedInactive &&
                          ' • Chưa tới thời gian điểm danh hoặc buổi đã khóa'}
                      </p>
                    ) : (
                      <p className="rbac-muted" style={{ marginBottom: '0.75rem' }}>
                        {detail.schedules.length === 0
                          ? 'Lớp chưa có buổi học nào.'
                          : 'Chưa có buổi học nào đang diễn ra hoặc hợp lệ để chọn tự động. Vui lòng chọn đúng buổi học trong danh sách phía trên.'}
                      </p>
                    )}

                    {requiresAdminOverride && (
                      <div className="rbac-field" style={{ marginBottom: '0.85rem' }}>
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

                    <div className="rbac-table-wrap">
                      <table className="rbac-table">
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
                                    <span
                                      className={`rbac-status rbac-status--${sessionAtt.status}`}
                                    >
                                      {sessionAtt.status}
                                    </span>
                                  ) : (
                                    <span className="rbac-muted">Chưa ghi nhận</span>
                                  )}
                                </td>
                                {canWrite && (
                                  <td>
                                    <div className="rbac-row-actions">
                                      <button
                                        type="button"
                                        className="rbac-btn rbac-btn--primary rbac-btn--sm"
                                        disabled={!canMarkSelectedSchedule}
                                        onClick={() =>
                                          void handleMarkAttendance(st.studentId, 'present')
                                        }
                                      >
                                        Có mặt
                                      </button>
                                      <button
                                        type="button"
                                        className="rbac-btn rbac-btn--outline rbac-btn--sm"
                                        disabled={!canMarkSelectedSchedule}
                                        onClick={() =>
                                          void handleMarkAttendance(st.studentId, 'late')
                                        }
                                      >
                                        Đi trễ
                                      </button>
                                      <button
                                        type="button"
                                        className="rbac-btn rbac-btn--danger rbac-btn--sm"
                                        disabled={!canMarkSelectedSchedule}
                                        onClick={() =>
                                          void handleMarkAttendance(
                                            st.studentId,
                                            'absent_unexcused',
                                          )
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

                  <div className="rbac-card">
                    <h2>Lịch sử điểm danh lớp {detail.classInfo.classCode}</h2>
                    <div className="rbac-table-wrap">
                      <table className="rbac-table">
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
                                    {att.timeSlot && (
                                      <div className="rbac-muted">{att.timeSlot}</div>
                                    )}
                                  </>
                                ) : (
                                  <span className="rbac-muted">Buổi #{att.scheduleId ?? '—'}</span>
                                )}
                              </td>
                              <td>
                                {att.studentCode} — {att.fullName}
                              </td>
                              <td>
                                <span className={`rbac-status rbac-status--${att.status}`}>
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
                </div>
              )}

              {activeTab === 'schedules' && (
                <div className={canWrite ? 'rbac-two-col' : 'rbac-stack'}>
                  {canWrite && (
                    <div className="rbac-card">
                      <h2>Thêm buổi học cho lớp {detail.classInfo.classCode}</h2>
                      <form className="rbac-form" onSubmit={(e) => void handleCreateSchedule(e)}>
                        <div className="rbac-field">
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
                        <div className="rbac-field-row">
                          <div className="rbac-field">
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
                          <div className="rbac-field">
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
                        <label className="rbac-checkbox">
                          <input
                            type="checkbox"
                            checked={newSchedule.checkinOpen}
                            onChange={(e) =>
                              setNewSchedule((prev) => ({ ...prev, checkinOpen: e.target.checked }))
                            }
                          />
                          <span>Mở ngay cổng cho học viên tự điểm danh (check-in)</span>
                        </label>
                        <button type="submit" className="rbac-btn rbac-btn--primary">
                          Thêm lịch buổi học
                        </button>
                      </form>
                    </div>
                  )}

                  <div className="rbac-card">
                    <h2>
                      {canWrite
                        ? 'Danh sách buổi học & bật/tắt check-in'
                        : `Danh sách buổi học lớp ${detail.classInfo.classCode}`}
                    </h2>
                    <div className="rbac-table-wrap">
                      <table className="rbac-table">
                        <thead>
                          <tr>
                            <th>Ngày / Giờ</th>
                            <th>Nội dung</th>
                            <th>Cổng HV check-in</th>
                          </tr>
                        </thead>
                        <tbody>
                          {detail.schedules.map((sch) => (
                            <tr key={sch.id}>
                              <td>
                                <strong>{sch.eventDate}</strong>
                                <div className="rbac-muted">{sch.timeSlot}</div>
                              </td>
                              <td>{sch.title}</td>
                              <td>
                                {canWrite ? (
                                  <button
                                    type="button"
                                    className={`rbac-btn rbac-btn--sm ${
                                      sch.checkinOpen ? 'rbac-btn--primary' : 'rbac-btn--outline'
                                    }`}
                                    disabled={!sch.checkinOpen && !sch.canTeacherOpenCheckin}
                                    onClick={() => void handleToggleCheckin(sch.id)}
                                  >
                                    {sch.checkinOpen
                                      ? sch.effectiveCheckinOpen
                                        ? 'Đang mở — Nhấn để đóng'
                                        : 'Đã quá hạn — Nhấn để đóng'
                                      : sch.canTeacherOpenCheckin
                                        ? 'Đang đóng — Mở ngay'
                                        : 'Ngoài khung giờ mở'}
                                  </button>
                                ) : (
                                  <span
                                    className={`rbac-status ${
                                      sch.effectiveCheckinOpen
                                        ? 'rbac-status--present'
                                        : 'rbac-status--pending'
                                    }`}
                                  >
                                    {sch.effectiveCheckinOpen ? 'Đang mở' : 'Đang đóng'}
                                  </span>
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === 'grades' && (
                <div className="rbac-card">
                  <h2>
                    {canWrite ? 'Nhập điểm học viên' : 'Bảng điểm học viên'} — Lớp{' '}
                    {detail.classInfo.classCode}
                  </h2>
                  <div className="rbac-table-wrap">
                    <table className="rbac-table">
                      <thead>
                        <tr>
                          <th>Học viên</th>
                          <th>Giữa kỳ (40%)</th>
                          <th>Cuối kỳ (60%)</th>
                          <th>Tổng kết</th>
                          <th>Xếp loại</th>
                          {canWrite && <th>Lưu</th>}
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
                                {canWrite ? (
                                  <input
                                    aria-label={`Điểm giữa kỳ ${st.fullName}`}
                                    type="number"
                                    step="0.1"
                                    min="0"
                                    max="10"
                                    className="rbac-input-sm"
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
                                {canWrite ? (
                                  <input
                                    aria-label={`Điểm cuối kỳ ${st.fullName}`}
                                    type="number"
                                    step="0.1"
                                    min="0"
                                    max="10"
                                    className="rbac-input-sm"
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
                                {canWrite ? (
                                  <input
                                    aria-label={`Kết quả ${st.fullName}`}
                                    className="rbac-input-sm"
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
                              {canWrite && (
                                <td>
                                  <button
                                    type="button"
                                    className="rbac-btn rbac-btn--primary rbac-btn--sm"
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
        </>
      )}
    </section>
  );
}
