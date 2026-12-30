# Task Information

- **Task ID:** `HS05`
- **Task Name:** `Hồ sơ học tập 360° theo học viên`
- **Assignee:** `Trần Đình Tình`
- **Branch:** `feat/HS05-student-360-profile`
- **Worktree:** `Không dùng`
- **Status:** `In Review`
- **Last Updated:** `2026-12-29`

## 1. Objective

Xây dựng năng lực **Hồ sơ học tập 360° theo học viên (`HS05`)** cho phép Giáo vụ (`/staff`), Quản trị viên (`/admin`) và Học viên chính chủ (`/student`) tra cứu hợp nhất toàn bộ lịch sử lớp học, biến động học vụ (chuyển lớp `TS05`, bảo lưu & quay lại học `TS07`, kiểm tra xếp lớp `TS01`, danh sách chờ `TS03`), sổ cái học phí & hoàn phí (`HP01`–`HP07`), nhật ký chuyên cần (`KQ01`–`KQ03`), kết quả học tập & chứng chỉ (`CC01`), cùng dòng thời gian sự kiện hợp nhất có hiệu ứng chuyển động mượt mà.

## 2. Scope

- **Trong phạm vi:**
  - Backend FastAPI: dịch vụ tổng hợp chỉ đọc `backend-py/app/core/student_profile_360.py` và endpoint `GET /students/{student_id}/profile-360` tại `backend-py/app/routes/student_profile_360.py` kèm phân quyền RBAC theo vai trò & chủ sở hữu, tự động ẩn ghi chú học vụ nội bộ đối với tài khoản `student`.
  - Frontend React + TypeScript (`src/features/students/`): kiểu dữ liệu, hàm xử lý thuần, service HTTP, unit test `studentProfile360.check.ts`, giao diện `StudentProfile360Panel` + `StudentProfile360TriggerButton` với hiệu ứng chuyển động (`motion/react` spring tab underline, staggered KPI cards, tactile sheen buttons).
  - Ghép nối có chọn lọc trên `/staff` (`StudentDirectoryPanel.tsx`), `/admin` (`AdminWorkspacePage.tsx`), và `/student` (`StudentWorkspacePage.tsx`).
  - Bộ kiểm thử QA cô lập `backend-py/tests/test_hs05_student_360_qa.py` và tài liệu API Contract.
- **Ngoài phạm vi (không chỉnh sửa):**
  - Không thay đổi lược đồ cơ sở dữ liệu (0 migration mới, giữ nguyên bảng hiện có).
  - Không sửa `src/app/router.tsx`, `src/shared/*`, `src/styles/global.css`, `package.json`, không cài thêm dependency mới.

## 3. Dependencies

- Tái sử dụng trực tiếp động cơ tính tỷ lệ chuyên cần & cảnh báo vắng `KQ03` (`compute_student_class_attendance_metrics` từ `backend-py/app/core/attendance_metrics.py`).
- Tái sử dụng động cơ đối soát sổ cái học phí & hoàn phí (`INVOICE_AGGREGATE_COLUMNS_SQL`, `enrich_invoice_row`, `classify_refund_payout_status` từ `backend-py/app/core/tuition_helpers.py`).
- Tái sử dụng motion tokens dùng chung (`SHADCN_EASE`, `SHADCN_SPRING` từ `@/shared/components`) và `motion/react`.

## 4. Planned Files

- `backend-py/app/core/student_profile_360.py` (mới)
- `backend-py/app/routes/student_profile_360.py` (mới)
- `backend-py/app/main.py` (cập nhật đăng ký router)
- `backend-py/tests/test_hs05_student_360_qa.py` (mới)
- `backend-py/tests/run-qa-tests.ps1` (đăng ký suite `test_hs05_student_360_qa.py`)
- `src/features/students/types/studentProfile360.types.ts` (mới)
- `src/features/students/utils/studentProfile360.ts` (mới)
- `src/features/students/services/studentProfile360Api.ts` (mới)
- `src/features/students/tests/studentProfile360.check.ts` (mới)
- `src/features/students/components/studentProfile360.css` (mới)
- `src/features/students/components/StudentProfile360Panel.tsx` (mới)
- `src/features/students/components/StudentDirectoryPanel.tsx` (gắn nút & ngăn Hồ sơ 360°)
- `src/features/students/index.ts` (public exports)
- `src/pages/AdminWorkspacePage.tsx` (gắn nút & ngăn Hồ sơ 360° ở mục Học viên)
- `src/pages/StudentWorkspacePage.tsx` (gắn mục Hồ sơ 360° trên cổng Học viên)
- `docs/api/API-CONTRACT.md` (bổ sung mục 2.27)
- `docs/tasks/HS05-student-360-profile.md` (mới)

