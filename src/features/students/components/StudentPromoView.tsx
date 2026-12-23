import type { PromoCourseRow } from '@/features/auth';

export interface StudentPromoViewProps {
  promoCourses: PromoCourseRow[];
  onGoRegister: () => void;
}

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

export function StudentPromoView({ promoCourses, onGoRegister }: StudentPromoViewProps) {
  return (
    <div className="rp-card rp-stack">
      <div className="rp-card__head" style={{ marginBottom: 0 }}>
        <div>
          <h2>Ưu đãi học phí đang áp dụng</h2>
          <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
            Các chương trình đào tạo đang mở tuyển sinh với mức ưu đãi trực tiếp từ bảng{' '}
            <code>courses</code>.
          </p>
        </div>
        <span className="rp-nav-badge rp-nav-badge--hot">HOT • {promoCourses.length} khóa</span>
      </div>

      {promoCourses.length === 0 ? (
        <div className="rp-empty-box">Hiện chưa có chương trình ưu đãi học phí nào.</div>
      ) : (
        <div className="rp-three-col">
          {promoCourses.map((co) => (
            <div key={co.id} className="rp-course-card">
              <div className="rp-stack" style={{ gap: '0.45rem' }}>
                <div className="rp-course-card__head">
                  <code>{co.courseCode}</code>
                  <span className="rp-status rp-status--danger">-{co.discountPercent}%</span>
                </div>
                <h3>{co.title}</h3>
                <p className="rp-muted">
                  {co.languageGroup} • {co.levelLabel} • {co.durationWeeks} tuần /{' '}
                  {co.sessionsCount} buổi
                </p>
                <p className="rp-muted">{co.summary}</p>
              </div>
              <div className="rp-course-card__foot">
                <div>
                  <span className="rp-price-promo">{formatMoney(co.promoFee)}</span>
                  <span className="rp-price-orig">{formatMoney(co.originalFee)}</span>
                </div>
                <button
                  type="button"
                  className="rp-btn rp-btn--primary rp-btn--sm"
                  onClick={onGoRegister}
                >
                  Đăng ký
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
