# Task Information

- **Task ID:** `LH08`
- **Task Name:** Xếp lại lịch bị ảnh hưởng & Hộp thông báo thay đổi lịch cá nhân
- **Assignee:** Trần Đình Tình
- **Branch:** `feat/LH08-affected-sessions-integration` (tách từ `develop` `2d41ca0`)
- **Worktree:** Không dùng (giữ nguyên worktree tham chiếu `ifbbpro-lh08` @ `5666978`)
- **Status:** In Review
- **Last Updated:** `2026-12-28`

## 1. Objective

Theo [Master Plan dòng 44](https://docs.google.com/spreadsheets/d/1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc/edit#gid=1585360531&range=D44:I44), tích hợp hoàn chỉnh luồng **Xếp lại lịch bị ảnh hưởng (`LH08`)** từ commit gốc `5666978` lên nền `develop` mới nhất (`37 → 38` bảng): chỉ đề xuất dời các buổi bị ảnh hưởng bởi ngày nghỉ hoặc do Giáo vụ chọn, giữ nguyên buổi đã khóa/đã điểm danh và các buổi khác, tự động né thời gian giáo viên nghỉ dạy đã duyệt (`LH09` — `TEACHER_ON_APPROVED_LEAVE`), so sánh lịch cũ với lịch đề xuất, và khi duyệt sẽ cập nhật lịch kèm gửi thông báo trong cổng cá nhân cho đúng giáo viên thực dạy và học viên ghi danh `confirmed`.

## 2. Scope

- **Trong phạm vi:**
  - Migration nâng cấp CSDL từ `37 → 38` bảng (`docs/database/migrations/20261228_lh08_schedule_notifications.sql` & `docs/database/schema.sql`), bảo toàn các mốc migration lịch sử `LH13` (`36` bảng) và `LH14` (`37` bảng).
  - Backend Python FastAPI: `affected_sessions.py`, `schedule_notifications.py`, tích hợp có chọn lọc vào `calendar.py`, `schedule_adjustments.py`, `schedule_conflicts.py`, `routes/schedule_adjustments.py`, `routes/timetable.py`.
  - Frontend React/TypeScript: `AffectedSessionsPanel`, `ScheduleNotices`, `affected.css`, `types/affected.ts`, `services/affected.ts`, `utils/affected.ts`, `tests/affected.check.ts`, tích hợp có chọn lọc vào `CalendarPanel.tsx`, `src/features/schedules/index.ts`, `StaffWorkspacePage.tsx`, `TeacherWorkspacePage.tsx`, `StudentWorkspacePage.tsx`.
  - Bộ kiểm thử QA cô lập: mở rộng `test_lh08_affected_qa.py` bao phủ tích hợp `LH08 × LH09`, chuyển lớp `TS05`, bảo lưu/quay lại `TS07` và cô lập quyền sở hữu thông báo; mở rộng `test_legacy_migration_qa.py`.
- **Ngoài phạm vi:**
  - Không sửa `src/app/router.tsx`, `src/shared/*`, `src/styles/global.css`, `package.json`, không thêm dependency.
  - Không đụng database vận hành `ifbbpro_center` (toàn bộ kiểm thử chạy trên CSDL QA tạm `*_qa`).

## 3. Dependencies

- `LH01`–`LH07` (cơ sở/phòng, ca/ngày nghỉ, sinh lịch, kiểm tra xung đột `schedule_mutex`, dời buổi/dạy thay, khóa buổi).
- `LH09` (`teacher_leave_requests` và mã lỗi `TEACHER_ON_APPROVED_LEAVE` trong `schedule_conflicts.py`).
- `TS05` (`class_transfers`) và `TS07` (`enrollment_reserves`) cho vòng đời trạng thái ghi danh học viên.

## 4. Planned Files

- `docs/database/migrations/20261228_lh08_schedule_notifications.sql`
- `docs/database/schema.sql`
- `backend-py/app/core/affected_sessions.py`
- `backend-py/app/core/schedule_notifications.py`
- `backend-py/app/core/calendar.py`
- `backend-py/app/core/schedule_adjustments.py`
- `backend-py/app/core/schedule_conflicts.py`
- `backend-py/app/routes/schedule_adjustments.py`
- `backend-py/app/routes/timetable.py`
- `backend-py/scripts/init_opening_data.py`
- `backend-py/tests/provision_qa_db.py`
- `backend-py/tests/run-qa-tests.ps1`
- `backend-py/tests/test_bg04_handover_gate_qa.py`
- `backend-py/tests/test_legacy_migration_qa.py`
- `backend-py/tests/test_lh08_affected_qa.py`
- `src/features/schedules/types/affected.ts`
- `src/features/schedules/utils/affected.ts`
- `src/features/schedules/services/affected.ts`
- `src/features/schedules/tests/affected.check.ts`
- `src/features/schedules/components/affected.css`
- `src/features/schedules/components/ScheduleNotices.tsx`
- `src/features/schedules/components/AffectedSessionsPanel.tsx`
- `src/features/schedules/components/CalendarPanel.tsx`
- `src/features/schedules/index.ts`
- `src/pages/StaffWorkspacePage.tsx`
- `src/pages/TeacherWorkspacePage.tsx`
- `src/pages/StudentWorkspacePage.tsx`
- `README.md`
- `docs/api/API-CONTRACT.md`
- `docs/known-issues/KNOWN-ISSUES.md`
- `docs/tasks/LH08-affected-sessions.md`

## 5. Implementation

- **Tích hợp `LH08 × LH09`:** Bổ sung chính xác mã `TEACHER_ON_APPROVED_LEAVE` vào `_RETRY_ON_NEXT_DATE` trong `affected_sessions.py` để khi dời lịch tự động sẽ bỏ qua ngày/khung giờ giáo viên có đơn nghỉ `approved` (nhưng không bị chặn bởi đơn `pending` hoặc `rejected`), đồng thời hỗ trợ `planned_moves` trong `schedule_conflicts.py` để các đề xuất trong cùng một đợt không tự đè lịch nhau.
- **Bảo toàn nguyên tử & chống duyệt bản cũ:** Cả `/preview` lẫn `/approve` chạy dưới `schedule_mutex` + transaction; khi `/approve` tính lại kế hoạch mà lệch `expected` (ví dụ có đơn nghỉ phép mới được duyệt sau khi preview hoặc phòng bị đặt trước), hệ thống từ chối `409 PREVIEW_CHANGED` và hoàn tác sạch.
- **Cô lập quyền thông báo & bảo mật lý do nội bộ:** Khi duyệt dời lịch, `reschedule_in_transaction(..., private_reason=True)` ẩn lý do nội bộ khỏi `schedules.summary`; bảng `schedule_notifications` chỉ ghi cho giáo viên thực dạy hiệu lực và học viên `confirmed` tại thời điểm duyệt, đồng thời kiểm tra lại trạng thái `confirmed` / phân công hiệu lực mỗi lần đọc (`GET /schedules/notifications`) hoặc đánh dấu đã đọc (`PATCH /schedules/notifications/:id/read`).

## 6. Changed Files

- Đúng theo danh sách tại Mục 4 (không chỉnh sửa bất kỳ file dùng chung bị cấm nào ở Mục 2).

## 7. API & Data Changes

- **Database (`37 → 38` bảng):** Thêm bảng `schedule_notifications` (migration `20261228_lh08_schedule_notifications.sql` xếp cuối theo thứ tự tên file, sau `LH13` và `LH14`).
- **API (`docs/api/API-CONTRACT.md` §2.27):**
  - `POST /staff/schedules/affected/preview`
  - `POST /staff/schedules/affected/approve`
  - `GET /schedules/notifications`
  - `PATCH /schedules/notifications/:id/read`

## 8. Testing

- **Frontend Quality Gates & Unit Suites:**
  - `npm run typecheck`: **PASS** (exit code `0`).
  - `npm run lint`: **PASS** (exit code `0`).
  - `npm run format:check`: **PASS** (exit code `0`).
  - `npm run build`: **PASS** (exit code `0`, `dist/assets/index-*.js` `1.189,00 kB`, gzip `308,42 kB`).
  - Toàn bộ **12/12** file `*.check.ts` chạy qua Vite SSR (`authRedirectAndValidation`, `permissions`, `profileCompletion`, `scheduleSelection`, `tuitionAccounting`, `adjustments`, `affected`, `calendar`, `generation`, `rooms`, `timetable`, `mockTests`): **12/12 PASS** (exit code `0`).
- **Backend Isolated QA & Database Migration Suites (`backend-py/tests/run-qa-tests.ps1`):**
  - Toàn bộ **40/40 suite PASS** (exit code `0`, `0` hồi quy trên toàn hệ thống, tự khởi tạo và dọn sạch CSDL tạm `ifbbpro_qa_*_qa` **38 bảng**).
  - `test_lh08_affected_qa.py`: **213/213 PASS** (tăng từ `125` kiểm tra gốc ở commit `5666978` lên `213`, bổ sung **+88 kiểm tra mới** bao phủ: tích hợp `LH08 × LH09` với đơn nghỉ `rejected`/`pending`/`approved`, nghỉ một phần ngày không trùng ca vs trùng ca, nghỉ nhiều ngày liên tiếp, đơn nghỉ duyệt sau `preview` trả `409 PREVIEW_CHANGED`, hết ngày hợp lệ trong 84 ngày trả `NO_SLOT`, hai người `staff` + `admin` duyệt đồng thời `[200, 409]`, cô lập quyền sở hữu thông báo không lộ lý do nội bộ, chuyển lớp `TS05` và bảo lưu/quay lại `TS07`).
  - `test_legacy_migration_qa.py`: **32/32 PASS** (giữ nguyên mốc `LH13` = `36` bảng, `LH14` = `37` bảng; bổ sung **+3 kiểm tra mới**: thứ tự tên file migration tăng dần với `20261228_lh08_schedule_notifications.sql` đứng sau `LH13`/`LH14`, chạy migration `LH08` hai lần liên tiếp đạt `38` bảng không lỗi, và đối chiếu tập `38` bảng khớp 100% với `schema.sql` cài mới).
- **Kiểm thử giao diện trình duyệt (Desktop `1280×800` & Mobile `390×844`):**
  - Công cụ `webview_browser` tích hợp trong môi trường Agent gặp lỗi `BROWSER_SANDBOX_TIMEOUT` (bridge của webview dừng ở `about:blank` sau khi máy chủ Agent khởi động lại), nên **chưa thể tự động hóa bước bấm trình duyệt trong phiên này**.
  - Hướng dẫn kiểm tra thực tế cho người phụ trách review (trên Desktop `1280px` và DevTools Mobile `390px`):
    1. Chạy migration `20261228_lh08_schedule_notifications.sql` (hoặc trỏ `IFBBPRO_DB_NAME` sang DB QA riêng) và bật `npm run dev:all`.
    2. Đăng nhập **Giáo vụ / Admin** → **Ca học & ngày nghỉ → Xếp lại lịch** (hoặc **Xếp lịch học → Xếp lại lịch**), kiểm tra **Xem đề xuất** (buổi mở được đề xuất ngày mới, buổi khóa giữ nguyên), bấm **Duyệt và dời** với lý do nội bộ, và thử chế độ **Chọn từng buổi đã công bố**.
    3. Đăng nhập **Giáo viên** (`/teacher`) và **Học viên** (`/student`): kiểm tra thẻ **Thay đổi lịch học** hiển thị đúng ngày cũ/ngày mới, không lộ lý do nội bộ, hiển thị gọn ở màn hình `390px` và bấm **Đã đọc** độc lập theo từng tài khoản.

## 9. Known Issues

- Thông báo `LH08` hiển thị trực tiếp trong cổng cá nhân (`TeacherWorkspacePage`, `StudentWorkspacePage`), chưa gửi qua kênh Email/SMS bên ngoài.
- Cảnh báo kích thước bundle JS tổng hợp (`KI-012`) giữ nguyên theo lộ trình tách code-splitting chung của nhóm.

## 10. Handover

- Nhánh `feat/LH08-affected-sessions-integration` giữ cục bộ chờ người phụ trách review; khi triển khai lên CSDL cũ cần sao lưu trước rồi chạy `SOURCE docs/database/migrations/20261228_lh08_schedule_notifications.sql;`.
