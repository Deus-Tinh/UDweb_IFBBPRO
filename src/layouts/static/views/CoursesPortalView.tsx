import { useMemo, useState } from 'react';
import {
  ArrowCounterClockwise,
  CalendarBlank,
  Clock,
  MagnifyingGlass,
  UsersThree,
} from '@phosphor-icons/react';
import { useSearchParams } from 'react-router-dom';
import { PortalPageHero } from '@/layouts/static/components/PortalPageHero';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { TUITION_DISCOUNT_TIERS, formatVnd } from '@/layouts/static/data/portalData';
import { PORTAL_COURSES } from '@/layouts/static/data/portalPagesData';

const LANGUAGE_GROUPS = [
  'Tất cả',
  'IELTS',
  'TOEIC',
  'VSTEP',
  'Giao tiếp',
  'Tiếng Nhật',
  'Tiếng Hàn',
  'Tiếng Trung',
  'Tiếng Đức',
] as const;

type StatusFilter = 'all' | 'open' | 'upcoming';
type SortOption = 'updated' | 'name_asc' | 'fee_asc' | 'fee_desc';

const SORT_LABELS: Record<SortOption, string> = {
  updated: 'Mới cập nhật',
  name_asc: 'Tên A-Z',
  fee_asc: 'Học phí tăng dần',
  fee_desc: 'Học phí giảm dần',
};

function parseDateScore(dateStr: string): number {
  const parts = dateStr.split('/').map(Number);
  if (parts.length !== 3 || parts.some((num) => Number.isNaN(num))) {
    return 0;
  }
  const [day, month, year] = parts;
  return year * 10000 + month * 100 + day;
}

function resolveGroupParam(value: string | null): string {
  if (!value) {
    return 'Tất cả';
  }
  const matched = LANGUAGE_GROUPS.find((group) => group.toLowerCase() === value.toLowerCase());
  return matched ?? 'Tất cả';
}

