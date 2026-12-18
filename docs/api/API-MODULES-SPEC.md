# Đặc tả API & Dữ liệu mẫu theo Module (`KT02` — Bước 02 đến Bước 07)

> **Phạm vi:** Bổ sung hợp đồng REST API chi tiết cho các module nghiệp vụ chưa triển khai (từ `AUTH04`/`AUTH05` đến Bước 02–07 trong `LỘ TRÌNH`), tuân thủ nghiêm định dạng phản hồi và chuẩn bảo mật trong [API-CONTRACT.md](./API-CONTRACT.md) và lược đồ bảng trong [ERD.md](../database/ERD.md).  
> **Lưu ý:** Các endpoint đã chạy thực tế ở Sprint 0 xem tại Mục 2 của [API-CONTRACT.md](./API-CONTRACT.md). Khi triển khai từng endpoint dưới đây vào `backend-php/`, chuyển trạng thái tương ứng sang Mục 2 của `API-CONTRACT.md`.

---

## 1. Quy ước chung cho toàn bộ Endpoint danh sách

- **Phân trang, tìm kiếm, sắp xếp:** `?page=1&pageSize=20&search=<keyword>&sortBy=<field>&sortOrder=asc|desc` (`pageSize` tối đa `100`).
- **Định dạng danh sách phân trang chuẩn:**

```json
{
  "success": true,
  "data": {
    "items": [],
    "meta": {
      "page": 1,
      "pageSize": 20,
      "totalItems": 42,
      "totalPages": 3
    }
  }
}
```

- **Mã lỗi chuẩn bổ sung theo nghiệp vụ:**
  - `400 VALIDATION_ERROR`: Dữ liệu đầu vào sai định dạng (luôn kèm `details: { field: [...] }`).
  - `403 FORBIDDEN` / `CLASS_ACCESS_DENIED`: Sai vai trò hoặc truy cập ngoài phạm vi sở hữu.
  - `409 DUPLICATE_ENROLLMENT` / `CLASS_FULL` / `SCHEDULE_CONFLICT`: Vi phạm ràng buộc nghiệp vụ cứng.
  - `409 LOCKED_RESOURCE`: Buổi học/bảng điểm đã khóa, cần Admin mở khóa kèm `overrideReason`.

---

## 2. Tài khoản mở rộng (`AUTH04` & `AUTH05` — Bước 02)

| Method & Path                                   | Vai trò          | Mục đích & Ràng buộc chính                                                                                      |
| ----------------------------------------------- | ---------------- | --------------------------------------------------------------------------------------------------------------- |
| `GET /staff/student-link-requests`              | `staff`, `admin` | Liệt kê yêu cầu liên kết hồ sơ học viên (`?status=pending\|approved\|rejected\|expired`).                       |
| `POST /staff/student-link-requests/:id/approve` | `staff`, `admin` | Duyệt liên kết `students.user_id` trong Transaction `FOR UPDATE`, cấp mã/luồng đặt mật khẩu mới + `audit_logs`. |
| `POST /staff/student-link-requests/:id/reject`  | `staff`, `admin` | Từ chối kèm `reason`, giải phóng email ngay trên `users` và lưu lịch sử trên `student_link_requests`.           |
| `GET /auth/profile`                             | Đã đăng nhập     | Xem hồ sơ cá nhân theo vai trò hiện tại.                                                                        |
| `PATCH /auth/profile`                           | Đã đăng nhập     | Cập nhật thông tin liên hệ cơ bản (không cho đổi `role`, `studentCode`, `teacherCode`).                         |
| `POST /auth/change-password`                    | Đã đăng nhập     | Đổi mật khẩu (`{ currentPassword, newPassword, newPasswordConfirm }`), tăng `session_version` thu hồi token cũ. |

---

## 3. Cổng thông tin công khai (Public Portal)

