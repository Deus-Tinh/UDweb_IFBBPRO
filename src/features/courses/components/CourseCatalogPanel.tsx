import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import { createCourseRecord, fetchCoursesCatalog, updateCourseRecord } from '../services/courseApi';
import type { CourseCatalogRow, CourseEnrollmentStatus } from '../types/course.types';

function formatVnd(amount: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(amount)} đ`;
}

export interface CourseCatalogPanelProps {
  onDataChanged?: () => void;
}

export function CourseCatalogPanel({ onDataChanged }: CourseCatalogPanelProps) {
  const [courses, setCourses] = useState<CourseCatalogRow[]>([]);
  const [q, setQ] = useState('');
  const [statusFilter, setStatusFilter] = useState<CourseEnrollmentStatus | ''>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const [form, setForm] = useState({
    courseCode: '',
    languageGroup: 'IELTS',
    title: '',
    levelLabel: 'Trung cấp',
    durationWeeks: '10',
    sessionsCount: '30',
    originalFee: '5000000',
    promoFee: '4200000',
    requiredEquipment: '',
    minAttendancePercent: '80',
    passingScore: '5.5',
    midtermWeight: '40',
    finalWeight: '60',
  });

  useEffect(() => {
    let cancelled = false;
    fetchCoursesCatalog({ q, status: statusFilter })
      .then((rows) => {
        if (cancelled) return;
        setCourses(rows);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError ? err.message : 'Không tải được danh mục khóa học.',
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [q, statusFilter, reloadTick]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    const mw = Number(form.midtermWeight);
    const fw = Number(form.finalWeight);
    if (mw + fw !== 100) {
      setError('Tổng trọng số điểm giữa kỳ và cuối kỳ phải bằng 100%.');
      return;
    }
    try {
      const created = await createCourseRecord({
        courseCode: form.courseCode,
        languageGroup: form.languageGroup,
        title: form.title,
        levelLabel: form.levelLabel,
        durationWeeks: Number(form.durationWeeks),
        sessionsCount: Number(form.sessionsCount),
        originalFee: Number(form.originalFee),
        promoFee: Number(form.promoFee),
        requiredEquipment: form.requiredEquipment || undefined,
        minAttendancePercent: Number(form.minAttendancePercent),
        passingScore: Number(form.passingScore),
        midtermWeight: mw,
        finalWeight: fw,
      });
      setNotice(`Đã tạo khóa học ${created.courseCode} — ${created.title}.`);
      setForm((p) => ({ ...p, courseCode: '', title: '' }));
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể tạo khóa học.');
    }
  };

  const handleCycleStatus = async (course: CourseCatalogRow) => {
    const next: CourseEnrollmentStatus =
      course.enrollmentStatus === 'open'
        ? 'closed'
        : course.enrollmentStatus === 'closed'
          ? 'upcoming'
          : 'open';
    setError(null);
    setNotice(null);
    try {
      await updateCourseRecord(course.id, { enrollmentStatus: next });
      setNotice(`Đã chuyển khóa ${course.courseCode} sang trạng thái '${next}'.`);
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể cập nhật khóa học.');
    }
  };

  return (
    <div className="rp-stack">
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
        <div className="rp-card rp-stack">
          <h2>Thiết lập khóa học &amp; Cấu hình đánh giá (DT01–DT03)</h2>
          <form className="rp-form" onSubmit={(e) => void handleCreate(e)}>
            <div className="rp-form-grid">
              <div className="rp-field">
                <label htmlFor="co-code">Mã khóa *</label>
                <input
                  id="co-code"
                  value={form.courseCode}
                  onChange={(e) => setForm((p) => ({ ...p, courseCode: e.target.value }))}
                  placeholder="IFB-IEL-75"
                  required
                />
              </div>
              <div className="rp-field">
                <label htmlFor="co-lang">Ngoại ngữ *</label>
                <input
                  id="co-lang"
                  value={form.languageGroup}
                  onChange={(e) => setForm((p) => ({ ...p, languageGroup: e.target.value }))}
                  required
                />
              </div>
            </div>
            <div className="rp-field">
              <label htmlFor="co-title">Tên khóa học *</label>
              <input
                id="co-title"
                value={form.title}
                onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))}
                placeholder="IELTS Intensive 6.5 -> 7.5+"
                required
              />
            </div>
            <div className="rp-form-grid">
              <div className="rp-field">
                <label htmlFor="co-level">Trình độ *</label>
                <input
                  id="co-level"
                  value={form.levelLabel}
                  onChange={(e) => setForm((p) => ({ ...p, levelLabel: e.target.value }))}
                  required
                />
              </div>
              <div className="rp-field">
                <label htmlFor="co-sessions">Số buổi *</label>
                <input
                  id="co-sessions"
                  type="number"
                  min={1}
                  value={form.sessionsCount}
                  onChange={(e) => setForm((p) => ({ ...p, sessionsCount: e.target.value }))}
                  required
                />
              </div>
            </div>
            <div className="rp-form-grid">
              <div className="rp-field">
                <label htmlFor="co-orig">Học phí gốc (VNĐ) *</label>
                <input
                  id="co-orig"
                  type="number"
                  min={100000}
                  value={form.originalFee}
                  onChange={(e) => setForm((p) => ({ ...p, originalFee: e.target.value }))}
                  required
                />
              </div>
              <div className="rp-field">
                <label htmlFor="co-promo">Học phí ưu đãi (VNĐ) *</label>
                <input
                  id="co-promo"
                  type="number"
                  min={100000}
                  value={form.promoFee}
                  onChange={(e) => setForm((p) => ({ ...p, promoFee: e.target.value }))}
                  required
                />
              </div>
            </div>
            <div className="rp-form-grid">
              <div className="rp-field">
                <label htmlFor="co-att">Chuyên cần tối thiểu (%)</label>
                <input
                  id="co-att"
                  type="number"
                  min={0}
                  max={100}
                  value={form.minAttendancePercent}
                  onChange={(e) => setForm((p) => ({ ...p, minAttendancePercent: e.target.value }))}
                />
              </div>
              <div className="rp-field">
                <label htmlFor="co-pass">Điểm đạt (0–10)</label>
                <input
                  id="co-pass"
                  type="number"
                  step="0.5"
                  min={0}
                  max={10}
                  value={form.passingScore}
                  onChange={(e) => setForm((p) => ({ ...p, passingScore: e.target.value }))}
                />
              </div>
            </div>
            <div className="rp-form-grid">
              <div className="rp-field">
                <label htmlFor="co-mid">Trọng số Giữa kỳ (%)</label>
                <input
                  id="co-mid"
                  type="number"
                  min={0}
                  max={100}
                  value={form.midtermWeight}
                  onChange={(e) => setForm((p) => ({ ...p, midtermWeight: e.target.value }))}
                />
              </div>
              <div className="rp-field">
                <label htmlFor="co-fin">Trọng số Cuối kỳ (%)</label>
                <input
                  id="co-fin"
                  type="number"
                  min={0}
                  max={100}
                  value={form.finalWeight}
                  onChange={(e) => setForm((p) => ({ ...p, finalWeight: e.target.value }))}
                />
              </div>
            </div>
            <button type="submit" className="rp-btn rp-btn--primary">
              Lưu khóa học mới
            </button>
          </form>
        </div>

        <div className="rp-card rp-stack">
          <h2>Danh mục khóa học ({courses.length})</h2>
          <div className="rp-form-grid">
            <div className="rp-field">
              <label htmlFor="co-search">Tìm kiếm</label>
              <input
                id="co-search"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Mã khóa, tên, ngoại ngữ..."
              />
            </div>
            <div className="rp-field">
              <label htmlFor="co-status">Trạng thái tuyển sinh</label>
              <select
                id="co-status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as CourseEnrollmentStatus | '')}
              >
                <option value="">Tất cả</option>
                <option value="open">Đang mở (open)</option>
                <option value="upcoming">Sắp mở (upcoming)</option>
                <option value="closed">Đã đóng (closed)</option>
              </select>
            </div>
          </div>

          {loading ? (
            <p>Đang tải danh mục khóa học...</p>
          ) : (
            <div className="rp-table-wrap">
              <table className="rp-table">
                <thead>
                  <tr>
                    <th>Mã khóa</th>
                    <th>Khóa học &amp; Trình độ</th>
                    <th>Học phí</th>
                    <th>Đánh giá (DT03)</th>
                    <th>Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {courses.map((co) => (
                    <tr key={co.id}>
                      <td>
                        <code>{co.courseCode}</code>
                        <div>{co.languageGroup}</div>
                      </td>
                      <td>
                        <strong>{co.title}</strong>
                        <div>
                          {co.levelLabel} · {co.sessionsCount} buổi · {co.classCount} lớp
                        </div>
                      </td>
                      <td>
                        <strong>{formatVnd(co.promoFee)}</strong>
                        {co.discountPercent > 0 && (
                          <div>
                            Gốc: {formatVnd(co.originalFee)} (-{co.discountPercent}%)
                          </div>
                        )}
                      </td>
                      <td>
                        <div>
                          GK {co.midtermWeight}% / CK {co.finalWeight}%
                        </div>
                        <div>
                          Đạt ≥ {co.passingScore} · CC ≥ {co.minAttendancePercent}%
                        </div>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="rp-btn rp-btn--outline rp-btn--sm"
                          onClick={() => void handleCycleStatus(co)}
                        >
                          {co.enrollmentStatus}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