export function CoursesPortalView() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');
  const [sortBy, setSortBy] = useState<SortOption>('updated');

  const selectedGroup = resolveGroupParam(searchParams.get('group'));

  const handleGroupChange = (group: string) => {
    const nextParams = new URLSearchParams(searchParams);
    if (group === 'Tất cả') {
      nextParams.delete('group');
    } else {
      nextParams.set('group', group);
    }
    setSearchParams(nextParams, { replace: true });
  };

  const filteredCourses = useMemo(() => {
    const normalizedQuery = searchQuery.trim().toLowerCase();

    const list = PORTAL_COURSES.filter((course) => {
      if (selectedGroup !== 'Tất cả' && course.languageGroup !== selectedGroup) {
        return false;
      }
      if (statusFilter !== 'all' && course.enrollmentStatus !== statusFilter) {
        return false;
      }
      if (!normalizedQuery) {
        return true;
      }
      return (
        course.title.toLowerCase().includes(normalizedQuery) ||
        course.courseCode.toLowerCase().includes(normalizedQuery) ||
        course.languageGroup.toLowerCase().includes(normalizedQuery) ||
        course.levelLabel.toLowerCase().includes(normalizedQuery) ||
        course.summary.toLowerCase().includes(normalizedQuery)
      );
    });

    return [...list].sort((a, b) => {
      if (sortBy === 'name_asc') {
        return a.title.localeCompare(b.title, 'vi');
      }
      if (sortBy === 'fee_asc') {
        return a.promoFee - b.promoFee;
      }
      if (sortBy === 'fee_desc') {
        return b.promoFee - a.promoFee;
      }
      return parseDateScore(b.updatedAt) - parseDateScore(a.updatedAt);
    });
  }, [searchQuery, selectedGroup, statusFilter, sortBy]);

  const averageFee = useMemo(() => {
    if (filteredCourses.length === 0) {
      return 0;
    }
    const total = filteredCourses.reduce((sum, course) => sum + course.promoFee, 0);
    return Math.round(total / filteredCourses.length);
  }, [filteredCourses]);

  const topThreeTiers = TUITION_DISCOUNT_TIERS.slice(0, 3);

  const handleReset = () => {
    setSearchQuery('');
    setStatusFilter('all');
    setSortBy('updated');
    const nextParams = new URLSearchParams(searchParams);
    nextParams.delete('group');
    setSearchParams(nextParams, { replace: true });
  };

  return (
    <>
      <PortalPageHero
        variant="soft"
        eyebrow="DANH MỤC KHÓA HỌC"
        title="Khóa học ngoại ngữ đang mở tuyển sinh"
        subtitle="Lộ trình đào tạo IELTS, TOEIC, VSTEP, Giao tiếp, Tiếng Nhật, Hàn, Trung và Đức với sĩ số lớp nhỏ, học phí minh bạch và nhiều lịch khai giảng linh hoạt."
        breadcrumbItems={[{ label: 'Trang chủ', href: '/' }, { label: 'Khóa học' }]}
        stats={[
          { label: 'Tổng khóa học', value: PORTAL_COURSES.length },
          { label: 'Hiển thị', value: filteredCourses.length },
          { label: 'Học phí trung bình', value: formatVnd(averageFee) },
        ]}
      />

      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <div className="pp-controls">
            <div className="pp-controls__grid">
              <div className="pp-search">
                <MagnifyingGlass
                  size={18}
                  weight="bold"
                  className="pp-search__icon"
                  aria-hidden="true"
                />
                <label htmlFor="course-search" className="portal-sr-only">
                  Tìm khóa học
                </label>
                <input
                  id="course-search"
                  type="search"
                  className="pp-search__input"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="Tìm khóa học theo tên, mã khóa hoặc trình độ..."
                />
              </div>

              <div>
                <label htmlFor="course-status" className="portal-sr-only">
                  Tình trạng tuyển sinh
                </label>
                <select
                  id="course-status"
                  className="pp-select"
                  value={statusFilter}
                  onChange={(event) => setStatusFilter(event.target.value as StatusFilter)}
                >
                  <option value="all">Tình trạng: Tất cả</option>
                  <option value="open">Đang tuyển sinh</option>
                  <option value="upcoming">Sắp khai giảng</option>
                </select>
              </div>

              <div>
                <label htmlFor="course-sort" className="portal-sr-only">
                  Sắp xếp khóa học
                </label>
                <select
                  id="course-sort"
                  className="pp-select"
                  value={sortBy}
                  onChange={(event) => setSortBy(event.target.value as SortOption)}
                >
                  <option value="updated">Sắp xếp: Mới cập nhật</option>
                  <option value="name_asc">Tên A-Z</option>
                  <option value="fee_asc">Học phí tăng dần</option>
                  <option value="fee_desc">Học phí giảm dần</option>
                </select>
              </div>
            </div>

            <div className="pp-controls__row">
              <div
                className="portal-filter-bar"
                role="group"
                aria-label="Lọc khóa học theo nhóm ngôn ngữ"
                style={{ marginBottom: 0 }}
              >
                {LANGUAGE_GROUPS.map((group) => (
                  <button
                    key={group}
                    type="button"
                    aria-pressed={selectedGroup === group}
                    className={`portal-filter-btn${selectedGroup === group ? ' is-active' : ''}`}
                    onClick={() => handleGroupChange(group)}
                  >
                    {group}
                  </button>
                ))}
              </div>

              <button type="button" className="pp-reset-btn" onClick={handleReset}>
                <ArrowCounterClockwise size={15} weight="bold" aria-hidden="true" />
                <span>LÀM MỚI</span>
              </button>
            </div>
          </div>

          <div className="pp-toolbar">
            <span className="pp-toolbar__count">
              Hiển thị <strong>{filteredCourses.length}</strong> khóa học phù hợp
            </span>
            <span className="pp-toolbar__page">Sắp xếp: {SORT_LABELS[sortBy]}</span>
          </div>

          {filteredCourses.length > 0 ? (
            <>
              <div className="pp-grid-3">
                {filteredCourses.map((course) => (
                  <article key={course.id} className="portal-course-card">
                    <div className="portal-course-card__media">
                      <img src={course.thumbnailUrl} alt={course.title} />
                      <span
                        className={`portal-status-badge${
                          course.enrollmentStatus === 'open'
                            ? ' portal-status-badge--open'
                            : ' portal-status-badge--upcoming'
                        }`}
                      >
                        {course.enrollmentStatus === 'open' ? 'Đang tuyển sinh' : 'Sắp khai giảng'}
                      </span>
                      {course.discountPercent > 0 && (
                        <span className="portal-discount-badge">-{course.discountPercent}%</span>
                      )}
                    </div>

                    <div className="portal-course-card__body">
                      <div className="portal-course-card__meta">
                        <span className="portal-mono-code">{course.courseCode}</span>
                        <span>{course.levelLabel}</span>
                      </div>

                      <h2 className="portal-course-card__title">
                        <PortalSmartLink href={`/courses/${course.slug}`}>
                          {course.title}
                        </PortalSmartLink>
                      </h2>
                      <p className="portal-course-card__desc">{course.summary}</p>

                      <div className="portal-course-card__specs">
                        <span>
                          <Clock size={14} weight="bold" aria-hidden="true" />{' '}
                          {course.durationWeeks} tuần
                        </span>
                        <span>
                          <CalendarBlank size={14} weight="bold" aria-hidden="true" />{' '}
                          {course.sessionsCount} buổi
                        </span>
                      </div>

                      <div className="pp-course-cohort-tag">
                        <UsersThree size={14} weight="bold" aria-hidden="true" />
                        <span>Có {course.cohorts.length} lớp đang mở</span>
                      </div>

                      <div className="portal-course-card__price-row">
                        <span className="portal-course-card__price-old">
                          {formatVnd(course.originalFee)}
                        </span>
                        <strong className="portal-course-card__price-new">
                          {formatVnd(course.promoFee)}
                        </strong>
                      </div>

                      <div className="portal-course-card__actions">
                        <PortalSmartLink
                          href={`/courses/${course.slug}`}
                          className="portal-btn portal-btn--outline"
                        >
                          Chi tiết
                        </PortalSmartLink>
                        <PortalSmartLink
                          href={`/courses/${course.slug}`}
                          className="portal-btn portal-btn--primary"
                        >
                          Xem lớp
                        </PortalSmartLink>
                      </div>
                    </div>
                  </article>
                ))}
              </div>

              <div className="pp-course-tiers" aria-label="Ưu đãi học phí tham khảo">
                <div className="pp-course-tiers__head">
                  <h2 className="pp-course-tiers__title">Chính sách ưu đãi học phí nổi bật</h2>
                  <PortalSmartLink
                    href="/news?category=uu_dai"
                    className="portal-btn portal-btn--ghost-light"
                  >
                    Xem tất cả ưu đãi
                  </PortalSmartLink>
                </div>
                <div className="pp-course-tiers__grid">
                  {topThreeTiers.map((tier) => (
                    <div key={tier.label} className="portal-promo-tier">
                      <strong className="portal-promo-tier__rate">{tier.label}</strong>
                      <span className="portal-promo-tier__cond">{tier.condition}</span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <div className="pp-empty">
              <div className="pp-empty__icon" aria-hidden="true">
                <MagnifyingGlass size={28} weight="bold" />
              </div>
              <h2 className="pp-empty__title">Không tìm thấy khóa học phù hợp</h2>
              <p className="pp-empty__desc">
                Vui lòng thử từ khóa khác hoặc đặt lại bộ lọc nhóm ngôn ngữ và tình trạng tuyển
                sinh.
              </p>
              <button
                type="button"
                className="portal-btn portal-btn--primary"
                onClick={handleReset}
              >
                <ArrowCounterClockwise size={15} weight="bold" aria-hidden="true" />
                <span>LÀM MỚI</span>
              </button>
            </div>
          )}
        </div>
      </section>
    </>
  );
}
