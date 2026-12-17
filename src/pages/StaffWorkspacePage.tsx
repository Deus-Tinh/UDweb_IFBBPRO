import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import {
  collectTuitionPayment,
  createRefundRequest,
  createStaffClass,
  createStaffSchedule,
  createStaffStudent,
  fetchStaffOverview,
} from '@/features/auth';
import type { StaffOverviewData } from '@/features/auth';
import { HttpClientError } from '@/shared/services';

type StaffTab = 'students' | 'classes' | 'schedules' | 'tuition';

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

export function StaffWorkspacePage() {
  const [data, setData] = useState<StaffOverviewData | null>(null);
  const [activeTab, setActiveTab] = useState<StaffTab>('classes');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [studentForm, setStudentForm] = useState({ fullName: '', phone: '', email: '' });
  const [classForm, setClassForm] = useState({
    courseId: 1,
    teacherId: 1,
    classCode: '',
    room: 'P.205',
    startDate: '2026-12-20',
  });
  const [scheduleForm, setScheduleForm] = useState({
    classId: 1,
    title: '',
    eventDate: '2026-12-22',
    timeSlot: '18:30 - 20:30',
    location: 'P.204 - Cơ sở 1',
  });
  const [refundForm, setRefundForm] = useState({ invoiceId: 1, amount: 500000, reason: '' });

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const overview = await fetchStaffOverview();
      setData(overview);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu Giáo vụ.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void fetchStaffOverview()
      .then((overview) => {
        if (!cancelled) {
          setData(overview);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu Giáo vụ.',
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

  const handleCreateStudent = async (e: FormEvent) => {
    e.preventDefault();
    setNotice(null);
    setError(null);
    try {
      const msg = await createStaffStudent(studentForm);
      setNotice(msg);
      setStudentForm({ fullName: '', phone: '', email: '' });
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Tạo học viên thất bại.');
    }
  };

  const handleCreateClass = async (e: FormEvent) => {
    e.preventDefault();
    setNotice(null);
    setError(null);
    try {
      const msg = await createStaffClass(classForm);
      setNotice(msg);
      setClassForm((prev) => ({ ...prev, classCode: '' }));
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Mở lớp thất bại.');
    }
  };

  const handleCreateSchedule = async (e: FormEvent) => {
    e.preventDefault();
    setNotice(null);
    setError(null);
    try {
      const msg = await createStaffSchedule(scheduleForm);
      setNotice(msg);
      setScheduleForm((prev) => ({ ...prev, title: '' }));
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Xếp lịch thất bại.');
    }
  };

  const handleCollect = async (invoiceId: number) => {
    setNotice(null);
    setError(null);
    try {
      const msg = await collectTuitionPayment(invoiceId, 500000);
      setNotice(msg);
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Thu học phí thất bại.');
    }
  };

  const handleCreateRefund = async (e: FormEvent) => {
    e.preventDefault();
    setNotice(null);
    setError(null);
    try {
      const msg = await createRefundRequest(refundForm);
      setNotice(msg);
      setRefundForm((prev) => ({ ...prev, reason: '' }));
      await loadOverview();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Lập đề nghị hoàn tiền thất bại.');
    }
  };

  return (
    <section className="rbac-page">
      <div className="rbac-page__header">
        <div>
          <span className="rbac-tag rbac-tag--navy">CẤP 3 — GIÁO VỤ (ACADEMIC STAFF)</span>
          <h1>Vận hành hồ sơ, mở lớp, xếp lịch &amp; thu học phí</h1>
          <p className="rbac-muted">
            Phụ trách vận hành hằng ngày: tạo hồ sơ học viên, mở lớp, phân công giảng viên, xếp lịch
            học, thu học phí và lập đề nghị hoàn tiền chuyển Admin phê duyệt (không có quyền đổi
            phân quyền hệ thống hay tự duyệt hoàn tiền).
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
        <div className="rbac-card">Đang tải dữ liệu phòng Giáo vụ...</div>
      ) : (
        <>
          <div className="rbac-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'classes'}
              className={`rbac-tab${activeTab === 'classes' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('classes')}
            >
              Mở lớp &amp; Phân công GV ({data.classes.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'students'}
              className={`rbac-tab${activeTab === 'students' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('students')}
            >
              Hồ sơ học viên ({data.students.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'schedules'}
              className={`rbac-tab${activeTab === 'schedules' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('schedules')}
            >
              Xếp lịch học ({data.schedules.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'tuition'}
              className={`rbac-tab${activeTab === 'tuition' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('tuition')}
            >
              Thu học phí &amp; Đề nghị hoàn tiền ({data.invoices.length})
            </button>
          </div>

          {activeTab === 'classes' && (
            <div className="rbac-two-col">
              <div className="rbac-card">
                <h2>Mở lớp mới &amp; phân công giảng viên</h2>
                <form className="rbac-form" onSubmit={(e) => void handleCreateClass(e)}>
                  <div className="rbac-field">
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
                  <div className="rbac-field">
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
                  <div className="rbac-field">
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
                          {t.teacherCode} — {t.fullName}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="rbac-field-row">
                    <div className="rbac-field">
                      <label htmlFor="cls-room">Phòng</label>
                      <input
                        id="cls-room"
                        value={classForm.room}
                        onChange={(e) =>
                          setClassForm((prev) => ({ ...prev, room: e.target.value }))
                        }
                      />
                    </div>
                    <div className="rbac-field">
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
                  <button type="submit" className="rbac-btn rbac-btn--primary">
                    Mở lớp mới
                  </button>
                </form>
              </div>

              <div className="rbac-card">
                <h2>Danh sách lớp hiện có</h2>
                <div className="rbac-table-wrap">
                  <table className="rbac-table">
                    <thead>
                      <tr>
                        <th>Mã lớp</th>
                        <th>Khóa học</th>
                        <th>Giảng viên</th>
                        <th>Phòng</th>
                        <th>Sĩ số</th>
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
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'students' && (
            <div className="rbac-two-col">
              <div className="rbac-card">
                <h2>Tạo hồ sơ học viên</h2>
                <form className="rbac-form" onSubmit={(e) => void handleCreateStudent(e)}>
                  <div className="rbac-field">
                    <label htmlFor="st-name">Họ và tên *</label>
                    <input
                      id="st-name"
                      value={studentForm.fullName}
                      onChange={(e) =>
                        setStudentForm((prev) => ({ ...prev, fullName: e.target.value }))
                      }
                      placeholder="Phạm Minh Nhật"
                      required
                    />
                  </div>
                  <div className="rbac-field">
                    <label htmlFor="st-phone">Số điện thoại *</label>
                    <input
                      id="st-phone"
                      value={studentForm.phone}
                      onChange={(e) =>
                        setStudentForm((prev) => ({ ...prev, phone: e.target.value }))
                      }
                      placeholder="0909123456"
                      required
                    />
                  </div>
                  <div className="rbac-field">
                    <label htmlFor="st-email">Email</label>
                    <input
                      id="st-email"
                      type="email"
                      value={studentForm.email}
                      onChange={(e) =>
                        setStudentForm((prev) => ({ ...prev, email: e.target.value }))
                      }
                      placeholder="hocvien@email.com"
                    />
                  </div>
                  <button type="submit" className="rbac-btn rbac-btn--primary">
                    Lưu hồ sơ học viên
                  </button>
                </form>
              </div>

              <div className="rbac-card">
                <h2>Danh sách học viên</h2>
                <div className="rbac-table-wrap">
                  <table className="rbac-table">
                    <thead>
                      <tr>
                        <th>Mã HV</th>
                        <th>Họ tên</th>
                        <th>SĐT</th>
                        <th>Trạng thái</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.students.map((st) => (
                        <tr key={st.id}>
                          <td>
                            <code>{st.studentCode}</code>
                          </td>
                          <td>{st.fullName}</td>
                          <td>{st.phone}</td>
                          <td>{st.status}</td>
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
                <h2>Xếp lịch buổi học mới</h2>
                <form className="rbac-form" onSubmit={(e) => void handleCreateSchedule(e)}>
                  <div className="rbac-field">
                    <label htmlFor="sch-class">Lớp học</label>
                    <select
                      id="sch-class"
                      value={scheduleForm.classId}
                      onChange={(e) =>
                        setScheduleForm((prev) => ({ ...prev, classId: Number(e.target.value) }))
                      }
                    >
                      {data.classes.map((cls) => (
                        <option key={cls.id} value={cls.id}>
                          {cls.classCode} — {cls.courseTitle}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="rbac-field">
                    <label htmlFor="sch-title">Nội dung buổi học</label>
                    <input
                      id="sch-title"
                      value={scheduleForm.title}
                      onChange={(e) =>
                        setScheduleForm((prev) => ({ ...prev, title: e.target.value }))
                      }
                      placeholder="Buổi 07: Reading Academic"
                      required
                    />
                  </div>
                  <div className="rbac-field-row">
                    <div className="rbac-field">
                      <label htmlFor="sch-date">Ngày học</label>
                      <input
                        id="sch-date"
                        type="date"
                        value={scheduleForm.eventDate}
                        onChange={(e) =>
                          setScheduleForm((prev) => ({ ...prev, eventDate: e.target.value }))
                        }
                      />
                    </div>
                    <div className="rbac-field">
                      <label htmlFor="sch-slot">Ca học</label>
                      <input
                        id="sch-slot"
                        value={scheduleForm.timeSlot}
                        onChange={(e) =>
                          setScheduleForm((prev) => ({ ...prev, timeSlot: e.target.value }))
                        }
                      />
                    </div>
                  </div>
                  <button type="submit" className="rbac-btn rbac-btn--primary">
                    Xếp lịch học
                  </button>
                </form>
              </div>

              <div className="rbac-card">
                <h2>Lịch học đã xếp</h2>
                <div className="rbac-table-wrap">
                  <table className="rbac-table">
                    <thead>
                      <tr>
                        <th>Lớp</th>
                        <th>Nội dung</th>
                        <th>Ngày</th>
                        <th>Ca học</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.schedules.map((sch) => (
                        <tr key={sch.id}>
                          <td>
                            <code>{sch.classCode}</code>
                          </td>
                          <td>{sch.title}</td>
                          <td>{sch.eventDate}</td>
                          <td>{sch.timeSlot}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'tuition' && (
            <div className="rbac-stack">
              <div className="rbac-card">
                <h2>Phiếu thu học phí (Giáo vụ ghi nhận thu)</h2>
                <div className="rbac-table-wrap">
                  <table className="rbac-table">
                    <thead>
                      <tr>
                        <th>Mã phiếu</th>
                        <th>Học viên / Lớp</th>
                        <th>Phải thu</th>
                        <th>Đã thu</th>
                        <th>Trạng thái</th>
                        <th>Thao tác</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.invoices.map((inv) => (
                        <tr key={inv.id}>
                          <td>
                            <code>{inv.invoiceCode}</code>
                          </td>
                          <td>
                            {inv.studentName} ({inv.classCode})
                          </td>
                          <td>{formatMoney(Number(inv.amountDue))}</td>
                          <td>{formatMoney(Number(inv.amountPaid))}</td>
                          <td>{inv.paymentStatus}</td>
                          <td>
                            {inv.paymentStatus !== 'paid' && inv.paymentStatus !== 'refunded' ? (
                              <button
                                type="button"
                                className="rbac-btn rbac-btn--primary rbac-btn--sm"
                                onClick={() => void handleCollect(inv.id)}
                              >
                                Thu +500.000đ
                              </button>
                            ) : (
                              <span className="rbac-muted">Hoàn tất</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="rbac-two-col">
                <div className="rbac-card">
                  <h2>Lập đề nghị hoàn tiền (chuyển Admin duyệt)</h2>
                  <p className="rbac-muted">
                    Tách biệt người lập phiếu và người duyệt tiền: Giáo vụ chỉ tạo đề nghị ở trạng
                    thái <code>pending</code>, chỉ Admin mới có quyền phê duyệt.
                  </p>
                  <form className="rbac-form" onSubmit={(e) => void handleCreateRefund(e)}>
                    <div className="rbac-field">
                      <label htmlFor="rf-inv">Phiếu thu</label>
                      <select
                        id="rf-inv"
                        value={refundForm.invoiceId}
                        onChange={(e) =>
                          setRefundForm((prev) => ({ ...prev, invoiceId: Number(e.target.value) }))
                        }
                      >
                        {data.invoices.map((inv) => (
                          <option key={inv.id} value={inv.id}>
                            {inv.invoiceCode} — {inv.studentName}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="rbac-field">
                      <label htmlFor="rf-amount">Số tiền đề nghị hoàn (VNĐ)</label>
                      <input
                        id="rf-amount"
                        type="number"
                        min={10000}
                        step={50000}
                        value={refundForm.amount}
                        onChange={(e) =>
                          setRefundForm((prev) => ({ ...prev, amount: Number(e.target.value) }))
                        }
                      />
                    </div>
                    <div className="rbac-field">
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
                    <button type="submit" className="rbac-btn rbac-btn--primary">
                      Gửi Admin phê duyệt
                    </button>
                  </form>
                </div>

                <div className="rbac-card">
                  <h2>Đề nghị hoàn tiền đã gửi</h2>
                  <div className="rbac-table-wrap">
                    <table className="rbac-table">
                      <thead>
                        <tr>
                          <th>Phiếu</th>
                          <th>Số tiền</th>
                          <th>Trạng thái</th>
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
                              <span className={`rbac-status rbac-status--${rf.status}`}>
                                {rf.status}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