| Method & Path                   | Vai trò | Request / Query                                     | Response `data` mẫu                                                       |
| ------------------------------- | ------- | --------------------------------------------------- | ------------------------------------------------------------------------- |
| `GET /courses?featured=1`       | Public  | `featured`, `languageGroup`                         | `{ items: [{ id, courseCode, title, levelLabel, promoFee, ... }] }`       |
| `GET /schedules?type=exam`      | Public  | `type=exam`                                         | `{ items: [{ id, scheduleCode, title, eventDate, timeSlot, location }] }` |
| `GET /announcements?featured=1` | Public  | `featured`, `category`                              | `{ items: [{ id, category, title, slug, excerpt, publishedAt }] }`        |
| `POST /consultations`           | Public  | `{ fullName, phone, email?, targetProgram, note? }` | `201 { id, status: 'new' }` (rate-limited, validate SĐT VN)               |

---

## 4. Học viên & Giáo viên (`HS01`–`HS06`, `GV01` — Bước 02)

| Method & Path                                                       | Vai trò                                  | Mục đích & Ràng buộc chính                                                                                                         |
| ------------------------------------------------------------------- | ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `GET /students`                                                     | `staff`, `admin`                         | Tìm kiếm & lọc đa tiêu chí (`search`, `courseId`, `classId`, `status`, `hasDebt`).                                                 |
| `POST /students/check-duplicate`                                    | `staff`, `admin`                         | Kiểm tra cảnh báo trùng SĐT / họ tên + ngày sinh (`HS03`) trả về danh sách hồ sơ nghi trùng (không chặn).                          |
| `POST /students`                                                    | `staff`, `admin`                         | Tạo hồ sơ học viên đầy đủ (`fullName`, `phone`, `email?`, `dateOfBirth?`, `guardianName?`, `guardianPhone?`, `confirmDuplicate?`). |
| `GET /students/:id`                                                 | `staff`, `admin`                         | Hồ sơ học tập **360°** (`profile`, `enrollments`, `transfers`, `reservations`, `tuitionSummary`, `attendanceStats`, `grades`).     |
| `PATCH /students/:id`                                               | `staff`, `admin`                         | Cập nhật thông tin liên hệ, tệp đính kèm + ghi `audit_logs`.                                                                       |
| `POST /students/import` / `GET /students/export`                    | `staff`, `admin`                         | Nhập Excel (báo lỗi theo từng dòng `rowErrors[]`) và xuất Excel theo bộ lọc hiện tại (`HS06`).                                     |
| `GET /teachers` / `POST /teachers` / `PATCH /teachers/:id`          | `staff`, `admin`                         | Quản lý hồ sơ GV, chuyên môn (`teacher_qualifications`), cơ sở và giới hạn giờ dạy/tuần (`GV01`).                                  |
| `GET /teachers/:id/availability` / `PUT /teachers/:id/availability` | `teacher` (chính mình), `staff`, `admin` | Khai báo khung giờ rảnh, khung bận và ca ưu tiên (`preference: 'preferred'\|'available'\|'unavailable'`).                          |

### Ví dụ Response `POST /students/check-duplicate` (`HS03`)

```json
{
  "success": true,
  "data": {
    "hasPotentialDuplicate": true,
    "matches": [
      {
        "id": 1,
        "studentCode": "HV-001",
        "fullName": "Nguyễn Gia An",
        "phone": "0912000111",
        "dateOfBirth": "2005-04-12",
        "matchedBy": ["phone"]
      }
    ]
  }
}
```

---

## 5. Danh mục Đào tạo, Phòng học, Ca học & Nghỉ lễ (`DT01`–`DT06`, `LH01`–`LH02` — Bước 02)

