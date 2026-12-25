import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  createPlacementTest,
  fetchPlacementRecommendations,
  fetchPlacementTests,
} from '../services/placementTestsApi';
import type {
  PlacementRecommendationResult,
  PlacementTestRow,
} from '../types/placementTests.types';

const LANGUAGE_GROUPS = ['IELTS', 'TOEIC', 'Giao tiếp', 'Tiếng Nhật', 'Tiếng Hàn', 'Tiếng Trung'];

function parseOptionalNum(raw: string): number | undefined {
  const t = raw.trim();
  if (!t) return undefined;
  const n = Number(t);
  return Number.isFinite(n) ? n : undefined;
}

export interface PlacementStudentOption {
  id: number;
  studentCode: string;
  fullName: string;
  phone: string;
}

export interface PlacementTestsPanelProps {
  students: PlacementStudentOption[];
  onDataChanged?: () => void;
}

export function PlacementTestsPanel({ students, onDataChanged }: PlacementTestsPanelProps) {
  const [tests, setTests] = useState<PlacementTestRow[]>([]);
  const [activeRec, setActiveRec] = useState<PlacementRecommendationResult | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const [form, setForm] = useState({
    studentId: '',
    languageGroup: 'IELTS',
    listeningScore: '',
    readingScore: '',
    writingScore: '',
    speakingScore: '',
    notes: '',
  });

  useEffect(() => {
    let cancelled = false;
    fetchPlacementTests()
      .then((rows) => {
        if (cancelled) return;
        setTests(rows);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError
            ? err.message
            : 'Không tải được danh sách kiểm tra đầu vào.',
        );
      });
    return () => {
      cancelled = true;
    };
  }, [reloadTick]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const sid = Number(form.studentId);
    if (!sid) {
      setError('Vui lòng chọn học viên kiểm tra đầu vào.');
      return;
    }
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await createPlacementTest({
        studentId: sid,
        languageGroup: form.languageGroup,
        listeningScore: parseOptionalNum(form.listeningScore),
        readingScore: parseOptionalNum(form.readingScore),
        writingScore: parseOptionalNum(form.writingScore),
        speakingScore: parseOptionalNum(form.speakingScore),
        notes: form.notes || undefined,
      });
      setActiveRec(res.data);
      setNotice(
        `${res.message} Trình độ đề xuất: ${res.data.recommendedLevel} (${res.data.recommendedClasses.length} lớp đang còn chỗ).`,
      );
      setForm((prev) => ({
        ...prev,
        listeningScore: '',
        readingScore: '',
        writingScore: '',
        speakingScore: '',
        notes: '',
      }));
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError ? err.message : 'Không thể lưu kết quả kiểm tra đầu vào.',
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleInspectRec = async (testId: number) => {
    setError(null);
    try {
      const rec = await fetchPlacementRecommendations(testId);
      setActiveRec(rec);
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError ? err.message : 'Không tải được gợi ý lớp cho bài test.',
      );
    }
  };

  return (
    <div className="rp-card rp-stack">
      <h2>Kiểm tra đầu vào &amp; Gợi ý trình độ / lớp học (TS01)</h2>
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
        <form className="rp-form" onSubmit={(e) => void handleSubmit(e)}>
          <div className="rp-form-grid">
            <div className="rp-field">
              <label htmlFor="ts01-student">Học viên *</label>
              <select
                id="ts01-student"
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
            <div className="rp-field">
              <label htmlFor="ts01-lang">Nhóm ngoại ngữ *</label>
              <select
                id="ts01-lang"
                value={form.languageGroup}
                onChange={(e) => setForm((p) => ({ ...p, languageGroup: e.target.value }))}
              >
                {LANGUAGE_GROUPS.map((lg) => (
                  <option key={lg} value={lg}>
                    {lg}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="rp-form-grid">
            <div className="rp-field">
              <label htmlFor="ts01-l">Nghe (0–10)</label>
              <input
                id="ts01-l"
                type="number"
                step="0.1"
                min={0}
                max={10}
                value={form.listeningScore}
                onChange={(e) => setForm((p) => ({ ...p, listeningScore: e.target.value }))}
                placeholder="VD: 6.5"
              />
            </div>
            <div className="rp-field">
              <label htmlFor="ts01-r">Đọc (0–10)</label>
              <input
                id="ts01-r"
                type="number"
                step="0.1"
                min={0}
                max={10}
                value={form.readingScore}
                onChange={(e) => setForm((p) => ({ ...p, readingScore: e.target.value }))}
                placeholder="VD: 7.0"
              />
            </div>
            <div className="rp-field">
              <label htmlFor="ts01-w">Viết (0–10)</label>
              <input
                id="ts01-w"
                type="number"
                step="0.1"
                min={0}
                max={10}
                value={form.writingScore}
                onChange={(e) => setForm((p) => ({ ...p, writingScore: e.target.value }))}
                placeholder="VD: 5.5"
              />
            </div>
            <div className="rp-field">
              <label htmlFor="ts01-s">Nói (0–10)</label>
              <input
                id="ts01-s"
                type="number"
                step="0.1"
                min={0}
                max={10}
                value={form.speakingScore}
                onChange={(e) => setForm((p) => ({ ...p, speakingScore: e.target.value }))}
                placeholder="VD: 6.0"
              />
            </div>
          </div>

          <div className="rp-field">
            <label htmlFor="ts01-notes">Nhận xét tư vấn</label>
            <input
              id="ts01-notes"
              value={form.notes}
              onChange={(e) => setForm((p) => ({ ...p, notes: e.target.value }))}
              placeholder="Điểm mạnh, kỹ năng cần củng cố..."
            />
          </div>

          <button type="submit" className="rp-btn rp-btn--primary" disabled={submitting}>
            {submitting ? 'Đang lưu & phân tích...' : 'Lưu điểm đầu vào & Gợi ý lớp'}
          </button>
        </form>

        <div className="rp-stack">
          <h3>Lịch sử kiểm tra đầu vào ({tests.length})</h3>
          {tests.length === 0 ? (
            <p className="rp-muted">Chưa có bài kiểm tra đầu vào nào được ghi nhận.</p>
          ) : (
            <div className="rp-table-wrap">
              <table className="rp-table">
                <thead>
                  <tr>
                    <th>Học viên</th>
                    <th>Ngôn ngữ / TB</th>
                    <th>Trình độ gợi ý</th>
                    <th>Gợi ý lớp</th>
                  </tr>
                </thead>
                <tbody>
                  {tests.map((row) => (
                    <tr key={row.id}>
                      <td>
                        <code>{row.studentCode}</code> — <strong>{row.studentName}</strong>
                        <div className="rp-muted">{row.testDate}</div>
                      </td>
                      <td>
                        {row.languageGroup} · <strong>{row.overallScore.toFixed(2)}/10</strong>
                      </td>
                      <td>
                        <span className="rp-status rp-status--ok">{row.recommendedLevel}</span>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="rp-btn rp-btn--outline rp-btn--sm"
                          onClick={() => void handleInspectRec(row.id)}
                        >
                          Xem lớp gợi ý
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

      {activeRec && (
        <div className="rp-stack">
          <div className="rp-alert rp-alert--info" role="status">
            <strong>
              Gợi ý xếp lớp cho {activeRec.test.studentCode} — {activeRec.test.studentName}:
            </strong>{' '}
            Điểm TB <strong>{activeRec.test.overallScore.toFixed(2)}/10</strong> → Trình độ{' '}
            <strong>{activeRec.recommendedLevel}</strong>
            {activeRec.test.weakestSkill && (
              <>
                {' '}
                · Kỹ năng cần ưu tiên: <strong>{activeRec.test.weakestSkill}</strong>
              </>
            )}
          </div>

          {activeRec.recommendedClasses.length === 0 ? (
            <p className="rp-muted">
              Hiện chưa có lớp đang mở còn chỗ trống khớp trực tiếp; giáo vụ có thể ghi nhận vào
              danh sách chờ (TS03).
            </p>
          ) : (
            <div className="rp-table-wrap">
              <table className="rp-table">
                <thead>
                  <tr>
                    <th>Lớp gợi ý</th>
                    <th>Khóa học &amp; Trình độ</th>
                    <th>Khai giảng &amp; Phòng</th>
                    <th>Chỗ trống</th>
                    <th>Lý do gợi ý</th>
                  </tr>
                </thead>
                <tbody>
                  {activeRec.recommendedClasses.map((cls) => (
                    <tr key={cls.classId}>
                      <td>
                        <code>{cls.classCode}</code>
                      </td>
                      <td>
                        <strong>{cls.courseTitle}</strong>
                        <div className="rp-muted">{cls.levelLabel}</div>
                      </td>
                      <td>
                        {cls.startDate} · {cls.room} ({cls.campus})
                      </td>
                      <td>
                        <strong>
                          {cls.seatsRemaining}/{cls.maxStudents}
                        </strong>
                      </td>
                      <td>{cls.matchReason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
