import { useEffect, useMemo, useState } from 'react';
import {
  ArrowCounterClockwise,
  ArrowRight,
  DownloadSimple,
  FileText,
  MagnifyingGlass,
  X,
} from '@phosphor-icons/react';
import { PortalPageHero } from '@/layouts/static/components/PortalPageHero';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import type { DocumentCategory, PortalDocumentItem } from '@/layouts/static/data/portalPagesData';
import { PORTAL_DOCUMENTS } from '@/layouts/static/data/portalPagesData';

const DOCUMENT_CATEGORIES: readonly DocumentCategory[] = [
  'Tất cả',
  'IELTS',
  'TOEIC',
  'VSTEP',
  'Giao tiếp',
  'Nhật - Hàn - Trung',
  'Biểu mẫu học vụ',
];

function formatNumber(value: number): string {
  return new Intl.NumberFormat('vi-VN').format(value);
}

export function DocumentsPortalView() {
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<DocumentCategory>('Tất cả');
  const [selectedDoc, setSelectedDoc] = useState<PortalDocumentItem | null>(null);

  useEffect(() => {
    if (!selectedDoc) {
      return;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setSelectedDoc(null);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [selectedDoc]);

  const totalDownloads = useMemo(
    () => PORTAL_DOCUMENTS.reduce((sum, doc) => sum + doc.downloadsCount, 0),
    [],
  );

  const filteredDocuments = useMemo(() => {
    const normalizedQuery = searchQuery.trim().toLowerCase();

    return PORTAL_DOCUMENTS.filter((doc) => {
      if (selectedCategory !== 'Tất cả' && doc.category !== selectedCategory) {
        return false;
      }
      if (!normalizedQuery) {
        return true;
      }
      return (
        doc.title.toLowerCase().includes(normalizedQuery) ||
        doc.code.toLowerCase().includes(normalizedQuery) ||
        doc.category.toLowerCase().includes(normalizedQuery) ||
        doc.fileType.toLowerCase().includes(normalizedQuery) ||
        doc.description.toLowerCase().includes(normalizedQuery)
      );
    });
  }, [searchQuery, selectedCategory]);

  const handleReset = () => {
    setSearchQuery('');
    setSelectedCategory('Tất cả');
  };

  return (
    <>
      <PortalPageHero
        variant="blue"
        eyebrow="KHO TÀI LIỆU & BIỂU MẪU"
        title="Tài liệu ôn luyện & Biểu mẫu học vụ IFBBPRO"
        subtitle="Tổng hợp đề cương lộ trình, từ vựng trọng tâm, tài liệu luyện nghe và biểu mẫu hành chính phục vụ học tập tại trung tâm."
        breadcrumbItems={[{ label: 'Trang chủ', href: '/' }, { label: 'Tài liệu' }]}
        stats={[
          { label: 'Tổng tài liệu', value: PORTAL_DOCUMENTS.length },
          { label: 'Danh mục', value: DOCUMENT_CATEGORIES.length - 1 },
          { label: 'Lượt tải', value: formatNumber(totalDownloads) },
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
                <label htmlFor="document-search" className="portal-sr-only">
                  Tìm kiếm tài liệu
                </label>
                <input
                  id="document-search"
                  type="search"
                  className="pp-search__input"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="Tìm theo tên tài liệu, mã DOC, định dạng PDF/DOCX/MP3/ZIP..."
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
              aria-label="Lọc tài liệu theo danh mục"
              style={{ marginBottom: 0 }}
            >
              {DOCUMENT_CATEGORIES.map((category) => (
                <button
                  key={category}
                  type="button"
                  aria-pressed={selectedCategory === category}
                  className={`portal-filter-btn${selectedCategory === category ? ' is-active' : ''}`}
                  onClick={() => setSelectedCategory(category)}
                >
                  {category}
                </button>
              ))}
            </div>
          </div>

          <div className="pp-toolbar">
            <span className="pp-toolbar__count">
              Hiển thị <strong>{filteredDocuments.length}</strong> tài liệu phù hợp
            </span>
            <span className="pp-toolbar__page">Trang 1/1</span>
          </div>

          {filteredDocuments.length > 0 ? (
            <div className="pp-grid-3">
              {filteredDocuments.map((doc) => (
                <article key={doc.id} className="pp-doc-card">
                  <div className="pp-doc-card__media">
                    <img src={doc.thumbnailUrl} alt={doc.title} />
                    <div className="pp-doc-card__badges">
                      <span className="pp-doc-card__type">{doc.fileType}</span>
                      <span
                        className={`pp-doc-card__access pp-doc-card__access--${doc.accessLevel}`}
                      >
                        {doc.accessLevel === 'public' ? 'Công khai' : 'Học viên'}
                      </span>
                    </div>
                  </div>

                  <div className="pp-doc-card__body">
                    <span className="portal-mono-code">{doc.code}</span>
                    <h2 className="pp-doc-card__title">{doc.title}</h2>
                    <p className="pp-doc-card__desc">{doc.description}</p>

                    <div className="pp-doc-card__meta">
                      <span>{doc.sizeLabel}</span>
                      <span>
                        <DownloadSimple size={14} weight="bold" aria-hidden="true" />{' '}
                        {formatNumber(doc.downloadsCount)} lượt tải
                      </span>
                      <span>{doc.updatedAt}</span>
                    </div>

                    <div className="pp-doc-card__footer">
                      <button
                        type="button"
                        className="portal-btn portal-btn--primary portal-btn--full"
                        onClick={() => setSelectedDoc(doc)}
                      >
                        <FileText size={15} weight="bold" aria-hidden="true" />
                        <span>Xem thông tin tài liệu</span>
                      </button>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <div className="pp-empty">
              <div className="pp-empty__icon" aria-hidden="true">
                <FileText size={28} weight="bold" />
              </div>
              <h2 className="pp-empty__title">Không tìm thấy tài liệu phù hợp</h2>
              <p className="pp-empty__desc">
                Thử xóa bớt từ khóa hoặc chọn danh mục khác để xem toàn bộ tài liệu hiện có.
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

      {selectedDoc && (
        <div className="pp-modal-backdrop" role="presentation" onClick={() => setSelectedDoc(null)}>
          <div
            className="pp-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="document-modal-title"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="pp-modal__head">
              <h2 id="document-modal-title" className="pp-modal__title">
                {selectedDoc.title}
              </h2>
              <button
                type="button"
                className="pp-modal__close"
                aria-label="Đóng hộp thoại"
                onClick={() => setSelectedDoc(null)}
              >
                <X size={18} weight="bold" aria-hidden="true" />
              </button>
            </div>

            <div className="pp-modal__body">
              <div className="pp-modal__meta">
                <span>
                  Mã tài liệu: <strong className="portal-mono-code">{selectedDoc.code}</strong>
                </span>
                <span>
                  Danh mục: <strong>{selectedDoc.category}</strong>
                </span>
                <span>
                  Định dạng: <strong>{selectedDoc.fileType}</strong>
                </span>
                <span>
                  Dung lượng: <strong>{selectedDoc.sizeLabel}</strong>
                </span>
                <span>
                  Quyền truy cập:{' '}
                  <strong>
                    {selectedDoc.accessLevel === 'public' ? 'Công khai' : 'Học viên IFBBPRO'}
                  </strong>
                </span>
                <span>
                  Cập nhật: <strong>{selectedDoc.updatedAt}</strong>
                </span>
              </div>

              <p>{selectedDoc.description}</p>

              <div className="pp-summary-callout">
                <strong>Chế độ xem trước tĩnh</strong> — chức năng tải tệp trực tiếp sẽ được kết nối
                khi hoàn tất API lưu trữ backend. Vui lòng liên hệ bộ phận học vụ nếu bạn cần nhận
                bản đầy đủ ngay hôm nay.
              </div>
            </div>

            <div className="pp-modal__foot">
              <button
                type="button"
                className="portal-btn portal-btn--outline"
                onClick={() => setSelectedDoc(null)}
              >
                Đóng
              </button>
              <PortalSmartLink
                href="/contact#consultation-form"
                className="portal-btn portal-btn--primary"
                onClick={() => setSelectedDoc(null)}
              >
                <span>Liên hệ nhận tài liệu</span>
                <ArrowRight size={15} weight="bold" aria-hidden="true" />
              </PortalSmartLink>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
