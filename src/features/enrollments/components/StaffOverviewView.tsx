import { ArrowRight, ChalkboardTeacher, CreditCard, Sparkle } from '@phosphor-icons/react';
import { formatMissingFieldLabels, getRemainingBalance } from '@/features/auth';
import type { StaffOverviewData, UserProfileData } from '@/features/auth';

export interface StaffOverviewViewProps {
  staffName: string;
  isAdmin: boolean;
  data: StaffOverviewData;
  profile: UserProfileData | null;
  onNavigate: (section: string) => void;
}

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

function formatCompactMoney(value: number): string {
  if (value >= 1_000_000) {
    return `${(value / 1_000_000).toFixed(2).replace(/\.00$/, '')}M`;
  }
  if (value >= 1_000) {
    return `${Math.round(value / 1_000)}K`;
  }
  return `${value} đ`;
}

export function StaffOverviewView({
  staffName,
  isAdmin,
  data,
  profile,
  onNavigate,
}: StaffOverviewViewProps) {
  const pendingEnrollments = data.pendingEnrollments ?? [];
  const pendingRefundsCount = data.refundRequests.filter((r) => r.status === 'pending').length;
  const totalDebt = data.invoices.reduce((sum, inv) => sum + getRemainingBalance(inv), 0);
  const unpaidCount = data.invoices.filter((inv) => getRemainingBalance(inv) > 0).length;

  const recentItems = [
    ...data.invoices.slice(0, 4).map((inv) => {
      const remaining = getRemainingBalance(inv);
      return {
        key: `inv-${inv.id}`,
        code: inv.invoiceCode,
        title: `${inv.studentName ?? 'Học viên'} (${inv.classCode})`,
        meta: `Đã thu ${formatMoney(Number(inv.amountPaid))} / ${formatMoney(Number(inv.amountDue))} • Hạn ${inv.dueDate}`,
        badge: remaining > 0 ? `Còn nợ ${formatMoney(remaining)}` : 'Hoàn tất',
        badgeCls: remaining > 0 ? 'rp-status--warn' : 'rp-status--ok',
      };
    }),
    ...pendingEnrollments.slice(0, 4).map((enr) => ({
      key: `enr-${enr.id}`,
      code: `GD-${String(enr.id).padStart(4, '0')}`,
      title: `${enr.studentName} (${enr.classCode})`,
      meta: `Học viên tự đăng ký trực tuyến • Báo giá ${formatMoney(Number(enr.quotedFee ?? enr.promoFee))}`,
      badge: 'Chờ xác nhận',
      badgeCls: 'rp-status--info',
    })),
  ].slice(0, 6);

  const missingLabels = profile ? formatMissingFieldLabels(profile.missingFields) : [];
  const todos: Array<{
    key: string;
    title: string;
    desc: string;
    target: string;
    tone: 'warn' | 'info' | 'ok';
  }> = [];

  if (!isAdmin && profile && profile.completionPercent < 100) {
    todos.push({
      key: 'complete-profile',
      title: 'Hoàn thiện hồ sơ giáo vụ',
      desc: `Còn thiếu: ${missingLabels.join(', ')} (${profile.completionPercent}% hoàn tất).`,
      target: 'profile',
      tone: 'warn',
    });
  }
  if (pendingEnrollments.length > 0) {
    todos.push({
      key: 'pending-enr',
      title: 'Xác nhận ghi danh mới',
      desc: `Có ${pendingEnrollments.length} đơn đăng ký lớp đang chờ Giáo vụ duyệt và phát hành phiếu thu.`,
      target: 'classes',
      tone: 'info',
    });
  }
  if (unpaidCount > 0) {
    todos.push({
      key: 'debt-invoices',
      title: `Thu công nợ (${unpaidCount} phiếu)`,
      desc: `Tổng công nợ còn phải thu: ${formatMoney(totalDebt)}.`,
      target: 'tuition',
      tone: 'warn',
    });
  }
  if (todos.length === 0) {
    todos.push({
      key: 'all-clear',
      title: 'Các đầu việc vận hành đã xử lý xong',
      desc: 'Có thể kiểm tra thêm lịch học hoặc theo dõi tình hình giảng dạy.',
      target: 'schedules',
      tone: 'ok',
    });
  }

  return (
    <div className="rp-stack">
      <div className="rp-card rp-hero">
        <div className="rp-hero__intro">
          <span className="rp-tag">
            <Sparkle size={14} weight="bold" aria-hidden="true" />
            <span>{isAdmin ? 'Admin — Vận hành học vụ' : 'Tổng quan giáo vụ'}</span>
          </span>
          <h1>Xin chào, {staffName}</h1>
          <p className="rp-muted" style={{ maxWidth: '58ch', lineHeight: 1.55 }}>
            Vận hành hồ sơ học viên, mở lớp &amp; phân công giảng viên, xác nhận ghi danh chờ duyệt
            và thu học phí theo công nợ thực tế.
          </p>
          <div className="rp-hero__actions">
            <button
              type="button"
              className="rp-btn rp-btn--primary"
              onClick={() => onNavigate('classes')}
            >
              <ChalkboardTeacher size={15} weight="bold" aria-hidden="true" />
              <span>Mở lớp mới</span>
            </button>
            <button
              type="button"
              className="rp-btn rp-btn--outline"
              onClick={() => onNavigate('tuition')}
            >
              <CreditCard size={15} weight="bold" aria-hidden="true" />
              <span>Thu học phí</span>
            </button>
          </div>
        </div>

        <div className="rp-kpi-grid">
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Học viên</span>
            <strong className="rp-kpi-tile__value">{data.students.length}</strong>
            <span className="rp-kpi-tile__sub">Hồ sơ trong hệ thống</span>
          </div>
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Lớp đang mở</span>
            <strong className="rp-kpi-tile__value">{data.classes.length}</strong>
            <span className="rp-kpi-tile__sub">{data.schedules.length} buổi học đã xếp</span>
          </div>
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Công nợ còn thu</span>
            <strong className="rp-kpi-tile__value rp-kpi-tile__value--accent">
              {formatCompactMoney(totalDebt)}
            </strong>
            <span className="rp-kpi-tile__sub">{unpaidCount} phiếu chưa hoàn tất</span>
          </div>
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Chờ xử lý</span>
            <strong className="rp-kpi-tile__value">
              {pendingEnrollments.length + pendingRefundsCount}
            </strong>
            <span className="rp-kpi-tile__sub">
              {pendingEnrollments.length} ghi danh • {pendingRefundsCount} hoàn tiền
            </span>
          </div>
        </div>
      </div>

      <div className="rp-overview-grid">
        <div className="rp-card">
          <div className="rp-card__head">
            <div>
              <h2>Phiếu thu &amp; Ghi danh gần đây</h2>
              <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                Theo dõi nhanh biến động học phí và đăng ký lớp mới cần xác nhận.
              </p>
            </div>
            <span className="rp-tag">6 mục gần nhất</span>
          </div>

          {recentItems.length === 0 ? (
            <div className="rp-empty-box">Chưa có phiếu thu hoặc đơn ghi danh mới nào.</div>
          ) : (
            <div className="rp-list-card">
              {recentItems.map((item) => (
                <div key={item.key} className="rp-list-row">
                  <div className="rp-list-row__main">
                    <div className="rp-list-row__title">
                      <code>{item.code}</code>
                      <span>{item.title}</span>
                    </div>
                    <span className="rp-muted">{item.meta}</span>
                  </div>
                  <span className={`rp-status ${item.badgeCls}`}>{item.badge}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rp-card rp-stack">
          <div className="rp-card__head" style={{ marginBottom: 0 }}>
            <div>
              <h2>Bảng điều khiển nhanh</h2>
              <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                Xem trạng thái và thao tác chính ở cùng một khu vực.
              </p>
            </div>
            <span className="rp-tag">Tổng quan</span>
          </div>

          <div
            className="rp-list-card"
            style={{ borderTop: '1px solid #d5e0f0', paddingTop: '0.9rem' }}
          >
            <div className="rp-card__head" style={{ marginBottom: '0.25rem' }}>
              <div>
                <h3>Việc cần làm</h3>
                <p className="rp-muted">Các bước nên xử lý trước.</p>
              </div>
              <span className="rp-nav-badge">{todos.length} mục</span>
            </div>

            {todos.map((todo) => (
              <button
                key={todo.key}
                type="button"
                className={`rp-todo-btn${todo.tone === 'warn' ? ' rp-todo-btn--warn' : todo.tone === 'ok' ? ' rp-todo-btn--ok' : ''}`}
                onClick={() => onNavigate(todo.target)}
              >
                <div>
                  <strong>{todo.title}</strong>
                  <span>{todo.desc}</span>
                </div>
                <ArrowRight size={16} weight="bold" aria-hidden="true" />
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
