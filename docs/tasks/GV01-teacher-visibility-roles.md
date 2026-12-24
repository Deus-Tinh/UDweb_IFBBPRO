# Task Information

- **Task ID:** `GV01`
- **Task Name:** Phân quyền hiển thị hồ sơ & chuyên môn giáo viên theo vai trò
- **Assignee:** Nhóm phát triển IFBBPRO
- **Branch:** `feat/GV01-teacher-visibility-roles` (tách từ `develop`)
- **Worktree:** Không dùng
- **Status:** In Review
- **Last Updated:** `2026-12-23`

## 1. Objective

Tách bạch thông tin vận hành (_giáo viên phụ trách / dạy môn gì, khóa nào_) khỏi thông tin nhạy cảm (_chứng chỉ, bằng cấp, địa chỉ, liên hệ cá nhân, giới thiệu_) giữa 3 vai trò:

- **Admin (`admin`):** xem đầy đủ hồ sơ chi tiết của giáo viên.
- **Giáo vụ (`staff`):** chỉ xem thông tin vận hành để mở lớp và xếp lịch (`teacherCode`, `fullName`, `specialization`, `courseIds`, `courseCodes`, `isActive`); **ẩn** `qualification`, `address`, `bio`, `email`, `phone`.
- **Học viên (`student`):** chỉ xem tên và chuyên môn giảng dạy (`teacherName`, `teacherSpecialization`) trên thẻ lớp đang mở; **ẩn** toàn bộ chứng chỉ và thông tin cá nhân giáo viên.

## 2. Scope

- **Trong phạm vi:** Mở rộng API `GET /admin/overview`, `GET /staff/overview`, `GET /student/dashboard`; cập nhật giao diện `/admin`, `/staff`, `/student?section=register`; cập nhật `docs/api/API-CONTRACT.md` và thêm kiểm thử tự động trong `test_endpoints_smoke.py`.
- **Ngoài phạm vi:** Không thay đổi schema database; chưa triển khai luồng nộp và duyệt hồ sơ ứng tuyển giáo viên/giáo vụ (`teacher_applications`).

## 3. Dependencies

- `docs/database/schema.sql` (`teachers`, `teacher_qualifications`, `courses`).
- `backend-py/app/routes/admin.py`, `staff.py`, `student.py`.

## 4. Planned Files

- `backend-py/app/routes/admin.py`
- `backend-py/app/routes/staff.py`
- `backend-py/app/routes/student.py`
- `backend-py/tests/test_endpoints_smoke.py`
- `src/features/auth/types/auth.types.ts`
- `src/features/students/components/StudentRegisterView.tsx`
- `src/pages/StaffWorkspacePage.tsx`
- `src/pages/AdminWorkspacePage.tsx`
- `docs/api/API-CONTRACT.md`
- `docs/tasks/GV01-teacher-visibility-roles.md`

## 5. Implementation

- **`GET /admin/overview`:** bổ sung `qualification`, `address`, `bio`, `courseIds`, `courseCodes` cho `teachers` (chỉ Admin truy cập được; `staff` nhận `403`).
- **`GET /staff/overview`:** bổ sung `isActive`, `courseIds`, `courseCodes` cho `teachers` phục vụ phân công lớp; giữ nguyên nguyên tắc không trả `qualification`, `address`, `bio`, `email`, `phone`.
- **`GET /student/dashboard`:** bổ sung duy nhất `teacherSpecialization` vào `catalog.openClasses`; không trả chứng chỉ hay thông tin liên hệ giáo viên.
- **Giao diện `/staff`:** thêm mục **Giảng viên phụ trách** (chỉ đọc) liệt kê mã GV, họ tên, chuyên môn, khóa được phép dạy, lớp đang phụ trách và trạng thái. Ở form **Mở lớp mới**, hiển thị chuyên môn trong dropdown giáo viên, hiển thị tóm tắt khóa được phép dạy và cảnh báo khi giáo viên chưa được cấu hình phụ trách khóa học đang chọn.
- **Giao diện `/admin`:** chuyển bố cục tab `people` sang xếp dọc (`rbac-stack`) và mở rộng bảng **Danh sách Giáo viên** để Admin xem đầy đủ chứng chỉ, khóa được dạy, liên hệ/địa chỉ, giới thiệu và trạng thái.
- **Giao diện `/student?section=register`:** hiển thị `teacherSpecialization` ngay sau tên giáo viên trên mỗi thẻ lớp đang mở.

