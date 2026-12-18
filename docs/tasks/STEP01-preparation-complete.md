# Task Information

- **Task ID:** `STEP01` (`PT01`, `PT02`, `PT04`, `PT05`, `PT06`, `KT02`, `KT03`)
- **Task Name:** Hoàn thiện toàn bộ Bước 01 · Chuẩn bị trên nhánh `develop` (đồng bộ tài liệu/CI + bổ sung UI Flows, Mẫu biểu in và đặc tả API theo module)
- **Assignee:** Nhóm phát triển IFBBPRO
- **Branch:** `docs/STEP01-preparation-complete` → `develop`
- **Worktree:** Không dùng
- **Status:** In Review
- **Last Updated:** `2026-12-18`

## 1. Objective

Đóng trọn **Bước 01 · Chuẩn bị** trong tab `LỘ TRÌNH` trên nhánh `develop` (sau Sprint 0 `25f2638`) mà không làm mất hay ghi đè bất kỳ tài liệu nào của Sprint 0 (`ERD.md`, `DATA-DICTIONARY.md`, `BUSINESS-RULES.md`, `SPRINT-0-HANDOVER.md`, `KNOWN-ISSUES.md`), tạo nền tảng đầy đủ để cả nhóm bước vào **Bước 02 · Nền tảng**.

## 2. Scope

- **Trong phạm vi:**
  - Đồng bộ từ `origin/main` sang `develop` và cập nhật khớp Sprint 0: `docs/requirements/SRS.md`, `docs/requirements/RBAC-MATRIX.md`, `docs/testing/TEST-PLAN.md`, `.github/workflows/ci.yml`, `backend-php/README.md`, `backend-php/sync-to-xampp.sh`.
  - Tạo mới hoàn chỉnh: `docs/design/UI-FLOWS.md` (`PT05`), `docs/design/LAYOUT-AND-PRINT-TEMPLATES.md` (`PT06`), `docs/api/API-MODULES-SPEC.md` (`KT02`).
  - Cập nhật liên kết và trạng thái: `docs/api/API-CONTRACT.md`, `docs/README.md`, `docs/architecture/DIRECTORY-MAP.md`, `docs/tasks/AUTH01..03*.md`, `docs/tasks/STEP01-preparation-complete.md`.
- **Ngoài phạm vi:** Không chỉnh sửa code thực thi (`src/`, `backend-php/*.php`), không chạm `docs/database/*`, `docs/SPRINT-0-HANDOVER.md`, `docs/known-issues/KNOWN-ISSUES.md` hay `package.json`.

## 3. Dependencies

- Nhánh `develop` sau `AUTH03` & Sprint 0 (`25f2638`).
- Tài liệu `SRS`, `RBAC`, `TEST-PLAN`, `ci.yml` đã duyệt ở PR #4 (`origin/main`).

## 4. Planned Files

- `docs/requirements/{SRS,RBAC-MATRIX}.md`
- `docs/testing/TEST-PLAN.md`
- `docs/design/{UI-FLOWS,LAYOUT-AND-PRINT-TEMPLATES}.md`
- `docs/api/{API-CONTRACT,API-MODULES-SPEC}.md`
- `.github/workflows/ci.yml`
- `backend-php/{README.md,sync-to-xampp.sh}`
- `docs/README.md`, `docs/architecture/DIRECTORY-MAP.md`, `docs/tasks/{AUTH01,AUTH02,AUTH03,STEP01}*.md`

## 5. Implementation

- Giữ nguyên toàn bộ tài liệu Sprint 0 trên `develop` (`ERD.md`, `DATA-DICTIONARY.md`, `BUSINESS-RULES.md`, `SPRINT-0-HANDOVER.md`, `KNOWN-ISSUES.md`).
- Đồng bộ `SRS.md`, `RBAC-MATRIX.md`, `TEST-PLAN.md`, `ci.yml`, `backend-php/README.md`, `sync-to-xampp.sh` và cập nhật chi tiết 17 bảng DB, `bootstrap-admin.php`, `dev_seed.sql`, `session_version`, `overrideReason`, `disburse`, `run-qa-tests.ps1`.
- Viết mới `docs/design/UI-FLOWS.md` (`PT05`) với sơ đồ Mermaid và đặc tả thao tác chi tiết theo 4 vai trò.
- Viết mới `docs/design/LAYOUT-AND-PRINT-TEMPLATES.md` (`PT06`) chuẩn hóa Design System `0px` không đổ bóng, menu 4 vai trò, bộ lọc/bảng và 3 mẫu biểu in (`Danh sách lớp`, `Phiếu thu học phí`, `Bảng điểm`).
- Viết mới `docs/api/API-MODULES-SPEC.md` (`KT02`) đặc tả REST API & JSON mẫu cho toàn bộ các module Bước 02–07 và gắn link từ `API-CONTRACT.md`.

## 6. Changed Files

- Tạo mới: `docs/requirements/RBAC-MATRIX.md`, `docs/testing/TEST-PLAN.md`, `docs/design/UI-FLOWS.md`, `docs/design/LAYOUT-AND-PRINT-TEMPLATES.md`, `docs/api/API-MODULES-SPEC.md`, `.github/workflows/ci.yml`, `backend-php/README.md`, `backend-php/sync-to-xampp.sh`, `docs/tasks/STEP01-preparation-complete.md`.
- Cập nhật: `docs/requirements/SRS.md`, `docs/api/API-CONTRACT.md`, `docs/README.md`, `docs/architecture/DIRECTORY-MAP.md`, `docs/tasks/AUTH01-rbac-auth-xampp.md`, `docs/tasks/AUTH02-tuition-refund-validation.md`, `docs/tasks/AUTH03-auth-modal-register.md`.

## 7. API & Data Changes

- Không sửa API hay schema thực thi hiện có; bổ sung đặc tả chuẩn hóa cho các endpoint Bước 02–07 tại `docs/api/API-MODULES-SPEC.md`.

## 8. Testing

- Đã chạy `bash -n backend-php/sync-to-xampp.sh`, `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` — toàn bộ đạt exit code `0`.

## 9. Known Issues

- `KT04` (phân công người phụ trách, số giờ và deadline cụ thể ở cột F–H trên Google Sheets) cần nhóm tự điền tên thành viên thực tế trước khi chia nhánh song song ở Bước 02.

## 10. Handover

- Sau khi review & merge `docs/STEP01-preparation-complete` vào `develop`, nhóm sẵn sàng triển khai **Bước 02 · Nền tảng** (`AUTH04`, `AUTH05`, `HS01–HS04`, `GV01`, `DT01–DT05`, `LH01–LH02`).