| Method & Path                                                   | Vai trò                      | Mục đích & Ràng buộc chính                                                                              |
| --------------------------------------------------------------- | ---------------------------- | ------------------------------------------------------------------------------------------------------- |
| `GET/POST/PATCH /courses`, `GET/PUT /courses/:id/grading-rules` | `admin`, `staff`             | Quản lý ngôn ngữ, khóa học, học phí chuẩn và cấu hình trọng số/điều kiện đạt (`DT01–03`).               |
| `GET/POST/PATCH /academic-terms`, `/intakes`                    | `admin`, `staff`             | Quản lý học kỳ và đợt mở lớp.                                                                           |
| `GET/POST/PATCH /campuses`, `/rooms`, `/time-slots`             | `admin`, `staff`             | Quản lý cơ sở, phòng học, sức chứa, thiết bị, lịch bảo trì phòng và khung ca học (`LH01–02`).           |
| `GET/POST/DELETE /holidays`                                     | `admin` (ghi), `staff` (xem) | Khai báo ngày nghỉ theo cơ sở; `POST /holidays` trả thêm `affectedPublishedSchedules[]` cần dời/bù.     |
| `GET/POST/PATCH /classes`, `PATCH /classes/:id/status`          | `staff`, `admin`             | Mở lớp theo đợt, theo dõi vòng đời (`open` → `ongoing` → `completed` / `cancelled`), chặn xếp khi đóng. |

---

## 6. Tuyển sinh, Xếp lớp, Chuyển lớp & Bảo lưu (`TS01`–`TS07` — Bước 03 & 06)

