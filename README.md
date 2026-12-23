# Local Invoice Manager

Ứng dụng Windows chạy local để quản lý danh mục hóa đơn, nhập ZIP/XML, quản lý hồ sơ Working/Packaged, nhập danh sách thanh toán và xuất Excel. Repository chỉ lưu **mã nguồn và tài liệu**; dữ liệu hóa đơn thực tế luôn nằm ngoài Git tại máy người dùng.

## Yêu cầu
- Windows 10/11
- Python 3.11+
- Git for Windows (để đồng bộ mã nguồn)
- Ổ D: (mặc định) hoặc cấu hình `LOCAL_INVOICE_ROOT`

## Cài đặt
1. Clone repository private về máy.
2. Chạy `scripts\install_windows.bat`.
3. Chạy `scripts\start.bat`.
4. Mở `http://127.0.0.1:8765`.

Kho dữ liệu mặc định: `D:\LOCAL_INVOICE_MANAGER`. Có thể override biến môi trường `LOCAL_INVOICE_ROOT` khi chạy kiểm thử.

## Khởi động cùng Windows
- `scripts\enable_startup.bat`: bật tự khởi động khi người dùng đăng nhập.
- `scripts\disable_startup.bat`: tắt tự khởi động.
- `scripts\stop.bat`: dừng server.

## Đồng bộ mã nguồn giữa nhiều máy
GitHub là nguồn mã nguồn chính thức; dữ liệu nghiệp vụ không đồng bộ qua Git.

### Máy đầu tiên
1. Tạo repository GitHub **Private**, tên `LOCAL-INVOICE-MANAGER`, để trống (không thêm README/license/gitignore).
2. Clone hoặc giải nén source vào thư mục làm việc.
3. Chạy `scripts\first_time_git_setup.bat`, nhập URL repo private và xác nhận danh sách file trước khi push.

### Máy tiếp theo
```powershell
git clone https://github.com/OWNER/LOCAL-INVOICE-MANAGER.git
cd LOCAL-INVOICE-MANAGER
scripts\install_windows.bat
```

### Quy trình làm việc mỗi ngày
Trước khi sửa code:
```powershell
git pull --rebase origin main
```
Sau khi sửa và kiểm thử:
```powershell
git status
git add app templates static scripts docs tests README.md requirements.txt .gitignore .env.example
git commit -m "Describe the change"
git push origin main
```
Trên máy khác, chạy `git pull --rebase origin main` trước khi tiếp tục làm việc. `scripts\sync_repo.bat` hỗ trợ pull/push khi working tree sạch; script không tự commit để tránh đẩy nhầm dữ liệu.

**Không làm việc đồng thời trên cùng branch từ hai máy.** Nếu cần phát triển song song, tạo branch `feature/<name>` và merge qua Pull Request. Không dùng `git push --force` để xử lý xung đột.

## Quy tắc bảo vệ dữ liệu
- Không commit XML, ZIP, PDF hóa đơn, Excel thanh toán, video, database, log hoặc `.env`.
- Không lưu mật khẩu, CAPTCHA, OTP, cookie hay token trong repository.
- Dữ liệu mặc định ở `D:\LOCAL_INVOICE_MANAGER`, tách biệt mã nguồn.
- GitHub đồng bộ code, không phải nơi đồng bộ kho hóa đơn.
- Sao lưu dữ liệu nghiệp vụ bằng cơ chế backup riêng, không dùng Git.

## Tính năng nền tảng hiện có
- Dashboard local.
- SQLite và chỉ mục hóa đơn.
- Nhập ZIP; bảo toàn ZIP gốc và giải nén an toàn.
- Đọc các trường XML hóa đơn GDT phổ biến.
- Nhập XLSX/CSV danh sách thanh toán và đối chiếu khóa chính xác.
- Xuất Excel danh sách hóa đơn.
- Tạo bản sao hồ sơ đóng gói, không ghi đè bản đã có.
- Chức năng xuất bản sao, không di chuyển/xóa file gốc.

## Chưa hoàn tất / cần kiểm thử thực tế
- Bộ điều khiển đăng nhập và thu thập danh sách trực tiếp trên cổng Thuế; CAPTCHA luôn do người dùng xử lý.
- Tải XML hàng loạt từ cổng Thuế.
- Tạo PDF kiểm tra bằng thao tác in trang đọc XML trên cổng Thuế.
- PDF hóa đơn tự động nếu cổng có nút in/tải tương ứng.
- Lịch worker chạy nền đầy đủ, System Tray native và Gmail OAuth.
- Bộ kiểm tra chữ ký số độc lập.

Không sử dụng bản nền tảng này để thay thế quy trình phê duyệt thanh toán. Kiểm tra nghiệp vụ và quyền truy cập của đơn vị trước khi đưa vào vận hành chính thức.
