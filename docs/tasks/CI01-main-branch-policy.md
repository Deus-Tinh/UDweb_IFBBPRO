# CI01 — Kiểm tra nhánh nguồn khi mở PR vào main

Phụ trách cấu hình cho Deus-Tinh. Mọi PR task nhắm vào `develop`. Chỉ đưa `develop` của repo này vào `main` khi chốt mốc.

## Triển khai

1. Review và merge CI01 vào `develop`. Không merge PR phát hành chỉ để bật quy tắc.
2. Trên PR `develop` → `main`, kiểm tra tab Files changed sau lần revert #4. Xác nhận có đủ mã nguồn và workflow. Chờ GitHub Actions chạy thành công “Main source must be develop”.
3. Tải bản raw của `.github/rulesets/main.json`. Trong Settings → Rules → Rulesets → New ruleset → Import a ruleset, nhập JSON. Xác nhận chỉ áp dụng cho main, nguồn check là GitHub Actions, không có bypass rồi lưu Active. File JSON trong repo không tự bật quy tắc.
4. Kiểm tra PR sai nguồn bị chặn và PR phát hành đúng nguồn vượt qua check. Kiểm tra thay đổi workflow khi review vì người có quyền ghi có thể sửa workflow trên nhánh PR. Không tái sử dụng cùng một commit cho PR phát hành và PR task vì GitHub lưu status theo SHA.

## Kiểm thử

Đã chạy riêng đoạn Bash. Chấp nhận develop cùng repo. Từ chối nhánh tính năng, Develop, develop từ fork và thiếu ID repo nguồn. Chưa kiểm thử tích hợp Rulesets. Không thay đổi ứng dụng hay yêu cầu số lượt duyệt.
