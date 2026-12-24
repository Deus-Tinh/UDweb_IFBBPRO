import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  fetchClassSessionLogs,
  updateCourseSessionLogPolicy,
  upsertScheduleSessionLog,
} from '../services/sessionLogsApi';
import type { ClassSessionLogsResponse, SessionLogScheduleItem } from '../types/sessionLogs.types';

export interface SessionLogsPanelProps {
  classId: number;
}

interface SessionLogDraft {
  lessonTopic: string;
  lessonSummary: string;
  homework: string;
  teacherNotes: string;
  overrideReason: string;
}

function buildDraft(item: SessionLogScheduleItem): SessionLogDraft {
  return {
    lessonTopic: item.log?.lessonTopic ?? item.title ?? '',
    lessonSummary: item.log?.lessonSummary ?? '',
    homework: item.log?.homework ?? '',
    teacherNotes: item.log?.teacherNotes ?? '',
    overrideReason: item.log?.overrideReason ?? '',
  };
}

export function SessionLogsPanel({ classId }: SessionLogsPanelProps) {
  const [data, setData] = useState<ClassSessionLogsResponse | null>(null);
  const [selectedScheduleId, setSelectedScheduleId] = useState<number | null>(null);
  const [draft, setDraft] = useState<SessionLogDraft>({
    lessonTopic: '',
    lessonSummary: '',
    homework: '',
    teacherNotes: '',
    overrideReason: '',
  });
  const [policyHours, setPolicyHours] = useState('48');
  const [saving, setSaving] = useState(false);
  const [savingPolicy, setSavingPolicy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    fetchClassSessionLogs(classId)
      .then((res) => {
        if (cancelled) return;
        setData(res);
        setPolicyHours(String(res.classInfo.sessionLogEditHours));
        setError(null);
        setSelectedScheduleId((prevId) => {
          const kept =
            prevId !== null ? res.items.find((it) => it.scheduleId === prevId) : undefined;
          const target = kept ?? res.items[0] ?? null;
          if (target) {
            setDraft(buildDraft(target));
            return target.scheduleId;
          }
          return null;
        });
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError
            ? err.message
            : 'Không tải được sổ nội dung buổi học của lớp.',
        );
      });
    return () => {
      cancelled = true;
    };
  }, [classId, reloadTick]);

  const selectedItem = data?.items.find((item) => item.scheduleId === selectedScheduleId) ?? null;

  const handleSelectSession = (item: SessionLogScheduleItem) => {
    setSelectedScheduleId(item.scheduleId);
    setDraft(buildDraft(item));
    setError(null);
    setNotice(null);
  };

  const handleSaveLog = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedItem) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const res = await upsertScheduleSessionLog(selectedItem.scheduleId, {
        lessonTopic: draft.lessonTopic,
        lessonSummary: draft.lessonSummary,
        homework: draft.homework || undefined,
        teacherNotes: draft.teacherNotes || undefined,
        overrideReason: selectedItem.requiresOverrideReason ? draft.overrideReason : undefined,
      });
      setNotice(res.message);
      setReloadTick((t) => t + 1);
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể lưu nội dung buổi học.');
    } finally {
      setSaving(false);
    }
  };

  const handleUpdatePolicy = async (e: FormEvent) => {
    e.preventDefault();
    if (!data) return;
    const parsed = Number(policyHours);
    if (!Number.isInteger(parsed) || parsed < 1 || parsed > 720) {
      setError('Hạn sửa phải là số nguyên từ 1 đến 720 giờ.');
      return;
    }
    setSavingPolicy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await updateCourseSessionLogPolicy(data.classInfo.courseId, parsed);
      setNotice(res.message);
      setReloadTick((t) => t + 1);
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError ? err.message : 'Không thể cập nhật hạn sửa khóa học.',
      );
    } finally {
      setSavingPolicy(false);
    }
  };

  if (!data && !error) {
    return (
      <div className="rp-card" role="status">
        Đang tải sổ nội dung buổi học...
      </div>
    );
  }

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

      {data && (
        <>
          <div className="rp-card rp-stack">
            <h2>
              Sổ nội dung buổi học &amp; Hạn sửa (KQ02) — Lớp{' '}
              <code>{data.classInfo.classCode}</code>
            </h2>
            <p className="rp-muted">
              Khóa học: <strong>{data.classInfo.courseTitle}</strong> · Hạn giáo viên chỉnh sửa
              chuẩn: <strong>{data.classInfo.sessionLogEditHours} giờ</strong> sau khi kết thúc buổi
              học · Đã ghi sổ: <strong>{data.summary.loggedCount}</strong>/
              {data.summary.activeSessions} buổi hiệu lực · Thiếu sổ:{' '}
              <strong>{data.summary.missingCount}</strong> · Đã quá hạn sửa:{' '}
              <strong>{data.summary.expiredCount}</strong>
            </p>

            {data.canConfigurePolicy && (
              <form
                onSubmit={(e) => void handleUpdatePolicy(e)}
                style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'flex-end' }}
              >
                <div className="rp-field" style={{ maxWidth: 240 }}>
                  <label htmlFor="kq02-policy-hours">Cấu hình hạn sửa toàn khóa (giờ, 1–720)</label>
                  <input
                    id="kq02-policy-hours"
                    type="number"
                    min={1}
                    max={720}
                    value={policyHours}
                    onChange={(e) => setPolicyHours(e.target.value)}
                    disabled={savingPolicy}
                  />
                </div>
                <button
                  type="submit"
                  className="rp-btn rp-btn--outline rp-btn--sm"
                  disabled={savingPolicy}
                >
                  {savingPolicy ? 'Đang cập nhật...' : 'Cập nhật hạn sửa khóa học'}
                </button>
              </form>
            )}
          </div>

          <div className="rp-two-col rp-two-col--weighted">
            <div className="rp-card rp-stack">
              <h3>Danh sách buổi học ({data.items.length})</h3>
              <div className="rp-table-wrap">
                <table className="rp-table">
                  <thead>
                    <tr>
                      <th>Buổi học</th>
                      <th>GV thực dạy</th>
                      <th>Hạn sửa</th>
                      <th>Tình trạng sổ</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((item) => {
                      const isSelected = item.scheduleId === selectedScheduleId;
                      return (
                        <tr
                          key={item.scheduleId}
                          onClick={() => handleSelectSession(item)}
                          style={{
                            cursor: 'pointer',
                            background: isSelected ? 'rgba(13, 94, 244, 0.08)' : undefined,
                          }}
                        >
                          <td>
                            <code>{item.scheduleCode}</code>
                            <div>
                              <strong>{item.title}</strong>
                            </div>
                            <div className="rp-muted">
                              {item.eventDate} • {item.timeSlot}
                            </div>
                          </td>
                          <td>
                            {item.effectiveTeacherName ?? 'Chưa phân công'}
                            {item.isSubstitute && <div className="rp-muted">[Dạy thay]</div>}
                          </td>
                          <td>
                            <div>{item.editDeadlineAt}</div>
                            <div className="rp-muted">
                              {item.isLocked
                                ? 'Đã khóa'
                                : item.isEditExpired
                                  ? 'Đã quá hạn'
                                  : item.isNotStarted
                                    ? 'Chưa diễn ra'
                                    : 'Trong hạn sửa'}
                            </div>
                          </td>
                          <td>
                            {item.log ? (
                              <span className="rp-status rp-status--ok">Đã ghi sổ</span>
                            ) : (
                              <span className="rp-status">Chưa ghi</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="rp-card rp-stack">
              <h3>Chi tiết bài dạy &amp; Bài tập về nhà</h3>
              {!selectedItem ? (
                <p className="rp-muted">Chọn một buổi học ở bảng bên trái để xem hoặc ghi sổ.</p>
              ) : (
                <>
                  <div className="rp-alert rp-alert--info" role="status">
                    <strong>
                      {selectedItem.scheduleCode} — {selectedItem.eventDate} (
                      {selectedItem.timeSlot})
                    </strong>
                    <div>
                      Hạn sửa chuẩn: <code>{selectedItem.editDeadlineAt}</code> (
                      {selectedItem.editWindowHours} giờ sau khi kết thúc buổi học)
                    </div>
                    {selectedItem.editBlockedReason && (
                      <div>
                        <strong>Lưu ý quyền sửa:</strong> {selectedItem.editBlockedReason}
                      </div>
                    )}
                  </div>

                  <form className="rp-form" onSubmit={(e) => void handleSaveLog(e)}>
                    <div className="rp-field">
                      <label htmlFor="kq02-topic">Chủ đề / Bài dạy *</label>
                      <input
                        id="kq02-topic"
                        value={draft.lessonTopic}
                        onChange={(e) =>
                          setDraft((prev) => ({ ...prev, lessonTopic: e.target.value }))
                        }
                        disabled={!selectedItem.canEdit || saving}
                        required
                      />
                    </div>
                    <div className="rp-field">
                      <label htmlFor="kq02-summary">Nội dung chi tiết đã giảng dạy *</label>
                      <textarea
                        id="kq02-summary"
                        rows={4}
                        value={draft.lessonSummary}
                        onChange={(e) =>
                          setDraft((prev) => ({ ...prev, lessonSummary: e.target.value }))
                        }
                        disabled={!selectedItem.canEdit || saving}
                        placeholder="Ghi tóm tắt kiến thức trọng tâm, kỹ năng đã luyện tập trên lớp..."
                        required
                      />
                    </div>
                    <div className="rp-field">
                      <label htmlFor="kq02-homework">Bài tập về nhà (Học viên nhìn thấy)</label>
                      <textarea
                        id="kq02-homework"
                        rows={3}
                        value={draft.homework}
                        onChange={(e) =>
                          setDraft((prev) => ({ ...prev, homework: e.target.value }))
                        }
                        disabled={!selectedItem.canEdit || saving}
                        placeholder="Bài tập workbook, tài liệu cần chuẩn bị cho buổi sau..."
                      />
                    </div>
                    <div className="rp-field">
                      <label htmlFor="kq02-notes">Ghi chú giảng dạy nội bộ (ẩn với học viên)</label>
                      <textarea
                        id="kq02-notes"
                        rows={2}
                        value={draft.teacherNotes}
                        onChange={(e) =>
                          setDraft((prev) => ({ ...prev, teacherNotes: e.target.value }))
                        }
                        disabled={!selectedItem.canEdit || saving}
                      />
                    </div>

                    {selectedItem.requiresOverrideReason && (
                      <div className="rp-field">
                        <label htmlFor="kq02-override">
                          Lý do sửa ngoại lệ (bắt buộc khi quá hạn hoặc buổi đã khóa) *
                        </label>
                        <input
                          id="kq02-override"
                          value={draft.overrideReason}
                          onChange={(e) =>
                            setDraft((prev) => ({ ...prev, overrideReason: e.target.value }))
                          }
                          disabled={!selectedItem.canEdit || saving}
                          placeholder="VD: Giáo viên báo bận đột xuất, giáo vụ cập nhật bổ sung..."
                          required
                        />
                      </div>
                    )}

                    <button
                      type="submit"
                      className="rp-btn rp-btn--primary"
                      disabled={!selectedItem.canEdit || saving}
                    >
                      {saving
                        ? 'Đang lưu...'
                        : selectedItem.log
                          ? 'Cập nhật sổ buổi học'
                          : 'Lưu sổ buổi học'}
                    </button>
                  </form>
                </>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
