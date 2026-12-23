# Task Information

- **Task ID:** `PORTAL01`
- **Task Name:** Xây dựng đầy đủ các trang nội dung công khai trên thanh điều hướng cổng thông tin IFBBPRO
- **Assignee:** Nhóm phát triển IFBBPRO
- **Branch:** `feat/PORTAL01-public-nav-pages` → `develop`
- **Worktree:** Không dùng
- **Status:** In Review
- **Last Updated:** `2026-12-23`

## 1. Objective

Hoàn thiện hệ thống trang con công khai gắn với toàn bộ liên kết điều hướng trên cổng thông tin **Trung tâm Ngoại ngữ IFBBPRO**, đồng bộ giao diện phẳng sắc nét theo `portal.css` (`border-radius: 5px`, `box-shadow: none`, bảng màu `#0D5EF4` / `#0B1933` / `#EA580C`), hỗ trợ điều hướng SPA mượt mà bằng React Router từ cả Header, Mega Menu, Mobile Quickbar, Mobile Drawer, Footer, Floating Support Bar và các CTA trên Trang chủ.

## 2. Scope

- **Trong phạm vi (`PORTAL01`):**
  - Bổ sung bộ route công khai mới: `/exams`, `/exams/:slug`, `/courses`, `/courses/:slug`, `/documents`, `/news`, `/news/:slug`, `/about`, `/support`, `/contact`.
  - Sử dụng dữ liệu tĩnh chuẩn thương hiệu **IFBBPRO** (Option 1 — không kết nối backend hay database trong task này; sẵn sàng mở rộng kết nối API ở task sau).
  - Loại bỏ hoàn toàn mọi tham chiếu thương hiệu/dữ liệu/URL bên ngoài (chỉ dùng thông tin từ `BRAND_CONTACT` và ảnh cục bộ trong `/images/*.jpg`).
  - Xây dựng stylesheet chuyên biệt `src/layouts/static/styles/portal-pages.css` tương thích responsive trên `360px` / `768px` / `1280px`.
  - Cập nhật toàn bộ liên kết nội bộ dùng `PortalSmartLink` và giữ nguyên logic xác thực/slot của `StaticLayout`, `StaticHeader`, `PortalShellPage`.
- **Ngoài phạm vi:**
  - Không thay đổi backend (`backend-py/`), database (`docs/database/`), `package.json`, `src/features/*` hay `src/shared/services/*`.
  - Không nhúng bản đồ bên ngoài, không gọi `fetch` trực tiếp từ UI component.
  - Các route hiện có (`/`, `/static`, `/login`, `/403`, `/architecture`, `/admin`, `/staff`, `/teacher`, `/student`) giữ nguyên hành vi.

## 3. Dependencies

- Bộ design token và class nền trong `src/layouts/static/styles/portal.css`.
- Cấu hình route trong `src/shared/constants/routes.ts` và `src/app/router.tsx`.
- Dữ liệu tĩnh trong `src/layouts/static/data/portalData.ts` và `src/layouts/static/data/portalPagesData.ts`.
- Thư viện `@phosphor-icons/react` và `react-router-dom` đã có trong `package.json`.

## 4. Planned Files

- **Routes & Data (đã chuẩn bị sẵn trên nhánh):**
  - `src/shared/constants/routes.ts`
  - `src/layouts/static/data/portalData.ts`
  - `src/layouts/static/data/portalPagesData.ts`
