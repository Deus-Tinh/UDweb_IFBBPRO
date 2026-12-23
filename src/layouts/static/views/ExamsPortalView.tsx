import { useMemo, useState } from 'react';
import {
  ArrowCounterClockwise,
  ArrowRight,
  CalendarBlank,
  Clock,
  MagnifyingGlass,
  MapPin,
} from '@phosphor-icons/react';
import { PortalPageHero } from '@/layouts/static/components/PortalPageHero';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import type { ExamScheduleItem } from '@/layouts/static/data/portalData';
import { EXAM_STATUS_LABELS, PORTAL_EXAMS } from '@/layouts/static/data/portalPagesData';

type ExamStatusFilter = 'all' | ExamScheduleItem['registrationStatus'];

const STATUS_FILTER_OPTIONS: readonly { value: ExamStatusFilter; label: string }[] = [
  { value: 'all', label: 'Tất cả' },
  { value: 'open', label: 'Đang mở đăng ký' },
  { value: 'closing_soon', label: 'Sắp đóng sổ' },
  { value: 'upcoming', label: 'Sắp diễn ra' },
  { value: 'closed', label: 'Đã đóng' },
];

function getExamStatusBadgeClass(status: ExamScheduleItem['registrationStatus']): string {
  if (status === 'open') {
    return 'portal-status-badge portal-status-badge--open';
  }
  if (status === 'closing_soon') {
    return 'portal-status-badge portal-status-badge--closing';
  }
  if (status === 'upcoming') {
    return 'portal-status-badge portal-status-badge--upcoming';
  }
  return 'portal-status-badge portal-status-badge--closed';
}

