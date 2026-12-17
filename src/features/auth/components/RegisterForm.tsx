import { useState } from 'react';
import type { FormEvent, RefObject } from 'react';
import { ArrowRight, ClockCounterClockwise, Eye, EyeSlash, UserPlus } from '@phosphor-icons/react';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { AuthUser } from '@/features/auth/types/auth.types';
import {
  type FieldErrorMap,
  REGISTER_PASSWORD_MIN_LENGTH,
  type RegisterFieldKey,
  validateRegisterInput,
} from '@/features/auth/utils/authValidation';
import { HttpClientError } from '@/shared/services';

export interface RegisterFormProps {
  onActiveSuccess: (user: AuthUser) => void;
  onPendingClose: () => void;
  onSwitchToLogin: () => void;
  onSubmittingChange?: (submitting: boolean) => void;
  initialFocusRef?: RefObject<HTMLInputElement | null>;
}

interface PendingVerificationNotice {
  message: string;
  expiresAt: string | null;
  email: string;
}

export function RegisterForm({
  onActiveSuccess,
  onPendingClose,
  onSwitchToLogin,
  onSubmittingChange,
  initialFocusRef,
}: RegisterFormProps) {
  const { register } = useAuth();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [passwordConfirm, setPasswordConfirm] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showPasswordConfirm, setShowPasswordConfirm] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrorMap<RegisterFieldKey>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [pendingNotice, setPendingNotice] = useState<PendingVerificationNotice | null>(null);

  const updateSubmitting = (next: boolean) => {
    setSubmitting(next);
    onSubmittingChange?.(next);
  };

  const clearFieldError = (field: RegisterFieldKey) => {
    setFieldErrors((prev) => {
      if (!prev[field]) return prev;
      const copy = { ...prev };
      delete copy[field];
      return copy;
    });
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) {
      return;
    }

    setFormError(null);
    const check = validateRegisterInput({
      fullName,
      email,
      phone,
      password,
      passwordConfirm,
    });

    if (!check.valid) {
      setFieldErrors(check.errors);
      return;
    }
    setFieldErrors({});

    updateSubmitting(true);
    try {
      const outcome = await register(check.normalized);
      if (outcome.status === 'ACTIVE' && outcome.user) {
        onActiveSuccess(outcome.user);
        return;
      }

      // Truong hop B/C: Xoa ngay mat khau khoi RAM va hien thong bao cho Giao vu xac minh
      setPassword('');
      setPasswordConfirm('');
      setPendingNotice({
        message: outcome.message,
        expiresAt: outcome.expiresAt,
        email: check.normalized.email,
      });
    } catch (error) {
      if (error instanceof HttpClientError) {
        const details = error.payload?.details;
        const mapped: FieldErrorMap<RegisterFieldKey> = {};
        const keys: RegisterFieldKey[] = [
          'fullName',
          'email',
          'phone',
          'password',
          'passwordConfirm',
        ];
        keys.forEach((key) => {
          const msg = details?.[key]?.[0];
          if (msg) {
            mapped[key] = msg;
          }
        });
        if (Object.keys(mapped).length > 0) {
          setFieldErrors(mapped);
        } else {
          setFormError(error.message);
        }
      } else {
        setFormError('Đăng ký tài khoản thất bại. Vui lòng thử lại.');
      }
    } finally {
      updateSubmitting(false);
    }
  };

  if (pendingNotice) {
    return (
      <div className="rbac-pending-box" role="status" aria-live="polite">
        <div className="rbac-pending-box__badge">
          <ClockCounterClockwise size={18} weight="bold" aria-hidden="true" />
          <span>CHỜ GIÁO VỤ XÁC MINH HỒ SƠ</span>
        </div>
        <h3 className="rbac-pending-box__title">Yêu cầu đăng ký đã được ghi nhận</h3>
        <p className="rbac-pending-box__text">{pendingNotice.message}</p>
        <div className="rbac-pending-box__meta">
          <div>
            <strong>Email yêu cầu:</strong> <code>{pendingNotice.email}</code>
          </div>
          {pendingNotice.expiresAt && (
            <div>
              <strong>Hiệu lực yêu cầu đến:</strong> <code>{pendingNotice.expiresAt}</code>
            </div>
          )}
        </div>
        <p className="rbac-muted">
          Để bảo vệ dữ liệu học tập, điểm số và học phí, hệ thống không tự động liên kết vào hồ sơ
          học viên đã tồn tại khi chưa xác minh danh tính trực tiếp với Giáo vụ.
        </p>
        <div className="rbac-pending-box__actions">
          <button type="button" className="rbac-btn rbac-btn--primary" onClick={onPendingClose}>
            Đã hiểu &amp; Đóng cửa sổ
          </button>
          <button type="button" className="rbac-btn rbac-btn--outline" onClick={onSwitchToLogin}>
            Quay lại tab Đăng nhập
          </button>
        </div>
      </div>
    );
  }

  return (
    <>
      <form className="rbac-form" onSubmit={(e) => void handleSubmit(e)} noValidate>
        <div className="rbac-field">
          <label htmlFor="register-fullname">Họ và tên học viên</label>
          <input
            ref={initialFocusRef}
            id="register-fullname"
            type="text"
            value={fullName}
            onChange={(e) => {
              setFullName(e.target.value);
              clearFieldError('fullName');
            }}
            placeholder="Ví dụ: Nguyễn Minh Khoa"
            autoComplete="name"
            disabled={submitting}
            aria-invalid={Boolean(fieldErrors.fullName)}
            aria-describedby={fieldErrors.fullName ? 'register-fullname-error' : undefined}
            required
          />
          {fieldErrors.fullName && (
            <span id="register-fullname-error" className="rbac-field__error" role="alert">
              {fieldErrors.fullName}
            </span>
          )}
        </div>

        <div className="rbac-field-row">
          <div className="rbac-field">
            <label htmlFor="register-email">Email tài khoản</label>
            <input
              id="register-email"
              type="email"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                clearFieldError('email');
              }}
              placeholder="hocvien@ifbbpro.edu.vn"
              autoComplete="email"
              disabled={submitting}
              aria-invalid={Boolean(fieldErrors.email)}
              aria-describedby={fieldErrors.email ? 'register-email-error' : undefined}
              required
            />
            {fieldErrors.email && (
              <span id="register-email-error" className="rbac-field__error" role="alert">
                {fieldErrors.email}
              </span>
            )}
          </div>

          <div className="rbac-field">
            <label htmlFor="register-phone">Số điện thoại</label>
            <input
              id="register-phone"
              type="tel"
              value={phone}
              onChange={(e) => {
                setPhone(e.target.value);
                clearFieldError('phone');
              }}
              placeholder="0912 345 678 hoặc +84..."
              autoComplete="tel"
              disabled={submitting}
              aria-invalid={Boolean(fieldErrors.phone)}
              aria-describedby={fieldErrors.phone ? 'register-phone-error' : undefined}
              required
            />
            {fieldErrors.phone && (
              <span id="register-phone-error" className="rbac-field__error" role="alert">
                {fieldErrors.phone}
              </span>
            )}
          </div>
        </div>

        <div className="rbac-field">
          <label htmlFor="register-password">
            Mật khẩu mới (tối thiểu {REGISTER_PASSWORD_MIN_LENGTH} ký tự)
          </label>
          <div className="rbac-password-wrap">
            <input
              id="register-password"
              type={showPassword ? 'text' : 'password'}
              className="rbac-password-wrap__input"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                clearFieldError('password');
              }}
              placeholder={`Nhập tối thiểu ${REGISTER_PASSWORD_MIN_LENGTH} ký tự`}
              autoComplete="new-password"
              disabled={submitting}
              aria-invalid={Boolean(fieldErrors.password)}
              aria-describedby={
                fieldErrors.password ? 'register-password-error' : 'register-password-hint'
              }
              required
            />
            <button
              type="button"
              className="rbac-password-toggle"
              onClick={() => setShowPassword((prev) => !prev)}
              disabled={submitting}
              aria-label={showPassword ? 'Ẩn mật khẩu đăng ký' : 'Hiển thị mật khẩu đăng ký'}
              aria-pressed={showPassword}
              aria-controls="register-password"
              title={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
            >
              {showPassword ? (
                <EyeSlash size={18} weight="regular" aria-hidden="true" />
              ) : (
                <Eye size={18} weight="regular" aria-hidden="true" />
              )}
            </button>
          </div>
          <span id="register-password-hint" className="rbac-field__hint">
            Sử dụng cụm mật khẩu dài từ {REGISTER_PASSWORD_MIN_LENGTH} đến 128 ký tự để bảo vệ tài
            khoản học viên.
          </span>
          {fieldErrors.password && (
            <span id="register-password-error" className="rbac-field__error" role="alert">
              {fieldErrors.password}
            </span>
          )}
        </div>

        <div className="rbac-field">
          <label htmlFor="register-password-confirm">Xác nhận mật khẩu</label>
          <div className="rbac-password-wrap">
            <input
              id="register-password-confirm"
              type={showPasswordConfirm ? 'text' : 'password'}
              className="rbac-password-wrap__input"
              value={passwordConfirm}
              onChange={(e) => {
                setPasswordConfirm(e.target.value);
                clearFieldError('passwordConfirm');
              }}
              placeholder="Nhập lại đúng mật khẩu ở trên"
              autoComplete="new-password"
              disabled={submitting}
              aria-invalid={Boolean(fieldErrors.passwordConfirm)}
              aria-describedby={
                fieldErrors.passwordConfirm ? 'register-password-confirm-error' : undefined
              }
              required
            />
            <button
              type="button"
              className="rbac-password-toggle"
              onClick={() => setShowPasswordConfirm((prev) => !prev)}
              disabled={submitting}
              aria-label={
                showPasswordConfirm ? 'Ẩn mật khẩu xác nhận' : 'Hiển thị mật khẩu xác nhận'
              }
              aria-pressed={showPasswordConfirm}
              aria-controls="register-password-confirm"
              title={showPasswordConfirm ? 'Ẩn mật khẩu xác nhận' : 'Hiện mật khẩu xác nhận'}
            >
              {showPasswordConfirm ? (
                <EyeSlash size={18} weight="regular" aria-hidden="true" />
              ) : (
                <Eye size={18} weight="regular" aria-hidden="true" />
              )}
            </button>
          </div>
          {fieldErrors.passwordConfirm && (
            <span id="register-password-confirm-error" className="rbac-field__error" role="alert">
              {fieldErrors.passwordConfirm}
            </span>
          )}
        </div>

        {formError && (
          <p className="rbac-alert rbac-alert--error" role="alert">
            {formError}
          </p>
        )}

        <button
          type="submit"
          className="rbac-btn rbac-btn--primary rbac-btn--block"
          disabled={submitting}
        >
          <UserPlus size={17} weight="bold" aria-hidden="true" />
          <span>{submitting ? 'Đang khởi tạo tài khoản...' : 'Đăng ký tài khoản học viên'}</span>
          <ArrowRight size={16} weight="bold" aria-hidden="true" />
        </button>
      </form>

      <div className="rbac-login-footer">
        <span>Đã có tài khoản IFBBPRO?</span>
        <button
          type="button"
          className="rbac-link-btn"
          onClick={onSwitchToLogin}
          disabled={submitting}
        >
          Chuyển sang Đăng nhập
        </button>
      </div>
    </>
  );
}
