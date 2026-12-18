# Task Information

- **Task ID:** `BE02` (gom sửa `BUG-08` đến `BUG-12` & chuẩn hóa môi trường Python)
- **Task Name:** Sửa `BUG-08` đến `BUG-12`, chuẩn hóa `.venv` Python và QA cô lập
- **Assignee:** Thành viên backend / AI Coding Agent (đối chiếu Master Plan: cột `Thành viên` ở `HT02`, `HT03`, `KQ01`, `HP07`, `T08` đang để trống; ghi nhận để reviewer/team gán người phụ trách chính thức)
- **Branch:** `fix/BE02-bug08-12-python-env`
- **Worktree:** Không dùng (tách từ `develop` tại commit `3984fdd`)
- **Status:** `In Review`
- **Last Updated:** `2026-12-18`

## 1. Objective

- Khắc phục triệt để 5 vấn đề bàn giao `BUG-08`..`BUG-12`:
  - **`BUG-08`:** Loại bỏ phụ thuộc `Invoice ID 1` legacy trong bộ test học phí, giúp QA chạy độc lập trên database cài mới và chạy lại nhiều lần không cần reset tay.
  - **`BUG-09`:** Triệt tiêu race condition ghi đè điểm danh khi học viên tự check-in đồng thời hoặc sau khi giáo viên/Admin đã chấm (`INSERT` thuần + khóa đơn điệu `schedules FOR UPDATE`).
  - **`BUG-10`:** Tính `Thực thu` (`netPaid`) theo số tiền **đã chi hoàn có chứng từ** (`disbursedRefundAmount`), tách riêng khoản **Chờ chi** (`pendingPayoutAmount`), phân biệt ca cũ `legacy_unreconciled`, giữ `refundableBalance` chính xác và đồng bộ toàn bộ Backend + Frontend.
  - **`BUG-11`:** Chuẩn hóa script đọc đối soát dữ liệu legacy (`20261218_bug01_*`, `20261218_bug05_*`) và bổ sung suite QA nâng cấp `test_legacy_migration_qa.py` kiểm chứng idempotency trên fixture pre-Sprint-0 mà không đụng tới `ifbbpro_center`.
  - **`BUG-12`:** Đóng lỗ hổng tự đăng ký ở môi trường `production` (`IFBBPRO_APP_ENV` phía server thay cho header `Host` và cờ đơn lẻ) kèm validate bí mật JWT lúc khởi động (`lifespan`).
- Chuẩn hóa môi trường Python `3.11` sạch (không `--system-site-packages`, lock `requirements.txt`), bỏ `USE`/`CREATE DATABASE` cứng trong SQL dùng chung, chuẩn hóa runner dev/QA có handshake `/health` và cập nhật README cho thành viên mới.

## 2. Scope

- **Trong phạm vi:** `backend-py/` (config, core helpers, routes, scripts, tests, runners, `requirements.txt`), `docs/database/schema.sql`, `docs/database/seeds/dev_seed.sql`, `docs/database/migrations/20261217_*` & `20261218_bug05_*`, `src/features/auth/` (`types`, `utils/tuitionAccounting.ts`, `tests/tuitionAccounting.check.ts`, `index.ts`), `src/pages/{Admin,Staff,Student}WorkspacePage.tsx`, và các tài liệu (`README.md`, `API-CONTRACT.md`, `BUSINESS-RULES.md`, `KNOWN-ISSUES.md`, `DECISIONS.md`, file task này).
- **Ngoài phạm vi:** Không sửa `package.json`, `src/app/router.tsx`, `src/styles/global.css`, `backend-php/`, không sửa trực tiếp dữ liệu trên database `ifbbpro_center`, không ghi tự ý lên Google Sheet Master Plan khi cột `Thành viên` đang trống, và không push/merge nhánh `main`/`develop`.

## 3. Dependencies & Master Plan Cross-Check

