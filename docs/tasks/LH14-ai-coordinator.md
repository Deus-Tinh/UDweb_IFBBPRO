# LH14 · AI Agent điều phối đào tạo (Quy tắc 15)

## 1. Phạm vi & Nguyên tắc an toàn (Quy tắc 15)

- **Nhận yêu cầu tiếng Việt**: Hỗ trợ 4 nhóm nghiệp vụ điều phối thực tế:
  1. `term_reschedule`: Gọi bộ tối ưu lịch cả kỳ (`LH13`), giải thích phạm vi lớp/buổi ảnh hưởng và lớp chưa xếp được.
  2. `substitute_or_makeup`: Tìm giáo viên đủ chuyên môn không trùng lịch/đơn nghỉ (`LH04`, `LH09`) và khung giờ học bù/dời lịch trống trong 14 ngày tới; so sánh song song ưu/nhược điểm giữa **Dạy thay**, **Dời buổi**, và **Hủy + Học bù liên kết**.
  3. `conflict_analysis`: Rà soát xung đột phòng học, ngày lễ (`LH02`) và đơn nghỉ giáo viên (`LH09`) trên lịch đang hoạt động.
  4. `leave_impact`: Thống kê buổi bị ảnh hưởng bởi đơn nghỉ giáo viên, phân tách rõ buổi đã khóa (`Quy tắc 11`) và đề xuất phương án cho buổi chưa khóa.
- **Kiểm soát quyền & Human-in-the-Loop (Quy tắc 15)**:
  - Chỉ `admin` và `staff` được thao tác (`teacher`/`student` bị chặn `403`).
  - AI Agent **chỉ đề xuất**; người phụ trách bấm **Xác nhận áp dụng** hoặc **Từ chối**.
  - **Không tự công bố lịch** (phương án cả kỳ chỉ lưu bản nháp `LH07 status='draft'`) và **không tự duyệt chấm công** (`teacher_timesheets`). Nếu câu yêu cầu đòi tự công bố/tự duyệt công, hệ thống trả cảnh báo chính sách rõ ràng (`policyWarnings`).
  - **Kiểm tra lại xung đột tức thời trước khi lưu**: Khi bấm `/confirm`, hệ thống khóa `schedule_mutex` và chạy lại `LH04 validate_sessions`; nếu có người đặt phòng/giáo viên trước khi duyệt, hệ thống chặn `409 AI_PROPOSAL_CONFLICT`, không lưu bản nháp/lịch mới nào, chuyển đề xuất sang `conflict_blocked` và ghi `audit_logs`.

## 2. Cơ sở dữ liệu

- Migration idempotent: `docs/database/migrations/20261225_lh14_ai_coordinator_proposals.sql` (bảng #37 `ai_coordinator_proposals`).
- Đồng bộ vào `docs/database/schema.sql`, `backend-py/tests/provision_qa_db.py` (37 bảng) và `backend-py/tests/test_legacy_migration_qa.py`.

## 3. API Endpoints

- `GET /ai-coordinator/proposals` — Danh sách lịch sử đề xuất & thống kê trạng thái (`admin`, `staff`).
- `GET /ai-coordinator/proposals/{proposal_id}` — Chi tiết đề xuất, phương án so sánh và kết quả kiểm tra/thực thi.
- `POST /ai-coordinator/proposals` — Gửi yêu cầu tiếng Việt, chạy công cụ điều phối và tạo đề xuất `proposed`.
- `POST /ai-coordinator/proposals/{proposal_id}/confirm` — Người có quyền xác nhận phương án đã chọn (kiểm tra lại xung đột trực tiếp dưới `schedule_mutex`).
- `POST /ai-coordinator/proposals/{proposal_id}/reject` — Từ chối đề xuất kèm lý do, lưu lịch sử.

## 4. Giao diện Frontend

- `src/features/schedules/components/AiCoordinatorPanel.tsx` tích hợp tại tab **"AI Điều phối (LH14)"** trong mục **Xếp lịch học** của `StaffWorkspacePage`.
- Gồm ô nhập yêu cầu tiếng Việt + 4 mẫu gợi ý nhanh, bộ lọc ngữ cảnh (lớp, buổi, giáo viên, ngày bắt đầu), thẻ so sánh phương án (ưu điểm / hạn chế / phạm vi ảnh hưởng), nút duyệt/từ chối và bảng lịch sử đầy đủ.

## 5. Kiểm thử tự động

- `backend-py/tests/test_lh14_ai_coordinator_qa.py` (đăng ký trong `backend-py/tests/run-qa-tests.ps1`).
- `backend-py/tests/test_legacy_migration_qa.py` (nâng cấp 14 → 37 bảng idempotent).
- `backend-py/tests/test_endpoints_smoke.py`.
- Frontend: `npm run typecheck && npm run lint && npm run format:check && npm run build`.
