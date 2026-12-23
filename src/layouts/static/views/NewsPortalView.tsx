import { useMemo, useState } from 'react';
import {
  ArrowCounterClockwise,
  ArrowRight,
  CalendarBlank,
  MagnifyingGlass,
  Newspaper,
} from '@phosphor-icons/react';
import { useSearchParams } from 'react-router-dom';
import { PortalPageHero } from '@/layouts/static/components/PortalPageHero';
import { PortalPagination } from '@/layouts/static/components/PortalPagination';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import type { AnnouncementItem } from '@/layouts/static/data/portalData';
import { PORTAL_NEWS } from '@/layouts/static/data/portalPagesData';

type NewsCategoryFilter = 'all' | AnnouncementItem['category'];

const CATEGORY_OPTIONS: readonly { value: NewsCategoryFilter; label: string }[] = [
  { value: 'all', label: 'Tất cả' },
  { value: 'khai_giang', label: 'Khai giảng' },
  { value: 'ky_thi', label: 'Kỳ thi' },
  { value: 'uu_dai', label: 'Ưu đãi' },
  { value: 'hoc_vu', label: 'Học vụ' },
];

const ITEMS_PER_PAGE = 6;

function resolveCategoryParam(value: string | null): NewsCategoryFilter {
  const matched = CATEGORY_OPTIONS.find((option) => option.value === value);
  return matched ? matched.value : 'all';
}

export function NewsPortalView() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [searchQuery, setSearchQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);

  const selectedCategory = resolveCategoryParam(searchParams.get('category'));
  const featuredCount = useMemo(
    () => PORTAL_NEWS.filter((article) => article.isFeatured).length,
    [],
  );

  const filteredNews = useMemo(() => {
    const normalizedQuery = searchQuery.trim().toLowerCase();

    return PORTAL_NEWS.filter((article) => {
      if (selectedCategory !== 'all' && article.category !== selectedCategory) {
        return false;
      }
      if (!normalizedQuery) {
        return true;
      }
      return (
        article.title.toLowerCase().includes(normalizedQuery) ||
        article.excerpt.toLowerCase().includes(normalizedQuery) ||
        article.categoryLabel.toLowerCase().includes(normalizedQuery) ||
        article.author.toLowerCase().includes(normalizedQuery)
      );
    });
  }, [searchQuery, selectedCategory]);

  const totalPages = Math.max(1, Math.ceil(filteredNews.length / ITEMS_PER_PAGE));
  const safePage = Math.min(currentPage, totalPages);
  const paginatedNews = useMemo(() => {
    const startIndex = (safePage - 1) * ITEMS_PER_PAGE;
    return filteredNews.slice(startIndex, startIndex + ITEMS_PER_PAGE);
  }, [filteredNews, safePage]);

  const handleCategoryChange = (category: NewsCategoryFilter) => {
    const nextParams = new URLSearchParams(searchParams);
    if (category === 'all') {
      nextParams.delete('category');
    } else {
      nextParams.set('category', category);
    }
    setSearchParams(nextParams, { replace: true });
    setCurrentPage(1);
  };

  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
    setCurrentPage(1);
  };

  const handleReset = () => {
    setSearchQuery('');
    setCurrentPage(1);
    const nextParams = new URLSearchParams(searchParams);
    nextParams.delete('category');
    setSearchParams(nextParams, { replace: true });
  };

  return (
    <>
      <PortalPageHero
        variant="blue"
        eyebrow="THÔNG BÁO & TIN TỨC"
        title="Thông báo học vụ, lịch khai giảng & ưu đãi"
        subtitle="Cập nhật mới nhất về các đợt khai giảng, quy trình phòng thi, chính sách học bổng và hoạt động câu lạc bộ tại IFBBPRO."
        breadcrumbItems={[{ label: 'Trang chủ', href: '/' }, { label: 'Tin tức' }]}
        stats={[
          { label: 'Tổng bài viết', value: PORTAL_NEWS.length },
          { label: 'Chủ đề', value: CATEGORY_OPTIONS.length - 1 },
          { label: 'Nổi bật', value: featuredCount },
        ]}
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
                <label htmlFor="news-search" className="portal-sr-only">
                  Tìm kiếm bài viết
                </label>
                <input
                  id="news-search"
                  type="search"
                  className="pp-search__input"
                  value={searchQuery}
                  onChange={(event) => handleSearchChange(event.target.value)}
                  placeholder="Tìm bài viết theo tiêu đề, chủ đề hoặc đơn vị đăng tải..."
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
              aria-label="Lọc tin tức theo chuyên mục"
              style={{ marginBottom: 0 }}
            >
              {CATEGORY_OPTIONS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={selectedCategory === option.value}
                  className={`portal-filter-btn${
                    selectedCategory === option.value ? ' is-active' : ''
                  }`}
                  onClick={() => handleCategoryChange(option.value)}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </div>

          <div className="pp-toolbar">
            <span className="pp-toolbar__count">
              Hiển thị <strong>{filteredNews.length}</strong> bài viết phù hợp
            </span>
            <span className="pp-toolbar__page">
              Trang {safePage}/{totalPages}
            </span>
          </div>

          {paginatedNews.length > 0 ? (
            <>
              <div className="pp-grid-3">
                {paginatedNews.map((article) => (
                  <article key={article.id} className="portal-news-card">
                    <div className="portal-news-card__media">
                      <img src={article.thumbnailUrl} alt={article.title} />
                      <span className="portal-news-card__cat">{article.categoryLabel}</span>
                      <span className="pp-news-date-badge">
                        <CalendarBlank size={12} weight="bold" aria-hidden="true" />{' '}
                        {article.publishedAt}
                      </span>
                    </div>

                    <div className="portal-news-card__body">
                      <h2 className="portal-news-card__title">
                        <PortalSmartLink href={`/news/${article.slug}`}>
                          {article.title}
                        </PortalSmartLink>
                      </h2>
                      <p className="portal-news-card__desc">{article.excerpt}</p>

                      <PortalSmartLink
                        href={`/news/${article.slug}`}
                        className="portal-inline-link"
                      >
                        <span>Đọc chi tiết</span>
                        <ArrowRight size={14} weight="bold" aria-hidden="true" />
                      </PortalSmartLink>
                    </div>
                  </article>
                ))}
              </div>

              <PortalPagination
                currentPage={safePage}
                totalPages={totalPages}
                onPageChange={(page) => {
                  setCurrentPage(page);
                  window.scrollTo({ top: 0, behavior: 'smooth' });
                }}
                ariaLabel="Phân trang tin tức"
              />
            </>
          ) : (
            <div className="pp-empty">
              <div className="pp-empty__icon" aria-hidden="true">
                <Newspaper size={28} weight="bold" />
              </div>
              <h2 className="pp-empty__title">Không tìm thấy bài viết phù hợp</h2>
              <p className="pp-empty__desc">
                Vui lòng thử từ khóa khác hoặc chuyển về chuyên mục Tất cả để xem toàn bộ thông báo.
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
