import { CaretLeft, CaretRight } from '@phosphor-icons/react';

export interface PortalPaginationProps {
  currentPage: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  ariaLabel?: string;
}

export function PortalPagination({
  currentPage,
  totalPages,
  onPageChange,
  ariaLabel = 'Phân trang',
}: PortalPaginationProps) {
  if (totalPages <= 1) return null;

  const pages = Array.from({ length: totalPages }, (_, index) => index + 1);

  return (
    <nav className="pp-pagination" aria-label={ariaLabel}>
      <button
        type="button"
        className="pp-pagination__btn"
        onClick={() => onPageChange(currentPage - 1)}
        disabled={currentPage <= 1}
        aria-label="Trang trước"
      >
        <CaretLeft size={16} weight="bold" aria-hidden="true" />
      </button>

      {pages.map((page) => {
        const isActive = page === currentPage;
        return (
          <button
            key={page}
            type="button"
            className={`pp-pagination__btn${isActive ? ' is-active' : ''}`}
            onClick={() => onPageChange(page)}
            aria-current={isActive ? 'page' : undefined}
            aria-label={`Trang ${page}`}
          >
            {String(page).padStart(2, '0')}
          </button>
        );
      })}

      <button
        type="button"
        className="pp-pagination__btn"
        onClick={() => onPageChange(currentPage + 1)}
        disabled={currentPage >= totalPages}
        aria-label="Trang sau"
      >
        <CaretRight size={16} weight="bold" aria-hidden="true" />
      </button>
    </nav>
  );
}
