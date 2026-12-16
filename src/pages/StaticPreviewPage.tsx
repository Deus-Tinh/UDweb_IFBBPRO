import { Link } from 'react-router-dom';
import { ROUTES } from '@/shared/constants';

export function StaticPreviewPage() {
  return (
    <section className="page-container">
      <div className="hero-card">
        <span className="badge">src/layouts/static</span>
        <h1>Khu vực Giao diện Tĩnh</h1>
        <p className="lead">
          Thư mục <code>src/layouts/static/</code> dùng để đặt các bố cục và màn hình giao diện tĩnh
          (ví dụ: trang giới thiệu, landing page, hoặc bản cắt UI tĩnh trước khi nối API).
        </p>
        <p>
          <Link to={ROUTES.HOME} className="action-link">
            ← Trở về trang tổng quan
          </Link>
        </p>
      </div>
    </section>
  );
}
