import { useEffect, useState } from 'react';
import { HttpClientError } from '@/shared/services';
import { fetchClassesCatalog, updateClassLifecycleStatus } from '../services/classApi';
import type { ClassCatalogRow, ClassLifecycleStatus } from '../types/class.types';

const STATUS_LABELS: Record<ClassLifecycleStatus, string> = {
  open: 'Đang tuyển sinh',
  ongoing: 'Đang học',
  completed: 'Đã kết thúc',
  cancelled: 'Đã hủy',
};

const STATUS_BADGE_CLASSES: Record<ClassLifecycleStatus, string> = {
  open: 'rp-status--info',
  ongoing: 'rp-status--ok',
  completed: 'rp-status--warn',
  cancelled: 'rp-status--danger',
};

const NEXT_TRANSITIONS: Record<ClassLifecycleStatus, ClassLifecycleStatus[]> = {
  open: ['ongoing', 'cancelled'],
  ongoing: ['completed', 'cancelled'],
  completed: [],
  cancelled: [],
};

function formatVnd(amount: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(amount)} đ`;
}

export interface ClassLifecyclePanelProps {
  refreshSignal?: number;
  onDataChanged?: () => void;
}

export function ClassLifecyclePanel({
  refreshSignal = 0,
  onDataChanged,
}: ClassLifecyclePanelProps) {
  const [classes, setClasses] = useState<ClassCatalogRow[]>([]);
  const [statusFilter, setStatusFilter] = useState<ClassLifecycleStatus | ''>('');
  const [q, setQ] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [localTick, setLocalTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    fetchClassesCatalog({ status: statusFilter, q })
      .then((rows) => {
        if (cancelled) return;
        setClasses(rows);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError ? err.message : 'Không tải được danh sách lớp học.',
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [statusFilter, q, refreshSignal, localTick]);

  const handleTransition = async (cls: ClassCatalogRow, next: ClassLifecycleStatus) => {
    setError(null);
    setNotice(null);
    try {
      await updateClassLifecycleStatus(cls.id, next);
      setNotice(`Đã chuyển lớp ${cls.classCode} sang trạng thái "${STATUS_LABELS[next]}".`);
      setLocalTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể chuyển trạng thái lớp.');
    }
  };

  return (
    <div className="rp-card rp-stack">
      <h2>Quản lý vòng đời lớp học (DT04 · DT05)</h2>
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
      <div className="rp-form-grid">
        <div className="rp-field">
          <label htmlFor="cl-search">Tìm lớp</label>
          <input
            id="cl-search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Mã lớp, khóa học, giảng viên..."
          />
        </div>
        <div className="rp-field">
          <label htmlFor="cl-status-filter">Trạng thái lớp</label>
          <select
            id="cl-status-filter"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as ClassLifecycleStatus | '')}
          >
            <option value="">Tất cả trạng thái</option>
            <option value="open">Đang tuyển sinh</option>
            <option value="ongoing">Đang học</option>
            <option value="completed">Đã kết thúc</option>
            <option value="cancelled">Đã hủy</option>
          </select>
        </div>
      </div>

      {loading ? (
        <p>Đang tải danh sách lớp học...</p>
      ) : (
        <div className="rp-table-wrap">
          <table className="rp-table">
            <thead>
              <tr>
                <th>Mã lớp</th>
                <th>Khóa học &amp; Học phí</th>
                <th>Giảng viên &amp; Phòng</th>
                <th>Sĩ số</th>
                <th>Vòng đời (DT05)</th>
              </tr>
            </thead>
            <tbody>
              {classes.map((cls) => (
                <tr key={cls.id}>
                  <td style={{ whiteSpace: 'nowrap' }}>
                    <code>{cls.classCode}</code>
                    <div className="rp-muted">{cls.startDate}</div>
                  </td>
                  <td>
                    <strong>{cls.courseTitle}</strong>
                    <div>{formatVnd(cls.tuitionFee)}</div>
                  </td>
                  <td>
                    <div>{cls.teacherName ?? 'Chưa phân công'}</div>
                    <div>
                      {cls.room} · {cls.campus}
                    </div>
                  </td>
                  <td style={{ whiteSpace: 'nowrap' }}>
                    <strong>
                      {cls.enrolledCount} / {cls.maxStudents}
                    </strong>
                    {cls.roomCapacity ? (
                      <div className="rp-muted">Phòng {cls.roomCapacity} chỗ</div>
                    ) : null}
                  </td>
                  <td>
                    <div className="rp-stack" style={{ gap: '0.45rem', alignItems: 'flex-start' }}>
                      <span className={`rp-status ${STATUS_BADGE_CLASSES[cls.status]}`}>
                        {STATUS_LABELS[cls.status]}
                      </span>
                      <div className="rp-row-actions">
                        {NEXT_TRANSITIONS[cls.status].map((next) => (
                          <button
                            key={next}
                            type="button"
                            className={`rp-btn rp-btn--sm ${next === 'cancelled' ? 'rp-btn--danger' : 'rp-btn--outline'}`}
                            onClick={() => void handleTransition(cls, next)}
                          >
                            {STATUS_LABELS[next]}
                          </button>
                        ))}
                      </div>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
