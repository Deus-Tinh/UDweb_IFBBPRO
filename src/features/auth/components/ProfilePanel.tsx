import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Eye, EyeSlash, FloppyDisk, LockKey } from '@phosphor-icons/react';
import { useAuth } from '@/features/auth/hooks/useAuth';
import {
  changePasswordRequest,
  fetchProfileRequest,
  updateProfileRequest,
} from '@/features/auth/services/authService';
import type { UpdateProfilePayload, UserProfileData } from '@/features/auth/types/auth.types';
import { formatMissingFieldLabels } from '@/features/auth/utils/profileCompletion';
import { ROLE_SHORT_LABELS } from '@/features/auth/utils/permissions';
import { HttpClientError } from '@/shared/services';

export interface ProfilePanelProps {
  onProfileUpdated?: (profile: UserProfileData) => void;
}

interface ProfileFormState {
  fullName: string;
  phone: string;
  department: string;
  address: string;
  bio: string;
  dateOfBirth: string;
  idCardNumber: string;
  specialization: string;
  qualification: string;
}

function toFormState(profile: UserProfileData): ProfileFormState {
  return {
    fullName: profile.fullName ?? '',
    phone: profile.phone ?? '',
    department: profile.department ?? '',
    address: profile.address ?? '',
    bio: profile.bio ?? '',
    dateOfBirth: profile.studentProfile?.dateOfBirth ?? '',
    idCardNumber: profile.studentProfile?.idCardNumber ?? '',
    specialization: profile.teacherProfile?.specialization ?? '',
    qualification: profile.teacherProfile?.qualification ?? '',
  };
}

