# AUTH05 — Cổng cá nhân 3 vai trò (`RolePortalShell` 5px), Hồ sơ cá nhân, Tự ghi danh & Đăng ký thi

- **Mã task:** `AUTH05`
- **Nhánh:** `feat/AUTH05-role-portals-profiles` (tách từ `develop`)
- **Trạng thái:** Implemented (chờ kiểm thử QA MariaDB & kiểm tra giao diện thực tế để đóng `KI-006`)
- **Đặc tả thiết kế:** [2026-12-19-auth05-role-portals-design.md](../superpowers/specs/2026-12-19-auth05-role-portals-design.md)

## 1. Phạm vi đã triển khai

### Database & Seed (giữ nguyên 17 bảng)

- `docs/database/migrations/20261219_auth05_profiles_and_registrations.sql`:
  - `users`: bổ sung `phone`, `department`, `address`, `bio` (nullable).
  - `students`: bổ sung `id_card_number` (tùy chọn), `address` (nullable).
  - `teachers`: bổ sung `qualification`, `address`, `bio` (nullable).
  - `enrollments`: bổ sung `quoted_fee INT UNSIGNED NULL`.
  - `consultation_requests`: bổ sung `student_id`, `exam_schedule_id` (nullable), FK `ON DELETE SET NULL`, `UNIQUE KEY uq_consultation_student_exam (student_id, exam_schedule_id)`.
- Đồng bộ vào `docs/database/schema.sql`.
- `docs/database/seeds/dev_seed.sql`: thêm 2 kỳ thi cố định (`EX-IEL-MOCK1`, `EX-TOE-MOCK2`) dùng ngày tương đối (`DATE_ADD(CURDATE(), INTERVAL ... DAY)`).

### Backend FastAPI (`backend-py/`)

- `app/core/auth.py` & `app/routes/teacher.py`: tách `authenticate_with_session()`; siết quyền `assignedClassIds`, `assert_student_enrolled_class`, danh sách lớp GV, điểm danh và nhập điểm **chỉ chấp nhận `status = 'confirmed'`** (giữ `pending + confirmed` cho sĩ số lớp).
- `app/routes/auth.py`: thêm `GET /auth/profile`, `PATCH /auth/profile` (fallback `students.phone`/`teachers.phone`, phân biệt omit vs `null`, chặn `phone: null`/`specialization: null` cho `student`/`teacher`, loại `idCardNumber` khỏi mẫu số hoàn thiện, audit PII-safe chỉ ghi tên trường), và `POST /auth/change-password` (tái sử dụng rule `AUTH03`, cập nhật có điều kiện theo `session_version`, vô hiệu hóa JWT cũ và cấp JWT mới).
- `app/routes/student.py`: mở rộng `GET /student/dashboard` (`classes` gồm cả `pending`, `schedules`/`grades` chỉ `confirmed`, thêm `catalog`); thêm `POST /student/enrollments` (khóa dòng lớp, đếm `confirmed + pending`, `cancelled → pending`, chặn `reserved`/`transferred`, lưu `quoted_fee`) và `POST /student/exam-registrations` (`open`/`closing_soon`, chưa bắt đầu, `UNIQUE(student_id, exam_schedule_id)`).
- `app/routes/staff.py`: mở rộng `GET /staff/overview` (`pendingEnrollments`); thêm `POST /staff/enrollments/:id/decision` (idempotent retry, `409` quyết định ngược, chốt `COALESCE(quoted_fee, promo_fee)`, sinh duy nhất 1 phiếu `PT-ENR-<id:06d>` hạn 7 ngày).

### Frontend React (`src/`)

