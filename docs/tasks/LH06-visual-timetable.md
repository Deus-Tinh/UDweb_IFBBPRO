# LH06 — Tra cứu thời khóa biểu trực quan

- **Phụ trách:** Tran Dinh Tinh (Deus-Tinh), hỗ trợ bởi Gemini Neon (chính) và subagent `frontend-lh06`
- **Nhánh:** `feat/LH06-visual-timetable`, từ `feat/LH05-session-adjustments@7d83d54` (kế thừa LH01–LH05 từ `develop@c2fdd95`)
- **Worktree:** Thư mục làm việc chính
- **Trạng thái:** In Review (chờ nghiệm thu)
- **Cập nhật:** 2026-12-20

## 1. Mục tiêu

Cung cấp giao diện và API tra cứu thời khóa biểu trực quan theo **Ngày**, **Tuần**, **Tháng**, **Kỳ**; lọc theo cơ sở, phòng, lớp, giáo viên và trạng thái; hiển thị ngày nghỉ lễ, nhãn dạy thay/học bù/đã dời/đã khóa; tự động giới hạn phạm vi theo vai trò (học viên chỉ nhận lịch từ các lớp đã ghi danh `confirmed`) theo [Master Plan](https://docs.google.com/spreadsheets/d/1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc/edit#gid=1585360531).

## 2. Phạm vi

Gồm endpoint `GET /schedules/timetable`, component `TimetablePanel` tích hợp vào cả 4 cổng (`Admin`, `Giáo vụ`, `Giáo viên`, `Học viên`), và sửa cảnh báo trùng ID DOM tĩnh trong `ScheduleSlotField` (chuyển sang `useId()`). Không thêm migration mới (dùng lại lược đồ 25 bảng của LH01–LH05).

## 3. Phụ thuộc

Cơ sở/phòng học (`LH01`), ngày nghỉ (`LH02`), lịch đã sinh (`LH03`), phân công dạy thay và liên kết buổi gốc/buổi bù (`LH05`).

## 4. Tệp dự kiến

Backend `core/timetable.py`, `routes/timetable.py`, `main.py`, QA `test_lh06_timetable_qa.py`, `run-qa-tests.ps1`, feature `schedules` (`TimetablePanel`, `timetable.css`, types/service/utils/check, sửa `ScheduleSlotField`), 4 trang workspace (`Admin`, `Staff`, `Teacher`, `Student`), hợp đồng API và README.

## 5. Triển khai

- **4 chế độ xem & khoảng ngày linh hoạt:** Hỗ trợ `day`, `week` (Thứ Hai–Chủ nhật ISO), `month`, `term` (quý dương lịch Q1–Q4) và tùy chọn `fromDate`/`toDate` (tối đa 366 ngày). Cho phép bấm tiêu đề ngày/tháng để đi sâu (drill-down) từ `Kỳ → Tháng → Ngày`.
- **Cô lập dữ liệu theo vai trò:**
  - `admin` / `staff`: `scope = 'all'`, tra cứu toàn trung tâm và lọc đủ cơ sở, phòng, lớp, giáo viên.
  - `teacher`: `scope = 'teacher'`, chỉ trả buổi có giáo viên thực dạy hiệu lực `COALESCE(session_assignments.teacher_id, classes.teacher_id) = user.teacherId` (bao gồm buổi được giao dạy thay, loại trừ buổi đã giao cho người khác). Gửi `teacherId` khác bản thân trả `403 FORBIDDEN`.
  - `student`: `scope = 'student'`, tự động lấy lịch từ các lớp `enrollments.status = 'confirmed'` kèm `myAttendanceStatus`; hiển thị tên giáo viên dạy thay nhưng không trả trường lý do riêng tư `reason` hay `summary`.
- **Tổng hợp & ngày nghỉ:** Trả kèm `summary` (`totalSessions`, `activeSessions`, `substituteSessions`, `makeupSessions`, `cancelledOrRescheduled`) và danh sách ngày nghỉ lễ phù hợp với cơ sở đang lọc.
- **Sửa tồn đọng LH05:** `ScheduleSlotField` chuyển HTML ID tĩnh (`sch-preset`, `sch-slot`) sang `useId()` để không trùng DOM ID khi mở modal điều chỉnh trên trang Giáo vụ.

## 6. Tệp thay đổi

- **Backend:** `backend-py/app/core/timetable.py`, `backend-py/app/routes/timetable.py`, `backend-py/app/main.py`, `backend-py/tests/test_lh06_timetable_qa.py`, `backend-py/tests/run-qa-tests.ps1`.
- **Frontend (`frontend-lh06`):** `src/features/schedules/types/timetable.ts`, `src/features/schedules/services/timetable.ts`, `src/features/schedules/utils/timetable.ts`, `src/features/schedules/tests/timetable.check.ts`, `src/features/schedules/components/TimetablePanel.tsx`, `src/features/schedules/components/timetable.css`, `src/features/schedules/components/ScheduleSlotField.tsx`, `src/features/schedules/index.ts`, `src/pages/AdminWorkspacePage.tsx`, `src/pages/StaffWorkspacePage.tsx`, `src/pages/TeacherWorkspacePage.tsx`, `src/pages/StudentWorkspacePage.tsx`.
- **Tài liệu:** `docs/api/API-CONTRACT.md`, `README.md`, `docs/tasks/LH06-visual-timetable.md`.

## 7. API và dữ liệu

Xem [hợp đồng API mục 2.11](../api/API-CONTRACT.md#211-tra-cứu-thời-khóa-biểu-trực-quan-lh06). Không có thay đổi lược đồ CSDL (giữ nguyên 25 bảng sau LH05).

## 8. Kiểm thử

- **Bộ QA backend cô lập (`backend-py/tests/run-qa-tests.ps1`):** **594/594 đạt** (13/13 suite, exit code `0`) trên DB tạm `ifbbpro_qa_2062c2f1_qa` và `ifbbpro_legacy_43039964_qa` (đã tự xóa sau khi chạy):
  - `test_auth03_backend.py`: 43/43
  - `test_sprint0_phase2_qa.py`: 35/35
  - `test_sprint0_phase3_tuition_qa.py`: 23/23
  - `test_auth05_profiles_and_enrollment_qa.py`: 23/23
  - `test_lh01_facilities_qa.py`: 56/56
  - `test_lh02_calendar_qa.py`: 68/68
  - `test_lh03_generation_qa.py`: 54/54
  - `test_lh04_conflicts_qa.py`: 68/68
  - `test_lh04_rules_qa.py`: 42/42
  - `test_lh05_adjustments_qa.py`: 99/99
  - `test_lh06_timetable_qa.py`: 44/44
  - `test_endpoints_smoke.py`: 21/21
  - `test_legacy_migration_qa.py`: 18/18
- **Frontend & SSR:** `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` (`dist/assets/index-C7yjjIC9.js` = `770.17 kB`) và `git diff --check` đều đạt (exit code `0`). 5 kiểm tra Vite SSR (`verifyRooms`, `verifyCalendar`, `verifyGeneration`, `verifyAdjustments`, `verifyTimetable`) đạt (`ALL_5_SSR_CHECKS_PASSED`).
- **Database cục bộ (`ifbbpro_center`):** Đã nâng cấp lên 25 bảng (trước khi triển khai LH06), không bị thay đổi bởi QA runner.

## 9. Giới hạn

- Kỳ (`term`) hiện tính theo quý dương lịch (Q1–Q4) do bảng `academic_terms` chưa triển khai; khi triển khai `academic_terms` có thể truyền `fromDate`/`toDate` trực tiếp qua API đã hỗ trợ.
- Chưa bao gồm xuất tệp Excel/PDF (`QT05`) và duyệt bản nháp lịch (`LH07`).

## 10. Bàn giao

Review sau PR LH05 (#15). Truy cập mục **Thời khóa biểu** trên cả 4 cổng (`/admin`, `/staff?section=timetable`, `/teacher?section=timetable`, `/student?section=timetable`). Nhánh `feat/LH06-visual-timetable` hiện giữ cục bộ chờ chỉ đạo push/mở PR.
