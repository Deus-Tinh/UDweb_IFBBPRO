import { ArrowRight, CalendarCheck, Medal, NotePencil, Sparkle } from '@phosphor-icons/react';
import { formatMissingFieldLabels, getNetPaidAmount } from '@/features/auth';
import type { StudentDashboardData, UserProfileData } from '@/features/auth';

export interface StudentOverviewViewProps {
  studentName: string;
  data: StudentDashboardData;
  profile: UserProfileData | null;
  onNavigate: (section: string) => void;
}

function formatShortMoney(value: number): string {
  if (value >= 1_000_000) {
    return `${(value / 1_000_000).toFixed(2).replace(/\.00$/, '')}M`;
  }
  if (value >= 1_000) {
    return `${Math.round(value / 1_000)}K`;
  }
  return `${value} đ`;
}

export function StudentOverviewView({
  studentName,
  data,
  profile,
  onNavigate,
}: StudentOverviewViewProps) {
  const examRegs = data.catalog?.examRegistrations ?? [];
  const totalRegistrations = data.classes.length + examRegs.length;
  const totalNetPaid = data.tuitionInvoices.reduce((sum, inv) => sum + getNetPaidAmount(inv), 0);
  const openCheckins = data.schedules.filter(
    (s) => s.effectiveCheckinOpen && !s.myAttendanceStatus,
  );
  const unpaidInvoices = data.tuitionInvoices.filter(
    (inv) => inv.paymentStatus === 'unpaid' || inv.paymentStatus === 'partial',
  );
  const gradedCount = data.grades.filter(
    (g) => g.overallScore !== null || g.midtermScore !== null || g.finalScore !== null,
  ).length;
  const latestOverall = data.grades.find((g) => g.overallScore !== null)?.overallScore ?? null;

  const recentItems = [
    ...data.classes.map((cls) => ({
      key: `cls-${cls.id}`,
      code: cls.classCode,
      title: cls.courseTitle,
      meta: `GV: ${cls.teacherName ?? 'Đang cập nhật'} • ${cls.room}`,
      badge: cls.enrollmentStatus === 'confirmed' ? 'Đã xác nhận' : 'Chờ duyệt',
      badgeCls: cls.enrollmentStatus === 'confirmed' ? 'rp-status--ok' : 'rp-status--warn',
    })),
    ...examRegs.map((reg) => ({
      key: `ex-${reg.id}`,
      code: reg.scheduleCode,
      title: reg.title,
      meta: `${reg.eventDate} • ${reg.timeSlot} • ${reg.location}`,
      badge: 'Đã gửi đăng ký',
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

  if (profile && profile.completionPercent < 100) {
    todos.push({
      key: 'complete-profile',
      title: 'Hoàn thiện hồ sơ cá nhân',
      desc: `Còn thiếu: ${missingLabels.join(', ')} (${profile.completionPercent}% hoàn tất).`,
      target: 'profile',
      tone: 'warn',
    });
  }
  if (openCheckins.length > 0) {
    const first = openCheckins[0];
    todos.push({
      key: 'open-checkin',
      title: `${openCheckins.length} buổi học đang mở Check-in`,
      desc: `${first.classCode ?? ''} — ${first.title} (${first.timeSlot}).`,
      target: 'schedules',
      tone: 'info',
    });
  }
  if (unpaidInvoices.length > 0) {
    todos.push({
      key: 'unpaid-tuition',
      title: `${unpaidInvoices.length} phiếu học phí chưa hoàn tất`,
      desc: 'Kiểm tra công nợ và hạn thanh toán trong mục Thanh toán.',
      target: 'tuition',
      tone: 'warn',
    });
  }
  if (todos.length === 0) {
    todos.push({
      key: 'all-good',
      title: 'Hồ sơ và lịch học đã sẵn sàng',
      desc: 'Bạn có thể làm bài Thi thử hoặc xem các khóa học ưu đãi học phí.',
      target: 'mock-test',
      tone: 'ok',
    });
  }

  return (
    <div className="rp-stack">
      <div className="rp-card rp-hero">
        <div className="rp-hero__intro">
          <span className="rp-tag">
            <Sparkle size={14} weight="bold" aria-hidden="true" />
            <span>Tổng quan học viên</span>
          </span>
          <h1>Xin chào, {studentName}</h1>
          <p className="rp-muted" style={{ maxWidth: '58ch', lineHeight: 1.55 }}>
            Quản lý hồ sơ, đăng ký học/thi, theo dõi thanh toán, tự điểm danh và xem kết quả học tập
            ở một màn hình duy nhất.
          </p>
          <div className="rp-hero__actions">
            <button
              type="button"
              className="rp-btn rp-btn--primary"
              onClick={() => onNavigate('register')}
            >
              <NotePencil size={15} weight="bold" aria-hidden="true" />
              <span>Đăng ký ngay</span>
            </button>
            <button
              type="button"
              className="rp-btn rp-btn--outline"
              onClick={() => onNavigate('grades')}
            >
              <Medal size={15} weight="bold" aria-hidden="true" />
              <span>Xem kết quả</span>
            </button>
          </div>
        </div>

        <div className="rp-kpi-grid">
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Đăng ký</span>
            <strong className="rp-kpi-tile__value">{totalRegistrations}</strong>
            <span className="rp-kpi-tile__sub">
              {data.classes.length} lớp • {examRegs.length} kỳ thi
            </span>
          </div>
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Đã thanh toán</span>
            <strong className="rp-kpi-tile__value rp-kpi-tile__value--accent">
              {formatShortMoney(totalNetPaid)}
            </strong>
            <span className="rp-kpi-tile__sub">{data.tuitionInvoices.length} phiếu thu</span>
          </div>
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Lịch học / thi</span>
            <strong className="rp-kpi-tile__value">
              {data.schedules.length + examRegs.length}
            </strong>
            <span className="rp-kpi-tile__sub">{openCheckins.length} buổi mở check-in</span>
          </div>
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Kết quả</span>
            <strong className="rp-kpi-tile__value">
              {latestOverall !== null ? latestOverall : gradedCount}
            </strong>
            <span className="rp-kpi-tile__sub">
              {latestOverall !== null ? 'Điểm tổng kết gần nhất' : 'Bản ghi điểm'}
            </span>
          </div>
        </div>
      </div>

      <div className="rp-overview-grid">
        <div className="rp-card">
          <div className="rp-card__head">
            <div>
              <h2>Đăng ký gần đây</h2>
              <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                Theo dõi nhanh trạng thái duyệt lớp học và đăng ký kỳ thi mới nhất.
              </p>
            </div>
            <span className="rp-tag">6 mục gần nhất</span>
          </div>

          {recentItems.length === 0 ? (
            <div className="rp-empty-box">
              <CalendarCheck size={28} weight="duotone" aria-hidden="true" />
              <span>Bạn chưa đăng ký kỳ thi hoặc khóa học nào.</span>
              <button
                type="button"
                className="rp-btn rp-btn--primary rp-btn--sm"
                onClick={() => onNavigate('register')}
              >
                Khám phá lớp &amp; kỳ thi đang mở
              </button>
            </div>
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
