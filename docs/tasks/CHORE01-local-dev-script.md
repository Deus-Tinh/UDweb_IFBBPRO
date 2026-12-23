# Task Information

- **Task ID:** `CHORE01`
- **Task Name:** Chạy toàn bộ môi trường local bằng một lệnh và dọn file rác
- **Assignee:** `Deus-Tinh`
- **Branch:** `chore/CHORE01-local-dev-script`
- **Worktree:** Không dùng
- **Status:** `In Review`
- **Last Updated:** `2026-12-21`

## 1. Objective

Giảm số bước khởi động môi trường dev từ 3 cửa sổ thủ công (MySQL XAMPP, Backend FastAPI, Frontend Vite) xuống còn một lệnh `npm run dev:all`, kèm lệnh `npm run dev:stop` để tắt an toàn. Đồng thời rà soát và dọn file rác cục bộ.

## 2. Scope

- Trong phạm vi: script khởi động local ở thư mục gốc, 2 script npm, tài liệu README và task.
- Ngoài phạm vi: không sửa mã nguồn React/FastAPI, lược đồ database, API contract hay dependency.

## 3. Dependencies

- `backend-py/start-dev.ps1` (BE01/BE02) — script khởi động Backend được tái sử dụng nguyên trạng.
- XAMPP MySQL/MariaDB cài cục bộ (`mysql_start.bat`, `mysqladmin.exe`).

## 4. Planned Files

- `start-local.ps1` (mới), `package.json`, `README.md`, `docs/tasks/CHORE01-local-dev-script.md`.

## 5. Implementation

- `start-local.ps1` (PowerShell 5.1, chỉ ký tự ASCII để tránh lỗi encoding khi file không có BOM):
  1. Kiểm tra `node_modules` và `backend-py/.venv` trước khi chạy.
  2. MySQL: dò cổng `IFBBPRO_DB_HOST:IFBBPRO_DB_PORT` (mặc định `127.0.0.1:3306`). Nếu đóng và host là local thì bật `mysql_start.bat` (cửa sổ thu nhỏ) và chờ tối đa 30 giây. Thư mục XAMPP: `-XamppPath` → `XAMPP_HOME` → `C:\xampp` → `D:\xampp` → `E:\xampp`.
  3. Backend: nếu cổng `8000` trống thì mở `backend-py/start-dev.ps1` trong cửa sổ PowerShell riêng; nếu đã có thì dùng lại. Sau đó gọi `/health` và báo `ok`, `DB_UNAVAILABLE` hoặc không phản hồi.
  4. Frontend: nếu Vite của chính dự án đã chạy (Vite chặn chạy 2 lần) thì báo và thoát `0`; ngược lại chạy `npm run dev` ở cửa sổ hiện tại. Khi đổi `-BackendPort` thì tự đặt `VITE_API_BASE_URL` cho phiên đó.
  5. `-Stop`: dừng tiến trình `uvicorn` đang giữ cổng Backend (chỉ đụng tới tiến trình có chữ `uvicorn`) và tắt MySQL bằng `mysqladmin shutdown` (dùng `IFBBPRO_DB_USER`/`IFBBPRO_DB_PASS` qua `MYSQL_PWD`, không in mật khẩu ra dòng lệnh).
- Lý do dùng `mysqladmin` thay vì `mysql_stop.bat`: bản XAMPP trên máy dev còn placeholder `@@BITROCK_INSTALLDIR@@` nên `mysql_stop.bat` không tắt được MySQL; đóng cửa sổ MySQL thì tắt không sạch (log có `crash recovery`).
- Không thêm dependency (`concurrently`, …).

## 6. Changed Files

- `start-local.ps1` — script khởi động/tắt môi trường local.
- `package.json` — thêm `dev:all`, `dev:stop`.
- `README.md` — thêm mục "Chạy nhanh toàn bộ bằng một lệnh" và 2 dòng trong bảng lệnh.
- `docs/tasks/CHORE01-local-dev-script.md` — tài liệu task.

Dọn rác cục bộ (đều là file bị `.gitignore`, không nằm trong Git):

- Đã xóa `dist/` (5.4 MB, tự sinh lại khi chạy `npm run build`).
- Đã xóa 4 thư mục `backend-py/**/__pycache__/` (ngoài `.venv/`), gồm cả 9 file `.pyc` cũ sót lại từ các nhánh `LH01`–`LH07` không còn file `.py` tương ứng trên `develop` (`calendar`, `facilities`, `schedule_adjustments`, `schedule_approval`, `schedule_conflicts`, `schedule_generation`, `timetable`, `schedule_rules`, `schedule_qa`).
- **Giữ nguyên** `.github/modernize/` vì đây là thư mục runtime do extension VS Code `vscjava.migrate-java-to-azure` tự tạo/cập nhật khi mở workspace (đã được thêm vào `.gitignore` và `.prettierignore` ở commit `ffe05ba`).
- Đã rà file đang được Git theo dõi: không có file tạm/backup/ảnh thừa; 7 file trong `public/` đều được dùng; 2 file `index.ts` rỗng trong `src/shared/components/` và `src/shared/hooks/` là khung theo kiến trúc nên giữ lại.

## 7. API & Data Changes

- Không có.

## 8. Testing

- Kiểm tra cú pháp PowerShell (`Parser::ParseFile`) cho `start-local.ps1`: `0` lỗi, toàn bộ chỉ ký tự ASCII.
- `npm run typecheck` — exit code `0`.
- `npm run lint` — exit code `0`.
- `npm run format:check` — exit code `0`.
- `npm run build` — exit code `0` (cảnh báo chunk > 500 kB có sẵn từ trước; `dist/` được dọn sau khi xác nhận build).
- Kiểm thử thực tế trên Windows + XAMPP `D:\xampp` (MariaDB 10.4.32):
  - MySQL đang tắt → script bật MySQL, mở Backend ở cổng `8001`, `/health` trả healthy; phát hiện Vite đã chạy và thoát `0`.
  - Chạy lại khi MySQL + Backend `8000` + Vite đã chạy → dùng lại toàn bộ, `/health` healthy.
  - `-Stop -BackendPort 8001` → dừng đúng uvicorn cổng `8001`, Backend cổng `8000` không bị ảnh hưởng; MySQL log `Shutdown complete`.
  - Chưa test nhánh tự chạy mới Frontend Vite vì Vite PID `26336` đã chạy sẵn trước đó.

## 9. Known Issues

- Chỉ chạy trên Windows (PowerShell). macOS/Linux chạy thủ công theo README.
- Mỗi lần dò cổng MySQL tạo 1 dòng `Aborted connection ... unauthenticated` trong `mysql_error.log` (vô hại).
- Script không tạo database hay nạp `schema.sql`/seed; máy mới vẫn làm theo các bước cài lần đầu trong README.

## 10. Handover

- Nếu đổi cổng Backend/Frontend, thư mục `backend-py/` hoặc chuyển sang Docker thì cập nhật `start-local.ps1` và README tương ứng.
- Giữ `start-local.ps1` chỉ gồm ký tự ASCII.
