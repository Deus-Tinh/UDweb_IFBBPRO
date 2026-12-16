import { PROJECT_MODULES } from '@/shared/constants';

export function HomePage() {
  return (
    <section className="page-container">
      <div className="hero-card">
        <span className="badge">Project Foundation Ready</span>
        <h1>Hệ thống Quản lý Trung tâm Ngoại ngữ — IFBBPRO</h1>
        <p className="lead">
          Bộ khung React + TypeScript + Vite theo kiến trúc Feature-based đã sẵn sàng để cả nhóm
          phát triển song song. Nghiệp vụ chi tiết sẽ được triển khai trên từng branch theo phân
          công.
        </p>
      </div>

      <div className="section-block">
        <h2>Bản đồ 11 Feature Modules</h2>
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
