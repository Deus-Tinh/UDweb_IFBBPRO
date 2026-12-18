import { Link } from 'react-router-dom';
import { ROUTES } from '@/shared/constants';

export function NotFoundPage() {
  return (
    <section className="portal-section">
      <div className="portal-container">
        <div className="hero-card">
          <span className="badge">404</span>
          <h1>Không tìm thấy trang</h1>
          <p className="lead">
            Đường dẫn bạn truy cập không tồn tại hoặc chưa được cấu hình trong router.
          </p>
          <p>
            <Link to={ROUTES.HOME} className="action-link">
              ← Quay về trang chủ IFBBPRO
            </Link>
          </p>
        </div>
      </div>
    </section>
  );
}
