import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  createWaitlistEntry,
  fetchWaitlistEntries,
  fetchWaitlistMatchingClasses,
  promoteWaitlistEntry,
  updateWaitlistEntry,
} from '../services/waitlistApi';
import type {
  WaitlistEntryRow,
  WaitlistMatchingClass,
  WaitlistShift,
  WaitlistStatus,
  WaitlistSummary,
} from '../types/waitlist.types';

const SHIFT_OPTIONS: Array<{ value: WaitlistShift; label: string }> = [
  { value: 'morning', label: 'Ca sáng' },
  { value: 'afternoon', label: 'Ca chiều' },
  { value: 'evening', label: 'Ca tối' },
  { value: 'weekend', label: 'Cuối tuần' },
  { value: 'flexible', label: 'Linh hoạt' },
];

const SHIFT_LABELS: Record<WaitlistShift, string> = {
  morning: 'Ca sáng',
  afternoon: 'Ca chiều',
  evening: 'Ca tối',
  weekend: 'Cuối tuần',
  flexible: 'Linh hoạt',
};

const STATUS_LABELS: Record<WaitlistStatus, string> = {
  waiting: 'Đang chờ',
  notified: 'Đã báo có chỗ',
  enrolled: 'Đã xếp lớp',
  cancelled: 'Đã hủy',
};

function statusBadgeClass(status: WaitlistStatus): string {
  switch (status) {
    case 'waiting':
      return 'rp-badge rp-badge--warn';
    case 'notified':
      return 'rp-badge rp-badge--info';
    case 'enrolled':
      return 'rp-badge rp-badge--ok';
    case 'cancelled':
      return 'rp-badge rp-badge--muted';
  }
}

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

export interface WaitlistStudentOption {
  id: number;
  studentCode: string;
  fullName: string;
  phone: string;
}

export interface WaitlistCourseOption {
  id: number;
  courseCode: string;
  title: string;
}

export interface WaitlistPanelProps {
  mode: 'staff' | 'student';
  courses: WaitlistCourseOption[];
  students?: WaitlistStudentOption[];
  activeStudentId?: number | null;
  onDataChanged?: () => void;
}

