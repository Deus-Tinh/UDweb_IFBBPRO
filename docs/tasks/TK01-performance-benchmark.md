# TK01 · Báo cáo Chạy thử Bản dựng & Đo Hiệu năng (Performance Benchmark)

- **Mã công việc:** `TK01`
- **Ngày đo đạc:** `2026-12-25`
- **Môi trường thử nghiệm:** MariaDB 11 (`ifbbpro-dev-mariadb`, 37 bảng), Python FastAPI + Uvicorn (`ifbbpro-dev-backend`), Frontend React 19 + TypeScript + Vite 8 (`http://localhost:5173`).
- **Bộ kiểm thử hiệu năng tự động:** `backend-py/tests/test_tk01_performance_benchmark_qa.py` (**24/24 PASS**, đã đăng ký trong `backend-py/tests/run-qa-tests.ps1`).

---

## 1. Kiểm tra Bản dựng & Sức khỏe Môi trường Thử nghiệm (Staging)

| Thành phần            | Địa chỉ / Lệnh kiểm tra                  | Kết quả thực đo                                    | Trạng thái |
| :-------------------- | :--------------------------------------- | :------------------------------------------------- | :--------- |
| **Backend FastAPI**   | `GET http://127.0.0.1:8000/health`       | `HTTP 200`, `115 bytes`, `36.34 ms`                | PASS       |
| **Frontend Vite Dev** | `GET http://127.0.0.1:5173/`             | `HTTP 200`, `1.644 bytes`, `221.71 ms`             | PASS       |
| **Production Build**  | `npm run build` (`tsc -b && vite build`) | `839 ms`, CSS `29.66 kB` gzip, JS `251.01 kB` gzip | PASS       |

---

## 2. Độ trễ API Chức năng Chính (`N = 20` lượt / endpoint sau warm-up)

| Endpoint                                  | Vai trò | P50 (ms) | P95 (ms) | Max (ms) | Ngưỡng SLO (P95) | Kết quả |
| :---------------------------------------- | :------ | -------: | -------: | -------: | ---------------: | :------ |
| `GET /health`                             | Public  |    21.15 |    26.91 |    28.86 |         ≤ 100 ms | PASS    |
| `GET /admin/overview`                     | Admin   |    28.27 |    37.39 |    38.49 |         ≤ 500 ms | PASS    |
| `GET /staff/overview`                     | Staff   |    26.58 |    30.59 |    35.84 |         ≤ 500 ms | PASS    |
| `GET /teacher/classes`                    | Teacher |    27.50 |    37.56 |    39.72 |         ≤ 300 ms | PASS    |
| `GET /student/dashboard`                  | Student |    31.33 |    39.90 |    45.69 |         ≤ 400 ms | PASS    |
| `GET /schedules/timetable`                | Staff   |    26.04 |    34.73 |    40.37 |         ≤ 400 ms | PASS    |
| `GET /reports/enrollments` (`QT02`)       | Staff   |    26.26 |    42.65 |    46.23 |         ≤ 500 ms | PASS    |
| `GET /reports/learning-teaching` (`QT03`) | Staff   |    34.24 |    43.69 |    48.06 |         ≤ 500 ms | PASS    |
| `GET /ai-coordinator/proposals` (`LH14`)  | Staff   |    23.18 |    38.01 |    40.84 |         ≤ 300 ms | PASS    |

---

## 3. Tải Đồng thời & Xuất Báo cáo Đa định dạng (`QT05`)

| Kịch bản kiểm thử                                       | Kết quả thực đo                                                                                                  | Ngưỡng SLO               | Trạng thái |
| :------------------------------------------------------ | :--------------------------------------------------------------------------------------------------------------- | :----------------------- | :--------- |
| **Tải đồng thời (10 luồng × 5 = 50 yêu cầu song song)** | `0` lỗi (`50/50 HTTP 200`), tổng `461.67 ms`, thông lượng **`108.3 req/s`**, `P50 = 82.71 ms`, `P95 = 123.71 ms` | 0% lỗi, `P95 ≤ 1.000 ms` | PASS       |
| **Xuất báo cáo học phí CSV (`tuition.csv`)**            | `458 bytes` trong **`25.32 ms`**                                                                                 | `≤ 1.000 ms`             | PASS       |
| **Xuất báo cáo tuyển sinh Excel (`enrollments.xlsx`)**  | `2.660 bytes` (ZIP/OOXML) trong **`23.47 ms`**                                                                   | `≤ 1.000 ms`             | PASS       |
| **Xuất báo cáo giờ dạy PDF (`teaching_hours.pdf`)**     | `1.797 bytes` (`%PDF-1.4`) trong **`19.96 ms`**                                                                  | `≤ 1.000 ms`             | PASS       |

---

## 4. Benchmark Bộ Xếp lịch Tự động Quy mô lớn (`LH13` — Quy tắc 10)

| Kịch bản quy mô             | Thông số đầu vào                                                 | Kết quả thực đo                                                                          | Ngưỡng SLO              | Trạng thái |
| :-------------------------- | :--------------------------------------------------------------- | :--------------------------------------------------------------------------------------- | :---------------------- | :--------- |
| **Quy mô chuẩn Quy tắc 10** | 50 GV · 1.000 HV · 100 lớp × 36 buổi = **3.600 buổi** · 20 phòng | Xếp **3.600/3.600 buổi** (`100%`), `0` trùng lịch trong **`1.124 ms` (~1,12 giây)**      | `< 5.000 ms`, 0 vi phạm | PASS       |
| **Căng tải thiếu phòng**    | 50 GV · 1.000 HV · 100 lớp × 36 buổi · **5 phòng**               | Xếp tối đa **40 lớp**, báo **60 lớp** chưa xếp kèm nguyên nhân cụ thể trong **`124 ms`** | `< 2.000 ms`, đủ lý do  | PASS       |

---

## 5. Kết luận & Khuyến nghị

- Toàn bộ 9 nhóm API nghiệp vụ đạt `P95 ≤ 44 ms` (thấp hơn ngưỡng SLO ~8–12 lần), chịu tải đồng thời `108.3 req/s` với tỷ lệ lỗi `0%`.
- Bộ xếp lịch tối ưu toàn kỳ đạt **1,12 giây cho 3.600 buổi học**, vượt xa yêu cầu vận hành thực tế.
- Đạt điều kiện chuyển sang **TK03 · Chuẩn bị dữ liệu và tài khoản đầu kỳ**.
