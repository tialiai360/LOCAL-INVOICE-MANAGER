# LOCAL INVOICE MANAGER

Ứng dụng Windows chạy cục bộ để quản lý hóa đơn mua vào, hồ sơ XML/PDF và đối chiếu thanh toán.

## Nguyên tắc dữ liệu

- GitHub chỉ lưu mã nguồn, tài liệu, cấu hình mẫu và kiểm thử.
- Database, ZIP/XML/PDF hóa đơn, bảng thanh toán, log vận hành và bản sao lưu không được đưa lên Git.
- Dữ liệu nghiệp vụ nằm riêng trên từng máy, mặc định tại `D:\LOCAL_INVOICE_MANAGER`.
- Không dùng Git để đồng bộ SQLite hoặc hồ sơ hóa đơn giữa các máy.
- ZIP/XML gốc và hồ sơ đã đóng gói phải được bảo toàn; không ghi đè âm thầm.
- Không lưu thông tin đăng nhập, cookie hoặc token vào repository.

## Thiết lập Windows

Yêu cầu Windows 10/11, Python 3.12 x64 và Git for Windows.

Chạy `scripts\install_windows.bat`, sau đó `scripts\start.bat`. Mở `http://127.0.0.1:8765`.

Kho dữ liệu mặc định: `D:\LOCAL_INVOICE_MANAGER`. Có thể cấu hình biến môi trường `LOCAL_INVOICE_ROOT` cho môi trường kiểm thử.

## Đồng bộ mã nguồn

Máy mới:
```powershell
git clone https://github.com/tialiai360/LOCAL-INVOICE-MANAGER.git
cd LOCAL-INVOICE-MANAGER
scripts\install_windows.bat
```

Máy đã cài đặt: chạy `SYNC_FROM_GITHUB.bat`. Script chỉ fast-forward nhánh main và dừng nếu có thay đổi local chưa được bảo vệ. Không dùng Git để đồng bộ dữ liệu nghiệp vụ.

## Quy tắc thu thập hóa đơn

- Đồng bộ hằng ngày mặc định T-1 theo múi giờ Việt Nam.
- Cho phép chọn ngày bắt đầu/kết thúc và rà soát lại kỳ cũ.
- Phân trang đầy đủ, checkpoint/resume, chống trùng và tránh tải lại tệp không đổi.
- Không vượt CAPTCHA hoặc cơ chế xác thực; người dùng tự đăng nhập và xử lý CAPTCHA.
- Chỉ ghi nhận xác minh từ cổng Thuế khi nhận được kết quả thực tế; không tạo bằng chứng giả.

## Chức năng hiện có trong source

- Dashboard local, SQLite và danh sách hóa đơn.
- Nhập ZIP, đọc XML hóa đơn, lưu hồ sơ làm việc.
- Nhập XLSX/CSV thanh toán và đối chiếu theo MST + ký hiệu + số hóa đơn.
- Xuất danh sách hóa đơn ra Excel.
- Đính kèm PDF hóa đơn/PDF xác minh và đóng gói hồ sơ khi đủ điều kiện.
- Lưu dữ liệu nghiệp vụ ngoài repository.

## Các hạng mục chưa được xác nhận hoàn tất

- Tự động đăng nhập/thu thập danh sách và tải XML trực tiếp từ cổng Thuế.
- Xác minh hóa đơn qua quy trình thực tế trên cổng Thuế.
- Lịch worker, checkpoint/resume, system tray và Gmail OAuth.
- Kiểm tra chữ ký số độc lập.
- Sao lưu/khôi phục có kiểm tra toàn vẹn và kiểm thử vận hành nhiều máy.

Không sử dụng ứng dụng để thay thế quy trình phê duyệt thanh toán của đơn vị. Cần kiểm thử nghiệp vụ và phân quyền trước khi vận hành chính thức.