- **Base branch:** `origin/develop` (`3984fdd` — merge commit `BE01`).
- **Master Plan (`1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc`):**
  - Kiểm tra công khai trên bảng kế hoạch trước khi code cho thấy các dòng liên quan tới auth/học phí/điểm danh (`HT02`, `HT03`, `KQ01`, `HP07`, `T08`) hiện để **trống** cột `F` (`Thành viên`), chưa có tên người nhận việc hay PR xung đột trên repo (`gh pr list` không còn PR mở xung đột sau PR #5).
- **Phụ thuộc còn mở ở Sprint sau:** `AUTH04` (`student_link_requests` UI/API), hạ tầng SMTP/OTP thật (`KI-005`), và quyết định nghiệp vụ hủy/chi thất bại khoản hoàn `pending_payout` (`KI-011`).

## 4. Planned Files

- `backend-py/requirements.txt`, `backend-py/start-dev.ps1`
- `backend-py/app/{config.py,main.py,core/auth.py,core/tuition_helpers.py,routes/{auth,admin,staff,student,teacher}.py}`
- `backend-py/tests/{provision_qa_db.py,run-qa-tests.ps1,test_auth03_backend.py,test_sprint0_phase2_qa.py,test_sprint0_phase3_tuition_qa.py,test_legacy_migration_qa.py}`
- `docs/database/{schema.sql,seeds/dev_seed.sql,migrations/20261217_auth03_register_security.sql,migrations/20261218_bug05_tuition_reconciliation_check.sql}`
- `src/features/auth/{index.ts,types/auth.types.ts,utils/tuitionAccounting.ts,tests/tuitionAccounting.check.ts}` & `src/pages/{Admin,Staff,Student}WorkspacePage.tsx`
- Tài liệu bàn giao & quy chuẩn (`README.md`, `API-CONTRACT.md`, `BUSINESS-RULES.md`, `KNOWN-ISSUES.md`, `DECISIONS.md`, `docs/tasks/BE02-bug08-12-python-env.md`).

## 5. Implementation

1. **Môi trường Python & QA cô lập (`BUG-08` & Section 8):**
   - Tạo lại `backend-py/.venv` trên `Python 3.11.4` với `include-system-site-packages = false`, chốt 31 phiên bản thư viện trong `backend-py/requirements.txt` và xác nhận sạch bằng `python -m pip check`.
   - Loại bỏ `CREATE DATABASE` / `USE ifbbpro_center;` khỏi `schema.sql`, `dev_seed.sql` và `20261217_auth03_register_security.sql`; bổ sung `backend-py/tests/provision_qa_db.py` mặc định dựng DB tạm riêng theo từng lượt chạy (`ifbbpro_qa_<8hex>_qa`) rồi tự dọn, từ chối xóa DB có sẵn nếu thiếu `--allow-reset` / `-AllowResetExisting`, kiểm tra nghiêm tên DB QA (`*_qa` / `*_test`), cấm câu lệnh chuyển DB và kiểm tra `SELECT DATABASE()`.
   - `run-qa-tests.ps1` kiểm tra cổng trống trước khi chạy Uvicorn, xác minh handshake `/health` trả đúng `qaRunId` + `databaseName` và chạy độc lập cả 5 suite để không che khuất kết quả smoke/migration.
2. **`BUG-08`:** Viết lại `test_sprint0_phase3_tuition_qa.py` tự tạo hóa đơn fixture mới (5.000.000 ₫), kiểm tra toàn bộ vòng đời và đối chiếu snapshot giữ nguyên 100% hóa đơn có sẵn sau khi test chạy xong.
3. **`BUG-09`:** `student_check_in` khóa `schedules ... FOR UPDATE` rồi thực thi `INSERT INTO attendance` thuần cho nhánh học viên (không dùng `ON DUPLICATE KEY UPDATE`), bắt lỗi trùng khóa `1062` -> `409 ALREADY_MARKED` để không ghi đè bản ghi GV/Admin hoặc lượt check-in trước; `teacher_toggle_checkin` và `teacher_mark_attendance` dùng chung thứ tự khóa `schedules -> enrollments -> attendance -> audit_logs`.
4. **`BUG-10`:** Tách module `backend-py/app/core/tuition_helpers.py` và `src/features/auth/utils/tuitionAccounting.ts`: `decision('approved')` ghi dòng `'refund'` (`pending_payout`) trong `tuition_payments` và giữ nguyên `tuition_invoices.amount_refunded`/`payment_status` cùng `netPaid`; `refundableBalance` trừ trước phần `pending_payout` + `disbursed` + `legacy_unreconciled` (và khóa về `0` với mã `409 RECONCILIATION_REQUIRED` nếu hóa đơn còn khoản hoàn lịch sử chưa đối soát); chỉ `disburse` mới cập nhật `amount_refunded` (bảo toàn mọi khoản legacy chỉ lưu trên hóa đơn + cộng dồn phần đã chi qua sổ cái), `payment_status` và trừ `netPaid`. Đồng bộ nhãn `Thực thu`, `Chờ chi`, `Đã chi hoàn`, `Legacy chờ đối soát` trên Staff/Admin/Student Workspace.
5. **`BUG-11` (Đối soát `ifbbpro_center` chỉ đọc & đường nâng cấp legacy):**
   - Mở rộng `20261218_bug05_tuition_reconciliation_check.sql` thành 6 truy vấn đối soát quan hệ chỉ đọc.
   - Kiểm tra chỉ đọc trên `ifbbpro_center` ghi nhận đúng trạng thái lịch sử cần xác minh thủ công (không hề chỉnh sửa `ifbbpro_center`):
     - **Điểm danh (`20261218_bug01_*`):** 2 bản ghi `attendance.id = 1, 2` mang `session_date = 2026-12-15` nhưng trỏ tới `schedule_id = 2` (`2026-12-19`) và `schedule_id = 4` (`2026-12-20`) — cần GV/sổ đầu bài xác nhận lại ngày thực tế hay ID buổi học đúng trước khi chạy `UPDATE` có điều kiện.
     - **Học phí (`20261218_bug05_*`):** Hóa đơn `PT-2026-001` (`tuition_invoices.id = 1`) có `amount_due = 3.510.000`, `amount_paid = 3.510.000`, `amount_refunded = 1.000.000`, `payment_status = 'refunded'`, gắn `refund_requests.id = 1` (`status = 'approved'`, `disbursed_at IS NULL`), `0` dòng `tuition_payments`, và `audit_logs.id = 34` chỉ ghi `APPROVE_REFUND` — chưa có chứng từ chi thực tế, cần kế toán/Admin đối chiếu phiếu chi trước khi cập nhật có điều kiện.
     - **Thu cũ chưa có ledger:** Các hóa đơn đã thu trước khi bật `tuition_payments` sẽ hiện ở truy vấn số 4 của `bug05` nếu chưa bổ sung chứng từ thu.
   - **Hướng dẫn áp dụng & phục hồi an toàn cho DB chính sau này:**
     1. Sao lưu trước qua `mysqldump` ra ngoài repo (`D:\xampp\tmp\ifbbpro_backup.sql`).
     2. Chạy `20261218_bug01_attendance_remediation_check.sql` và `20261218_bug05_tuition_reconciliation_check.sql` để chốt danh sách bản ghi lệch.
     3. Chạy 3 migration theo đúng thứ tự (`20261217_*`, `20261218_sprint0_schedules_*`, `20261218_sprint0_tuition_*`) bằng `mysql -D ifbbpro_center -e "SOURCE ..."` (đã kiểm chứng chạy lại 2 lần hoàn toàn idempotent qua `test_legacy_migration_qa.py`).
     4. Với các ca thiếu chứng từ (`attendance.id IN (1, 2)`, `PT-2026-001`), chỉ sửa bằng câu lệnh có `WHERE` kèm chứng từ sau khi chủ dự án/kế toán xác minh; nếu có sai sót sau nâng cấp, khôi phục tức thì từ file dump sao lưu trước bước 1 (`mysql -D ifbbpro_center < D:\xampp\tmp\ifbbpro_backup.sql`).
6. **`BUG-12`:** Chuẩn hóa `resolve_app_env()`, `validate_runtime_config()` (chặn khởi động fail-closed ở `lifespan` khi bỏ trống `IFBBPRO_APP_ENV`, đặt sai giá trị, hoặc `production` dùng JWT secret mặc định/dưới 32 byte; `start-dev.ps1` khai báo tường minh `development` khi chạy dev cục bộ), bỏ kiểm tra `Host`, và giữ `can_auto_activate_registration()` luôn trả `False` ở `production` (`503 EMAIL_VERIFICATION_REQUIRED`) tới khi `EMAIL_VERIFICATION_IMPLEMENTED = True` với hạ tầng OTP/Link thật.
7. **Đồng bộ `origin/develop` (`b1f502f`) & Prettier CI:** Ghép `origin/develop` mới nhất (`merge commit fcc59c4`) và chuẩn hóa định dạng Prettier cho `.github/rulesets/main.json` để `npm run format:check` xanh.

## 6. Changed Files

- **Backend & Scripts:** `backend-py/requirements.txt`, `backend-py/start-dev.ps1`, `backend-py/app/config.py`, `backend-py/app/main.py`, `backend-py/app/core/{auth.py,tuition_helpers.py}`, `backend-py/app/routes/{auth.py,admin.py,staff.py,student.py,teacher.py}`.
- **QA Tests:** `backend-py/tests/{provision_qa_db.py,run-qa-tests.ps1,test_auth03_backend.py,test_sprint0_phase2_qa.py,test_sprint0_phase3_tuition_qa.py,test_legacy_migration_qa.py}`.
- **Database & Migrations:** `docs/database/{schema.sql,seeds/dev_seed.sql,migrations/20261217_auth03_register_security.sql,migrations/20261218_bug05_tuition_reconciliation_check.sql}`.
- **Frontend:** `src/features/auth/{index.ts,types/auth.types.ts,utils/tuitionAccounting.ts,tests/tuitionAccounting.check.ts}`, `src/pages/{AdminWorkspacePage.tsx,StaffWorkspacePage.tsx,StudentWorkspacePage.tsx}`.
- **Build & Ruleset:** `.github/rulesets/main.json` (định dạng Prettier sau khi ghép `origin/develop` `b1f502f`).
- **Docs:** `README.md`, `docs/api/API-CONTRACT.md`, `docs/database/BUSINESS-RULES.md`, `docs/known-issues/KNOWN-ISSUES.md`, `docs/decisions/DECISIONS.md`, `docs/tasks/BE02-bug08-12-python-env.md`.

## 7. API & Data Changes

- Không thêm cột mới ngoài schema 17 bảng đã có ở `BE01`/`Sprint 0`; mở rộng JSON trả ra cho hóa đơn (`approvedRefundAmount`, `pendingPayoutAmount`, `disbursedRefundAmount`, `legacyUnreconciledRefundAmount`, `hasLegacyUnreconciledRefund`, giữ `amountRefunded = disbursedRefundAmount` để tương thích) và yêu cầu hoàn (`payoutStatus`), cùng mã lỗi `409 RECONCILIATION_REQUIRED` ở `/admin/refunds/:id/disburse`.
- `POST /auth/register` trên `production` khóa cứng `503 EMAIL_VERIFICATION_REQUIRED` bất kể `Host` hoặc cờ đơn lẻ `IFBBPRO_EMAIL_VERIFICATION_ENABLED`.

## 8. Testing

- Chạy trên `Python 3.11.4` (`.venv` sạch, `pip check` sạch), MariaDB `10.4.32` cô lập (`ifbbpro_center_qa` & `ifbbpro_center_legacy_qa`, tuyệt đối không ghi vào `ifbbpro_center`):
  - `run-qa-tests.ps1` lần 1 (cài mới) & lần 2 (`-SkipProvisionFresh`): **5/5 suite pass** (`test_auth03_backend.py`: 42/42, `test_sprint0_phase2_qa.py`: 35/35, `test_sprint0_phase3_tuition_qa.py`: 19/19, `test_endpoints_smoke.py`: 19/19, `test_legacy_migration_qa.py`: 13/13).
  - Unit check TypeScript (`permissions`, `authRedirectAndValidation`, `scheduleSelection`, `tuitionAccounting`): pass (`ALL_FE_CHECKS_PASS`).
  - `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`, `git diff --check`: đều pass.
  - Kiểm tra UI trực tiếp: trang `/` render sạch kết nối QA FastAPI (`localhost:15173`), còn thao tác click tương tác trên `/staff`, `/admin`, `/teacher`, `/student` bị timeout script `30000ms` ở harness `webview_browser` nên phần này được xác minh chủ yếu bằng automated API integration test + unit check TypeScript.

## 9. Known Issues

- `KI-005`: Mở đăng ký công khai trên Production cần hạ tầng SMTP + OTP/Link thật.
- `KI-008`, `KI-010`: Dữ liệu lịch sử trên `ifbbpro_center` vẫn giữ nguyên chờ chủ dự án đối soát chứng từ.
- `KI-011`: Cần chốt chính sách nghiệp vụ cho phép hủy hay giữ khóa khoản hoàn đã duyệt (`pending_payout`) trước khi chi.

## 10. Handover

- Thành viên mới chỉ cần làm theo mục **Đường cài mới chuẩn trên Windows** trong `README.md` và chạy `.\backend-py\tests\run-qa-tests.ps1` để sẵn sàng dev mà không ảnh hưởng DB chính hay phụ thuộc package toàn máy.
- Xem bảng tóm tắt bàn giao chi tiết (`BUG-08`..`BUG-12`, điều kiện Production, tình trạng `ifbbpro_center`) tại báo cáo kết thúc task `BE02`.
