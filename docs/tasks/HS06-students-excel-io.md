# Task HS06 — Nhập / Xuất danh sách học viên (Excel `.xlsx` & CSV)

- **Mã việc:** `HS06`
- **Người thực hiện:** `Lê Duy Khánh`
- **Ngày hoàn thành:** `2026-12-23`
- **Phạm vi:** Backend Python FastAPI (`backend-py/`) + Frontend React/TypeScript (`src/features/students/`) + QA tự động cô lập DB (`backend-py/tests/test_hs06_students_excel_qa.py`)

---

## 1. Tóm tắt thay đổi

### Backend (`backend-py/`)

- **[spreadsheet.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/core/spreadsheet.py):**
  - Sinh và đọc chuẩn **Office Open XML (`.xlsx`)** và **CSV UTF-8 BOM** thuần thư viện chuẩn Python (`zipfile`, `xml.etree.ElementTree`, `csv`) — không phát sinh dependency mới trong `requirements.txt`.
  - Chống Zip-Bomb (giới hạn dung lượng nén 5MB, giải nén 15MB, tối đa 100 entries, chặn path traversal).
  - Chống **CSV/Excel Formula Injection (OWASP)** bằng cách tự động thêm dấu `'` trước các ô bắt đầu bằng `=`, `+`, `-`, `@`, `\t`, `\r` khi xuất cả `.csv` và `.xlsx`.
  - Hỗ trợ chuẩn hóa ngày `YYYY-MM-DD`, `DD/MM/YYYY`, `YYYY/MM/DD` và số serial ngày của Excel.
- **[students_io.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/routes/students_io.py):**
  - `GET /students/import-template?format=xlsx|csv`: Tải file mẫu chuẩn gồm 10 cột + 1 dòng ví dụ.
  - `POST /students/import`: Hỗ trợ `xlsxBase64`, `csvText`, `rows`; tiêu đề tiếng Anh & tiếng Việt linh hoạt; chế độ `dry_run` (kiểm tra trước không ghi DB) và `commit` (`allowPartial=true|false`); báo lỗi chi tiết theo từng dòng Excel (`rowErrors[{ rowNumber, field, message }]`); cảnh báo trùng hồ sơ `HS03` (Quy tắc 01 — cảnh báo không chặn khi anh em dùng chung SĐT phụ huynh); ghi `audit_logs` (`IMPORT_STUDENTS`).
  - `GET /students/export?format=xlsx|csv&q=&status=&classId=&courseId=&debtStatus=`: Tái sử dụng đúng truy vấn lọc `query_filtered_students` của `HS04`; ghi `audit_logs` (`EXPORT_STUDENTS`).
- **[foundation.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/routes/foundation.py)** & **[main.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/main.py):** Tách dùng chung `query_filtered_students`, đăng ký `students_io.router`, mở `expose_headers=["Content-Disposition"]` trong CORS.

### Frontend (`src/`)

- **[httpClient.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/shared/services/httpClient.ts):** Bổ sung `httpDownload` tải nhị phân/tệp kèm Bearer JWT và đọc tên file từ `Content-Disposition`.
- **[studentDirectory.types.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/students/types/studentDirectory.types.ts)** & **[studentDirectoryApi.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/students/services/studentDirectoryApi.ts):** Bổ sung kiểu dữ liệu và service `downloadStudentImportTemplate`, `exportStudentsSpreadsheet`, `importStudentsBatch`.
- **[StudentDirectoryPanel.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/students/components/StudentDirectoryPanel.tsx):** Tích hợp khung **Nhập / Xuất danh sách học viên Excel & CSV (HS06)** với nút tải mẫu `.xlsx`/`.csv`, chọn file, bật/tắt nhập từng phần, kiểm tra trước (Dry-run), nhập chính thức, xuất theo bộ lọc hiện tại và hiển thị bảng chi tiết dòng lỗi + cảnh báo trùng `HS03`.

---

## 2. Kiểm thử tự động

- **[test_hs06_students_excel_qa.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/test_hs06_students_excel_qa.py)** (đã đăng ký trong `run-qa-tests.ps1`): Kiểm thử đầy đủ RBAC, tải mẫu `.xlsx`/`.csv`, validate cấu trúc file hỏng, `dry_run`, `allowPartial=false`, `allowPartial=true`, tiêu đề tiếng Việt + ngày serial Excel, cảnh báo trùng `HS03`, xuất lọc theo tiêu chí, chống Formula Injection và kiểm tra `audit_logs`.