export function ProfilePanel({ onProfileUpdated }: ProfilePanelProps) {
  const { applySessionUpdate } = useAuth();
  const [profile, setProfile] = useState<UserProfileData | null>(null);
  const [form, setForm] = useState<ProfileFormState | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string[]>>({});
  const [profileNotice, setProfileNotice] = useState<string | null>(null);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [newPasswordConfirm, setNewPasswordConfirm] = useState('');
  const [showCurrentPw, setShowCurrentPw] = useState(false);
  const [showNewPw, setShowNewPw] = useState(false);
  const [showConfirmPw, setShowConfirmPw] = useState(false);
  const [changingPw, setChangingPw] = useState(false);
  const [pwError, setPwError] = useState<string | null>(null);
  const [pwFieldErrors, setPwFieldErrors] = useState<Record<string, string[]>>({});
  const [pwNotice, setPwNotice] = useState<string | null>(null);

  const loadProfile = useCallback(async () => {
    setLoading(true);
    setProfileError(null);
    try {
      const next = await fetchProfileRequest();
      setProfile(next);
      setForm(toFormState(next));
      onProfileUpdated?.(next);
    } catch (err) {
      setProfileError(
        err instanceof HttpClientError ? err.message : 'Không tải được hồ sơ cá nhân.',
      );
    } finally {
      setLoading(false);
    }
  }, [onProfileUpdated]);

  useEffect(() => {
    let cancelled = false;
    void fetchProfileRequest()
      .then((next) => {
        if (!cancelled) {
          setProfile(next);
          setForm(toFormState(next));
          setProfileError(null);
          onProfileUpdated?.(next);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setProfileError(
            err instanceof HttpClientError ? err.message : 'Không tải được hồ sơ cá nhân.',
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
  }, [onProfileUpdated]);

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    if (!profile || !form || saving) return;

    setProfileError(null);
    setProfileNotice(null);
    setFieldErrors({});

    const baseline = toFormState(profile);
    const diff: UpdateProfilePayload = {};

    if (form.fullName !== baseline.fullName) diff.fullName = form.fullName;
    if (form.phone !== baseline.phone) {
      diff.phone =
        form.phone.trim() === ''
          ? profile.role === 'student' || profile.role === 'teacher'
            ? ''
            : null
          : form.phone;
    }
    if (form.address !== baseline.address) {
      diff.address = form.address.trim() === '' ? null : form.address;
    }
    if (form.bio !== baseline.bio) {
      diff.bio = form.bio.trim() === '' ? null : form.bio;
    }
    if (profile.role === 'staff' || profile.role === 'admin') {
      if (form.department !== baseline.department) {
        diff.department = form.department.trim() === '' ? null : form.department;
      }
    }
    if (profile.role === 'student') {
      if (form.dateOfBirth !== baseline.dateOfBirth) {
        diff.dateOfBirth = form.dateOfBirth.trim() === '' ? null : form.dateOfBirth;
      }
      if (form.idCardNumber !== baseline.idCardNumber) {
        diff.idCardNumber = form.idCardNumber.trim() === '' ? null : form.idCardNumber;
      }
    }
    if (profile.role === 'teacher') {
      if (form.specialization !== baseline.specialization) {
        diff.specialization = form.specialization;
      }
      if (form.qualification !== baseline.qualification) {
        diff.qualification = form.qualification.trim() === '' ? null : form.qualification;
      }
    }

    if (Object.keys(diff).length === 0) {
      setProfileNotice('Bạn chưa thay đổi thông tin nào.');
      return;
    }

    setSaving(true);
    try {
      const res = await updateProfileRequest(diff);
      setProfile(res.profile);
      setForm(toFormState(res.profile));
      applySessionUpdate(res.user);
      onProfileUpdated?.(res.profile);
      setProfileNotice(res.message);
    } catch (err) {
      if (err instanceof HttpClientError) {
        setProfileError(err.message);
        setFieldErrors(err.payload?.details ?? {});
      } else {
        setProfileError('Không thể cập nhật hồ sơ cá nhân.');
      }
    } finally {
      setSaving(false);
    }
  };

  const handleChangePassword = async (e: FormEvent) => {
    e.preventDefault();
    if (changingPw) return;
    setPwError(null);
    setPwNotice(null);
    setPwFieldErrors({});

    setChangingPw(true);
    try {
      const res = await changePasswordRequest({
        currentPassword,
        newPassword,
        newPasswordConfirm,
      });
      // Save new JWT BEFORE updating state or allowing any subsequent /auth/me call
      applySessionUpdate(res.data.user, res.data.token);
      setCurrentPassword('');
      setNewPassword('');
      setNewPasswordConfirm('');
      setPwNotice(res.message);
    } catch (err) {
      if (err instanceof HttpClientError) {
        setPwError(err.message);
        setPwFieldErrors(err.payload?.details ?? {});
      } else {
        setPwError('Không thể đổi mật khẩu lúc này.');
      }
    } finally {
      setChangingPw(false);
    }
  };

  if (loading) {
    return (
      <div className="rp-card" role="status">
        Đang tải thông tin hồ sơ cá nhân...
      </div>
    );
  }

  if (!profile || !form) {
    return (
      <div className="rp-card rp-stack">
        {profileError && (
          <p className="rp-alert rp-alert--error" role="alert">
            {profileError}
          </p>
        )}
        <div>
          <button
            type="button"
            className="rp-btn rp-btn--primary"
            onClick={() => void loadProfile()}
          >
            Tải lại hồ sơ
          </button>
        </div>
      </div>
    );
  }

  const missingLabels = formatMissingFieldLabels(profile.missingFields);

  return (
    <div className="rp-two-col--weighted rp-two-col">
      <div className="rp-card rp-stack">
        <div className="rp-card__head" style={{ marginBottom: 0 }}>
          <div>
            <h2>Hồ sơ cá nhân ({ROLE_SHORT_LABELS[profile.role]})</h2>
            <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
              Dữ liệu đồng bộ trực tiếp với tài khoản và hồ sơ nghiệp vụ IFBBPRO.
            </p>
          </div>
          <div className="rp-progress-wrap">
            <span className="rp-progress-label">
              Hoàn thiện: <strong>{profile.completionPercent}%</strong>
            </span>
            <div
              className="rp-progress-track"
              aria-label={`Hoàn thiện ${profile.completionPercent}%`}
            >
              <div
                className="rp-progress-fill"
                style={{ width: `${Math.min(100, Math.max(0, profile.completionPercent))}%` }}
              />
            </div>
          </div>
        </div>

        {missingLabels.length > 0 && (
          <p className="rp-alert rp-alert--info" role="status">
            Các mục bắt buộc còn thiếu: {missingLabels.join(', ')}.
          </p>
        )}

        {profileError && (
          <p className="rp-alert rp-alert--error" role="alert">
            {profileError}
          </p>
        )}
        {profileNotice && (
          <p className="rp-alert rp-alert--success" role="status">
            {profileNotice}
          </p>
        )}

        <form className="rp-form" onSubmit={(e) => void handleSaveProfile(e)}>
          <div className="rp-form-grid">
            {profile.studentProfile && (
              <>
                <div className="rp-field">
                  <label htmlFor="pf-st-code">Mã học viên</label>
                  <input id="pf-st-code" value={profile.studentProfile.studentCode} disabled />
                </div>
                <div className="rp-field">
                  <label htmlFor="pf-st-status">Trạng thái học tập</label>
                  <input id="pf-st-status" value={profile.studentProfile.status} disabled />
                </div>
              </>
            )}

            {profile.teacherProfile && (
              <>
                <div className="rp-field">
                  <label htmlFor="pf-tc-code">Mã giảng viên</label>
                  <input id="pf-tc-code" value={profile.teacherProfile.teacherCode} disabled />
                </div>
                <div className="rp-field">
                  <label htmlFor="pf-tc-status">Trạng thái giảng dạy</label>
                  <input
                    id="pf-tc-status"
                    value={profile.teacherProfile.isActive ? 'Đang hoạt động' : 'Tạm ngưng'}
                    disabled
                  />
                </div>
              </>
            )}

            <div className="rp-field">
              <label htmlFor="pf-email">Email tài khoản (không đổi)</label>
              <input id="pf-email" value={profile.email} disabled />
            </div>

            <div className="rp-field">
              <label htmlFor="pf-fullname">Họ và tên *</label>
              <input
                id="pf-fullname"
                value={form.fullName}
                onChange={(e) =>
                  setForm((prev) => (prev ? { ...prev, fullName: e.target.value } : prev))
                }
                required
              />
              {fieldErrors.fullName && (
                <span className="rp-field-error">{fieldErrors.fullName[0]}</span>
              )}
            </div>

            <div className="rp-field">
              <label htmlFor="pf-phone">
                Số điện thoại {profile.role === 'student' || profile.role === 'teacher' ? '*' : ''}
              </label>
              <input
                id="pf-phone"
                value={form.phone}
                placeholder="09xxxxxxxx"
                onChange={(e) =>
                  setForm((prev) => (prev ? { ...prev, phone: e.target.value } : prev))
                }
                required={profile.role === 'student' || profile.role === 'teacher'}
              />
              {fieldErrors.phone && <span className="rp-field-error">{fieldErrors.phone[0]}</span>}
            </div>

            {profile.role === 'student' && (
              <>
                <div className="rp-field">
                  <label htmlFor="pf-dob">Ngày sinh *</label>
                  <input
                    id="pf-dob"
                    type="date"
                    value={form.dateOfBirth}
                    onChange={(e) =>
                      setForm((prev) => (prev ? { ...prev, dateOfBirth: e.target.value } : prev))
                    }
                  />
                  {fieldErrors.dateOfBirth && (
                    <span className="rp-field-error">{fieldErrors.dateOfBirth[0]}</span>
                  )}
                </div>
                <div className="rp-field">
                  <label htmlFor="pf-id-card">Số CCCD / CMND (Tùy chọn)</label>
                  <input
                    id="pf-id-card"
                    value={form.idCardNumber}
                    placeholder="9 hoặc 12 chữ số (không bắt buộc)"
                    onChange={(e) =>
                      setForm((prev) => (prev ? { ...prev, idCardNumber: e.target.value } : prev))
                    }
                  />
                  {fieldErrors.idCardNumber && (
                    <span className="rp-field-error">{fieldErrors.idCardNumber[0]}</span>
                  )}
                </div>
              </>
            )}

            {profile.role === 'teacher' && (
              <>
                <div className="rp-field">
                  <label htmlFor="pf-spec">Chuyên môn giảng dạy *</label>
                  <input
                    id="pf-spec"
                    value={form.specialization}
                    onChange={(e) =>
                      setForm((prev) => (prev ? { ...prev, specialization: e.target.value } : prev))
                    }
                    required
                  />
                  {fieldErrors.specialization && (
                    <span className="rp-field-error">{fieldErrors.specialization[0]}</span>
                  )}
                </div>
                <div className="rp-field">
                  <label htmlFor="pf-qual">Học vị / Chứng chỉ *</label>
                  <input
                    id="pf-qual"
                    value={form.qualification}
                    placeholder="Ví dụ: Thạc sĩ TESOL • IELTS 8.0"
                    onChange={(e) =>
                      setForm((prev) => (prev ? { ...prev, qualification: e.target.value } : prev))
                    }
                  />
                  {fieldErrors.qualification && (
                    <span className="rp-field-error">{fieldErrors.qualification[0]}</span>
                  )}
                </div>
              </>
            )}

            {(profile.role === 'staff' || profile.role === 'admin') && (
              <div className="rp-field">
                <label htmlFor="pf-dept">Bộ phận / Chức danh *</label>
                <input
                  id="pf-dept"
                  value={form.department}
                  placeholder="Ví dụ: Phòng Học vụ & Tuyển sinh"
                  onChange={(e) =>
                    setForm((prev) => (prev ? { ...prev, department: e.target.value } : prev))
                  }
                />
                {fieldErrors.department && (
                  <span className="rp-field-error">{fieldErrors.department[0]}</span>
                )}
              </div>
            )}

            <div className="rp-field rp-field--full">
              <label htmlFor="pf-address">
                Địa chỉ liên hệ {profile.role === 'student' || profile.role === 'staff' ? '*' : ''}
              </label>
              <input
                id="pf-address"
                value={form.address}
                placeholder="Số nhà, đường, phường/xã, quận/huyện, tỉnh/TP"
                onChange={(e) =>
                  setForm((prev) => (prev ? { ...prev, address: e.target.value } : prev))
                }
              />
              {fieldErrors.address && (
                <span className="rp-field-error">{fieldErrors.address[0]}</span>
              )}
            </div>

            <div className="rp-field rp-field--full">
              <label htmlFor="pf-bio">
                {profile.role === 'teacher' ? 'Giới thiệu ngắn *' : 'Ghi chú cá nhân'}
              </label>
              <textarea
                id="pf-bio"
                maxLength={500}
                value={form.bio}
                placeholder="Tối đa 500 ký tự..."
                onChange={(e) =>
                  setForm((prev) => (prev ? { ...prev, bio: e.target.value } : prev))
                }
              />
              {fieldErrors.bio && <span className="rp-field-error">{fieldErrors.bio[0]}</span>}
            </div>
          </div>

          <div className="rp-row-actions">
            <button type="submit" className="rp-btn rp-btn--primary" disabled={saving}>
              <FloppyDisk size={15} weight="bold" aria-hidden="true" />
              <span>{saving ? 'Đang lưu...' : 'Lưu thay đổi hồ sơ'}</span>
            </button>
            <span className="rp-muted">Chỉ cập nhật các trường bạn chỉnh sửa.</span>
          </div>
        </form>
      </div>

      <div className="rp-card rp-stack">
        <div className="rp-card__head" style={{ marginBottom: 0 }}>
          <div>
            <h2>Đổi mật khẩu tài khoản</h2>
            <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
              Yêu cầu 8–128 ký tự, gồm ít nhất 1 chữ in hoa và 1 ký tự đặc biệt. Sau khi đổi, mọi
              JWT cũ trên các thiết bị khác đều hết hiệu lực; phiên hiện tại được cấp JWT mới.
            </p>
          </div>
        </div>

        {pwError && (
          <p className="rp-alert rp-alert--error" role="alert">
            {pwError}
          </p>
        )}
        {pwNotice && (
          <p className="rp-alert rp-alert--success" role="status">
            {pwNotice}
          </p>
        )}

        <form className="rp-form" onSubmit={(e) => void handleChangePassword(e)}>
          <div className="rp-field">
            <label htmlFor="pw-current">Mật khẩu hiện tại *</label>
            <div className="rp-password-wrap">
              <input
                id="pw-current"
                type={showCurrentPw ? 'text' : 'password'}
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                required
              />
              <button
                type="button"
                className="rp-password-toggle"
                onClick={() => setShowCurrentPw((p) => !p)}
                aria-label={showCurrentPw ? 'Ẩn mật khẩu hiện tại' : 'Hiện mật khẩu hiện tại'}
              >
                {showCurrentPw ? <EyeSlash size={16} /> : <Eye size={16} />}
              </button>
            </div>
            {pwFieldErrors.currentPassword && (
              <span className="rp-field-error">{pwFieldErrors.currentPassword[0]}</span>
            )}
          </div>

          <div className="rp-field">
            <label htmlFor="pw-new">Mật khẩu mới *</label>
            <div className="rp-password-wrap">
              <input
                id="pw-new"
                type={showNewPw ? 'text' : 'password'}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
              />
              <button
                type="button"
                className="rp-password-toggle"
                onClick={() => setShowNewPw((p) => !p)}
                aria-label={showNewPw ? 'Ẩn mật khẩu mới' : 'Hiện mật khẩu mới'}
              >
                {showNewPw ? <EyeSlash size={16} /> : <Eye size={16} />}
              </button>
            </div>
            {pwFieldErrors.newPassword && (
              <span className="rp-field-error">{pwFieldErrors.newPassword[0]}</span>
            )}
          </div>

          <div className="rp-field">
            <label htmlFor="pw-confirm">Xác nhận mật khẩu mới *</label>
            <div className="rp-password-wrap">
              <input
                id="pw-confirm"
                type={showConfirmPw ? 'text' : 'password'}
                value={newPasswordConfirm}
                onChange={(e) => setNewPasswordConfirm(e.target.value)}
                required
              />
              <button
                type="button"
                className="rp-password-toggle"
                onClick={() => setShowConfirmPw((p) => !p)}
                aria-label={showConfirmPw ? 'Ẩn xác nhận mật khẩu' : 'Hiện xác nhận mật khẩu'}
              >
                {showConfirmPw ? <EyeSlash size={16} /> : <Eye size={16} />}
              </button>
            </div>
            {pwFieldErrors.newPasswordConfirm && (
              <span className="rp-field-error">{pwFieldErrors.newPasswordConfirm[0]}</span>
            )}
          </div>

          <button type="submit" className="rp-btn rp-btn--navy" disabled={changingPw}>
            <LockKey size={15} weight="bold" aria-hidden="true" />
            <span>{changingPw ? 'Đang cập nhật...' : 'Cập nhật mật khẩu'}</span>
          </button>
        </form>
      </div>
    </div>
  );
}
