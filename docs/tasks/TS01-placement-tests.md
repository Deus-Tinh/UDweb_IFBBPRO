# Task TS01 — Kiểm tra đầu vào và gợi ý trình độ / lớp học

- **Mã việc:** `TS01`
- **Người thực hiện:** `Lê Duy Khánh`
- **Ngày hoàn thành:** `2026-12-24`
- **Phạm vi:** Migration CSDL (`placement_tests`, bảng thứ 31) + Backend Python FastAPI (`placement_tests.py`) + Frontend React/TypeScript (`PlacementTestsPanel`) + QA cô lập DB (`test_ts01_placement_tests_qa.py`)

---

## 1. Tóm tắt thay đổi

### Cơ sở dữ liệu (`docs/database/`)

- **[20261224_ts01_placement_tests.sql](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/docs/database/migrations/20261224_ts01_placement_tests.sql)** (idempotent, đã đồng bộ vào [schema.sql](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/docs/database/schema.sql) và chạy trên MariaDB local `ifbbpro_center` — tổng **31 bảng**):
  - Tạo bảng **`placement_tests`** (`student_id`, `language_group`, `test_date`, `listening_score`, `reading_score`, `writing_score`, `speaking_score`, `overall_score`, `recommended_level`, `recommended_course_id`, `evaluated_by_user_id`, `notes`).
- Cập nhật [provision_qa_db.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/provision_qa_db.py) (31 bảng) và [test_legacy_migration_qa.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/test_legacy_migration_qa.py).

### Backend (`backend-py/`)

- **[placement_tests.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/routes/placement_tests.py)** (đăng ký trong [main.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/main.py)):
  - `GET /placement-tests?studentId=&languageGroup=`: Tra cứu lịch sử bài test đầu vào (chống IDOR: học viên chỉ xem được bài test của chính mình).
  - `POST /placement-tests`: Lưu điểm 1–4 kỹ năng (`0..10`), tự tính `overallScore`, chỉ ra kỹ năng yếu nhất/mạnh nhất (`weakestSkill`/`strongestSkill`), phân loại 4 bậc trình độ (`Sơ cấp (A1-A2)`, `Cơ bản (A2-B1)`, `Trung cấp (B1-B2)`, `Nâng cao (B2-C1)`), gợi ý khóa & lớp đang mở còn chỗ (tự loại lớp đã đầy và lớp học viên đã ghi danh) và ghi `CREATE_PLACEMENT_TEST` vào `audit_logs`.
  - `GET /placement-tests/{test_id}/recommendations`: Tính toán lại danh sách lớp gợi ý trực tiếp theo sĩ số trống hiện tại.

### Frontend (`src/`)

- [placementTests.types.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/enrollments/types/placementTests.types.ts), [placementTestsApi.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/enrollments/services/placementTestsApi.ts), [PlacementTestsPanel.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/enrollments/components/PlacementTestsPanel.tsx), export tại [index.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/enrollments/index.ts).
- Tích hợp vào tab **Mở lớp & Ghi danh** của [StaffWorkspacePage.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/pages/StaffWorkspacePage.tsx).

---

## 2. Kiểm thử tự động

- **[test_ts01_placement_tests_qa.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/test_ts01_placement_tests_qa.py)** (đăng ký trong `run-qa-tests.ps1`): Kiểm thử đầy đủ RBAC, Anti-IDOR, validate điểm/ngày/học viên/khóa học, cả 4 bậc trình độ, điểm kỹ năng từng phần, lọc lớp còn chỗ / loại lớp đầy / loại lớp đã ghi danh, cập nhật động khi lớp hết chỗ và `audit_logs`.
