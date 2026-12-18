# Task Information

- **Task ID:** `PT01` (liên quan `PT02`, `PT03`, `PT04`, `KT03`)
- **Task Name:** Hoàn thiện bộ tài liệu nền tảng theo Kế hoạch nhóm, bổ sung CI workflow và sửa lệch tài liệu
- **Assignee:** Nhóm phát triển IFBBPRO
- **Branch:** `docs/PT01-complete-project-docs-and-ci` → `develop`
- **Worktree:** Không dùng
- **Status:** In Review
- **Last Updated:** `2026-12-18`

## 1. Objective

Đồng bộ đầy đủ tài liệu phân tích, thiết kế, phân quyền, dữ liệu và kiểm thử từ Kế hoạch Google Sheets của nhóm vào repository `UDweb_IFBBPRO`, bổ sung GitHub Actions CI workflow tự động (`KT03`), hỗ trợ đồng bộ Backend XAMPP trên Linux/macOS, và khắc phục các điểm lỗi thời (doc drift) so với nhánh `develop`.

## 2. Scope

- **Trong phạm vi:** `docs/requirements/{SRS,RBAC-MATRIX}.md`, `docs/database/ERD.md`, `docs/testing/TEST-PLAN.md`, `docs/README.md`, `docs/architecture/DIRECTORY-MAP.md`, `docs/known-issues/KNOWN-ISSUES.md`, `docs/tasks/{AUTH01,AUTH02,PT01}*.md`, `README.md`, `.github/workflows/ci.yml`, `backend-php/{README.md,sync-to-xampp.sh}`.
- **Ngoài phạm vi:** Không thay đổi mã nguồn ứng dụng (`src/`, `backend-php/*.php`), không sửa `package.json`, không merge vào `main`.

## 3. Dependencies

- Kế hoạch nhóm Google Sheets (`TỔNG THỂ DỰ ÁN`, `LỘ TRÌNH`, `QUY TẮC & KIỂM THỬ`, `PHÂN QUYỀN`).
- Nhánh `develop` sau `AUTH01` (PR #2) và `AUTH02` (PR #3).

## 4. Planned Files

- `docs/requirements/SRS.md`
- `docs/requirements/RBAC-MATRIX.md`
- `docs/database/ERD.md`
- `docs/testing/TEST-PLAN.md`
- `.github/workflows/ci.yml`
- `backend-php/README.md`, `backend-php/sync-to-xampp.sh`
- `README.md`, `docs/README.md`, `docs/architecture/DIRECTORY-MAP.md`, `docs/known-issues/KNOWN-ISSUES.md`
- `docs/tasks/AUTH01-rbac-auth-xampp.md`, `docs/tasks/AUTH02-tuition-refund-validation.md`, `docs/tasks/PT01-complete-project-docs-and-ci.md`

## 5. Implementation

- Chuẩn hóa `SRS.md` với bảng ánh xạ Mã việc trên Plan ↔ 11 module `src/features/*`, đặc tả đầy đủ 8 nhóm chức năng (`HT`, `HS`, `TS`, `DT`, `LH`, `HP`, `KQ`, `QT`, `GV/HV/TB/CC`), lộ trình 8 bước và yêu cầu phi chức năng.
- Tạo `RBAC-MATRIX.md` đồng bộ đủ 11 nhóm nghiệp vụ từ tab `PHÂN QUYỀN`, đồng thời ghi rõ điểm cần chốt về phạm vi `admin` giữa Sheet và `AUTH01/02`.
- Tạo `ERD.md` với sơ đồ Mermaid cho 14 bảng hiện có trong `schema.sql`, từ điển dữ liệu, bảng lộ trình mở rộng CSDL theo Plan và quy ước migration.
- Tạo `TEST-PLAN.md` gồm 15 quy tắc nghiệp vụ trọng yếu, 18 ca kiểm thử `T01`–`T18`, `NT01`–`NT03`, `TK01`–`TK03` và cổng kiểm tra CI.
- Bổ sung `.github/workflows/ci.yml` kiểm tra tự động Frontend (`typecheck`, `lint`, `format:check`, `build`) và Backend (`php -l`).
- Bổ sung `backend-php/README.md` (hướng dẫn cấu trúc, chạy cục bộ, sao lưu/khôi phục MySQL) và `backend-php/sync-to-xampp.sh` cho Linux/macOS.
- Cập nhật lại `README.md`, `docs/README.md`, `DIRECTORY-MAP.md`, `KNOWN-ISSUES.md` và trạng thái `Done` cho `AUTH01`/`AUTH02`.

## 6. Changed Files

- Tạo mới: `docs/requirements/RBAC-MATRIX.md`, `docs/database/ERD.md`, `docs/testing/TEST-PLAN.md`, `.github/workflows/ci.yml`, `backend-php/README.md`, `backend-php/sync-to-xampp.sh`, `docs/tasks/PT01-complete-project-docs-and-ci.md`.
- Cập nhật: `docs/requirements/SRS.md`, `docs/README.md`, `README.md`, `docs/architecture/DIRECTORY-MAP.md`, `docs/known-issues/KNOWN-ISSUES.md`, `docs/tasks/AUTH01-rbac-auth-xampp.md`, `docs/tasks/AUTH02-tuition-refund-validation.md`.

## 7. API & Data Changes

- Không thay đổi API hoặc lược đồ SQL thực thi; chỉ bổ sung tài liệu đặc tả, ERD và lộ trình mở rộng bảng cho các đợt tiếp theo.

## 8. Testing

- Đã chạy kiểm tra cú pháp shell (`bash -n backend-php/sync-to-xampp.sh`) và kiểm tra toàn bộ cổng Frontend (`npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`) đều đạt exit code `0`.

## 9. Known Issues

- Còn các mục cần nhóm thống nhất và bổ sung ở đợt tiếp theo: `PT05–PT06` (wireframe UI/UX và mẫu in biểu mẫu), `KT04` (phân công thành viên/deadline trên Google Sheets), `KI-003` (cài Vitest), `KI-004` (tách `workspaceService.ts` về đúng feature), `KI-005` (commit script test hồi quy BE).

## 10. Handover

- Nhóm review nhánh `docs/PT01-complete-project-docs-and-ci` trước khi merge vào `develop`, đồng thời chốt mục 4 trong `docs/requirements/RBAC-MATRIX.md` (phạm vi thao tác trực tiếp của `admin`) và cập nhật phân công `KT04` trên Google Sheets.
