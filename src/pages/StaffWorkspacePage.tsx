import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Link } from 'react-router-dom';
import {
  collectTuitionPayment,
  createRefundRequest,
  createStaffClass,
  createStaffSchedule,
  createStaffStudent,
  fetchStaffOverview,
  usePermission,
} from '@/features/auth';
import type { RefundCategory, StaffOverviewData, TuitionInvoiceRow } from '@/features/auth';
import { ROUTES } from '@/shared/constants';
import { HttpClientError } from '@/shared/services';

type StaffTab = 'students' | 'classes' | 'schedules' | 'tuition';

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

function getRemainingBalance(inv: TuitionInvoiceRow): number {
  if (
    inv.paymentStatus === 'paid' ||
    inv.paymentStatus === 'partially_refunded' ||
    inv.paymentStatus === 'refunded'
  ) {
    return 0;
  }
  return inv.remainingBalance ?? Math.max(0, Number(inv.amountDue) - Number(inv.amountPaid));
}

function getRefundableBalance(inv: TuitionInvoiceRow): number {
  if (inv.paymentStatus === 'refunded') {
    return 0;
  }
  if (inv.refundableBalance !== undefined) {
    return Math.max(0, Number(inv.refundableBalance));
  }
  return Math.max(0, Number(inv.amountPaid) - Number(inv.amountRefunded ?? 0));
}

