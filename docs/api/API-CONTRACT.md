# Quy ước giao tiếp Frontend & Backend (API Contract)

Tài liệu thống nhất cấu trúc request/response và xử lý lỗi giữa Frontend (`src/shared/services/httpClient.ts` + `src/features/*/services/`) và Backend.

## 1. Cấu hình Base URL

- Biến môi trường: `VITE_API_BASE_URL` (khai báo mẫu trong `.env.example`).
- Mặc định phát triển cục bộ: `http://localhost:3000/api`.
- Mọi endpoint trong feature service dùng đường dẫn tương đối (ví dụ: `/students`, `/courses/:id`), **không** hardcode domain.

## 2. Định dạng phản hồi chuẩn (Response Envelope)

Tương ứng với `src/shared/types/common.ts`:

### Thành công (đối tượng đơn)

```json
{
  "success": true,
  "data": {},
  "message": "Optional message"
}
```

### Thành công (danh sách phân trang)

```json
{
  "success": true,
  "data": {
    "items": [],
    "meta": {
      "page": 1,
      "pageSize": 20,
      "totalItems": 0,
      "totalPages": 0
    }
  }
}
```

### Lỗi chuẩn (HTTP 4xx / 5xx)

```json
{
  "code": "VALIDATION_ERROR",
  "message": "Dữ liệu không hợp lệ",
  "details": {
    "email": ["Email không đúng định dạng"]
  }
}
```

## 3. Quy ước phân trang, tìm kiếm và lọc

- Query chuẩn: `?page=1&pageSize=20&search=<keyword>&sortBy=<field>&sortOrder=asc|desc`.
- Xác thực: Truyền token hoặc cookie theo cơ chế sẽ được nhóm chốt tại module `auth` (cập nhật vào `DECISIONS.md` và tài liệu này ngay khi Backend chốt cơ chế auth).

## 4. Quy tắc thay đổi API Contract

- Không tự ý đổi tên trường, cấu trúc response hoặc HTTP status code khi chưa thông báo và cập nhật tài liệu này trước.
- Khi có endpoint mới cho từng feature, bổ sung bảng endpoint tương ứng vào mục mới bên dưới hoặc tách file `docs/api/<feature>.md`.