- **Shell, Reusable Components & Homepage Sections:**
  - `src/layouts/static/StaticLayout.tsx`
  - `src/layouts/static/index.ts`
  - `src/layouts/static/components/PortalSmartLink.tsx`
  - `src/layouts/static/components/PortalBreadcrumb.tsx`
  - `src/layouts/static/components/PortalPageHero.tsx`
  - `src/layouts/static/components/PortalPagination.tsx`
  - `src/layouts/static/components/StaticHeader.tsx`
  - `src/layouts/static/components/StaticTopBar.tsx`
  - `src/layouts/static/components/StaticFooter.tsx`
  - `src/layouts/static/components/FloatingSupportBar.tsx`
  - `src/layouts/static/sections/HeroAndPromoSection.tsx`
  - `src/layouts/static/sections/ProgramsAndAboutSection.tsx`
  - `src/layouts/static/sections/FeaturedCoursesSection.tsx`
  - `src/layouts/static/sections/TrustAndGallerySection.tsx`
  - `src/layouts/static/sections/SupportAndExamsSection.tsx`
  - `src/layouts/static/sections/ContactNewsAndCtaSection.tsx`
- **Portal Inner Views (10 view):**
  - `src/layouts/static/views/ExamsPortalView.tsx`
  - `src/layouts/static/views/ExamDetailPortalView.tsx`
  - `src/layouts/static/views/CoursesPortalView.tsx`
  - `src/layouts/static/views/CourseDetailPortalView.tsx`
  - `src/layouts/static/views/DocumentsPortalView.tsx`
  - `src/layouts/static/views/NewsPortalView.tsx`
  - `src/layouts/static/views/NewsDetailPortalView.tsx`
  - `src/layouts/static/views/AboutPortalView.tsx`
  - `src/layouts/static/views/SupportPortalView.tsx`
  - `src/layouts/static/views/ContactPortalView.tsx`
- **Route Pages & Router:**
  - `src/pages/ExamsPage.tsx`
  - `src/pages/ExamDetailPage.tsx`
  - `src/pages/CoursesPage.tsx`
  - `src/pages/CourseDetailPage.tsx`
  - `src/pages/DocumentsPage.tsx`
  - `src/pages/NewsPage.tsx`
  - `src/pages/NewsDetailPage.tsx`
  - `src/pages/AboutPage.tsx`
  - `src/pages/SupportPage.tsx`
  - `src/pages/ContactPage.tsx`
  - `src/app/router.tsx`
- **Stylesheet & Documentation:**
  - `src/layouts/static/styles/portal.css`
  - `src/layouts/static/styles/portal-pages.css`
  - `docs/tasks/PORTAL01-public-nav-pages.md`

## 5. Implementation

- **Kiến trúc UI & Điều hướng:**
  - Tách `PortalSmartLink` tự động chọn `<Link>` cho đường dẫn nội bộ (`/…`) và `<a>` cho liên kết giao thức (`tel:`, `mailto:`).
  - `StaticLayout` nạp `portal-pages.css` ngay sau `portal.css` và xử lý tự động cuộn về đầu trang hoặc phần tử `#hash` khi chuyển route.
  - `StaticHeader` tô sáng mục đang active dựa trên `useLocation().pathname` (`.is-active` kèm `aria-current="page"`).
- **Tái sử dụng component trang con:**
  - `PortalBreadcrumb`: đường dẫn phân cấp với `tone="light" | "dark"`.
  - `PortalPageHero`: hỗ trợ 2 biến thể `blue` (gradient học thuật phẳng) và `soft` (nền xanh nhạt viền crisp `1px`), kèm `stats`, `actions`, `breadcrumbItems`, `aside`.
  - `PortalPagination`: phân trang đánh số `01`, `02`, ... có nút trước/sau và tự ẩn khi `totalPages <= 1`.