function formatPaymentStatusLabel(status: TuitionInvoiceRow['paymentStatus']): string {
  switch (status) {
    case 'unpaid':
      return 'Chưa đóng';
    case 'partial':
      return 'Đóng một phần';
    case 'paid':
      return 'Đã thu đủ';
    case 'partially_refunded':
      return 'Hoàn một phần';
    case 'refunded':
      return 'Đã hoàn đủ';
  }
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
  const { role, can } = usePermission();
  const canRequestRefund = can('refunds:request');
  const isAdmin = role === 'admin';

  const [data, setData] = useState<StaffOverviewData | null>(null);
  const [activeTab, setActiveTab] = useState<StaffTab>('classes');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [collectDrafts, setCollectDrafts] = useState<Record<number, string>>({});
  const [collectingInvoiceId, setCollectingInvoiceId] = useState<number | null>(null);
  const [submittingRefund, setSubmittingRefund] = useState(false);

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
  const [refundForm, setRefundForm] = useState<{
    invoiceId: number;
    amount: number;
    reason: string;
    refundCategory: RefundCategory;
  }>({ invoiceId: 1, amount: 200000, reason: '', refundCategory: 'reserve' });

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
    void fetchStaffOverview()
      .then((overview) => {
        if (!cancelled) {
          applyOverview(overview);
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
  }, [applyOverview]);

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

  return (
    <section className="rbac-page">
      <div className="rbac-page__header">
        <div>
          <span className={isAdmin ? 'rbac-tag' : 'rbac-tag rbac-tag--navy'}>
            {isAdmin
              ? 'CẤP 4 — ADMIN (VẬN HÀNH HỌC VỤ, TRỪ LẬP HOÀN TIỀN)'
              : 'CẤP 3 — GIÁO VỤ (ACADEMIC STAFF)'}
          </span>
          <h1>Vận hành hồ sơ, mở lớp, xếp lịch &amp; thu học phí</h1>
          <p className="rbac-muted">
            {isAdmin
              ? 'Admin hỗ trợ vận hành hồ sơ, mở lớp, xếp lịch và thu học phí theo công nợ thực tế. Riêng chức năng lập yêu cầu hoàn tiền chỉ dành cho Giáo vụ nhằm đảm bảo nguyên tắc người lập không tự phê duyệt.'
              : 'Phụ trách vận hành hằng ngày: tạo hồ sơ học viên, mở lớp, phân công giảng viên, xếp lịch học, thu học phí theo công nợ thực tế và lập đề nghị hoàn tiền chuyển Admin phê duyệt.'}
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
                <h2>Phiếu thu học phí (thu theo công nợ thực tế)</h2>
                <div className="rbac-table-wrap">
                  <table className="rbac-table">
                    <thead>
                      <tr>
                        <th>Mã phiếu</th>
                        <th>Học viên / Lớp</th>
                        <th>Phải thu</th>
                        <th>Đã thu</th>
                        <th>Đã hoàn</th>
                        <th>Thực thu</th>
                        <th>Còn nợ</th>
                        <th>Trạng thái</th>
                        <th>Thu học phí</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.invoices.map((inv) => {
                        const remaining = getRemainingBalance(inv);
                        const refundedAmount = Number(inv.amountRefunded ?? 0);
                        const netPaidAmount =
                          inv.netPaid ?? Math.max(0, Number(inv.amountPaid) - refundedAmount);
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
                            <td>{formatMoney(refundedAmount)}</td>
                            <td>
                              <strong>{formatMoney(netPaidAmount)}</strong>
                            </td>
                            <td>
                              <strong className={remaining > 0 ? 'rbac-balance-due' : ''}>
                                {formatMoney(remaining)}
                              </strong>
                            </td>
                            <td>{formatPaymentStatusLabel(inv.paymentStatus)}</td>
                            <td>
                              {isOpen ? (
                                <div className="rbac-collect-group">
                                  <input
                                    type="number"
                                    min={1}
                                    max={remaining}
                                    step={1}
                                    aria-label={`Số tiền thu cho phiếu ${inv.invoiceCode}`}
                                    className="rbac-input-sm rbac-collect-input"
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
                                    className="rbac-btn rbac-btn--primary rbac-btn--sm"
                                    disabled={collectingInvoiceId !== null}
                                    onClick={() => void handleCollect(inv.id, remaining)}
                                  >
                                    {isProcessingThis ? 'Đang xử lý...' : 'Thu học phí'}
                                  </button>
                                </div>
                              ) : (
                                <span className="rbac-muted">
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

              <div className="rbac-two-col">
                {canRequestRefund ? (
                  <div className="rbac-card">
                    <h2>Lập đề nghị hoàn tiền (chuyển Admin duyệt)</h2>
                    <p className="rbac-muted">
                      Tách biệt người lập phiếu và người duyệt tiền: Giáo vụ tạo đề nghị ở trạng
                      thái <code>pending</code>, chỉ Admin mới có quyền phê duyệt.
                    </p>
                    <form className="rbac-form" onSubmit={(e) => void handleCreateRefund(e)}>
                      <div className="rbac-field">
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
                      <div className="rbac-field">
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
                      <div className="rbac-field">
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
                      <button
                        type="submit"
                        className="rbac-btn rbac-btn--primary"
                        disabled={submittingRefund || maxRefundableAmount <= 0}
                      >
                        {submittingRefund ? 'Đang gửi yêu cầu...' : 'Gửi Admin phê duyệt'}
                      </button>
                    </form>
                  </div>
                ) : (
                  <div className="rbac-card rbac-card--tint">
                    <h2>Phân tách quyền hoàn tiền (Maker-Checker)</h2>
                    <p className="rbac-muted" style={{ marginBottom: '0.9rem' }}>
                      Theo quy tắc kiểm soát nội bộ, chỉ <strong>Giáo vụ</strong> mới được lập đề
                      nghị hoàn tiền. Tài khoản <strong>Admin</strong> chỉ thực hiện phê duyệt hoặc
                      từ chối yêu cầu do Giáo vụ gửi lên và không được tự lập để tự duyệt.
                    </p>
                    <Link to={ROUTES.ADMIN} className="rbac-btn rbac-btn--outline">
                      Sang trang Admin để duyệt hoàn tiền
                    </Link>
                  </div>
                )}

                <div className="rbac-card">
                  <h2>Đề nghị hoàn tiền đã gửi</h2>
                  <div className="rbac-table-wrap">
                    <table className="rbac-table">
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
                              <span className={`rbac-status rbac-status--${rf.status}`}>
                                {rf.status}
                              </span>
                            </td>
                            <td>
                              {rf.disbursedAt
                                ? 'Đã chi'
                                : rf.status === 'approved'
                                  ? 'Chờ chi'
                                  : '—'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>

              {data.tuitionPayments && data.tuitionPayments.length > 0 && (
                <div className="rbac-card">
                  <h2>Lịch sử giao dịch thu &amp; hoàn học phí</h2>
                  <div className="rbac-table-wrap">
                    <table className="rbac-table">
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
    </section>
  );
}
