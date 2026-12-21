# LH05 — Dời buổi, dạy thay và học bù

- **Phụ trách:** Tran Dinh Tinh (Deus-Tinh), hỗ trợ bởi Gemini Neon (chính) và subagent `frontend-lh05`
- **Nhánh:** `feat/LH05-session-adjustments`, từ `feat/LH04-schedule-conflicts@ce96082` (kế thừa LH01–LH04 từ `develop@c2fdd95`)
- **Worktree:** Thư mục làm việc chính
- **Trạng thái:** In Review (chờ nghiệm thu)
- **Cập nhật:** 2026-12-20

## 1. Mục tiêu

Khi dời buổi, phân công giáo viên dạy thay, hủy buổi hoặc xếp học bù đều kiểm tra lại toàn bộ ràng buộc. Giữ nguyên lịch sử phân công, xác định đúng giáo viên thực dạy và liên kết tuyến tính buổi gốc với buổi bù/buổi dời theo [Master Plan](https://docs.google.com/spreadsheets/d/1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc/edit#gid=1585360531) (hạng mục `LH05`, Quy tắc #04, #08, #12, #13).

## 2. Phạm vi

Bao gồm: dời buổi (`reschedule`), phân công dạy thay (`substitute`), hủy buổi (`cancel`), xếp học bù (`makeup`), xem chuỗi lịch sử (`history`), giới hạn quyền theo buổi cho giáo viên dạy thay và ẩn lý do nghỉ/dạy thay riêng tư phía học viên. Chưa bao gồm quy trình đơn xin nghỉ dạy (`LH09`), xác nhận từ giáo viên nhận thay (`LH10`), chấm công thực dạy (`LH12`), duyệt bản nháp lịch (`LH07`) và thông báo tự động (`TB01`).

## 3. Phụ thuộc

Phòng học và lịch ngừng sử dụng (`LH01`), ca học và ngày nghỉ (`LH02`), sinh lịch (`LH03`), kiểm tra xung đột và điều kiện xếp lịch (`LH04`), cùng cột `schedules.makeup_for_schedule_id`.

## 4. Tệp dự kiến

Schema, migration idempotent LH05, backend kiểm tra xung đột theo giáo viên thực dạy, core/route điều chỉnh buổi, phân quyền theo buổi trong `auth`/`teacher`, làm giàu dữ liệu `staff`/`student`, QA backend, feature `schedules`, 3 trang workspace (`Staff`, `Teacher`, `Student`), tài liệu hợp đồng API, ERD, từ điển dữ liệu, quy tắc nghiệp vụ và README.

## 5. Triển khai

- **Khóa & kiểm tra lại toàn bộ điều kiện:** Tất cả 4 thao tác ghi chạy dưới `schedule_mutex` (`GET_LOCK`) và một transaction. Kiểm tra phòng, lịch nghỉ, bảo trì, trùng phòng/lớp/giáo viên/học viên, thiết bị, chuyên môn, giờ rảnh/bận, giới hạn phút dạy ngày/tuần và thời gian di chuyển (loại trừ chính buổi đang dời hoặc đổi giáo viên). Dữ liệu cũ thiếu giờ hoặc `"TBD"` trả `409 SCHEDULE_TIME_UNRESOLVED`.
- **Giáo viên thực dạy hiệu lực:** Truy vấn xung đột và tính tải dạy dùng `COALESCE(session_assignments.teacher_id, classes.teacher_id)` trên bản ghi `status = 'active'`. Khi B dạy thay A, giờ dạy và xung đột chuyển sang B, còn A được giải phóng.
- **Chuỗi buổi gốc – buổi bù không rẽ nhánh:** `schedules.makeup_for_schedule_id` có `UNIQUE KEY uq_schedules_makeup_parent` để chặn tạo hai buổi kế tiếp từ cùng một buổi gốc ở tầng DB. Buổi gốc đã hủy hoặc đã dời vẫn giữ nguyên trạng thái (`cancelled`/`rescheduled`), đóng `checkin_open`, cập nhật `classes.end_date` theo ngày buổi hiệu lực mới nhất và hỗ trợ dời nhiều lần.
- **Quyền theo buổi & bảo mật thông tin (Quy tắc #12):** Giáo viên dạy thay thấy lớp với `accessScope = 'substitute'`, chỉ thấy buổi được phân công trong chi tiết lớp, bị ẩn điểm và khóa quyền thêm lịch (`403 CLASS_ACCESS_DENIED`), sửa điểm (`403 CLASS_ACCESS_DENIED`) hoặc chấm điểm danh/mở check-in buổi khác (`403 SESSION_ACCESS_DENIED`). Giáo viên chính bị chặn thao tác trên buổi đã giao dạy thay. Học viên thấy nhãn `"{B} (dạy thay {A})"` nhưng API không trả trường lý do riêng tư `reason`.

## 6. Tệp thay đổi

- **CSDL & migration:** `docs/database/migrations/20261220_lh05_session_adjustments.sql`, `docs/database/schema.sql`, `backend-py/tests/provision_qa_db.py` (24 → 25 bảng).
- **Backend:** `backend-py/app/core/schedule_conflicts.py`, `backend-py/app/core/schedule_adjustments.py`, `backend-py/app/routes/schedule_adjustments.py`, `backend-py/app/main.py`, `backend-py/app/core/auth.py`, `backend-py/app/routes/staff.py`, `backend-py/app/routes/teacher.py`, `backend-py/app/routes/student.py`.
- **Frontend (`frontend-lh05`):** `src/features/auth/types/auth.types.ts`, `src/features/schedules/types/adjustments.ts`, `src/features/schedules/services/adjustments.ts`, `src/features/schedules/utils/adjustments.ts`, `src/features/schedules/tests/adjustments.check.ts`, `src/features/schedules/components/SessionAdjustmentsTable.tsx`, `src/features/schedules/components/catalog.css`, `src/features/schedules/index.ts`, `src/pages/StaffWorkspacePage.tsx`, `src/pages/TeacherWorkspacePage.tsx`, `src/pages/StudentWorkspacePage.tsx`.
- **QA & tài liệu:** `backend-py/tests/test_lh05_adjustments_qa.py`, `backend-py/tests/test_legacy_migration_qa.py`, `backend-py/tests/run-qa-tests.ps1`, `docs/api/API-CONTRACT.md`, `docs/database/ERD.md`, `docs/database/DATA-DICTIONARY.md`, `docs/database/BUSINESS-RULES.md`, `README.md`, `docs/tasks/LH05-session-adjustments.md`.

## 7. API và dữ liệu

Xem [hợp đồng API mục 2.10](../api/API-CONTRACT.md#210-điều-chỉnh-lịch-dạy-thay-và-học-bù-lh05) và [từ điển dữ liệu](../database/DATA-DICTIONARY.md#điều-chỉnh-buổi-học-và-dạy-thay-lh05). Với DB đã có LH04, chạy [migration LH05](../database/migrations/20261220_lh05_session_adjustments.sql) sau khi sao lưu. Bảng mới `session_assignments` nâng tổng số bảng lên 25, sử dụng cột ảo `active_schedule_id` có `UNIQUE KEY` để bảo đảm tối đa 1 phân công `active` trên mỗi buổi trong khi giữ nguyên lịch sử (`replaced`, `cancelled`).

## 8. Kiểm thử

- **Bộ QA backend cô lập (`backend-py/tests/run-qa-tests.ps1`):** **550/550 đạt** (12/12 suite, exit code `0`) trên DB tạm `ifbbpro_qa_a4a0b04d_qa` và `ifbbpro_legacy_0854a742_qa` (đã tự động xóa sau khi chạy):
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
  - `test_endpoints_smoke.py`: 21/21
  - `test_legacy_migration_qa.py`: 18/18 (đã kiểm tra migration LH05 chạy lặp 2 lần idempotent, đủ 25 bảng và có `uq_schedules_makeup_parent`)
  - _(Cảnh báo cũ không gây lỗi: `StarletteDeprecationWarning` về `httpx` trong `TestClient`.)_
- **Điểm đã phát hiện và sửa trong QA:** `test_lh05_adjustments_qa.py` phát hiện lỗi phân quyền trong `backend-py/app/routes/teacher.py` do thao tác sửa nhiều vị trí vô tình thay `assert_can_write_teacher_class` thành `resolve_teacher_class_access` ở `teacher_create_schedule` và `teacher_save_grade` — đã khôi phục và xác minh lại 99/99 đạt.
- **Frontend:** `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` (`dist/assets/index-DQ7vtRgs.js` = `745.03 kB`) và `git diff --check` đều đạt (exit code `0`). 4 kiểm tra Vite SSR (`verifyRooms`, `verifyCalendar`, `verifyGeneration`, `verifyAdjustments`) đạt (`ALL_4_SSR_CHECKS_PASSED`).
- **Database thật (`ifbbpro_center`):** Không bị thay đổi (giữ nguyên **17 bảng**), không còn DB tạm `ifbbpro_qa_*` tồn đọng.

## 9. Giới hạn

- `ScheduleSlotField` (dùng lại trong modal `Dời buổi`/`Xếp bù` của `StaffWorkspacePage`) đang dùng HTML ID tĩnh (`sch-preset`, `sch-slot`), nên khi mở modal đồng thời trên trang có sẵn form tạo buổi lẻ sẽ tạm xuất hiện trùng ID DOM (xử lý React vẫn hoạt động bình thường). Có thể tách ID động bằng `useId()` ở task kế tiếp.
- Chưa có bước giáo viên nhận thay bấm xác nhận (`LH10`) hoặc đơn xin nghỉ dạy (`LH09`); hiện Giáo vụ/Admin trực tiếp phân công dạy thay kèm lý do bắt buộc.
- Chưa có thông báo tự động tới giáo viên/học viên (`TB01`) và chưa tách chấm công giờ thực dạy (`LH12`).

## 10. Bàn giao

Review sau LH04. Giáo vụ vào `/staff?section=schedules` để dùng bảng điều chỉnh (`Dời buổi`, `Dạy thay`, `Hủy buổi`, `Xếp bù`, `Lịch sử`). Giáo viên dạy thay vào `/teacher` chỉ thấy buổi được giao. Học viên vào `/student?section=schedules` xem tên giáo viên thực dạy và nhãn `Học bù`/`Đã dời` (không hiển thị lý do nội bộ). Chỉ làm việc cục bộ; chưa push, tạo PR, merge, cập nhật Google Sheets hay chạy migration trên `ifbbpro_center`.