## 5. Implementation

- **Phân quyền & Bảo vệ quyền riêng tư theo chủ sở hữu:**
  - `admin` và `staff` được phép tra cứu mọi `student_id > 0` (`internalNotesRedacted: false`).
  - `student` chỉ được truy cập khi tài khoản đã liên kết hồ sơ và `own_student_id == student_id`; mọi truy vấn sang ID khác (kể cả ID không tồn tại) đều trả đồng nhất `403 FORBIDDEN` để chống dò mã hồ sơ (ID enumeration). Toàn bộ các trường `notes` nội bộ trên `students`, `placement_tests`, `waitlist_entries`, `certificates` đều bị lọc thành `null` ở tầng API trước khi trả về.
  - `teacher` truy cập trực tiếp endpoint này bị chặn `403 FORBIDDEN`.
- **Tổng hợp 6 khối nghiệp vụ nhất quán nguồn đơn:**
  1. `student` & `kpis`: định danh, liên kết tài khoản, thống kê lượt học theo trạng thái, chuyên cần tích lũy, điểm trung bình, số chứng chỉ đã cấp, tổng phải thu / thực thu ròng (`netPaid`) / công nợ còn thiếu / số dư bảo lưu đang hiệu lực.
  2. `enrollments`: lịch sử toàn bộ lượt ghi danh kèm chuyên cần từng lớp (`KQ03`), điểm số (`grades`) và chứng chỉ (`CC01`).
  3. `academicChanges`: lịch sử chuyển lớp (`TS05`), bảo lưu & quay lại học (`TS07`), thi xếp lớp đầu vào (`TS01`) và danh sách chờ (`TS03`).
  4. `tuition`: danh sách hóa đơn học phí đã đối soát sổ cái, lịch sử phiếu thu/chi (`tuition_payments`) và yêu cầu hoàn phí (`refund_requests`).
  5. `recentAttendance`: tối đa 50 bản ghi điểm danh gần nhất.
  6. `timeline`: dòng thời gian hợp nhất sắp xếp giảm dần theo `occurredAt` có bộ lọc nhóm (`all`, `academic`, `finance`, `attendance`).
- **Hiệu ứng chuyển động UI (`Motion & Micro-interactions`):**
  - Bổ sung hiệu ứng quét sáng chéo (light-sweep sheen), nhấc nhẹ `translateY(-2px)` và độ nảy nhấn `:active` `scale(0.955)` trên các nút kích hoạt/hành động `.sp360-trigger-btn`, `.sp360-action-btn`, `.sp360-filter-pill`.
  - Thanh gạch chân tab trượt mượt bằng shared layout `motion.span` (`SHADCN_SPRING`), chuyển nội dung tab bằng `AnimatePresence`, lưới 4 thẻ KPI xuất hiện tuần tự (`staggerChildren`), có hỗ trợ `prefers-reduced-motion: reduce`.

## 6. Changed Files

