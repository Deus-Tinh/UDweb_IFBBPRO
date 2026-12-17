import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import {
  createTeacherSchedule,
  fetchTeacherClassDetail,
  fetchTeacherClasses,
  markStudentAttendance,
  saveStudentGrade,
  toggleScheduleCheckin,
  useAuth,
} from '@/features/auth';
import type {
  AttendanceRecordRow,
  ClassOverviewRow,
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

function buildGradeDrafts(
  classDetail: TeacherClassDetailData,
): Record<number, { midterm: string; final: string; label: string }> {
  const nextDrafts: Record<number, { midterm: string; final: string; label: string }> = {};
  classDetail.students.forEach((st) => {
    nextDrafts[st.enrollmentId] = {
      midterm: st.midtermScore !== null ? String(st.midtermScore) : '',
      final: st.finalScore !== null ? String(st.finalScore) : '',
      label: st.resultLabel ?? 'Đang học',
    };
  });
  return nextDrafts;
}

export function TeacherWorkspacePage() {
  const { user } = useAuth();
  const [classes, setClasses] = useState<ClassOverviewRow[]>([]);
  const [canWriteList, setCanWriteList] = useState(false);
  const [selectedClassId, setSelectedClassId] = useState<number | null>(null);
  const [detail, setDetail] = useState<TeacherClassDetailData | null>(null);
  const [activeTab, setActiveTab] = useState<TeacherTab>('attendance');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [newSchedule, setNewSchedule] = useState({
    title: '',
    eventDate: '2026-12-21',
    timeSlot: '18:30 - 20:30',
    location: 'P.204 - Cơ sở 1',
    checkinOpen: true,
  });

  const [gradeDrafts, setGradeDrafts] = useState<
    Record<number, { midterm: string; final: string; label: string }>
  >({});

  const canWrite = detail ? detail.canWrite : canWriteList;
  const isAdmin = user?.role === 'admin';
  const isStaff = user?.role === 'staff';

  const loadClassDetail = useCallback(async (classId: number) => {
    setError(null);
    try {
      const classDetail = await fetchTeacherClassDetail(classId);
      setDetail(classDetail);
      setGradeDrafts(buildGradeDrafts(classDetail));
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Không tải được chi tiết lớp.');
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void fetchTeacherClasses()
      .then(async (res) => {
        if (cancelled) return;
        setClasses(res.classes);
        setCanWriteList(res.canWrite);
        if (res.classes.length > 0) {
          const firstId = res.classes[0].id;
          setSelectedClassId(firstId);
          const classDetail = await fetchTeacherClassDetail(firstId);
          if (!cancelled) {
            setDetail(classDetail);
            setGradeDrafts(buildGradeDrafts(classDetail));
          }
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
    };
  }, []);

  const handleSelectClass = async (classId: number) => {
    setSelectedClassId(classId);
    setNotice(null);
    await loadClassDetail(classId);
  };

  const handleCreateSchedule = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedClassId || !canWrite) return;
    setNotice(null);
    setError(null);
    try {
      const msg = await createTeacherSchedule(selectedClassId, newSchedule);
      setNotice(msg);
      setNewSchedule((prev) => ({ ...prev, title: '' }));
      await loadClassDetail(selectedClassId);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Thêm lịch học thất bại.');
    }
  };

  const handleToggleCheckin = async (scheduleId: number) => {
    if (!selectedClassId || !canWrite) return;
    setNotice(null);
    setError(null);
    try {
      const msg = await toggleScheduleCheckin(scheduleId);
      setNotice(msg);
      await loadClassDetail(selectedClassId);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Cập nhật cổng điểm danh thất bại.');
    }
  };

  const handleMarkAttendance = async (studentId: number, status: AttendanceRecordRow['status']) => {
    if (!selectedClassId || !canWrite) return;
    const latestSchedule = detail?.schedules[detail.schedules.length - 1];
    if (!latestSchedule) {
      setError('Lớp chưa có buổi học nào để chấm điểm danh. Vui lòng thêm lịch buổi học trước.');
      return;
    }
    setNotice(null);
    setError(null);
    try {
      const msg = await markStudentAttendance(selectedClassId, {
        studentId,
        scheduleId: latestSchedule.id,
        sessionDate: latestSchedule.eventDate,
        status,
      });
      setNotice(msg);
      await loadClassDetail(selectedClassId);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Chấm điểm danh thất bại.');
    }
  };

  const handleSaveGrade = async (enrollmentId: number) => {
    if (!selectedClassId || !canWrite) return;
    const draft = gradeDrafts[enrollmentId];
    if (!draft) return;
    setNotice(null);
    setError(null);
    try {
      const msg = await saveStudentGrade(selectedClassId, {
        enrollmentId,
        midtermScore: draft.midterm,
        finalScore: draft.final,
        resultLabel: draft.label,
      });
      setNotice(msg);
      await loadClassDetail(selectedClassId);
    } catch (err) {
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
                      {canWrite ? 'Chấm điểm danh nhanh' : 'Danh sách học viên'} — Lớp{' '}
                      <code>{detail.classInfo.classCode}</code>
                    </h2>
                    <div className="rbac-table-wrap">
                      <table className="rbac-table">
                        <thead>
                          <tr>
                            <th>Mã HV</th>
                            <th>Họ tên</th>
                            <th>Liên hệ</th>
                            {canWrite && <th>Cập nhật trạng thái buổi mới nhất</th>}
                          </tr>
                        </thead>
                        <tbody>
                          {detail.students.map((st) => (
                            <tr key={st.studentId}>
                              <td>
                                <code>{st.studentCode}</code>
                              </td>
                              <td>{st.fullName}</td>
                              <td>{st.phone}</td>
                              {canWrite && (
                                <td>
                                  <div className="rbac-row-actions">
                                    <button
                                      type="button"
                                      className="rbac-btn rbac-btn--primary rbac-btn--sm"
                                      onClick={() =>
                                        void handleMarkAttendance(st.studentId, 'present')
                                      }
                                    >
                                      Có mặt
                                    </button>
                                    <button
                                      type="button"
                                      className="rbac-btn rbac-btn--outline rbac-btn--sm"
                                      onClick={() =>
                                        void handleMarkAttendance(st.studentId, 'late')
                                      }
                                    >
                                      Đi trễ
                                    </button>
                                    <button
                                      type="button"
                                      className="rbac-btn rbac-btn--danger rbac-btn--sm"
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
                          ))}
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
                                    onClick={() => void handleToggleCheckin(sch.id)}
                                  >
                                    {sch.checkinOpen
                                      ? 'Đang mở — Nhấn để đóng'
                                      : 'Đang đóng — Mở ngay'}
                                  </button>
                                ) : (
                                  <span
                                    className={`rbac-status ${
                                      sch.checkinOpen
                                        ? 'rbac-status--present'
                                        : 'rbac-status--pending'
                                    }`}
                                  >
                                    {sch.checkinOpen ? 'Đang mở' : 'Đang đóng'}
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
                          const draft = gradeDrafts[st.enrollmentId] ?? {
                            midterm: '',
                            final: '',
                            label: 'Đang học',
                          };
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
                                    onClick={() => void handleSaveGrade(st.enrollmentId)}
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