| Method & Path                    | Vai trò          | Mục đích & Ràng buộc chính                                                                                                                                                                                                                                                      |
| -------------------------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /placement-tests`          | `staff`, `admin` | Lưu điểm đầu vào các kỹ năng và trả gợi ý danh sách khóa/lớp phù hợp (`TS01`).                                                                                                                                                                                                  |
| `GET/POST /waitlists`            | `staff`, `admin` | Ghi nhận danh sách chờ theo khóa và ca mong muốn; chưa giữ chỗ và chưa tạo `tuition_invoices` (`TS03`).                                                                                                                                                                         |
| `POST /enrollments`              | `staff`, `admin` | **Transaction `FOR UPDATE` trên `classes`:** kiểm tra trạng thái lớp, sĩ số `max_students`, trùng cùng khóa/đợt (`409 DUPLICATE_ENROLLMENT`), trùng lịch HV (`409 SCHEDULE_CONFLICT`) → tạo 1 `enrollments` (`confirmed`) + tự sinh đúng 1 `tuition_invoices` (`TS04`, `HP01`). |
| `POST /enrollments/:id/transfer` | `staff`, `admin` | Chuyển sang lớp đích (`targetClassId`): kiểm tra chỗ/lịch lớp đích, giữ lịch sử, tính chênh lệch phí (`TS05`).                                                                                                                                                                  |
| `POST /enrollments/:id/reserve`  | `staff`, `admin` | Bảo lưu đúng 1 lượt học (`reservedUntil`, `reason`), nhả chỗ lớp, bảo toàn số dư (`TS06`).                                                                                                                                                                                      |
| `POST /enrollments/:id/resume`   | `staff`, `admin` | Học lại sau bảo lưu (`targetClassId`): kiểm hạn bảo lưu, chỗ, lịch và cấn trừ số dư tối đa 1 lần (`TS07`).                                                                                                                                                                      |

---

## 7. Lịch giảng dạy, Dạy thay, Học bù, Chấm công & AI Agent (`LH03`–`LH14` — Bước 03 & 07)

| Method & Path                                                                                 | Vai trò                                           | Mục đích & Ràng buộc chính                                                                                                   |
| --------------------------------------------------------------------------------------------- | ------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| `POST /classes/:id/schedules/generate`                                                        | `staff`, `admin`                                  | Tự sinh đủ `sessions_count` buổi theo ca, trừ `holidays` theo cơ sở, tính `end_date` và trả danh sách xung đột (`LH03–04`).  |
| `GET /schedules/calendar`                                                                     | Đã đăng nhập (theo scope)                         | Tra cứu TKB trực quan (`from`, `to`, `campusId`, `roomId`, `classId`, `teacherId`); HV tự lọc theo lớp đã ghi danh (`LH06`). |
| `POST /schedules/versions/:id/publish` / `lock`                                               | `staff`, `admin`                                  | Duyệt & công bố lịch nháp (`LH07`); mở khóa buổi đã chốt cần `admin` + `overrideReason`.                                     |
| `POST /teacher-leaves`, `PATCH /teacher-leaves/:id/decision`                                  | `teacher` (tạo), `staff`/`admin` (duyệt)          | Xin nghỉ dạy, tự liệt kê các buổi bị ảnh hưởng và chặn phân công mới trong thời gian nghỉ đã duyệt (`LH09`).                 |
| `POST /substitutions`, `PATCH /substitutions/:id/respond`, `PATCH /substitutions/:id/approve` | `staff` (đề xuất/duyệt), `teacher` (nhận/từ chối) | Quy trình 2 bước: GV nhận thay xác nhận trước → Giáo vụ duyệt; chỉ cấp quyền theo đúng `schedule_id` (`LH10`).               |
| `POST /schedules/:id/makeup`                                                                  | `staff`, `admin`                                  | Tạo buổi học bù liên kết `makeup_for_schedule_id`, kiểm tra trùng 4 đối tượng, tính lại ngày kết thúc (`LH11`).              |
| `POST /timesheets/check`, `PATCH /timesheets/:id/approve`                                     | `teacher` (ghi giờ/sổ), `staff` (duyệt)           | Đối chiếu giờ vào/ra + sổ đầu bài; GV không tự duyệt; buổi hủy = 0; chặn duyệt trùng (`LH12`).                               |
| `POST /schedules/optimize` (Đợt sau)                                                          | `staff`, `admin`                                  | Chạy job tối ưu lịch theo kỳ (`schedule_generation_jobs`, gọi Python OR-Tools CP-SAT) và trả báo cáo buổi chưa xếp (`LH13`). |
| `POST /ai-agent/schedule-proposal` (Đợt sau)                                                  | `staff`, `admin`                                  | Nhận yêu cầu tiếng Việt, trả phương án so sánh lịch cũ/mới + giải thích xung đột; chờ gọi endpoint duyệt riêng (`LH14`).     |

---

## 8. Học phí mở rộng, Điểm danh, Bảng điểm & Báo cáo (`HP02`, `HP04`, `KQ02`–`KQ05`, `QT01`–`QT05`)

| Method & Path                                                                                                 | Vai trò                                | Mục đích & Ràng buộc chính                                                                                              |
| ------------------------------------------------------------------------------------------------------------- | -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `POST /tuition/invoices/:id/discounts`                                                                        | `staff` (đề nghị), `admin` (duyệt)     | Miễn giảm/học bổng theo % hoặc số tiền kèm lý do (Maker-Checker, `HP02`).                                               |
| `POST /tuition/payments/:id/void-request`, `POST /admin/payments/:id/void-decision`                           | `staff` (đề nghị), `admin` (duyệt)     | Hủy phiếu thu sai giữ nguyên chứng từ gốc (không xóa cứng) và khôi phục đúng công nợ (`HP04`).                          |
| `GET /tuition/invoices/:id/receipt`                                                                           | `admin`, `staff`, `student` (của mình) | Trả dữ liệu chuẩn hóa để render **Mẫu 02 — Phiếu thu học phí** (`PT06`).                                                |
| `PUT /schedules/:id/lesson-log`                                                                               | `teacher` (đúng buổi), `admin`         | Lưu nội dung bài dạy, bài tập về nhà (`KQ02`, `DT06`), kiểm tra hạn sửa sau buổi học.                                   |
| `POST /classes/:id/grades/finalize`                                                                           | `staff`, `admin`                       | Kiểm tra đủ điểm bắt buộc & chuyên cần (bỏ buổi hủy) trước khi chốt công bố và gợi ý cấp độ tiếp (`KQ05`).              |
| `GET /reports/overview`, `/reports/enrollments`, `/reports/tuition-reconciliation`, `/reports/teaching-hours` | Theo `RBAC-MATRIX.md`                  | Báo cáo tổng quan, tuyển sinh, đối soát thu–giảm–hoàn–nợ (loại chuyển nội bộ khỏi thu mới) và giờ thực dạy (`QT01–04`). |
| `GET /reports/export?type=...&format=xlsx\|pdf`                                                               | Theo `RBAC-MATRIX.md`                  | Xuất file Excel/PDF áp dụng cùng giới hạn quyền truy cập của người xuất (`QT05`).                                       |