- `backend-py/app/core/student_profile_360.py`: Lõi truy vấn & tổng hợp dữ liệu 360° theo học viên.
- `backend-py/app/routes/student_profile_360.py`: Route `GET /students/{student_id}/profile-360` và kiểm soát RBAC/chủ sở hữu.
- `backend-py/app/main.py`: Gắn `student_profile_360.router`.
- `backend-py/tests/test_hs05_student_360_qa.py`: Bộ kiểm thử QA cô lập 52 assertions cho `HS05`.
- `backend-py/tests/run-qa-tests.ps1`: Đưa `test_hs05_student_360_qa.py` vào pipeline QA chung.
- `backend-py/tests/test_endpoints_smoke.py`: Đổi mốc ngày tạo lịch smoke cứng `2026-12-29` (đã trôi qua giờ hệ thống buổi tối) sang ngày tương lai tương đối không trùng ngày nghỉ lễ.
- `backend-py/tests/test_tk01_performance_benchmark_qa.py`: Khởi tạo sẵn `httpx.Client` ngoài vòng đo độ trễ để không tính chi phí nạp kho chứng chỉ SSL Windows vào thời gian phản hồi API, đồng thời bổ sung đo SLO `<= 300ms` cho `GET /students/1/profile-360`.
- `src/features/students/types/studentProfile360.types.ts`: Kiểu dữ liệu TypeScript cho Hồ sơ 360°.
- `src/features/students/utils/studentProfile360.ts`: Hàm định dạng tiền tệ, phần trăm, nhãn trạng thái, bộ lọc dòng thời gian và bộ đếm tab.
- `src/features/students/services/studentProfile360Api.ts`: Hàm gọi API qua `httpRequest`.
- `src/features/students/tests/studentProfile360.check.ts`: Unit test kiểm chứng toàn bộ hàm tiện ích `studentProfile360`.
- `src/features/students/components/studentProfile360.css`: Stylesheet đóng gói riêng `.sp360-*` và hiệu ứng chuyển động nút/thẻ/tab.
- `src/features/students/components/StudentProfile360Panel.tsx`: Component hiển thị Hồ sơ 360° (chế độ `drawer` và `embedded`) và nút `StudentProfile360TriggerButton`.
- `src/features/students/components/StudentDirectoryPanel.tsx`: Bổ sung nút mở ngăn Hồ sơ 360° trên từng dòng học viên cho Giáo vụ.
- `src/features/students/index.ts`: Xuất public API của feature `students`.
- `src/pages/AdminWorkspacePage.tsx`: Bổ sung cột & ngăn Hồ sơ 360° trong danh sách Học viên của Admin.
- `src/pages/StudentWorkspacePage.tsx`: Bổ sung mục điều hướng `Hồ sơ 360°` (`?section=profile-360`) trên cổng Học viên.
- `docs/api/API-CONTRACT.md`: Bổ sung đặc tả endpoint `GET /students/:id/profile-360`.
- `docs/tasks/HS05-student-360-profile.md`: Hồ sơ theo dõi task `HS05`.

## 7. API & Data Changes

- **Endpoint mới:** `GET /students/{student_id}/profile-360`
  - **Roles:** `admin`, `staff`, `student` (chỉ chính chủ).
  - **Response `200 OK`:** `{ success: true, data: StudentProfile360Data }`.
  - **Error codes:** `401 AUTH_REQUIRED`, `403 FORBIDDEN`, `400 VALIDATION_ERROR` (ID `<= 0` với `staff`/`admin`), `404 NOT_FOUND` (không tồn tại với `staff`/`admin`).
- **Database Schema:** Không thay đổi (0 bảng mới, 0 migration mới).

## 8. Testing

- `npm run typecheck`: PASS (`exit code 0`).
- `npm run lint`: PASS (`exit code 0`).
- `npm run format:check`: PASS (`exit code 0`).
- `npm run build`: PASS (`exit code 0`).
- Toàn bộ `*.check.ts` (bao gồm `studentProfile360.check.ts`): PASS (`exit code 0`).
- `backend-py/tests/run-qa-tests.ps1`: PASS toàn bộ các bộ QA trên database tạm cô lập `*_qa` (riêng `test_hs05_student_360_qa.py` đạt `52/52` assertions PASS).
- **Kịch bản kiểm thử giao diện:**
  1. Đăng nhập Giáo vụ (`/staff`) → mục Học viên → bấm nút **Hồ sơ 360°** tại một học viên → kiểm tra hiệu ứng mở drawer, hiệu ứng trượt gạch chân 5 tab, bộ lọc dòng thời gian và hiển thị ghi chú nội bộ.
  2. Đăng nhập Admin (`/admin?section=students`) → bấm **Hồ sơ 360°** → xác nhận dữ liệu đồng nhất.
  3. Đăng nhập Học viên (`/student?section=profile-360`) → xác nhận hiển thị đầy đủ lịch sử lớp, học phí, chuyên cần, kết quả của chính mình và không lộ bất kỳ ghi chú học vụ nội bộ nào.

## 9. Known Issues

- Không có lỗi tồn đọng trong phạm vi `HS05`.

## 10. Handover

- Nhánh `feat/HS05-student-360-profile` được tách độc lập từ `develop` (`2d41ca0`) đúng chuẩn `AGENTS.md`, không đụng các file dùng chung bị khóa (`router.tsx`, `shared/*`, `global.css`, `package.json`) và không thay đổi schema DB nên có thể mở PR độc lập vào `develop` bất kỳ lúc nào.