export function WaitlistPanel({
  mode,
  courses,
  students = [],
  activeStudentId = null,
  onDataChanged,
}: WaitlistPanelProps) {
  const isStaff = mode === 'staff';
  const [items, setItems] = useState<WaitlistEntryRow[]>([]);
  const [summary, setSummary] = useState<WaitlistSummary>({
    total: 0,
    waiting: 0,
    notified: 0,
    enrolled: 0,
    cancelled: 0,
  });
  const [filterCourseId, setFilterCourseId] = useState('');
  const [filterShift, setFilterShift] = useState<WaitlistShift | ''>('');
  const [filterStatus, setFilterStatus] = useState<string>(isStaff ? 'active' : '');
  const [reloadTick, setReloadTick] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [form, setForm] = useState({
    studentId: '',
    courseId: '',
    preferredShift: 'evening' as WaitlistShift,
    preferredDays: '',
    notes: '',
  });

  const [promoteEntry, setPromoteEntry] = useState<WaitlistEntryRow | null>(null);
  const [matchingClasses, setMatchingClasses] = useState<WaitlistMatchingClass[]>([]);
  const [loadingMatches, setLoadingMatches] = useState(false);
  const [selectedClassId, setSelectedClassId] = useState('');
  const [confirmImmediately, setConfirmImmediately] = useState(true);

  useEffect(() => {
    let cancelled = false;
    fetchWaitlistEntries({
      courseId: filterCourseId ? Number(filterCourseId) : undefined,
      preferredShift: filterShift || undefined,
      status: filterStatus || undefined,
      studentId: !isStaff && activeStudentId ? activeStudentId : undefined,
    })
      .then((res) => {
        if (cancelled) return;
        setItems(res.items);
        setSummary(res.summary);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError ? err.message : 'Không tải được danh sách chờ lớp.',
        );
      });
    return () => {
      cancelled = true;
    };
  }, [filterCourseId, filterShift, filterStatus, isStaff, activeStudentId, reloadTick]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    const courseId = Number(form.courseId || courses[0]?.id || 0);
    if (!courseId) {
      setError('Vui lòng chọn khóa học mong muốn.');
      return;
    }
    const studentId = isStaff ? Number(form.studentId) : (activeStudentId ?? undefined);
    if (isStaff && !studentId) {
      setError('Vui lòng chọn học viên đăng ký danh sách chờ.');
      return;
    }
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await createWaitlistEntry({
        studentId,
        courseId,
        preferredShift: form.preferredShift,
        preferredDays: form.preferredDays.trim() || undefined,
        notes: form.notes.trim() || undefined,
      });
      setNotice(
        `${res.message} Thứ tự ưu tiên FIFO hiện tại: #${res.data.queuePosition ?? 1} (${SHIFT_LABELS[res.data.preferredShift]}).`,
      );
      setForm((prev) => ({
        ...prev,
        preferredDays: '',
        notes: '',
      }));
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể thêm vào danh sách chờ.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleStatusChange = async (entryId: number, nextStatus: 'notified' | 'cancelled') => {
    setBusyId(entryId);
    setError(null);
    setNotice(null);
    try {
      const res = await updateWaitlistEntry(entryId, { status: nextStatus });
      setNotice(res.message ?? 'Đã cập nhật trạng thái danh sách chờ.');
      if (promoteEntry?.id === entryId && nextStatus === 'cancelled') {
        setPromoteEntry(null);
        setMatchingClasses([]);
      }
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể cập nhật trạng thái chờ.');
    } finally {
      setBusyId(null);
    }
  };

  const handleOpenPromote = async (entry: WaitlistEntryRow) => {
    setPromoteEntry(entry);
    setMatchingClasses([]);
    setSelectedClassId('');
    setConfirmImmediately(true);
    setLoadingMatches(true);
    setError(null);
    try {
      const res = await fetchWaitlistMatchingClasses(entry.id);
      setMatchingClasses(res.classes);
      const firstOpen = res.classes.find((c) => !c.isFull);
      setSelectedClassId(firstOpen ? String(firstOpen.classId) : '');
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError ? err.message : 'Không tải được danh sách lớp phù hợp.',
      );
    } finally {
      setLoadingMatches(false);
    }
  };

  const handleConfirmPromote = async (e: FormEvent) => {
    e.preventDefault();
    if (!promoteEntry || !selectedClassId) {
      setError('Vui lòng chọn lớp đích còn chỗ để xếp học viên.');
      return;
    }
    setBusyId(promoteEntry.id);
    setError(null);
    setNotice(null);
    try {
      const res = await promoteWaitlistEntry(promoteEntry.id, {
        classId: Number(selectedClassId),
        confirmImmediately,
      });
      setNotice(res.message ?? 'Đã xếp học viên vào lớp thành công.');
      setPromoteEntry(null);
      setMatchingClasses([]);
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError ? err.message : 'Không thể xếp học viên vào lớp đã chọn.',
      );
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="rp-card rp-stack">
      <div className="rp-card__head" style={{ marginBottom: 0 }}>
        <div>
          <h2>
            {isStaff
              ? 'Danh sách chờ theo khóa và ca (TS03)'
              : 'Đăng ký danh sách chờ theo khóa và ca (TS03)'}
          </h2>
          <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
            Ghi nhận khóa học và ca mong muốn theo thứ tự FIFO. Khi chưa xếp lớp chính thức, hệ
            thống <strong>không giữ chỗ</strong> và <strong>không phát sinh công nợ học phí</strong>
            .
          </p>
        </div>
        <div className="rp-actions">
          <span className="rp-badge rp-badge--warn">Đang chờ: {summary.waiting}</span>
          <span className="rp-badge rp-badge--info">Đã báo chỗ: {summary.notified}</span>
          <span className="rp-badge rp-badge--ok">Đã xếp lớp: {summary.enrolled}</span>
        </div>
      </div>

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

      <div className="rp-two-col rp-two-col--weighted">
        <form className="rp-form" onSubmit={(e) => void handleCreate(e)}>
          <div className="rp-form-grid">
            {isStaff && (
              <div className="rp-field">
                <label htmlFor="ts03-student">Học viên *</label>
                <select
                  id="ts03-student"
                  value={form.studentId}
                  onChange={(e) => setForm((p) => ({ ...p, studentId: e.target.value }))}
                  required
                >
                  <option value="">-- Chọn học viên --</option>
                  {students.map((st) => (
                    <option key={st.id} value={st.id}>
                      {st.studentCode} — {st.fullName} ({st.phone})
                    </option>
                  ))}
                </select>
              </div>
            )}
            <div className="rp-field">
              <label htmlFor="ts03-course">Khóa học mong muốn *</label>
              <select
                id="ts03-course"
                value={form.courseId || String(courses[0]?.id ?? '')}
                onChange={(e) => setForm((p) => ({ ...p, courseId: e.target.value }))}
                required
              >
                {courses.length === 0 && <option value="">Chưa có khóa học mở</option>}
                {courses.map((co) => (
                  <option key={co.id} value={co.id}>
                    {co.courseCode} — {co.title}
                  </option>
                ))}
              </select>
            </div>
            <div className="rp-field">
              <label htmlFor="ts03-shift">Ca học mong muốn *</label>
              <select
                id="ts03-shift"
                value={form.preferredShift}
                onChange={(e) =>
                  setForm((p) => ({ ...p, preferredShift: e.target.value as WaitlistShift }))
                }
              >
                {SHIFT_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="rp-field">
              <label htmlFor="ts03-days">Ngày học ưu tiên</label>
              <input
                id="ts03-days"
                value={form.preferredDays}
                onChange={(e) => setForm((p) => ({ ...p, preferredDays: e.target.value }))}
                placeholder="VD: T2-T4-T6 hoặc T7-CN"
                maxLength={64}
              />
            </div>
          </div>
          <div className="rp-field">
            <label htmlFor="ts03-notes">Ghi chú nhu cầu</label>
            <input
              id="ts03-notes"
              value={form.notes}
              onChange={(e) => setForm((p) => ({ ...p, notes: e.target.value }))}
              placeholder="VD: Ưu tiên khai giảng sau ngày 15, muốn học cơ sở 1..."
              maxLength={500}
            />
          </div>
          <button
            type="submit"
            className="rp-btn rp-btn--primary"
            disabled={submitting || courses.length === 0}
          >
            {submitting ? 'Đang ghi nhận...' : 'Thêm vào danh sách chờ'}
          </button>
        </form>

        <div className="rp-stack">
          {isStaff && promoteEntry ? (
            <form
              className="rp-card rp-stack"
              style={{ borderColor: 'var(--rp-accent, #2563eb)' }}
              onSubmit={(e) => void handleConfirmPromote(e)}
            >
              <div className="rp-card__head" style={{ marginBottom: 0 }}>
                <div>
                  <h3>
                    Xếp lớp cho {promoteEntry.studentCode} — {promoteEntry.studentName}
                  </h3>
                  <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                    Khóa: <strong>{promoteEntry.courseTitle}</strong> • Ca mong muốn:{' '}
                    <strong>{SHIFT_LABELS[promoteEntry.preferredShift]}</strong>
                  </p>
                </div>
                <button
                  type="button"
                  className="rp-btn"
                  onClick={() => {
                    setPromoteEntry(null);
                    setMatchingClasses([]);
                  }}
                >
                  Đóng
                </button>
              </div>

              {loadingMatches ? (
                <p className="rp-muted">Đang tải danh sách lớp mở cùng khóa...</p>
              ) : matchingClasses.length === 0 ? (
                <p className="rp-alert rp-alert--warn">
                  Chưa có lớp nào đang mở cho khóa {promoteEntry.courseCode}. Học viên vẫn tiếp tục
                  ở danh sách chờ (không phát sinh công nợ).
                </p>
              ) : (
                <>
                  <div className="rp-field">
                    <label htmlFor="ts03-promote-class">Chọn lớp đích *</label>
                    <select
                      id="ts03-promote-class"
                      value={selectedClassId}
                      onChange={(e) => setSelectedClassId(e.target.value)}
                      required
                    >
                      <option value="">-- Chọn lớp còn chỗ --</option>
                      {matchingClasses.map((cl) => (
                        <option key={cl.classId} value={cl.classId} disabled={cl.isFull}>
                          {cl.classCode} ({cl.occupiedSeats}/{cl.maxStudents} chỗ, còn{' '}
                          {cl.seatsRemaining} chỗ • {formatMoney(cl.tuitionFee)} • KG:{' '}
                          {cl.startDate}) {cl.isFull ? '[ĐẦY]' : ''}
                        </option>
                      ))}
                    </select>
                  </div>
                  <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                    <input
                      type="checkbox"
                      checked={confirmImmediately}
                      onChange={(e) => setConfirmImmediately(e.target.checked)}
                    />
                    <span>
                      Xác nhận xếp lớp ngay (giữ chỗ &amp; tạo phiếu thu học phí trong cùng giao
                      dịch)
                    </span>
                  </label>
                  <div className="rp-actions">
                    <button
                      type="submit"
                      className="rp-btn rp-btn--primary"
                      disabled={busyId === promoteEntry.id || !selectedClassId}
                    >
                      {busyId === promoteEntry.id ? 'Đang xếp lớp...' : 'Xác nhận xếp lớp'}
                    </button>
                  </div>
                </>
              )}
            </form>
          ) : (
            <div className="rp-empty-box">
              <strong>Nguyên tắc danh sách chờ (Quy tắc 03):</strong>
              <ul style={{ margin: '0.45rem 0 0 1.15rem', lineHeight: 1.55 }}>
                <li>Học viên trong hàng chờ được xếp thứ tự FIFO theo từng khóa học và ca học.</li>
                <li>
                  Trạng thái <strong>Đang chờ</strong> và <strong>Đã báo có chỗ</strong> chưa giữ
                  ghế lớp và chưa phát sinh khoản phải thu.
                </li>
                <li>
                  Khi Giáo vụ bấm <strong>Xếp lớp</strong>, hệ thống kiểm tra đồng thời sĩ số lớp,
                  trùng khóa và trùng lịch học (LH04) rồi mới giữ chỗ &amp; sinh phiếu thu.
                </li>
              </ul>
            </div>
          )}
        </div>
      </div>

      <div className="rp-form-grid">
        <div className="rp-field">
          <label htmlFor="ts03-filter-course">Lọc theo khóa học</label>
          <select
            id="ts03-filter-course"
            value={filterCourseId}
            onChange={(e) => setFilterCourseId(e.target.value)}
          >
            <option value="">Tất cả khóa học</option>
            {courses.map((co) => (
              <option key={co.id} value={co.id}>
                {co.courseCode} — {co.title}
              </option>
            ))}
          </select>
        </div>
        <div className="rp-field">
          <label htmlFor="ts03-filter-shift">Lọc theo ca học</label>
          <select
            id="ts03-filter-shift"
            value={filterShift}
            onChange={(e) => setFilterShift(e.target.value as WaitlistShift | '')}
          >
            <option value="">Tất cả ca</option>
            {SHIFT_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
        <div className="rp-field">
          <label htmlFor="ts03-filter-status">Lọc trạng thái</label>
          <select
            id="ts03-filter-status"
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
          >
            <option value="">Tất cả</option>
            <option value="active">Đang hoạt động (Chờ + Đã báo)</option>
            <option value="waiting">Đang chờ</option>
            <option value="notified">Đã báo có chỗ</option>
            <option value="enrolled">Đã xếp lớp</option>
            <option value="cancelled">Đã hủy</option>
          </select>
        </div>
      </div>

      {items.length === 0 ? (
        <div className="rp-empty-box">Chưa có mục danh sách chờ nào khớp bộ lọc.</div>
      ) : (
        <div className="rp-table-wrap">
          <table className="rp-table">
            <thead>
              <tr>
                <th>FIFO</th>
                {isStaff && <th>Học viên</th>}
                <th>Khóa học</th>
                <th>Ca &amp; Ngày mong muốn</th>
                <th>Trạng thái</th>
                <th>Giữ chỗ / Học phí</th>
                <th>Ghi chú</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {items.map((row) => {
                const isActive = row.status === 'waiting' || row.status === 'notified';
                return (
                  <tr key={row.id}>
                    <td>
                      {row.queuePosition !== null ? (
                        <strong>#{row.queuePosition}</strong>
                      ) : (
                        <span className="rp-muted">—</span>
                      )}
                    </td>
                    {isStaff && (
                      <td>
                        <code>{row.studentCode}</code>
                        <div>
                          <strong>{row.studentName}</strong>
                        </div>
                        <span className="rp-muted">{row.studentPhone}</span>
                      </td>
                    )}
                    <td>
                      <code>{row.courseCode}</code>
                      <div>{row.courseTitle}</div>
                    </td>
                    <td>
                      <strong>{SHIFT_LABELS[row.preferredShift]}</strong>
                      {row.preferredSlotLabel && (
                        <div className="rp-muted">{row.preferredSlotLabel}</div>
                      )}
                      {row.preferredDays && <div className="rp-muted">{row.preferredDays}</div>}
                    </td>
                    <td>
                      <span className={statusBadgeClass(row.status)}>
                        {STATUS_LABELS[row.status]}
                      </span>
                      {row.enrolledClassCode && (
                        <div className="rp-muted">Lớp: {row.enrolledClassCode}</div>
                      )}
                    </td>
                    <td>
                      {row.seatHeld ? (
                        <div>
                          <span className="rp-badge rp-badge--ok">Đã giữ chỗ</span>
                          {row.invoiceCode && (
                            <div className="rp-muted">Phiếu: {row.invoiceCode}</div>
                          )}
                        </div>
                      ) : (
                        <span className="rp-muted">Chưa giữ chỗ • 0 đ công nợ</span>
                      )}
                    </td>
                    <td>{row.notes || <span className="rp-muted">—</span>}</td>
                    <td>
                      {isActive ? (
                        <div className="rp-actions">
                          {isStaff && row.status === 'waiting' && (
                            <button
                              type="button"
                              className="rp-btn"
                              disabled={busyId === row.id}
                              onClick={() => void handleStatusChange(row.id, 'notified')}
                            >
                              Báo có chỗ
                            </button>
                          )}
                          {isStaff && (
                            <button
                              type="button"
                              className="rp-btn rp-btn--primary"
                              disabled={busyId === row.id}
                              onClick={() => void handleOpenPromote(row)}
                            >
                              Xếp lớp
                            </button>
                          )}
                          <button
                            type="button"
                            className="rp-btn rp-btn--danger"
                            disabled={busyId === row.id}
                            onClick={() => void handleStatusChange(row.id, 'cancelled')}
                          >
                            Hủy chờ
                          </button>
                        </div>
                      ) : (
                        <span className="rp-muted">—</span>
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
  );
}
