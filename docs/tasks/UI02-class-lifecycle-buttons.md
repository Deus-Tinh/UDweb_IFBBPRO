# Task Information

- **Task ID:** `UI02`
- **Task Name:** Sửa tràn viền nút chuyển vòng đời lớp học và bỏ ký tự mũi tên
- **Assignee:** Trần Đình Tình
- **Branch:** `fix/UI02-class-lifecycle-buttons`
- **Worktree:** Không dùng
- **Status:** Done
- **Last Updated:** 2026-12-25

## 1. Objective

Khắc phục lỗi tràn chữ ra ngoài viền nút ở cột `Vòng đời (DT05)` trong bảng **Quản lý vòng đời lớp học** (`ClassLifecyclePanel`), bỏ ký tự mũi tên `→` trước nhãn nút theo yêu cầu người phụ trách và giữ gọn cột `Mã lớp` / `Sĩ số` không bị ngắt dòng giữa chừng.

## 2. Scope

- Trong phạm vi: `src/features/classes/components/ClassLifecyclePanel.tsx`, `docs/tasks/UI02-class-lifecycle-buttons.md`.
- Ngoài phạm vi: không thay đổi API, database hay logic nghiệp vụ chuyển trạng thái lớp.

## 3. Dependencies

- `STEP02` (`ClassLifecyclePanel` — `DT04` / `DT05`).

## 4. Planned Files

- `src/features/classes/components/ClassLifecyclePanel.tsx`
- `docs/tasks/UI02-class-lifecycle-buttons.md`

## 5. Implementation

- Thay `<div className="rp-form-grid">` bên trong `<td>` cột `Vòng đời (DT05)` bằng `<div className="rp-row-actions">` để nút co giãn tự nhiên theo độ dài nhãn, không bị ép `minmax(0, 1fr)` nhỏ hơn chữ.
- Bổ sung badge màu `.rp-status` (`rp-status--info/ok/warn/danger`) cho trạng thái hiện tại của lớp.
- Xóa tiền tố mũi tên `→ ` trên các nút chuyển trạng thái (`Đang học`, `Đã kết thúc`, `Đã hủy`).
- Thêm `whiteSpace: 'nowrap'` cho cột `Mã lớp` và `Sĩ số`, tách ngày khai giảng và sức chứa phòng thành dòng phụ `.rp-muted` gọn gàng.

## 6. Changed Files

- `src/features/classes/components/ClassLifecyclePanel.tsx`: sửa layout nút, badge trạng thái và căn dòng bảng.
- `docs/tasks/UI02-class-lifecycle-buttons.md`: tài liệu task.

## 7. API & Data Changes

- Không có.

## 8. Testing

- `npm run typecheck` — Pass (exit 0)
- `npm run lint` — Pass (exit 0)
- `npm run format:check` — Pass (exit 0)
- `npm run build` — Pass (exit 0)
- Đã kiểm tra thực tế trên trình duyệt bởi người phụ trách.

## 9. Known Issues

- Không có.

## 10. Handover

- Đã xác nhận ổn và merge vào `develop`.
