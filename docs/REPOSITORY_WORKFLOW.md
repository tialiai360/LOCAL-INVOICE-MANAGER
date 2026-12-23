# Quy trình đồng bộ repository

## Phân vai
- `main`: bản ổn định, có thể cài đặt.
- `develop`: tích hợp tính năng đã qua test.
- `feature/*`: mỗi tính năng hoặc module riêng.
- `fix/*`: sửa lỗi.

## Quy trình trên mỗi máy
1. Trước khi làm: `git switch main` và `git pull --rebase origin main`.
2. Tạo branch: `git switch -c feature/<ten-tinh-nang>`.
3. Sửa code, chạy `python -m pytest -q`.
4. Kiểm tra `git status` và nội dung `git diff`.
5. Stage rõ ràng các file code/docs; không stage dữ liệu local.
6. Commit và push branch.
7. Mở Pull Request vào `develop`; sau khi tích hợp và kiểm thử mới đưa vào `main`.
8. Máy khác fetch/pull branch cần làm trước khi tiếp tục.

## Không đồng bộ qua Git
- Database SQLite và file WAL.
- ZIP/XML/PDF hóa đơn.
- Excel thanh toán và báo cáo có dữ liệu thật.
- Cookie, browser profile, token, mật khẩu, OTP, CAPTCHA.
- Log có thể chứa thông tin nghiệp vụ.

## Xung đột
Không dùng force push. Nếu rebase conflict, dừng, xem từng file, giải quyết thủ công và chạy test lại. Không sửa/xóa lịch sử dữ liệu nghiệp vụ bằng Git.
