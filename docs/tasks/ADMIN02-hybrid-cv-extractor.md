# Task Information

- **Task ID:** `ADMIN02`
- **Task Name:** Trích xuất CV Hybrid và thiết lập nhanh hồ sơ Giáo viên
- **Assignee:** Trần Đình Tình
- **Branch:** `feat/ADMIN02-hybrid-cv-extractor`
- **Worktree:** Không dùng
- **Status:** In Review
- **Last Updated:** 2026-12-25

## 1. Objective

Cho phép Admin tải lên CV giáo viên (PDF, DOCX, PNG, JPG) hoặc bấm trích xuất từ CV ứng viên đã nộp sẵn để tự động điền bản nháp hồ sơ giáo viên và gợi ý khóa học được dạy, giảm thao tác nhập tay nhưng vẫn yêu cầu Admin kiểm tra/chỉnh sửa trước khi lưu Database.

## 2. Scope

- Trong phạm vi:
  - Hỗ trợ đọc `.pdf` (`PyMuPDF`), `.docx` (XML stdlib, đọc cả đoạn văn lẫn bảng 2 cột, chống ZIP bomb), `.png`/`.jpg` (tùy chọn `Tesseract OCR` cục bộ nếu máy có cài) + lớp AI Gemini tùy chọn (`IFBBPRO_GEMINI_API_KEY`, tự fallback về Regex cục bộ khi offline/lỗi) + hậu kiểm DB.
  - 3 endpoint Admin-only: `POST /admin/applications/:id/extract-cv`, `POST /admin/teachers/cv-extract`, `POST /admin/teachers/import-from-cv`.
  - Hỗ trợ override thông tin đã rà soát khi duyệt đơn ứng tuyển GV (`POST /admin/applications/:id/decision`).
  - UI `AdminTeacherCvImportPanel` tích hợp trong tab `Phân quyền tài khoản` và `Hồ sơ Giáo viên`, nút `Trích xuất từ CV` trong `AdminApplicationsPanel`, hỗ trợ `.docx` trên `ApplyRolePanel`.
- Ngoài phạm vi:
  - Không thay đổi schema MySQL (giữ nguyên cấu trúc bảng hiện tại).
  - Không thêm dependency nặng (`python-docx`, `pytesseract`, `Pillow`, `google-genai`); dùng stdlib + `httpx` sẵn có + `PyMuPDF==2.3`.

## 3. Dependencies

- `ADMIN01` (`job_applications`, private CV storage, `RolePortalShell` cho `/admin`).
- `GV01` (phân quyền ẩn thông tin nhạy cảm giáo viên chỉ Admin xem).

## 4. Planned Files

- `backend-py/requirements.txt`
- `backend-py/app/config.py`
- `.env.example`
- `backend-py/app/core/applications.py`
- `backend-py/app/core/cv_extractor.py`
- `backend-py/app/routes/applications.py`
- `backend-py/tests/test_admin02_cv_extractor_qa.py`
- `backend-py/tests/run-qa-tests.ps1`
- `src/features/auth/services/applications.ts`
- `src/features/auth/components/AdminTeacherCvImportPanel.tsx`
- `src/features/auth/components/AdminApplicationsPanel.tsx`
- `src/features/auth/components/ApplyRolePanel.tsx`
- `src/features/auth/index.ts`
- `src/pages/AdminWorkspacePage.tsx`
- `docs/api/API-CONTRACT.md`
- `docs/tasks/ADMIN02-hybrid-cv-extractor.md`

## 5. Implementation

- **Validation & Security:** Kiểm tra magic bytes, `<= 5 MB`, giới hạn số entry/đường dẫn/tổng kích thước giải nén (12 MB) cho `.docx`; khóa cứng quyền `admin` cho cả 3 endpoint mới; audit log không chứa mật khẩu tạm hay địa chỉ riêng tư.
- **Hybrid Extraction Pipeline:** `Local Extractor + Regex` chạy trước → `Gemini API` (qua header `x-goog-api-key`, timeout có kiểm soát, chỉ kích hoạt khi có `IFBBPRO_GEMINI_API_KEY`) chạy bổ trợ ngữ nghĩa/ảnh scan → hợp nhất bù chéo, chuẩn hóa SĐT VN, lọc `suggestedCourseIds` khớp bảng `courses` thật, dò `matchedUser`/`matchedTeacher`.
- **Single-Transaction Onboarding:** `import-from-cv` hỗ trợ cả `create_new` (tự sinh mật khẩu tạm theo policy `AUTH03`) và `link_existing` (nâng quyền `teacher`, tăng `session_version`, đóng đơn ứng tuyển GV đang `pending`).

## 6. Changed Files

- Đúng theo danh sách tại mục 4.

## 7. API & Data Changes

- Cập nhật mục `2.14` và thêm mục `2.15` trong `docs/api/API-CONTRACT.md`.
- Không thêm bảng mới; giữ nguyên schema DB.

## 8. Testing

- `.\backend-py\.venv\Scripts\python.exe -m py_compile` (các file Python đã sửa/tạo mới) — Pass (exit 0).
- `.\backend-py\tests\run-qa-tests.ps1 -Port 18083` (với `NO_PROXY=127.0.0.1,localhost` do môi trường Windows có proxy hệ thống ảnh hưởng `urllib` trong `test_hs06_students_excel_qa.py`) — **23/23 suite PASS** trên DB QA tươi 30 bảng (`test_admin02_cv_extractor_qa.py`: **18 passed, 0 failed**; `test_endpoints_smoke.py`: **24 passed, 0 failed**; `test_legacy_migration_qa.py`: **22 passed, 0 failed**).
- `npm run typecheck` — Pass (exit 0).
- `npm run lint` — Pass (exit 0).
- `npm run format:check` — Pass (exit 0).
- `npm run build` — Pass (exit 0).
- Chưa chạy kiểm tra thủ công trên trình duyệt trong phiên Admin (chờ người phụ trách test thực tế qua `npm run dev:all`).

## 9. Known Issues

- Ảnh CV / PDF scan không có lớp chữ sẽ hiển thị cảnh báo yêu cầu nhập tay nếu máy chủ chưa cấu hình `IFBBPRO_GEMINI_API_KEY` hoặc chưa cài `Tesseract OCR`.
- Khi pull `develop` mới nhất (`86b7dd3`), nhánh đã tích hợp thêm các task của nhóm (`STEP02`, `HS06`, `KQ02`, `KQ03`, `LH09`, `LH12`); nếu chưa chạy migration cho 4 file SQL mới trên DB local `ifbbpro_center`, cần áp dụng trước khi test các tab đó.

## 10. Handover

- Nhánh `feat/ADMIN02-hybrid-cv-extractor` đã mở PR nhắm vào `develop`, chờ người phụ trách test thực tế trên trình duyệt trước khi merge.
