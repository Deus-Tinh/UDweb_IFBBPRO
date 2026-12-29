import { useCallback, useEffect, useState } from 'react';
import { MagicWand } from '@phosphor-icons/react';
import { HttpClientError } from '@/shared/services';
import {
  decideAdminApplication,
  downloadAdminApplicationCv,
  extractApplicationCvDraft,
  fetchAdminApplications,
} from '../services/applications';
import type {
  AdminApplicationsData,
  AdminJobApplicationRow,
  ApplicationStatus,
  CvExtractionResult,
} from '../services/applications';

const STATUS_META: Record<ApplicationStatus, { label: string; cls: string }> = {
  pending: { label: 'Chờ duyệt', cls: 'rp-status--warn' },
  approved: { label: 'Đã duyệt', cls: 'rp-status--ok' },
  rejected: { label: 'Đã từ chối', cls: 'rp-status--danger' },
};

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export interface AdminApplicationsPanelProps {
  onUpdated?: () => Promise<void> | void;
}

export function AdminApplicationsPanel({ onUpdated }: AdminApplicationsPanelProps) {
  const [data, setData] = useState<AdminApplicationsData | null>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [extractingId, setExtractingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [courseDrafts, setCourseDrafts] = useState<Record<number, number[]>>({});
  const [deptDrafts, setDeptDrafts] = useState<Record<number, string>>({});
  const [reasonDrafts, setReasonDrafts] = useState<Record<number, string>>({});
  const [extractedMeta, setExtractedMeta] = useState<Record<number, CvExtractionResult>>({});
  const [teacherDrafts, setTeacherDrafts] = useState<
    Record<
      number,
      {
        fullName: string;
        phone: string;
        specialization: string;
        qualification: string;
        address: string;
        bio: string;
      }
    >
  >({});

  const applyData = useCallback((res: AdminApplicationsData) => {
    setData(res);
    const nextCourses: Record<number, number[]> = {};
    const nextDepts: Record<number, string> = {};
    for (const app of res.applications) {
      nextCourses[app.id] = app.desiredCourseIds;
      nextDepts[app.id] = app.department ?? 'Phòng Học vụ & Tuyển sinh';
    }
    setCourseDrafts(nextCourses);
    setDeptDrafts(nextDepts);
  }, []);

  const reload = useCallback(async () => {
    const res = await fetchAdminApplications(statusFilter || undefined);
    applyData(res);
  }, [applyData, statusFilter]);

  useEffect(() => {
    let cancelled = false;
    void fetchAdminApplications(statusFilter || undefined)
      .then((res) => {
        if (!cancelled) {
          applyData(res);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof HttpClientError ? err.message : 'Không tải được danh sách ứng tuyển.',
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
  }, [applyData, statusFilter]);

  const handleOpenCv = async (app: AdminJobApplicationRow) => {
    setError(null);
    try {
      const blob = await downloadAdminApplicationCv(app.id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = app.cvOriginalName;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 10000);
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Không tải được file CV.');
    }
  };

  const toggleCourse = (appId: number, courseId: number) => {
    setCourseDrafts((prev) => {
      const cur = prev[appId] ?? [];
      return {
        ...prev,
        [appId]: cur.includes(courseId) ? cur.filter((id) => id !== courseId) : [...cur, courseId],
      };
    });
  };

  const handleExtractCv = async (app: AdminJobApplicationRow) => {
    if (extractingId !== null) return;
    setError(null);
    setNotice(null);
    setExtractingId(app.id);
    try {
      const res = await extractApplicationCvDraft(app.id);
      setExtractedMeta((prev) => ({ ...prev, [app.id]: res }));
      setTeacherDrafts((prev) => ({
        ...prev,
        [app.id]: {
          fullName: res.draft.fullName || app.fullName,
          phone: res.draft.phone || app.phone || '',
          specialization: res.draft.specialization || app.specialization || '',
          qualification: res.draft.qualification || app.qualification || '',
          address: res.draft.address || app.address || '',
          bio: res.draft.bio || app.bio || app.experienceNote || '',
        },
      }));
      if (res.draft.suggestedCourseIds.length > 0) {
        setCourseDrafts((prev) => {
          const merged = new Set([...(prev[app.id] ?? []), ...res.draft.suggestedCourseIds]);
          return { ...prev, [app.id]: Array.from(merged) };
        });
      }
      setNotice(
        `Đã trích xuất CV hồ sơ #${app.id} (${res.extractionMode === 'hybrid_ai' ? 'AI + Regex hậu kiểm' : 'Regex cục bộ'}). Vui lòng kiểm tra trước khi duyệt.`,
      );
    } catch (err) {
      setError(
        err instanceof HttpClientError ? err.message : 'Không trích xuất được thông tin CV.',
      );
    } finally {
      setExtractingId(null);
    }
  };

  const handleDecision = async (app: AdminJobApplicationRow, decision: 'approved' | 'rejected') => {
    if (busyId !== null) return;
    const reason = (reasonDrafts[app.id] ?? '').trim();
    if (decision === 'rejected' && reason === '') {
      setError('Từ chối hồ sơ ứng tuyển bắt buộc nhập lý do.');
      return;
    }
    setError(null);
    setNotice(null);
    setBusyId(app.id);
    const tDraft = teacherDrafts[app.id];
    try {
      const msg = await decideAdminApplication(app.id, {
        decision,
        reason: reason || undefined,
        courseIds: app.targetRole === 'teacher' ? (courseDrafts[app.id] ?? []) : undefined,
        department: app.targetRole === 'staff' ? (deptDrafts[app.id] ?? '') : undefined,
        ...(decision === 'approved' && app.targetRole === 'teacher' && tDraft
          ? {
              fullName: tDraft.fullName.trim() || undefined,
              phone: tDraft.phone.trim() || undefined,
              specialization: tDraft.specialization.trim() || undefined,
              qualification: tDraft.qualification.trim() || undefined,
              address: tDraft.address.trim() || undefined,
              bio: tDraft.bio.trim() || undefined,
            }
          : {}),
      });
      setNotice(msg);
      await reload();
      if (onUpdated) {
        await onUpdated();
      }
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Xử lý hồ sơ thất bại.');
    } finally {
      setBusyId(null);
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

      <div className="rp-card rp-stack">
        <div className="rp-card__head" style={{ marginBottom: 0 }}>
          <div>
            <h2>Duyệt hồ sơ ứng tuyển GV &amp; Giáo vụ</h2>
            <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
              Chỉ Admin xem được CV, chứng chỉ và duyệt cấp quyền. Khi duyệt Giáo viên, hệ thống tự
              tạo hồ sơ <code>teachers</code> mới và gán khóa được phép dạy — không cần tạo sẵn bằng
              tay.
            </p>
          </div>
          <select
            className="rp-select-toolbar"
            aria-label="Lọc trạng thái hồ sơ ứng tuyển"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">Tất cả trạng thái</option>
            <option value="pending">Chờ duyệt</option>
            <option value="approved">Đã duyệt</option>
            <option value="rejected">Đã từ chối</option>
          </select>
        </div>

        {loading ? (
          <p className="rp-muted" role="status">
            Đang tải danh sách hồ sơ ứng tuyển...
          </p>
        ) : !data || data.applications.length === 0 ? (
          <div className="rp-empty-box">Chưa có hồ sơ ứng tuyển nào khớp bộ lọc.</div>
        ) : (
          <div className="rp-stack">
            {data.applications.map((app) => {
              const meta = STATUS_META[app.status];
              const isPending = app.status === 'pending';
              return (
                <div key={app.id} className="rp-card rp-stack" style={{ background: '#f8fbff' }}>
                  <div className="rp-card__head" style={{ marginBottom: 0 }}>
                    <div>
                      <strong>
                        #{app.id} · {app.fullName}
                      </strong>{' '}
                      <span className="rp-muted">
                        ({app.email}
                        {app.phone ? ` • ${app.phone}` : ''})
                      </span>
                      <div className="rp-muted" style={{ marginTop: '0.2rem' }}>
                        Ứng tuyển:{' '}
                        <strong>{app.targetRole === 'teacher' ? 'Giáo viên' : 'Giáo vụ'}</strong>
                        {app.specialization && ` • Chuyên môn: ${app.specialization}`}
                        {app.qualification && ` • Bằng cấp: ${app.qualification}`}
                        {app.targetRole === 'staff' && app.department && ` • ${app.department}`}
                      </div>
                    </div>
                    <span className={`rp-status ${meta.cls}`}>{meta.label}</span>
                  </div>

                  {app.experienceNote && <p className="rp-muted">Ghi chú: {app.experienceNote}</p>}

                  <div className="rp-row-actions">
                    <button
                      type="button"
                      className="rp-btn rp-btn--outline rp-btn--sm"
                      onClick={() => void handleOpenCv(app)}
                    >
                      Tải CV ({app.cvOriginalName} · {formatSize(app.cvSizeBytes)})
                    </button>
                    {isPending && app.targetRole === 'teacher' && (
                      <button
                        type="button"
                        className="rp-btn rp-btn--primary rp-btn--sm"
                        disabled={extractingId !== null}
                        onClick={() => void handleExtractCv(app)}
                      >
                        <MagicWand size={14} weight="bold" aria-hidden="true" />
                        <span>
                          {extractingId === app.id ? 'Đang trích xuất...' : 'Trích xuất từ CV'}
                        </span>
                      </button>
                    )}
                    {app.decisionReason && (
                      <span className="rp-muted">Phản hồi: {app.decisionReason}</span>
                    )}
                  </div>

                  {isPending && app.targetRole === 'teacher' && teacherDrafts[app.id] && (
                    <div
                      className="rp-card rp-stack"
                      style={{ padding: '0.9rem', backgroundColor: '#ffffff', gap: '0.65rem' }}
                    >
                      <div className="rp-row-actions">
                        <strong>Bản nháp thông tin trích từ CV (chỉnh sửa trước khi duyệt)</strong>
                        {extractedMeta[app.id] && (
                          <span
                            className={`rp-status ${extractedMeta[app.id].extractionMode === 'hybrid_ai' ? 'rp-status--ok' : 'rp-status--info'}`}
                          >
                            {extractedMeta[app.id].extractionMode === 'hybrid_ai'
                              ? 'AI + Regex hậu kiểm'
                              : 'Cục bộ: Regex'}
                          </span>
                        )}
                      </div>
                      {extractedMeta[app.id]?.warnings.length ? (
                        <div className="rp-alert rp-alert--info">
                          {extractedMeta[app.id].warnings.join(' · ')}
                        </div>
                      ) : null}
                      <div className="rp-form-grid">
                        <div className="rp-field">
                          <label htmlFor={`app-fn-${app.id}`}>Họ và tên GV</label>
                          <input
                            id={`app-fn-${app.id}`}
                            maxLength={120}
                            value={teacherDrafts[app.id].fullName}
                            onChange={(e) =>
                              setTeacherDrafts((prev) => ({
                                ...prev,
                                [app.id]: { ...prev[app.id], fullName: e.target.value },
                              }))
                            }
                          />
                        </div>
                        <div className="rp-field">
                          <label htmlFor={`app-ph-${app.id}`}>Số điện thoại</label>
                          <input
                            id={`app-ph-${app.id}`}
                            maxLength={24}
                            value={teacherDrafts[app.id].phone}
                            onChange={(e) =>
                              setTeacherDrafts((prev) => ({
                                ...prev,
                                [app.id]: { ...prev[app.id], phone: e.target.value },
                              }))
                            }
                          />
                        </div>
                        <div className="rp-field">
                          <label htmlFor={`app-sp-${app.id}`}>Chuyên môn giảng dạy</label>
                          <input
                            id={`app-sp-${app.id}`}
                            maxLength={120}
                            value={teacherDrafts[app.id].specialization}
                            onChange={(e) =>
                              setTeacherDrafts((prev) => ({
                                ...prev,
                                [app.id]: { ...prev[app.id], specialization: e.target.value },
                              }))
                            }
                          />
                        </div>
                        <div className="rp-field">
                          <label htmlFor={`app-qf-${app.id}`}>Bằng cấp / chứng chỉ</label>
                          <input
                            id={`app-qf-${app.id}`}
                            maxLength={160}
                            value={teacherDrafts[app.id].qualification}
                            onChange={(e) =>
                              setTeacherDrafts((prev) => ({
                                ...prev,
                                [app.id]: { ...prev[app.id], qualification: e.target.value },
                              }))
                            }
                          />
                        </div>
                        <div className="rp-field">
                          <label htmlFor={`app-ad-${app.id}`}>Địa chỉ</label>
                          <input
                            id={`app-ad-${app.id}`}
                            maxLength={255}
                            value={teacherDrafts[app.id].address}
                            onChange={(e) =>
                              setTeacherDrafts((prev) => ({
                                ...prev,
                                [app.id]: { ...prev[app.id], address: e.target.value },
                              }))
                            }
                          />
                        </div>
                        <div className="rp-field">
                          <label htmlFor={`app-bi-${app.id}`}>Tóm tắt kinh nghiệm</label>
                          <input
                            id={`app-bi-${app.id}`}
                            maxLength={500}
                            value={teacherDrafts[app.id].bio}
                            onChange={(e) =>
                              setTeacherDrafts((prev) => ({
                                ...prev,
                                [app.id]: { ...prev[app.id], bio: e.target.value },
                              }))
                            }
                          />
                        </div>
                      </div>
                    </div>
                  )}

                  {isPending && (
                    <div className="rp-stack" style={{ gap: '0.6rem' }}>
                      {app.targetRole === 'teacher' ? (
                        <div className="rp-field">
                          <label>Phân công khóa học được phép dạy khi duyệt</label>
                          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                            {data.courses.map((co) => (
                              <label
                                key={co.id}
                                style={{
                                  display: 'inline-flex',
                                  alignItems: 'center',
                                  gap: '0.3rem',
                                }}
                              >
                                <input
                                  type="checkbox"
                                  checked={(courseDrafts[app.id] ?? []).includes(co.id)}
                                  onChange={() => toggleCourse(app.id, co.id)}
                                />
                                <span>
                                  <code>{co.courseCode}</code>
                                </span>
                              </label>
                            ))}
                          </div>
                        </div>
                      ) : (
                        <div className="rp-field" style={{ maxWidth: '380px' }}>
                          <label htmlFor={`dept-${app.id}`}>Bộ phận phân công</label>
                          <input
                            id={`dept-${app.id}`}
                            value={deptDrafts[app.id] ?? ''}
                            maxLength={120}
                            onChange={(e) =>
                              setDeptDrafts((prev) => ({ ...prev, [app.id]: e.target.value }))
                            }
                          />
                        </div>
                      )}

                      <div className="rp-row-actions">
                        <input
                          type="text"
                          className="rp-search-input"
                          maxLength={255}
                          placeholder="Ghi chú duyệt / lý do từ chối (bắt buộc nếu từ chối)"
                          style={{ minWidth: '240px', flex: 1, height: '34px' }}
                          value={reasonDrafts[app.id] ?? ''}
                          onChange={(e) =>
                            setReasonDrafts((prev) => ({ ...prev, [app.id]: e.target.value }))
                          }
                        />
                        <button
                          type="button"
                          className="rp-btn rp-btn--primary rp-btn--sm"
                          disabled={busyId !== null}
                          onClick={() => void handleDecision(app, 'approved')}
                        >
                          {busyId === app.id ? 'Đang xử lý...' : 'Duyệt & Cấp quyền'}
                        </button>
                        <button
                          type="button"
                          className="rp-btn rp-btn--danger rp-btn--sm"
                          disabled={busyId !== null}
                          onClick={() => void handleDecision(app, 'rejected')}
                        >
                          Từ chối
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
