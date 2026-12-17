import { useState } from 'react';
import type { FormEvent, RefObject } from 'react';
import { ArrowRight, Eye, EyeSlash } from '@phosphor-icons/react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { AuthUser } from '@/features/auth/types/auth.types';
import {
  type FieldErrorMap,
  type LoginFieldKey,
  validateLoginInput,
} from '@/features/auth/utils/authValidation';
import { getDefaultRouteForRole } from '@/features/auth/utils/permissions';
import { ROUTES } from '@/shared/constants';
import { HttpClientError } from '@/shared/services';

export interface LoginFormProps {
  variant?: 'card' | 'modal';
  onSuccess?: (user: AuthUser) => void;
  onSwitchToRegister?: () => void;
  onSubmittingChange?: (submitting: boolean) => void;
  initialFocusRef?: RefObject<HTMLInputElement | null>;
}

export function LoginForm({
  variant = 'card',
  onSuccess,
  onSwitchToRegister,
  onSubmittingChange,
  initialFocusRef,
}: LoginFormProps) {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrorMap<LoginFieldKey>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const updateSubmitting = (next: boolean) => {
    setSubmitting(next);
    onSubmittingChange?.(next);
  };

  const clearFieldError = (field: LoginFieldKey) => {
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
    const check = validateLoginInput({ email, password });
    if (!check.valid) {
      setFieldErrors(check.errors);
      return;
    }
    setFieldErrors({});

    updateSubmitting(true);
    try {
      const signedInUser = await login(check.normalized);
      if (onSuccess) {
        onSuccess(signedInUser);
      } else {
        navigate(getDefaultRouteForRole(signedInUser.role), { replace: true });
      }
    } catch (error) {
      if (error instanceof HttpClientError) {
        const details = error.payload?.details;
        const mapped: FieldErrorMap<LoginFieldKey> = {};
        if (details?.email?.[0]) {
          mapped.email = details.email[0];
        }
        if (details?.password?.[0]) {
          mapped.password = details.password[0];
        }
        if (Object.keys(mapped).length > 0) {
          setFieldErrors(mapped);
        } else {
          setFormError(error.message);
        }
      } else {
        setFormError('Đăng nhập thất bại. Vui lòng thử lại.');
      }
    } finally {
      updateSubmitting(false);
    }
  };

  const formBody = (
    <>
      {variant === 'card' && (
        <div className="rbac-card__head">
          <span className="rbac-tag">CỔNG XÁC THỰC IFBBPRO</span>
          <h1>Đăng nhập hệ thống</h1>
          <p className="rbac-muted">
            Nhập email và mật khẩu tài khoản của bạn để truy cập vào không gian học tập và quản lý
            tại Trung tâm Ngoại ngữ IFBBPRO.
          </p>
        </div>
      )}

      <form className="rbac-form" onSubmit={(e) => void handleSubmit(e)} noValidate>
        <div className="rbac-field">
          <label htmlFor="login-email">Email tài khoản</label>
          <input
            ref={initialFocusRef}
            id="login-email"
            type="email"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              clearFieldError('email');
            }}
            placeholder="email@ifbbpro.edu.vn"
            autoComplete="username"
            disabled={submitting}
            aria-invalid={Boolean(fieldErrors.email)}
            aria-describedby={fieldErrors.email ? 'login-email-error' : undefined}
            required
          />
          {fieldErrors.email && (
            <span id="login-email-error" className="rbac-field__error" role="alert">
              {fieldErrors.email}
            </span>
          )}
        </div>

        <div className="rbac-field">
          <label htmlFor="login-password">Mật khẩu</label>
          <div className="rbac-password-wrap">
            <input
              id="login-password"
              type={showPassword ? 'text' : 'password'}
              className="rbac-password-wrap__input"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                clearFieldError('password');
              }}
              placeholder="Nhập mật khẩu"
              autoComplete="current-password"
              disabled={submitting}
              aria-invalid={Boolean(fieldErrors.password)}
              aria-describedby={fieldErrors.password ? 'login-password-error' : undefined}
              required
            />
            <button
              type="button"
              className="rbac-password-toggle"
              onClick={() => setShowPassword((prev) => !prev)}
              disabled={submitting}
              aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiển thị mật khẩu'}
              aria-pressed={showPassword}
              aria-controls="login-password"
              title={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
            >
              {showPassword ? (
                <EyeSlash size={18} weight="regular" aria-hidden="true" />
              ) : (
                <Eye size={18} weight="regular" aria-hidden="true" />
              )}
            </button>
          </div>
          {fieldErrors.password && (
            <span id="login-password-error" className="rbac-field__error" role="alert">
              {fieldErrors.password}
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
          <span>{submitting ? 'Đang xác thực...' : 'Đăng nhập'}</span>
          <ArrowRight size={16} weight="bold" aria-hidden="true" />
        </button>
      </form>

      <div className="rbac-login-footer">
        <span>Chưa có tài khoản học viên?</span>
        {onSwitchToRegister ? (
          <button
            type="button"
            className="rbac-link-btn"
            onClick={onSwitchToRegister}
            disabled={submitting}
          >
            Đăng ký tài khoản mới
          </button>
        ) : (
          <Link to={`${ROUTES.HOME}?auth=register`} className="rbac-login-footer__link">
            Đăng ký tài khoản mới
          </Link>
        )}
      </div>
    </>
  );

  if (variant === 'modal') {
    return formBody;
  }

  return (
    <div className="rbac-login-wrap">
      <div className="rbac-card">{formBody}</div>
    </div>
  );
}
