import { useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import { FileArrowUp, MagicWand, X } from '@phosphor-icons/react';
import { HttpClientError } from '@/shared/services';
import {
  extractTeacherCvDraft,
  fetchApplicationCourses,
  importTeacherFromCv,
} from '../services/applications';
import type {
  ApplicationCourseOption,
  CvExtractionResult,
  ImportTeacherFromCvResult,
} from '../services/applications';
import type { AdminUserRow } from '../types/auth.types';

const MAX_CV_BYTES = 5 * 1024 * 1024;
const ALLOWED_EXTENSIONS = ['.pdf', '.docx', '.png', '.jpg', '.jpeg'];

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

function hasAllowedExtension(fileName: string): boolean {
  const lower = fileName.toLowerCase();
  return ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

export interface AdminTeacherCvImportPanelProps {
  users: AdminUserRow[];
  initialLinkUserId?: number | null;
  onImported: () => Promise<void> | void;
  onClose?: () => void;
}

export function AdminTeacherCvImportPanel({
  users,
  initialLinkUserId = null,
  onImported,
  onClose,
}: AdminTeacherCvImportPanelProps) {
  const [courses, setCourses] = useState<ApplicationCourseOption[]>([]);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [fileInputKey, setFileInputKey] = useState(0);
  const [extracting, setExtracting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [extraction, setExtraction] = useState<CvExtractionResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{
    message: string;
    data: ImportTeacherFromCvResult;
  } | null>(null);

  const linkableUsers = useMemo(
    () => users.filter((u) => u.role !== 'admin' && u.accountStatus !== 'pending_verification'),
    [users],
  );

  const [accountMode, setAccountMode] = useState<'link_existing' | 'create_new'>(
    initialLinkUserId ? 'link_existing' : 'create_new',
  );
  const [targetUserId, setTargetUserId] = useState<string>(
    initialLinkUserId ? String(initialLinkUserId) : '',
  );
  const [initialPassword, setInitialPassword] = useState('');

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [specialization, setSpecialization] = useState('');
  const [qualification, setQualification] = useState('');
  const [address, setAddress] = useState('');
  const [bio, setBio] = useState('');
  const [courseIds, setCourseIds] = useState<number[]>([]);

  useEffect(() => {
    let cancelled = false;
    void fetchApplicationCourses()
      .then((list) => {
        if (!cancelled) {
          setCourses(list);
        }
      })
      .catch(() => {
        // Keep form usable; save endpoint validates course IDs on submit.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const toggleCourse = (cid: number) => {
    setCourseIds((prev) => (prev.includes(cid) ? prev.filter((id) => id !== cid) : [...prev, cid]));
  };

  const applyInitialUser = (uid: number | null) => {
    if (!uid) return;
    const found = linkableUsers.find((u) => u.id === uid);
    if (!found) return;
    setAccountMode('link_existing');
    setTargetUserId(String(found.id));
    if (!fullName) setFullName(found.fullName);
    if (!email) setEmail(found.email);
  };

  const [appliedInitialId, setAppliedInitialId] = useState<number | null>(null);
  if (initialLinkUserId !== null && initialLinkUserId !== appliedInitialId) {
    setAppliedInitialId(initialLinkUserId);
    applyInitialUser(initialLinkUserId);
  }

  const handleExtract = async () => {
    if (extracting) return;
    setError(null);
    setResult(null);

    if (!selectedFile) {
      setError('Vui lòng chọn file CV (PDF, DOCX, PNG hoặc JPG tối đa 5 MB).');
      return;
    }
    if (!hasAllowedExtension(selectedFile.name)) {
      setError('Chỉ chấp nhận file CV định dạng PDF, DOCX, PNG hoặc JPG/JPEG.');
      return;
    }
    if (selectedFile.size > MAX_CV_BYTES) {
      setError('Dung lượng file CV tối đa 5 MB.');
      return;
    }

    setExtracting(true);
    try {
      const b64 = await fileToBase64(selectedFile);
      const res = await extractTeacherCvDraft({
        cvFileName: selectedFile.name,
        cvContentBase64: b64,
      });
      setExtraction(res);
      setFullName(res.draft.fullName || '');
      setEmail(res.draft.email || '');
      setPhone(res.draft.phone || '');
      setSpecialization(res.draft.specialization || '');
      setQualification(res.draft.qualification || '');
      setAddress(res.draft.address || '');
      setBio(res.draft.bio || '');
      setCourseIds(res.draft.suggestedCourseIds || []);

      if (
        res.matchedUser &&
        res.matchedUser.role !== 'admin' &&
        res.matchedUser.accountStatus !== 'pending_verification' &&
        !initialLinkUserId
      ) {
        setAccountMode('link_existing');
        setTargetUserId(String(res.matchedUser.id));
      } else if (initialLinkUserId) {
        setAccountMode('link_existing');
        setTargetUserId(String(initialLinkUserId));
      }
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Trích xuất thông tin CV thất bại.');
    } finally {
      setExtracting(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (saving) return;
    setError(null);
    setResult(null);

    const parsedUserId = Number(targetUserId);
    if (accountMode === 'link_existing' && (!parsedUserId || parsedUserId <= 0)) {
      setError('Vui lòng chọn tài khoản muốn gắn hồ sơ và nâng quyền Giáo viên.');
      return;
    }
    if (accountMode === 'create_new' && email.trim() === '') {
      setError('Vui lòng nhập email để tạo tài khoản Giáo viên mới.');
      return;
    }
    if (fullName.trim().length < 2) {
      setError('Vui lòng nhập họ và tên Giáo viên.');
      return;
    }
    if (phone.trim() === '') {
      setError('Vui lòng nhập số điện thoại liên hệ.');
      return;
    }
    if (specialization.trim().length < 2) {
      setError('Vui lòng nhập chuyên môn giảng dạy.');
      return;
    }

    setSaving(true);
    try {
      const saved = await importTeacherFromCv({
        accountMode,
        userId: accountMode === 'link_existing' ? parsedUserId : undefined,
        initialPassword:
          accountMode === 'create_new' ? initialPassword.trim() || undefined : undefined,
        fullName: fullName.trim(),
        email: email.trim() || undefined,
        phone: phone.trim(),
        specialization: specialization.trim(),
        qualification: qualification.trim() || undefined,
        address: address.trim() || undefined,
        bio: bio.trim() || undefined,
        courseIds,
      });
      setResult(saved);
      setInitialPassword('');
      setSelectedFile(null);
      setFileInputKey((prev) => prev + 1);
      await onImported();
    } catch (err) {
      setError(err instanceof HttpClientError ? err.message : 'Lưu hồ sơ Giáo viên thất bại.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="rp-card rp-stack" style={{ backgroundColor: '#f8fbff' }}>
      <div className="rp-card__head" style={{ marginBottom: 0 }}>
        <div>
          <h2>Import CV &amp; Thiết lập nhanh hồ sơ Giáo viên</h2>
          <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
            Hỗ trợ <strong>PDF, DOCX, PNG, JPG</strong> (≤ 5 MB). Hệ thống dùng{' '}
            <strong>Hybrid</strong> (AI đa phương thức nếu máy chủ có cấu hình key + Regex cục bộ
            làm fallback &amp; hậu kiểm DB) để điền sẵn bản nháp — Admin kiểm tra rồi mới lưu.
          </p>
        </div>
        {onClose && (
          <button
            type="button"
            className="rp-btn rp-btn--outline rp-btn--sm"
            onClick={onClose}
            aria-label="Đóng khung Import CV"
          >
            <X size={14} weight="bold" aria-hidden="true" />
            <span>Đóng</span>
          </button>
        )}
      </div>

      {error && (
        <p className="rp-alert rp-alert--error" role="alert">
          {error}
        </p>
      )}

      {result && (
        <div
          className="rp-alert rp-alert--success rp-stack"
          style={{ gap: '0.35rem' }}
          role="status"
        >
          <div>
            <strong>{result.message}</strong> · Mã GV: <code>{result.data.teacherCode}</code> ·
            Email: <code>{result.data.email}</code>
          </div>
          {result.data.generatedPassword && (
            <div>
              Mật khẩu tạm (chỉ hiển thị 1 lần, hãy gửi cho giáo viên để đăng nhập và đổi ngay):{' '}
              <code>{result.data.generatedPassword}</code>
            </div>
          )}
        </div>
      )}

      <div className="rp-toolbar">
        <input
          key={fileInputKey}
          type="file"
          className="rp-search-input"
          style={{
            width: 'auto',
            minWidth: '280px',
            paddingTop: '0.45rem',
            paddingBottom: '0.45rem',
          }}
          accept=".pdf,.docx,.png,.jpg,.jpeg"
          aria-label="Chọn file CV giáo viên"
          onChange={(e) => {
            const file = e.target.files?.[0] ?? null;
            setSelectedFile(file);
            setError(null);
          }}
        />
        <button
          type="button"
          className="rp-btn rp-btn--primary"
          style={{ height: '38px' }}
          disabled={extracting || !selectedFile}
          onClick={() => void handleExtract()}
        >
          <MagicWand size={16} weight="bold" aria-hidden="true" />
          <span>{extracting ? 'Đang trích xuất CV...' : 'Trích xuất thông tin CV'}</span>
        </button>
        {selectedFile && (
          <span className="rp-muted">
            Đã chọn: <strong>{selectedFile.name}</strong> ({Math.round(selectedFile.size / 1024)}{' '}
            KB)
          </span>
        )}
      </div>

      {extraction && (
        <div className="rp-stack" style={{ gap: '0.6rem' }}>
          <div className="rp-row-actions">
            <span
              className={`rp-status ${extraction.extractionMode === 'hybrid_ai' ? 'rp-status--ok' : 'rp-status--info'}`}
            >
              {extraction.extractionMode === 'hybrid_ai'
                ? 'AI + Regex hậu kiểm'
                : 'Cục bộ: Regex & Rule-based'}
            </span>
            <span className="rp-muted">
              <FileArrowUp size={14} aria-hidden="true" /> {extraction.fileName} (
              {Math.round(extraction.fileSizeBytes / 1024)} KB)
            </span>
          </div>

          {extraction.warnings.length > 0 && (
            <div className="rp-alert rp-alert--info">
              <strong>Lưu ý kiểm tra lại:</strong>
              <ul style={{ margin: '0.35rem 0 0 1.15rem', padding: 0 }}>
                {extraction.warnings.map((w, idx) => (
                  <li key={idx}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {extraction.matchedTeacher && (
            <div className="rp-alert rp-alert--info">
              Cảnh báo trùng hồ sơ GV: Đã tồn tại{' '}
              <code>{extraction.matchedTeacher.teacherCode}</code> (
              <strong>{extraction.matchedTeacher.fullName}</strong> —{' '}
              <code>{extraction.matchedTeacher.email}</code> /{' '}
              <code>{extraction.matchedTeacher.phone}</code>). Hãy kiểm tra trước khi tạo mới.
            </div>
          )}

          {extraction.matchedUser && (
            <p className="rp-muted">
              Hệ thống tìm thấy tài khoản trùng email <code>{extraction.matchedUser.email}</code> (
              <strong>{extraction.matchedUser.fullName}</strong>, vai trò hiện tại:{' '}
              <code>{extraction.matchedUser.role}</code>).
            </p>
          )}

          {extraction.rawTextPreview && (
            <details>
              <summary className="rp-muted" style={{ cursor: 'pointer', fontWeight: 600 }}>
                Xem văn bản thô trích từ CV (tối đa 700 ký tự)
              </summary>
              <pre
                style={{
                  marginTop: '0.45rem',
                  padding: '0.75rem',
                  borderRadius: '5px',
                  border: '1px solid #cbd5e1',
                  backgroundColor: '#ffffff',
                  fontSize: '0.78rem',
                  whiteSpace: 'pre-wrap',
                  maxHeight: '180px',
                  overflowY: 'auto',
                }}
              >
                {extraction.rawTextPreview}
              </pre>
            </details>
          )}
        </div>
      )}

      <form className="rp-form" onSubmit={(e) => void handleSubmit(e)}>
        <div className="rp-form-grid">
          <div className="rp-field">
            <label htmlFor="cv-account-mode">Chế độ tài khoản *</label>
            <select
              id="cv-account-mode"
              value={accountMode}
              onChange={(e) => setAccountMode(e.target.value as 'link_existing' | 'create_new')}
            >
              <option value="create_new">Tạo tài khoản Giáo viên mới</option>
              <option value="link_existing">Gắn vào tài khoản đã có &amp; nâng quyền</option>
            </select>
          </div>

          {accountMode === 'link_existing' ? (
            <div className="rp-field">
              <label htmlFor="cv-link-user">Chọn tài khoản liên kết *</label>
              <select
                id="cv-link-user"
                value={targetUserId}
                onChange={(e) => {
                  const nextId = e.target.value;
                  setTargetUserId(nextId);
                  const picked = linkableUsers.find((u) => String(u.id) === nextId);
                  if (picked) {
                    if (!fullName) setFullName(picked.fullName);
                    if (!email) setEmail(picked.email);
                  }
                }}
              >
                <option value="">-- Chọn tài khoản --</option>
                {linkableUsers.map((u) => (
                  <option key={u.id} value={u.id}>
                    #{u.id} · {u.fullName} ({u.email}) — {u.role}
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <div className="rp-field">
              <label htmlFor="cv-init-password">Mật khẩu khởi tạo (tùy chọn)</label>
              <input
                id="cv-init-password"
                type="password"
                autoComplete="new-password"
                placeholder="Để trống để tự sinh mật khẩu mạnh"
                value={initialPassword}
                onChange={(e) => setInitialPassword(e.target.value)}
              />
            </div>
          )}

          <div className="rp-field">
            <label htmlFor="cv-full-name">Họ và tên Giáo viên *</label>
            <input
              id="cv-full-name"
              required
              maxLength={120}
              placeholder="Ví dụ: ThS. Nguyễn Minh Anh"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
            />
          </div>

          <div className="rp-field">
            <label htmlFor="cv-email">
              Email {accountMode === 'create_new' ? 'đăng nhập *' : 'liên hệ hồ sơ GV'}
            </label>
            <input
              id="cv-email"
              type="email"
              required={accountMode === 'create_new'}
              maxLength={160}
              placeholder="gv.example@ifbbpro.edu.vn"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div className="rp-field">
            <label htmlFor="cv-phone">Số điện thoại *</label>
            <input
              id="cv-phone"
              required
              maxLength={24}
              placeholder="09xxxxxxxx"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </div>

          <div className="rp-field">
            <label htmlFor="cv-specialization">Chuyên môn giảng dạy *</label>
            <input
              id="cv-specialization"
              required
              maxLength={120}
              placeholder="Ví dụ: Luyện thi IELTS / Tiếng Trung HSK"
              value={specialization}
              onChange={(e) => setSpecialization(e.target.value)}
            />
          </div>

          <div className="rp-field">
            <label htmlFor="cv-qualification">Bằng cấp / chứng chỉ (chỉ Admin xem)</label>
            <input
              id="cv-qualification"
              maxLength={160}
              placeholder="Ví dụ: IELTS 8.0, TESOL, ThS. Ngôn ngữ Anh"
              value={qualification}
              onChange={(e) => setQualification(e.target.value)}
            />
          </div>

          <div className="rp-field">
            <label htmlFor="cv-address">Địa chỉ liên hệ (chỉ Admin xem)</label>
            <input
              id="cv-address"
              maxLength={255}
              placeholder="Số nhà, đường, quận/huyện, tỉnh/TP"
              value={address}
              onChange={(e) => setAddress(e.target.value)}
            />
          </div>

          <div className="rp-field rp-field--full">
            <label htmlFor="cv-bio">Tóm tắt kinh nghiệm / giới thiệu (chỉ Admin xem)</label>
            <textarea
              id="cv-bio"
              maxLength={500}
              placeholder="Kinh nghiệm giảng dạy nổi bật..."
              value={bio}
              onChange={(e) => setBio(e.target.value)}
            />
          </div>

          <div className="rp-field rp-field--full">
            <label>Khóa học được phân công dạy (tự gợi ý từ CV — Admin kiểm tra lại)</label>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.65rem' }}>
              {courses.length === 0 ? (
                <span className="rp-muted">Chưa có danh sách khóa học.</span>
              ) : (
                courses.map((co) => (
                  <label
                    key={co.id}
                    className="rp-checkbox"
                    style={{
                      padding: '0.32rem 0.58rem',
                      border: '1px solid #cbd5e1',
                      borderRadius: '5px',
                      backgroundColor: courseIds.includes(co.id) ? '#e8f1ff' : '#ffffff',
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={courseIds.includes(co.id)}
                      onChange={() => toggleCourse(co.id)}
                    />
                    <span>
                      <code>{co.courseCode}</code> — {co.title}
                    </span>
                  </label>
                ))
              )}
            </div>
          </div>
        </div>

        <div className="rp-row-actions">
          <button type="submit" className="rp-btn rp-btn--primary" disabled={saving}>
            {saving ? 'Đang lưu hồ sơ...' : 'Xác nhận lưu Hồ sơ & Phân quyền Giáo viên'}
          </button>
          <span className="rp-muted">
            Lưu trọn gói trong 1 giao dịch DB (<code>users</code> + <code>teachers</code> +{' '}
            <code>teacher_qualifications</code>).
          </span>
        </div>
      </form>
    </div>
  );
}
