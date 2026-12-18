# PR06 — Rà soát hồi quy trước khi tích hợp

- **Task ID:** PR06
- **Nhánh xử lý:** `fix/PR06-review-regressions`
- **PR:** [#6, develop vào main](https://github.com/Deus-Tinh/UDweb_IFBBPRO/pull/6)

## Phạm vi và thay đổi

- **Không gian giáo viên:** Ẩn dữ liệu lớp cũ trong lúc đổi lớp, bỏ phản hồi đến muộn và chỉ hiện kết quả thao tác trong lớp tương ứng. Giữ các bản nháp điểm chưa lưu khi tải lại cùng lớp.
- **Không gian học viên:** Điểm danh hộ dựa trên hồ sơ đang hiển thị. Giữ lựa chọn cũ nếu tải hồ sơ mới lỗi, khóa chọn học viên trong lúc đang ghi điểm danh và hiện nút tải lại nếu lần tải đầu thất bại.
- **FastAPI:** Từ chối giá trị mở cổng điểm danh sai định dạng và nhãn kết quả dài quá 32 ký tự. Thêm hai kiểm tra hồi quy vào bộ smoke test.

## Kiểm thử

Chạy typecheck, ESLint, Prettier, production build, kiểm tra cú pháp Python, QA FastAPI trên MariaDB cô lập và kiểm thử React mô phỏng phản hồi đến sai thứ tự.
