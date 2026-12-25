import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  createTeacherRecord,
  fetchTeachersDirectory,
  updateTeacherRecord,
} from '../services/teacherDirectoryApi';
import type { TeacherDirectoryRow } from '../types/teacherDirectory.types';

const DAY_LABELS: Record<number, string> = {
  1: 'T2',
  2: 'T3',
  3: 'T4',
  4: 'T5',
  5: 'T6',
  6: 'T7',
  7: 'CN',
};

export interface TeacherCatalogPanelProps {
  onDataChanged?: () => void;
}

export function TeacherCatalogPanel({ onDataChanged }: TeacherCatalogPanelProps) {
  const [teachers, setTeachers] = useState<TeacherDirectoryRow[]>([]);
  const [q, setQ] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const [form, setForm] = useState({
    fullName: '',
    phone: '',
    email: '',
    specialization: '',
    qualification: '',
    maxDailyMinutes: '240',
    maxWeeklyMinutes: '1200',
  });

  useEffect(() => {
    let cancelled = false;
    fetchTeachersDirectory(q)
      .then((rows) => {
        if (cancelled) return;
        setTeachers(rows);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError ? err.message : 'Không tải được danh sách giảng viên.',
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [q, reloadTick]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const created = await createTeacherRecord({
        fullName: form.fullName,
        phone: form.phone,
        email: form.email,
        specialization: form.specialization,
        qualification: form.qualification || undefined,
        maxDailyMinutes: form.maxDailyMinutes ? Number(form.maxDailyMinutes) : undefined,
        maxWeeklyMinutes: form.maxWeeklyMinutes ? Number(form.maxWeeklyMinutes) : undefined,
      });
      setNotice(`Đã thêm giảng viên ${created.teacherCode} — ${created.fullName}.`);
      setForm({
        fullName: '',
        phone: '',
        email: '',
        specialization: '',
        qualification: '',
        maxDailyMinutes: '240',
        maxWeeklyMinutes: '1200',
      });
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể thêm giảng viên.');
    }
  };

  const handleToggleActive = async (teacher: TeacherDirectoryRow) => {
    setError(null);
    setNotice(null);
    try {
      await updateTeacherRecord(teacher.id, { isActive: !teacher.isActive });
      setNotice(
        `Đã chuyển giảng viên ${teacher.teacherCode} sang ${!teacher.isActive ? 'đang hoạt động' : 'tạm ngưng'}.`,
      );
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể cập nhật trạng thái.');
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
          <h2>Thêm giảng viên mới (GV01)</h2>
          <form className="rp-form" onSubmit={(e) => void handleCreate(e)}>
            <div className="rp-field">
              <label htmlFor="gv-name">Họ và tên *</label>
              <input
                id="gv-name"
                value={form.fullName}
                onChange={(e) => setForm((p) => ({ ...p, fullName: e.target.value }))}
                placeholder="ThS. Lê Hoàng Nam"
                required
              />
            </div>
            <div className="rp-form-grid">
              <div className="rp-field">
                <label htmlFor="gv-phone">Số điện thoại *</label>
                <input
                  id="gv-phone"
                  value={form.phone}
                  onChange={(e) => setForm((p) => ({ ...p, phone: e.target.value }))}
                  placeholder="0908111222"
                  required
                />
              </div>
              <div className="rp-field">
                <label htmlFor="gv-email">Email *</label>
                <input
                  id="gv-email"
                  type="email"
                  value={form.email}
                  onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))}
                  placeholder="gv.nam@ifbbpro.edu.vn"
                  required
                />
              </div>
            </div>
            <div className="rp-field">
              <label htmlFor="gv-spec">Chuyên môn *</label>
              <input
                id="gv-spec"
                value={form.specialization}
                onChange={(e) => setForm((p) => ({ ...p, specialization: e.target.value }))}
                placeholder="IELTS 8.0 / Giao tiếp doanh nghiệp"
                required
              />
            </div>
            <div className="rp-field">
              <label htmlFor="gv-qual">Bằng cấp / Chứng chỉ</label>
              <input
                id="gv-qual"
                value={form.qualification}
                onChange={(e) => setForm((p) => ({ ...p, qualification: e.target.value }))}
                placeholder="TESOL, Thạc sĩ Ngôn ngữ Anh"
              />
            </div>
            <div className="rp-form-grid">
              <div className="rp-field">
                <label htmlFor="gv-max-day">Giới hạn phút/ngày</label>
                <input
                  id="gv-max-day"
                  type="number"
                  min={30}
                  max={1440}
                  value={form.maxDailyMinutes}
                  onChange={(e) => setForm((p) => ({ ...p, maxDailyMinutes: e.target.value }))}
                />
              </div>
              <div className="rp-field">
                <label htmlFor="gv-max-week">Giới hạn phút/tuần</label>
                <input
                  id="gv-max-week"
                  type="number"
                  min={60}
                  max={10080}
                  value={form.maxWeeklyMinutes}
                  onChange={(e) => setForm((p) => ({ ...p, maxWeeklyMinutes: e.target.value }))}
                />
              </div>
            </div>
            <button type="submit" className="rp-btn rp-btn--primary">
              Lưu hồ sơ giảng viên
            </button>
          </form>
        </div>

        <div className="rp-card rp-stack">
          <h2>Danh sách giảng viên &amp; Lịch rảnh ({teachers.length})</h2>
          <div className="rp-field">
            <label htmlFor="gv-search">Tìm theo mã, họ tên, chuyên môn, email</label>
            <input
              id="gv-search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="VD: IELTS, GV-001..."
            />
          </div>
          {loading ? (
            <p>Đang tải danh sách giảng viên...</p>
          ) : (
            <div className="rp-table-wrap">
              <table className="rp-table">
                <thead>
                  <tr>
                    <th>Mã GV</th>
                    <th>Giảng viên</th>
                    <th>Chuyên môn &amp; Định mức</th>
                    <th>Lịch rảnh / Bận (LH04)</th>
                    <th>Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {teachers.map((t) => (
                    <tr key={t.id}>
                      <td>
                        <code>{t.teacherCode}</code>
                        <div>{t.activeClassCount} lớp</div>
                      </td>
                      <td>
                        <strong>{t.fullName}</strong>
                        <div>{t.email}</div>
                        <div>{t.phone}</div>
                      </td>
                      <td>
                        <div>{t.specialization}</div>
                        {t.qualification && <div>{t.qualification}</div>}
                        <div>
                          Giới hạn: {t.maxDailyMinutes ?? '—'}p/ngày · {t.maxWeeklyMinutes ?? '—'}
                          p/tuần
                        </div>
                        {t.qualifications.length > 0 && (
                          <div>
                            Khóa được dạy: {t.qualifications.map((qf) => qf.courseCode).join(', ')}
                          </div>
                        )}
                      </td>
                      <td>
                        {t.availability.length === 0
                          ? 'Chưa khai báo (dùng mục Điều kiện xếp lịch)'
                          : t.availability
                              .slice(0, 4)
                              .map(
                                (a) =>
                                  `${DAY_LABELS[a.dayOfWeek] ?? a.dayOfWeek} ${a.startTime}-${a.endTime} (${a.availabilityType === 'available' ? 'Rảnh' : 'Bận'})`,
                              )
                              .join('; ')}
                      </td>
                      <td>
                        <button
                          type="button"
                          className={`rp-btn rp-btn--sm ${t.isActive ? 'rp-btn--outline' : 'rp-btn--primary'}`}
                          onClick={() => void handleToggleActive(t)}
                        >
                          {t.isActive ? 'Đang dạy (Tạm ngưng)' : 'Tạm ngưng (Mở lại)'}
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