- **10 trang con nghiệp vụ công khai (dữ liệu tĩnh):**
  - **Lịch thi (`/exams`, `/exams/:slug`):** Lọc theo trạng thái & tìm kiếm từ khóa, trang chi tiết gồm 3 thẻ thông tin, mục mô tả có cấu trúc, checklist và sidebar hỗ trợ.
  - **Khóa học (`/courses`, `/courses/:slug`):** Đồng bộ tham số `?group=`, lọc tình trạng/sắp xếp, xem ưu đãi học phí, danh sách lớp đang mở và tài liệu liên quan.
  - **Tài liệu (`/documents`):** Tìm kiếm, lọc theo 6 danh mục, xem thẻ tài liệu kèm modal xem trước ở chế độ tĩnh (sẵn sàng nối API tải về).
  - **Tin tức (`/news`, `/news/:slug`):** Đồng bộ tham số `?category=`, phân trang 6 bài/trang, bài chi tiết kèm nút sao chép liên kết chia sẻ và tin liên quan.
  - **Giới thiệu (`/about`):** 3 trụ cột đào tạo, không gian học tập, 4 chỉ số nổi bật, đội ngũ giảng viên và tin tức mới.
  - **Hỗ trợ (`/support`):** 4 kênh hỗ trợ, quy trình 3 bước, FAQ tìm kiếm/lọc danh mục và accordion chuẩn `aria-expanded`.
  - **Liên hệ (`/contact`):** Wizard đăng ký tư vấn 3 bước có validate thông tin cá nhân/email/SĐT Việt Nam, bảng xác nhận, thông tin 2 cơ sở IFBBPRO (không nhúng bản đồ bên ngoài) và 4 thẻ liên hệ nhanh.
- **Stylesheet `portal-pages.css`:**
  - Hệ thống class `.pp-*` phủ đầy đủ bố cục trang con, đảm bảo `border-radius: var(--portal-radius)` (`5px`), `box-shadow: none`, `:focus-visible` rõ nét và không tràn ngang ở `360px` / `768px` / `1280px` qua 3 breakpoint (`1024px`, `768px`, `540px`).
- **Bản vá sau kiểm tra vòng 1 & visual QA vòng 2:**
  - `StaticHeader.tsx`: bổ sung class `is-route-active` cho liên kết active trong mobile drawer (khớp `.portal-mobile-drawer__link.is-route-active`).
  - `portalPagesData.ts`: chuẩn hóa định dạng bằng Prettier.
  - `PortalPageHero.tsx`: đảo `breadcrumbTone` thành `variant === 'blue' ? 'light' : 'dark'` để đồng nhất tương phản với `.pp-breadcrumb--light` / `.pp-breadcrumb--dark`.
  - `PortalBreadcrumb.tsx`: bổ sung class `pp-breadcrumb__current` trên phần tử trang hiện tại và `pp-breadcrumb__sep` trên icon phân cách `<CaretRight />`.
  - `ExamDetailPortalView.tsx`, `CourseDetailPortalView.tsx`, `NewsDetailPortalView.tsx`: truyền `tone="dark"` cho toàn bộ 6 vị trí `<PortalBreadcrumb>` trên nền sáng.
  - `ContactPortalView.tsx`: gắn `key="wizard-next"` (`type="button"`) và `key="wizard-submit"` (`type="submit"`) để tránh React tái sử dụng nút DOM khiến bước chuyển từ Bước 2 sang Bước 3 tự kích hoạt submit form.

## 6. Changed Files

- **Stylesheet & Docs (phần phụ trách `styles-docs`):**
  - `src/layouts/static/styles/portal.css` (cập nhật) bổ sung kiểu hiển thị cho banner trượt trên trang chủ và hỗ trợ tùy chọn giảm chuyển động.
  - `src/layouts/static/styles/portal-pages.css` (mới): Stylesheet phẳng đồng bộ `portal.css` cho toàn bộ 10 trang con, component `.pp-*`, pagination, modal, wizard và trạng thái active nav.
  - `docs/tasks/PORTAL01-public-nav-pages.md` (mới): Hồ sơ task theo `TASK-TEMPLATE.md`.
- **Các file song song khác trong task (chi tiết theo báo cáo bàn giao từng nhóm):**
  - `src/shared/constants/routes.ts`, `src/layouts/static/data/portalData.ts`, `src/layouts/static/data/portalPagesData.ts`.
  - `src/layouts/static/StaticLayout.tsx`, `src/layouts/static/index.ts`, 4 component mới và 4 component shell cập nhật, 6 section trang chủ.
  - 10 view trong `src/layouts/static/views/`, 10 page wrapper trong `src/pages/` và `src/app/router.tsx`.

