import { useState } from 'react';
import type { FormEvent } from 'react';
import { ArrowRight, Key, ShieldCheck } from '@phosphor-icons/react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { getDefaultRouteForRole } from '@/features/auth/utils/permissions';
import { HttpClientError } from '@/shared/services';

interface DemoAccount {
  roleLabel: string;
  email: string;
  scope: string;
}

const DEV_TEST_ACCOUNTS: readonly DemoAccount[] = [
  {
    roleLabel: 'ADMIN (Cấp 4)',
    email: 'admin@ifbbpro.edu.vn',
    scope: 'Quản trị hệ thống, phân quyền, phê duyệt hoàn tiền',
  },
  {
    roleLabel: 'GIÁO VỤ (Cấp 3)',
    email: 'giaovu@ifbbpro.edu.vn',
    scope: 'Hồ sơ HV, mở lớp, xếp lịch, phân công GV, thu học phí',
  },
  {
    roleLabel: 'GIÁO VIÊN A (Cấp 2)',
    email: 'gv.anh@ifbbpro.edu.vn',
    scope: 'Chỉ truy cập lớp IEL65-26A (lịch học, điểm danh, nhập điểm)',
  },
  {
    roleLabel: 'GIÁO VIÊN B (Cấp 2)',
    email: 'gv.minh@ifbbpro.edu.vn',
    scope: 'Chỉ truy cập lớp TOE70-26B (test chặn trỏ chéo sang lớp A)',
  },
  {
    roleLabel: 'HỌC VIÊN A (Cấp 1)',
    email: 'hv.an@ifbbpro.edu.vn',
    scope: 'Xem lịch lớp IEL65-26A, tự check-in điểm danh, xem điểm & học phí',
  },
  {
    roleLabel: 'HỌC VIÊN B (Cấp 1)',
    email: 'hv.binh@ifbbpro.edu.vn',
    scope: 'Xem lịch lớp TOE70-26B, tự check-in điểm danh, xem điểm & học phí',
  },
];

export function LoginForm() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('admin@ifbbpro.edu.vn');
  const [password, setPassword] = useState('');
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
    <div className="rbac-login-grid">
      <div className="rbac-card">
        <div className="rbac-card__head">
          <span className="rbac-tag">XÁC THỰC HỆ THỐNG IFBBPRO</span>
          <h1>Đăng nhập cổng quản lý 4 vai trò</h1>
          <p className="rbac-muted">
            Hệ thống xác thực trực tiếp qua Backend PHP 8.2 + MySQL XAMPP và điều hướng về đúng
            không gian làm việc theo vai trò của tài khoản.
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
            <input
              id="login-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Nhập mật khẩu"
              autoComplete="current-password"
              required
            />
          </div>

          {errorMessage && (
            <p className="rbac-alert rbac-alert--error" role="alert">
              {errorMessage}
            </p>
          )}

          <button type="submit" className="rbac-btn rbac-btn--primary" disabled={submitting}>
            <span>{submitting ? 'Đang xác thực...' : 'Đăng nhập hệ thống'}</span>
            <ArrowRight size={16} weight="bold" aria-hidden="true" />
          </button>
        </form>
      </div>

      <aside className="rbac-card rbac-card--tint">
        <div className="rbac-card__head">
          <span className="rbac-tag rbac-tag--navy">
            <ShieldCheck size={14} weight="bold" aria-hidden="true" /> TÀI KHOẢN SEED DEV (XAMPP)
          </span>
          <h2>Chọn nhanh tài khoản để kiểm thử phân quyền</h2>
          <p className="rbac-muted">
            Mật khẩu chung cho dữ liệu seed trong <code>docs/database/schema.sql</code>:{' '}
            <code>Ifbbpro@2026</code>
          </p>
        </div>

        <div className="rbac-demo-list">
          {DEV_TEST_ACCOUNTS.map((acc) => (
            <button
              key={acc.email}
              type="button"
              className={`rbac-demo-item${email === acc.email ? ' is-selected' : ''}`}
              onClick={() => {
                setEmail(acc.email);
                setPassword('Ifbbpro@2026');
                setErrorMessage(null);
              }}
            >
              <div className="rbac-demo-item__top">
                <strong>{acc.roleLabel}</strong>
                <span>
                  <Key size={13} weight="bold" aria-hidden="true" /> Điền nhanh
                </span>
              </div>
              <code>{acc.email}</code>
              <p>{acc.scope}</p>
            </button>
          ))}
        </div>
      </aside>
    </div>
  );
}
