import { Link } from 'react-router-dom';
import { PROJECT_MODULES, ROUTES } from '@/shared/constants';

export function ArchitecturePage() {
  return (
    <section className="page-container">
      <div className="hero-card">
        <span className="badge">Project Architecture Map</span>
        <h1>Bản đồ 11 Feature Modules — UDweb_IFBBPRO</h1>
        <p className="lead">
          Trang tham chiếu nội bộ giúp thành viên xem nhanh phân chia 11 module nghiệp vụ React +
          TypeScript và lược đồ cơ sở dữ liệu MySQL XAMPP (<code>docs/database/schema.sql</code>).
        </p>
        <p>
          <Link to={ROUTES.HOME} className="action-link">
            ← Quay lại cổng thông tin IFBBPRO
          </Link>
        </p>
      </div>

      <div className="section-block">
        <h2>Danh mục 11 Feature Modules</h2>
        <div className="module-grid">
          {PROJECT_MODULES.map((module) => (
            <article key={module.id} className="module-card">
              <div className="module-card__header">
                <h3>{module.name}</h3>
                <code>{module.directory}</code>
              </div>
              <p>{module.description}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