- `src/layouts/RolePortalShell.tsx` + `src/styles/role-portal.css`: khung Cổng cá nhân bo góc `5px`, viền `1px`, Sidebar thu gọn được, không import ngược `@/features/*`.
- Đồng bộ chuẩn `border-radius: 5px` (giữ `box-shadow: none`) trên toàn bộ UI từ A đến Z: `src/styles/global.css`, `src/styles/rbac.css`, `src/layouts/static/styles/portal.css` và `src/styles/role-portal.css`.
- `src/features/auth/components/ProfilePanel.tsx`, `AuthContext.ts`, `AuthProvider.tsx` (`applySessionUpdate` lưu JWT mới trước khi gọi lại `/auth/me`), `PortalAuthActions.tsx` (lối tắt **Hồ sơ cá nhân**).
- `src/features/students/`: `StudentOverviewView`, `StudentRegisterView`, `StudentPromoView`, `StudentMockTestView` + `utils/mockTests.ts`.
- `src/features/teachers/`: `TeacherOverviewView`.
- `src/features/enrollments/`: `StaffOverviewView`, `PendingEnrollmentsCard`.
- `src/pages/StudentWorkspacePage.tsx`, `TeacherWorkspacePage.tsx`, `StaffWorkspacePage.tsx`, `src/app/router.tsx` (giữ nguyên `/admin` trên `WorkspaceLayout`).

### Kiểm thử & Tài liệu

- `backend-py/tests/test_auth05_profiles_and_enrollment_qa.py` + nối vào `run-qa-tests.ps1`.
- Mở rộng `backend-py/tests/test_legacy_migration_qa.py` kiểm tra chạy migration `20261219` **2 lần** trên DB cũ.
- `src/features/auth/tests/profileCompletion.check.ts`, `src/features/students/tests/mockTests.check.ts`.
- Cập nhật `docs/api/API-CONTRACT.md`, `docs/decisions/DECISIONS.md` (`ADR-012`), `docs/known-issues/KNOWN-ISSUES.md` (giữ mở `KI-006` chờ kiểm tra UI thực tế).

## 2. Kết quả kiểm tra

- `py_compile` (`app/core/auth.py`, `app/routes/auth.py`, `app/routes/staff.py`, `app/routes/student.py`, `app/routes/teacher.py`, `tests/test_auth05_profiles_and_enrollment_qa.py`, `tests/test_legacy_migration_qa.py`): **PASS** (exit code `0`).
- `npm run typecheck`: **PASS** (exit code `0`).
- `npm run lint`: **PASS** (exit code `0`, 0 lỗi, 0 cảnh báo).
- `npm run format:check`: **PASS** (exit code `0`).
- `npm run build`: **PASS** (exit code `0`, `dist/` build thành công).
- Frontend unit checks qua Vite SSR (`verifyProfileCompletion`, `verifyMockTests`): **PASS** (exit code `0`).
- Backend QA cô lập (`powershell -ExecutionPolicy Bypass -File .\backend-py\tests\run-qa-tests.ps1`): **PASS 6/6 suite** (exit code `0`, tự tạo và dọn DB tạm `ifbbpro_qa_d9be6b12_qa`):
  - `test_auth03_backend.py`: **43/43 PASS**
  - `test_sprint0_phase2_qa.py`: **PASS**
  - `test_sprint0_phase3_tuition_qa.py`: **PASS**
  - `test_auth05_profiles_and_enrollment_qa.py`: **23/23 PASS** (tranh chỗ cuối `[201, 409]`, chặn `pending` check-in/roster/điểm danh/điểm, `cancelled → pending`, khóa `reserved`, chốt `quoted_fee` + duyệt lặp 1 phiếu `PT-ENR-000007` + `409` ngược, đăng ký thi `closing_soon` đồng thời `[201, 409]`, profile fallback & partial PATCH & CCCD ngoài mẫu số & audit PII-safe, đổi mật khẩu đồng thời `[200, 409]` + JWT cũ `401 SESSION_INVALIDATED` + JWT mới OK)
  - `test_endpoints_smoke.py`: **21/21 PASS**
  - `test_legacy_migration_qa.py`: **14/14 PASS** (gồm chạy migration `20261219` 2 lần trên DB cũ, giữ nguyên 17 bảng & dòng `consultation_requests` cũ)
- `KI-006`: **Chưa đóng** — cần kiểm tra tương tác trực tiếp chỉnh hồ sơ và đổi mật khẩu trên trình duyệt trước khi đóng.