## 7. API & Data Changes

- Không thay đổi API Backend hay schema cơ sở dữ liệu.
- Bổ sung hằng số route trong `src/shared/constants/routes.ts`: `EXAMS`, `COURSES`, `DOCUMENTS`, `NEWS`, `ABOUT`, `SUPPORT`, `CONTACT`.
- Bổ sung `slug` cho `PortalCourseItem` và `ExamScheduleItem`, cùng bộ dữ liệu tĩnh mở rộng tại `src/layouts/static/data/portalPagesData.ts`.
- Form tư vấn 3 bước ở `/contact` và modal tài liệu ở `/documents` hoạt động ở chế độ tĩnh (sẵn sàng gắn API Backend `consultation_requests` và endpoint tải tài liệu trong các task sau).

## 8. Testing

Ngày 23/12/2026, trước khi đẩy nhánh, `npm run typecheck`, `npm run lint`, `npm run format:check` và `npm run build` đều trả về mã `0`. Vite cảnh báo gói JavaScript chính đạt 935,47 kB sau khi rút gọn, vượt ngưỡng 500 kB.

> Đã hoàn tất kiểm tra tự động vòng 2 bởi **verifier** (mọi quality gate đều đạt exit code `0`).

- [x] Audit thương hiệu & an toàn (`Select-String` xác nhận 0 từ khóa bị cấm, 0 URL ngoài trong mã nguồn, 6/6 `/images/*.jpg` tồn tại trong `public/images/`).
- [x] Đối chiếu nhất quán giữa class `.pp-*` (118/118 class tĩnh + các modifier động) trong TSX và `portal-pages.css`.
- [x] Kiểm tra không còn liên kết anchor chết (`#student-feedback` và `#consultation-form` đều có đích thực tế).
- [x] `npm run typecheck` (exit code `0`).
- [x] `npm run lint` (exit code `0`).
- [x] `npm run format:check` (exit code `0`, `All matched files use Prettier code style!`).
- [x] `npm run build` (exit code `0`, `index-BclM_qPU.css` 130.14 kB, `index-Bv_XjSlM.js` 834.26 kB; cảnh báo chunk >500 kB không chặn build).
- [x] Smoke check preview HTTP `200` với `<div id="root">` trên toàn bộ 11 route công khai (`/`, `/exams`, `/exams/thi-thu-ielts-academic-4-ky-nang-thang-12`, `/courses`, `/courses/ielts-academic-55-65`, `/documents`, `/news`, `/news/khai-giang-ielts-toeic-dot-cuoi-thang-12`, `/about`, `/support`, `/contact`).
- [x] Kiểm chứng mã nguồn các bản vá vòng 2: tương phản breadcrumb trên `PortalPageHero` và 3 trang chi tiết, class `.pp-breadcrumb__current` / `.pp-breadcrumb__sep`, nút wizard Bước 2/3 có `key` tách biệt ở `ContactPortalView`, liên kết tiêu đề bài viết ở `NewsPortalView`.
- [ ] Kiểm tra trực quan cuối cùng trên trình duyệt sau bản vá vòng 2 (responsive `360px`/`768px`/`1280px`, focus bàn phím, bộ lọc, phân trang, modal, accordion FAQ và wizard 3 bước).

## 9. Known Issues

- Form tư vấn 3 bước (`/contact`) và nút tải tài liệu (`/documents`) hiện chạy ở chế độ xem trước dữ liệu tĩnh, chưa gửi dữ liệu lên Backend/MySQL.

## 10. Handover

- PR cần trỏ nhánh đích `develop` (không commit/merge trực tiếp vào `main`).
- Reviewer xác nhận kết quả chạy các quality gate, không có chỉnh sửa ngoài phạm vi (`backend-py/`, `docs/database/`, `package.json`, `src/features/*`) và không có tham chiếu thương hiệu/URL bên ngoài.
