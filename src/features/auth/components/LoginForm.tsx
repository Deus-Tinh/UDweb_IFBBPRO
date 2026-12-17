import { useState } from 'react';
import type { FormEvent } from 'react';
import { ArrowRight, Eye, EyeSlash } from '@phosphor-icons/react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { getDefaultRouteForRole } from '@/features/auth/utils/permissions';
import { ROUTES } from '@/shared/constants';
import { HttpClientError } from '@/shared/services';

export function LoginForm() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!email.trim() || !password) {
      setErrorMessage('Vui lòng nhập đầy đủ email và mật khẩu.');
      return;
    }

    setErrorMessage(null);
    setSubmitting(true);
    try {
      const signedInUser = await login({ email: email.trim(), password });
      navigate(getDefaultRouteForRole(signedInUser.role), { replace: true });
    } catch (error) {
      if (error instanceof HttpClientError) {
        setErrorMessage(error.message);
      } else {
        setErrorMessage('Đăng nhập thất bại. Vui lòng thử lại.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="rbac-login-wrap">
      <div className="rbac-card">
        <div className="rbac-card__head">
          <span className="rbac-tag">CỔNG XÁC THỰC IFBBPRO</span>
          <h1>Đăng nhập hệ thống</h1>
          <p className="rbac-muted">
            Nhập email và mật khẩu tài khoản của bạn để truy cập vào không gian học tập và quản lý
            tại Trung tâm Ngoại ngữ IFBBPRO.
          </p>
        </div>

        <form className="rbac-form" onSubmit={(e) => void handleSubmit(e)} noValidate>
          <div className="rbac-field">
            <label htmlFor="login-email">Email tài khoản</label>
            <input
              id="login-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="email@ifbbpro.edu.vn"
              autoComplete="username"
              required
            />
          </div>

          <div className="rbac-field">
            <label htmlFor="login-password">Mật khẩu</label>
            <div className="rbac-password-wrap">
              <input
                id="login-password"
                type={showPassword ? 'text' : 'password'}
                className="rbac-password-wrap__input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Nhập mật khẩu"
                autoComplete="current-password"
                required
              />
              <button
                type="button"
                className="rbac-password-toggle"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label="Hiển thị mật khẩu"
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
          </div>

          {errorMessage && (
            <p className="rbac-alert rbac-alert--error" role="alert">
              {errorMessage}
            </p>
          )}

          <button type="submit" className="rbac-btn rbac-btn--primary" disabled={submitting}>
            <span>{submitting ? 'Đang xác thực...' : 'Đăng nhập'}</span>
            <ArrowRight size={16} weight="bold" aria-hidden="true" />
          </button>
        </form>

        <div className="rbac-login-footer">
          <span>Chưa có tài khoản học viên?</span>
          <Link to={`${ROUTES.HOME}#consultation-register`} className="rbac-login-footer__link">
            Đăng ký tư vấn &amp; ghi danh
          </Link>
        </div>
      </div>
    </div>
  );
}
