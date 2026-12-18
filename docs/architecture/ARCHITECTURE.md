# Kiến trúc tổng quan (Architecture)

## 1. Mục tiêu kiến trúc

- Cho phép nhiều thành viên và AI Coding Agents phát triển song song 11 nghiệp vụ mà giảm tối đa xung đột merge.
- Tách bạch rõ 3 lớp trách nhiệm: **UI (trình bày)**, **Business Logic (hooks/utils)** và **API Communication (services)**.
- Dễ mở rộng từng module độc lập mà không làm phá vỡ các module còn lại.

## 2. Sơ đồ quan hệ giữa các lớp

```text
main.tsx
  └── app/App.tsx
        ├── app/providers/AppProviders.tsx
        └── app/router.tsx
              ├── layouts/MainLayout.tsx          (Ứng dụng quản lý chính)
              ├── layouts/static/StaticLayout.tsx (Giao diện tĩnh / landing / UI tĩnh)
              └── pages/*
                    └── features/<domain>/index.ts (Public API của từng feature)
                          ├── components/
                          ├── hooks/
                          ├── services/ ──▶ shared/services/httpClient.ts ──▶ Backend API
                          ├── types/
                          └── utils/
                                └── shared/{components,hooks,utils,constants,types}
```

## 3. Quy tắc phụ thuộc (Dependency Rules)

1. **`app/`** được import từ `layouts/`, `pages/`, `features/*/index.ts` và `shared/`.
2. **`pages/`** được import từ `layouts/`, `features/*/index.ts` và `shared/`.
3. **`layouts/`** (gồm cả `layouts/static/`) chỉ import từ `shared/` và `react-router-dom`, không phụ thuộc sâu vào nội bộ `features/`.
4. **`features/<A>/`** được import từ `shared/` và public export `features/<B>/index.ts` khi thực sự cần; **cấm** import sâu vào file nội bộ của feature khác (ví dụ cấm `@/features/students/services/studentApi`).
5. **`shared/`** chỉ phụ thuộc thư viện chuẩn/bên thứ ba, **cấm** import từ `features/`, `pages/`, `layouts/` hay `app/`.

## 4. Luồng dữ liệu chính

```text
User Action (UI Component)
  → Feature Hook (quản lý state, loading, error, gọi service)
    → Feature Service (chuẩn hóa endpoint, payload, response type)
      → shared/services/httpClient.ts (gắn baseURL, headers, xử lý HTTP error)
        → Backend REST API
```

- Khi chưa có Backend hoặc cần dựng giao diện tĩnh để duyệt thiết kế, đặt bố cục tĩnh trong `src/layouts/static/` và hiển thị qua route tĩnh (`/static` hoặc route công khai tương ứng), sau đó tách dần logic động sang `src/features/*` khi có API contract chính thức.
