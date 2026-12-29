import { ArrowRight, CalendarBlank, Clock, MapPin } from '@phosphor-icons/react';
import { EXAM_SCHEDULES, SUPPORT_CHANNELS } from '@/layouts/static/data/portalData';
import { ScrollReveal, StaggerGrid, StaggerItem } from '@/shared/components';

export function SupportAndExamsSection() {
  return (
    <>
      {/* Dải hỗ trợ nhanh nền tối */}
      <section className="portal-dark-cta">
        <ScrollReveal className="portal-container portal-dark-cta__inner">
          <div>
            <h2 className="portal-dark-cta__title">
              Cần hỗ trợ nhanh về lịch thi, hồ sơ ghi danh hoặc thủ tục học vụ?
            </h2>
            <p className="portal-dark-cta__desc">
              Đội ngũ tư vấn và học vụ IFBBPRO trực tuyến xuyên suốt từ Thứ 2 đến Chủ nhật để giải
              đáp kịp thời.
            </p>
          </div>
          <div className="portal-dark-cta__actions">
            <a href="#support-channels" className="portal-btn portal-btn--primary-lg">
              <span>Xem kênh hỗ trợ</span>
              <ArrowRight size={15} weight="bold" aria-hidden="true" />
            </a>
            <a href="#quick-contact" className="portal-btn portal-btn--ghost-light">
              Thông tin liên hệ
            </a>
          </div>
        </ScrollReveal>
      </section>

      {/* Kênh hỗ trợ học viên */}
      <section id="support-channels" className="portal-section">
        <div className="portal-container portal-support__layout">
          <ScrollReveal className="portal-support__intro">
            <h2 className="portal-section__title">Kênh hỗ trợ học viên chuyên trách</h2>
            <p className="portal-section__desc">
              Mỗi bộ phận phụ trách một đầu mối nghiệp vụ riêng biệt giúp giảm thời gian chờ và đảm
              bảo thông tin chính xác cho học viên.
            </p>
            <div className="portal-support__buttons">
              <a href="#featured-courses" className="portal-btn portal-btn--primary">
                <span>Xem chương trình</span>
                <ArrowRight size={15} weight="bold" aria-hidden="true" />
              </a>
              <a href="#quick-contact" className="portal-btn portal-btn--orange">
                Liên hệ phòng ban
              </a>
            </div>
          </ScrollReveal>

          <StaggerGrid className="portal-support__grid">
            {SUPPORT_CHANNELS.map((channel) => (
              <StaggerItem key={channel.id}>
                <article className="portal-support-card">
                  <div className="portal-support-card__media">
                    <img src={channel.imageUrl} alt={channel.title} />
                    <span className="portal-support-card__dept">{channel.department}</span>
                  </div>
                  <div className="portal-support-card__body">
                    <h3 className="portal-support-card__title">{channel.title}</h3>
                    <p className="portal-support-card__desc">{channel.detail}</p>
                    <div className="portal-support-card__footer">
                      <span className="portal-support-card__time">{channel.schedule}</span>
                      <a href={channel.href} className="portal-inline-link">
                        <span>{channel.actionLabel}</span>
                        <ArrowRight size={14} weight="bold" aria-hidden="true" />
                      </a>
                    </div>
                  </div>
                </article>
              </StaggerItem>
            ))}
          </StaggerGrid>
        </div>
      </section>

      {/* Lịch thi đánh giá năng lực gần nhất */}
      <section id="exam-schedules" className="portal-section portal-section--tinted">
        <div className="portal-container">
          <ScrollReveal className="portal-section__bar">
            <div>
              <h2 className="portal-section__title">Lịch thi &amp; kiểm tra đầu vào gần nhất</h2>
              <p className="portal-section__desc">
                Dữ liệu tương thích trực tiếp với bảng <code>schedules</code> trong cơ sở dữ liệu
                MySQL XAMPP.
              </p>
            </div>
            <a href="#consultation-register" className="portal-btn portal-btn--primary">
              <span>Đăng ký dự thi</span>
              <ArrowRight size={15} weight="bold" aria-hidden="true" />
            </a>
          </ScrollReveal>

          <StaggerGrid className="portal-exams__grid">
            {EXAM_SCHEDULES.map((exam) => (
              <StaggerItem key={exam.id}>
                <article className="portal-exam-card">
                  <div className="portal-exam-card__media">
                    <img src={exam.thumbnailUrl} alt={exam.title} />
                    <span
                      className={`portal-status-badge${
                        exam.registrationStatus === 'open'
                          ? ' portal-status-badge--open'
                          : ' portal-status-badge--closing'
                      }`}
                    >
                      {exam.registrationStatus === 'open' ? 'Đang mở đăng ký' : 'Sắp đóng sổ'}
                    </span>
                  </div>

                  <div className="portal-exam-card__body">
                    <div className="portal-exam-card__meta">
                      <span className="portal-mono-code">{exam.scheduleCode}</span>
                      <span>
                        <CalendarBlank size={14} weight="bold" aria-hidden="true" />{' '}
                        {exam.eventDate}
                      </span>
                    </div>

                    <h3 className="portal-exam-card__title">{exam.title}</h3>
                    <p className="portal-exam-card__desc">{exam.summary}</p>

                    <div className="portal-exam-card__info">
                      <span>
                        <Clock size={14} weight="bold" aria-hidden="true" /> {exam.timeSlot}
                      </span>
                      <span>
                        <MapPin size={14} weight="bold" aria-hidden="true" /> {exam.location}
                      </span>
                    </div>

                    <a href="#consultation-register" className="portal-inline-link">
                      <span>Xem chi tiết &amp; đăng ký</span>
                      <ArrowRight size={14} weight="bold" aria-hidden="true" />
                    </a>
                  </div>
                </article>
              </StaggerItem>
            ))}
          </StaggerGrid>
        </div>
      </section>
    </>
  );
}