export function ExamsPortalView() {
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<ExamStatusFilter>('all');

  const stats = useMemo(() => {
    const openCount = PORTAL_EXAMS.filter(
      (exam) => exam.registrationStatus === 'open' || exam.registrationStatus === 'closing_soon',
    ).length;
    const upcomingCount = PORTAL_EXAMS.filter(
      (exam) => exam.registrationStatus === 'upcoming',
    ).length;
    const closedCount = PORTAL_EXAMS.filter((exam) => exam.registrationStatus === 'closed').length;

    return [
      { label: 'Tổng kỳ thi', value: PORTAL_EXAMS.length },
      { label: 'Mở đăng ký', value: openCount },
      { label: 'Sắp diễn ra', value: upcomingCount },
      { label: 'Đã đóng', value: closedCount },
    ];
  }, []);

  const filteredExams = useMemo(() => {
    const normalizedQuery = searchQuery.trim().toLowerCase();

    return PORTAL_EXAMS.filter((exam) => {
      if (statusFilter !== 'all' && exam.registrationStatus !== statusFilter) {
        return false;
      }
      if (!normalizedQuery) {
        return true;
      }
      return (
        exam.title.toLowerCase().includes(normalizedQuery) ||
        exam.scheduleCode.toLowerCase().includes(normalizedQuery) ||
        exam.examTypeTag.toLowerCase().includes(normalizedQuery) ||
        exam.location.toLowerCase().includes(normalizedQuery) ||
        exam.summary.toLowerCase().includes(normalizedQuery)
      );
    });
  }, [searchQuery, statusFilter]);

  const handleReset = () => {
    setSearchQuery('');
    setStatusFilter('all');
  };

  return (
    <>
      <PortalPageHero
        variant="blue"
        eyebrow="KHẢO THÍ & ĐÁNH GIÁ NĂNG LỰC"
        title="Lịch thi định kỳ & thi thử tại IFBBPRO"
        subtitle="Theo dõi các đợt thi thử IELTS, TOEIC, VSTEP, chứng chỉ VEPT và kiểm tra xếp lớp miễn phí trên hệ thống phòng máy chuẩn hóa."
        breadcrumbItems={[{ label: 'Trang chủ', href: '/' }, { label: 'Lịch thi' }]}
        stats={stats}
      />

      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <div className="pp-controls">
            <div className="pp-controls__row">
              <div className="pp-search">
                <MagnifyingGlass
                  size={18}
                  weight="bold"
                  className="pp-search__icon"
                  aria-hidden="true"
                />
                <label htmlFor="exam-search" className="portal-sr-only">
                  Tìm kiếm kỳ thi
                </label>
                <input
                  id="exam-search"
                  type="search"
                  className="pp-search__input"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="Tìm theo tên kỳ thi, mã ca thi, loại chứng chỉ hoặc địa điểm..."
                />
              </div>
              <button type="button" className="pp-reset-btn" onClick={handleReset}>
                <ArrowCounterClockwise size={15} weight="bold" aria-hidden="true" />
                <span>Làm mới</span>
              </button>
            </div>

            <div
              className="portal-filter-bar"
              role="group"
              aria-label="Lọc kỳ thi theo trạng thái đăng ký"
              style={{ marginBottom: 0 }}
            >
              {STATUS_FILTER_OPTIONS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={statusFilter === option.value}
                  className={`portal-filter-btn${statusFilter === option.value ? ' is-active' : ''}`}
                  onClick={() => setStatusFilter(option.value)}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </div>

          <div className="pp-toolbar">
            <span className="pp-toolbar__count">
              Hiển thị <strong>{filteredExams.length}</strong> kỳ thi phù hợp
            </span>
            <span className="pp-toolbar__page">Trang 1/1</span>
          </div>

          {filteredExams.length > 0 ? (
            <div className="pp-grid-3">
              {filteredExams.map((exam) => {
                const badgeClass = getExamStatusBadgeClass(exam.registrationStatus);
                return (
                  <article key={exam.id} className="portal-exam-card">
                    <div className="portal-exam-card__media">
                      <img src={exam.thumbnailUrl} alt={exam.title} />
                      <span className={badgeClass}>
                        {EXAM_STATUS_LABELS[exam.registrationStatus]}
                      </span>
                    </div>

                    <div className="portal-exam-card__body">
                      <div className="portal-exam-card__meta">
                        <span className="portal-mono-code">{exam.scheduleCode}</span>
                        <span>
                          <CalendarBlank size={14} weight="bold" aria-hidden="true" />
                          {exam.eventDate}
                        </span>
                      </div>

                      <h2 className="portal-exam-card__title">
                        <PortalSmartLink href={`/exams/${exam.slug}`}>{exam.title}</PortalSmartLink>
                      </h2>
                      <p className="portal-exam-card__desc">{exam.summary}</p>

                      <div className="portal-exam-card__info">
                        <span>
                          <Clock size={14} weight="bold" aria-hidden="true" />
                          {exam.timeSlot}
                        </span>
                        <span>
                          <MapPin size={14} weight="bold" aria-hidden="true" />
                          {exam.location}
                        </span>
                      </div>

                      <div className="pp-card-foot">
                        <span className="pp-deadline">Hạn ĐK: {exam.registrationDeadline}</span>
                        <PortalSmartLink
                          href={`/exams/${exam.slug}`}
                          className="portal-inline-link"
                        >
                          <span>Chi tiết</span>
                          <ArrowRight size={14} weight="bold" aria-hidden="true" />
                        </PortalSmartLink>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          ) : (
            <div className="pp-empty">
              <div className="pp-empty__icon" aria-hidden="true">
                <CalendarBlank size={28} weight="bold" />
              </div>
              <h2 className="pp-empty__title">Không tìm thấy kỳ thi phù hợp</h2>
              <p className="pp-empty__desc">
                Hãy thử thay đổi từ khóa tìm kiếm hoặc chọn lại bộ lọc trạng thái đăng ký.
              </p>
              <button
                type="button"
                className="portal-btn portal-btn--primary"
                onClick={handleReset}
              >
                <ArrowCounterClockwise size={15} weight="bold" aria-hidden="true" />
                <span>Đặt lại bộ lọc</span>
              </button>
            </div>
          )}
        </div>
      </section>
    </>
  );
}
