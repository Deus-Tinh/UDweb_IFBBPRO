import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { ShieldWarning } from '@phosphor-icons/react';
import {
  createTeacherSchedule,
  fetchTeacherClassDetail,
  fetchTeacherClasses,
  markStudentAttendance,
  saveStudentGrade,
  toggleScheduleCheckin,
} from '@/features/auth';
import type {
  AttendanceRecordRow,
  ClassOverviewRow,
  TeacherClassDetailData,
} from '@/features/auth';
import { HttpClientError } from '@/shared/services';

type TeacherTab = 'schedules' | 'attendance' | 'grades';

export function TeacherWorkspacePage() {
  const [classes, setClasses] = useState<ClassOverviewRow[]>([]);
  const [selectedClassId, setSelectedClassId] = useState<number | null>(null);
  const [detail, setDetail] = useState<TeacherClassDetailData | null>(null);
  const [activeTab, setActiveTab] = useState<TeacherTab>('attendance');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [crossClassResult, setCrossClassResult] = useState<string | null>(null);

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

  const loadClassDetail = useCallback(async (classId: number) => {
    setError(null);
    try {
      const classDetail = await fetchTeacherClassDetail(classId);
      setDetail(classDetail);
      const nextDrafts: Record<number, { midterm: string; final: string; label: string }> = {};
      classDetail.students.forEach((st) => {
        nextDrafts[st.enrollmentId] = {
          midterm: st.midtermScore !== null ? String(st.midtermScore) : '',
          final: st.finalScore !== null ? String(st.finalScore) : '',
          label: st.resultLabel ?? 'Đang học',
        };
      });
      setGradeDrafts(nextDrafts);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Không tải được chi tiết lớp.');
    }
  }, []);

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const list = await fetchTeacherClasses();
        setClasses(list);
        if (list.length > 0) {
          setSelectedClassId(list[0].id);
          await loadClassDetail(list[0].id);
        }
      } catch (err) {
        setError(
          err instanceof HttpClientError ? err.message : 'Không tải được danh sách lớp phụ trách.',
        );
      } finally {
        setLoading(false);
      }
    };
    void init();
  }, [loadClassDetail]);

  const handleSelectClass = async (classId: number) => {
    setSelectedClassId(classId);
    setNotice(null);
    setCrossClassResult(null);
    await loadClassDetail(classId);
  };

  const handleCreateSchedule = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedClassId) return;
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
    if (!selectedClassId) return;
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
    if (!selectedClassId) return;
    setNotice(null);
    setError(null);
    const activeSessionDate = detail?.schedules[0]?.eventDate ?? '2026-12-17';
    const activeScheduleId = detail?.schedules[0]?.id;
    try {
      const msg = await markStudentAttendance(selectedClassId, {
        studentId,
        scheduleId: activeScheduleId,
        sessionDate: activeSessionDate,
        status,
      });
      setNotice(msg);
      await loadClassDetail(selectedClassId);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Chấm điểm danh thất bại.');
    }
  };

  const handleSaveGrade = async (enrollmentId: number) => {
    if (!selectedClassId) return;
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

  const handleTestCrossClassAccess = async () => {
    const otherClassId = selectedClassId === 1 ? 2 : 1;
    setCrossClassResult(null);
    try {
      await fetchTeacherClassDetail(otherClassId);
      setCrossClassResult(`CẢNH BÁO: Truy cập được lớp #${otherClassId}`);
    } catch (err) {
      if (err instanceof HttpClientError) {
        setCrossClassResult(
          `ĐÃ CHẶN THÀNH CÔNG — HTTP ${err.status} (${err.payload?.code ?? 'FORBIDDEN'}): ${err.message}`,
        );
      } else {
        setCrossClassResult('Đã chặn truy cập lớp không thuộc quyền.');
      }
    }
  };

  return (
    <section className="rbac-page">
      <div className="rbac-page__header">
        <div>
          <span className="rbac-tag">CẤP 2 — GIÁO VIÊN (CHỈ LỚP PHỤ TRÁCH)</span>
          <h1>Quản lý lịch dạy, điểm danh &amp; nhập điểm lớp của tôi</h1>
          <p className="rbac-muted">
            Giáo viên chỉ nhìn thấy và thao tác trên đúng lớp được phân công. Mọi yêu cầu trỏ sang
            lớp giáo viên khác hoặc vùng Admin / Giáo vụ đều bị chặn <code>HTTP 403</code> tại PHP
            API.
          </p>
        </div>

        <button
          type="button"
          className="rbac-btn rbac-btn--outline"
          onClick={() => void handleTestCrossClassAccess()}
        >
          <ShieldWarning size={16} weight="bold" aria-hidden="true" />
          <span>Thử gọi API lớp của GV khác (Test 403)</span>
        </button>
      </div>

      {crossClassResult && (
        <p className="rbac-alert rbac-alert--info" role="status">
          {crossClassResult}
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
        <div className="rbac-card">Đang tải danh sách lớp bạn phụ trách...</div>
      ) : classes.length === 0 ? (
        <div className="rbac-card">Hiện bạn chưa được phân công lớp học nào.</div>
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
                  Điểm danh học viên ({detail.students.length})
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'schedules'}
                  className={`rbac-tab${activeTab === 'schedules' ? ' is-active' : ''}`}
                  onClick={() => setActiveTab('schedules')}
                >
                  Lịch học &amp; Mở check-in ({detail.schedules.length})
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'grades'}
                  className={`rbac-tab${activeTab === 'grades' ? ' is-active' : ''}`}
                  onClick={() => setActiveTab('grades')}
                >
                  Nhập điểm lớp ({detail.students.length})
                </button>
              </div>

              {activeTab === 'attendance' && (
                <div className="rbac-stack">
                  <div className="rbac-card">
                    <h2>
                      Chấm điểm danh nhanh — Lớp <code>{detail.classInfo.classCode}</code>
                    </h2>
                    <div className="rbac-table-wrap">
                      <table className="rbac-table">
                        <thead>
                          <tr>
                            <th>Mã HV</th>
                            <th>Họ tên</th>
                            <th>Liên hệ</th>
                            <th>Cập nhật trạng thái buổi mới nhất</th>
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
                                    onClick={() => void handleMarkAttendance(st.studentId, 'late')}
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
                              <td>
                                {att.markedByRole === 'student' ? 'HV tự check-in' : 'Giáo viên'}
                              </td>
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
                <div className="rbac-two-col">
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

                  <div className="rbac-card">
                    <h2>Danh sách buổi học &amp; bật/tắt check-in</h2>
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
                  <h2>Nhập điểm học viên — Lớp {detail.classInfo.classCode}</h2>
                  <div className="rbac-table-wrap">
                    <table className="rbac-table">
                      <thead>
                        <tr>
                          <th>Học viên</th>
                          <th>Giữa kỳ (40%)</th>
                          <th>Cuối kỳ (60%)</th>
                          <th>Tổng kết</th>
                          <th>Xếp loại</th>
                          <th>Lưu</th>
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
                              </td>
                              <td>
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
                              </td>
                              <td>
                                <strong>{st.overallScore ?? '—'}</strong>
                              </td>
                              <td>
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
                              </td>
                              <td>
                                <button
                                  type="button"
                                  className="rbac-btn rbac-btn--primary rbac-btn--sm"
                                  onClick={() => void handleSaveGrade(st.enrollmentId)}
                                >
                                  Lưu điểm
                                </button>
                              </td>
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
