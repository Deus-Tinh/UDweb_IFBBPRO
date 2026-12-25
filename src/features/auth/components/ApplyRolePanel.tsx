import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  fetchApplicationCourses,
  fetchMyApplications,
  submitJobApplication,
} from '../services/applications';
import type {
  ApplicationCourseOption,
  ApplicationStatus,
  ApplicationTargetRole,
  MyJobApplicationRow,
} from '../services/applications';

const MAX_CV_BYTES = 5 * 1024 * 1024;

const STATUS_META: Record<ApplicationStatus, { label: string; cls: string }> = {
  pending: { label: 'Chờ Admin duyệt', cls: 'rp-status--warn' },
  approved: { label: 'Đã duyệt', cls: 'rp-status--ok' },
  rejected: { label: 'Đã từ chối', cls: 'rp-status--danger' },
};

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = typeof reader.result === 'string' ? reader.result : '';
      resolve(result);
    };
    reader.onerror = () => reject(new Error('Không đọc được file CV.'));
    reader.readAsDataURL(file);
  });
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function ApplyRolePanel() {
  const [courses, setCourses] = useState<ApplicationCourseOption[]>([]);
  const [applications, setApplications] = useState<MyJobApplicationRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [targetRole, setTargetRole] = useState<ApplicationTargetRole>('teacher');
  const [specialization, setSpecialization] = useState('');
  const [qualification, setQualification] = useState('');
  const [department, setDepartment] = useState('Phòng Học vụ & Tuyển sinh');
  const [desiredCourseIds, setDesiredCourseIds] = useState<number[]>([]);
  const [experienceNote, setExperienceNote] = useState('');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [fileInputKey, setFileInputKey] = useState(0);

  const reloadApplications = useCallback(async () => {
    const list = await fetchMyApplications();
    setApplications(list);
  }, []);

  useEffect(() => {
    let cancelled = false;
    void Promise.all([fetchApplicationCourses(), fetchMyApplications()])
      .then(([courseList, appList]) => {
        if (!cancelled) {
          setCourses(courseList);
          setApplications(appList);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu ứng tuyển.',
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

  const hasPending = applications.some((a) => a.status === 'pending');

  const toggleCourse = (courseId: number) => {
    setDesiredCourseIds((prev) =>
      prev.includes(courseId) ? prev.filter((id) => id !== courseId) : [...prev, courseId],
    );
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (submitting || hasPending) return;
    setError(null);
    setNotice(null);

    if (targetRole === 'teacher' && specialization.trim() === '') {
      setError('Ứng tuyển Giáo viên bắt buộc nhập chuyên môn giảng dạy.');
      return;
    }
    if (!selectedFile) {
      setError('Vui lòng đính kèm file CV (PDF, DOCX, PNG hoặc JPG tối đa 5 MB).');
      return;
    }
    if (selectedFile.size > MAX_CV_BYTES) {
      setError('Dung lượng file CV tối đa 5 MB.');
      return;
    }

    setSubmitting(true);
    try {
      const b64 = await fileToBase64(selectedFile);
      const msg = await submitJobApplication({
        targetRole,
        specialization: targetRole === 'teacher' ? specialization.trim() : undefined,
        qualification: qualification.trim() || undefined,
        desiredCourseIds: targetRole === 'teacher' ? desiredCourseIds : undefined,
        department: targetRole === 'staff' ? department.trim() : undefined,
        experienceNote: experienceNote.trim() || undefined,
        cvFileName: selectedFile.name,
        cvContentBase64: b64,
      });
      setNotice(msg);
      setSpecialization('');
      setQualification('');
      setDesiredCourseIds([]);
      setExperienceNote('');
      setSelectedFile(null);
      setFileInputKey((k) => k + 1);
      await reloadApplications();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Gửi hồ sơ ứng tuyển thất bại.');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="rp-card" role="status">
        Đang tải thông tin ứng tuyển...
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

      <div className="rp-two-col rp-two-col--weighted">
        <div className="rp-card rp-stack">
          <div>
            <h2>Ứng tuyển vị trí Giáo viên / Giáo vụ</h2>
            <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
              File CV và chứng chỉ được lưu kín — <strong>chỉ Admin</strong> có quyền xem và xét
              duyệt cấp quyền tài khoản.
            </p>
          </div>

          {hasPending && (
            <p className="rp-alert rp-alert--info" role="status">
              Bạn đang có hồ sơ chờ Admin xét duyệt. Vui lòng đợi kết quả trước khi gửi đơn mới.
            </p>
          )}

          <form className="rp-form" onSubmit={(e) => void handleSubmit(e)}>
            <div className="rp-field">
              <label htmlFor="app-target-role">Vị trí ứng tuyển *</label>
              <select
                id="app-target-role"
                value={targetRole}
                disabled={hasPending || submitting}
                onChange={(e) => setTargetRole(e.target.value as ApplicationTargetRole)}
              >
                <option value="teacher">Giáo viên</option>
                <option value="staff">Giáo vụ</option>
              </select>
            </div>

            {targetRole === 'teacher' ? (
              <>
                <div className="rp-field">
                  <label htmlFor="app-spec">Chuyên môn / môn muốn dạy *</label>
                  <input
                    id="app-spec"
                    value={specialization}
                    maxLength={120}
                    disabled={hasPending || submitting}
                    onChange={(e) => setSpecialization(e.target.value)}
                    placeholder="Ví dụ: IELTS Academic 7.5+, Tiếng Hàn TOPIK I-II"
                    required
                  />
                </div>
                <div className="rp-field">
                  <label htmlFor="app-qual">Bằng cấp / chứng chỉ (chỉ Admin xem)</label>
                  <input
                    id="app-qual"
                    value={qualification}
                    maxLength={160}
                    disabled={hasPending || submitting}
                    onChange={(e) => setQualification(e.target.value)}
                    placeholder="Ví dụ: Thạc sĩ TESOL · IELTS Overall 8.0"
                  />
                </div>
                <div className="rp-field">
                  <label>Khóa học đăng ký giảng dạy</label>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                    {courses.map((co) => (
                      <label
                        key={co.id}
                        style={{ display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}
                      >
                        <input
                          type="checkbox"
                          disabled={hasPending || submitting}
                          checked={desiredCourseIds.includes(co.id)}
                          onChange={() => toggleCourse(co.id)}
                        />
                        <span>
                          <code>{co.courseCode}</code> {co.title}
                        </span>
                      </label>
                    ))}
                  </div>
                </div>
              </>
            ) : (
              <div className="rp-field">
                <label htmlFor="app-dept">Bộ phận ứng tuyển</label>
                <input
                  id="app-dept"
                  value={department}
                  maxLength={120}
                  disabled={hasPending || submitting}
                  onChange={(e) => setDepartment(e.target.value)}
                  placeholder="Phòng Học vụ & Tuyển sinh"
                />
              </div>
            )}

            <div className="rp-field">
              <label htmlFor="app-note">Kinh nghiệm &amp; ghi chú thêm</label>
              <textarea
                id="app-note"
                rows={3}
                maxLength={500}
                disabled={hasPending || submitting}
                value={experienceNote}
                onChange={(e) => setExperienceNote(e.target.value)}
                placeholder="Tóm tắt số năm kinh nghiệm, thành tích giảng dạy hoặc học vụ..."
              />
            </div>

            <div className="rp-field">
              <label htmlFor="app-cv">
                File CV / hồ sơ năng lực * (PDF, DOCX, PNG, JPG ≤ 5 MB)
              </label>
              <input
                key={fileInputKey}
                id="app-cv"
                type="file"
                accept=".pdf,.docx,.png,.jpg,.jpeg,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,image/png,image/jpeg"
                disabled={hasPending || submitting}
                onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                required
              />
              {selectedFile && (
                <span className="rp-muted">
                  Đã chọn: {selectedFile.name} ({formatSize(selectedFile.size)})
                </span>
              )}
            </div>

            <button
              type="submit"
              className="rp-btn rp-btn--primary"
              disabled={hasPending || submitting}
            >
              {submitting ? 'Đang tải CV & gửi hồ sơ...' : 'Gửi hồ sơ ứng tuyển'}
            </button>
          </form>
        </div>

        <div className="rp-card rp-stack">
          <h2>Hồ sơ đã nộp của tôi ({applications.length})</h2>
          {applications.length === 0 ? (
            <div className="rp-empty-box">Bạn chưa nộp hồ sơ ứng tuyển nào.</div>
          ) : (
            <div className="rp-list-card">
              {applications.map((app) => {
                const meta = STATUS_META[app.status];
                return (
                  <div key={app.id} className="rp-list-row">
                    <div className="rp-list-row__main">
                      <div className="rp-list-row__title">
                        <strong>{app.targetRole === 'teacher' ? 'Giáo viên' : 'Giáo vụ'}</strong>
                        {app.specialization && <span>• {app.specialization}</span>}
                        {app.targetRole === 'staff' && app.department && (
                          <span>• {app.department}</span>
                        )}
                      </div>
                      <span className="rp-muted">
                        CV: {app.cvOriginalName} ({formatSize(app.cvSizeBytes)}) • {app.createdAt}
                      </span>
                      {app.decisionReason && (
                        <span className="rp-muted">Phản hồi Admin: {app.decisionReason}</span>
                      )}
                    </div>
                    <span className={`rp-status ${meta.cls}`}>{meta.label}</span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