## 6. Changed Files

- `backend-py/app/routes/admin.py`: trả thêm `qualification`, `address`, `bio`, `courseIds`, `courseCodes` trong `GET /admin/overview`.
- `backend-py/app/routes/staff.py`: trả thêm `isActive`, `courseIds`, `courseCodes` cho `teachers` trong `GET /staff/overview` (ẩn dữ liệu nhạy cảm).
- `backend-py/app/routes/student.py`: trả thêm `teacherSpecialization` trong `catalog.openClasses`.
- `backend-py/tests/test_endpoints_smoke.py`: thêm 3 assert kiểm tra biên hiển thị giữa `admin`, `staff` và `student`.
- `src/features/auth/types/auth.types.ts`: bổ sung field tùy chọn cho `OpenClassCatalogRow` và `TeacherSummaryRow`.
- `src/features/students/components/StudentRegisterView.tsx`: hiển thị chuyên môn giáo viên trên thẻ lớp mở.
- `src/pages/StaffWorkspacePage.tsx`: thêm mục **Giảng viên phụ trách** và cải tiến dropdown chọn GV khi **Mở lớp mới**.
- `src/pages/AdminWorkspacePage.tsx`: mở rộng bảng **Danh sách Giáo viên** chỉ dành cho Admin.
- `docs/api/API-CONTRACT.md`: đồng bộ mô tả payload `GET /admin/overview`, `GET /staff/overview`, `GET /student/dashboard`.
- `docs/tasks/GV01-teacher-visibility-roles.md`: tài liệu task.

## 7. API & Data Changes

- Không thay đổi bảng hay cột database.
- `GET /admin/overview` → `teachers[]`: thêm `qualification`, `address`, `bio`, `courseIds`, `courseCodes`.
- `GET /staff/overview` → `teachers[]`: thêm `isActive`, `courseIds`, `courseCodes` (vẫn ẩn `qualification`, `address`, `bio`, `email`, `phone`).
- `GET /student/dashboard` → `catalog.openClasses[]`: thêm `teacherSpecialization`.

## 8. Testing

- `npm run typecheck`: **PASS** (exit code `0`).
- `npm run lint`: **PASS** (exit code `0`).
- `npx prettier --write docs/api/API-CONTRACT.md src/pages/StaffWorkspacePage.tsx` + `npm run format:check`: **PASS** (exit code `0`).
- `npm run build`: **PASS** (exit code `0`, `dist/` build thành công; cảnh báo kích thước bundle cũ `KI-012`).
- `py_compile` (`admin.py`, `staff.py`, `student.py`, `test_endpoints_smoke.py`): **PASS** (exit code `0`).
- `backend-py\tests\run-qa-tests.ps1`: **PASS 14/14 suite** (exit code `0`, `test_endpoints_smoke.py`: **24/24 PASS**, tự tạo và dọn DB tạm `ifbbpro_qa_d8b334b0_qa`).

## 9. Known Issues

- Cần người phụ trách kiểm tra thủ công hiển thị trên trình duyệt với 3 vai trò (`admin`, `staff`, `student`) sau khi backend reload.
- Luồng nộp và duyệt hồ sơ ứng tuyển giáo viên/giáo vụ (chỉ Admin xem) chưa thuộc phạm vi task này.

## 10. Handover

- Nhánh `feat/GV01-teacher-visibility-roles` được tạo từ `develop`, chưa commit/push/mở PR để chờ người phụ trách review.
- Nhánh trước đó `feat/PORTAL01-public-nav-pages` được giữ nguyên không chỉnh sửa.
