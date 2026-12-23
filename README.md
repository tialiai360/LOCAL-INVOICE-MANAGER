# LOCAL INVOICE MANAGER

Ứng dụng Windows chạy cục bộ để quản lý hóa đơn mua vào, hồ sơ XML/PDF và đối chiếu thanh toán.

## Nguyên tắc dữ liệu

- GitHub chỉ lưu mã nguồn, tài liệu, cấu hình mẫu và kiểm thử.
- Database, ZIP/XML/PDF hóa đơn, bảng thanh toán, log vận hành và bản sao lưu không được đưa lên Git.
- Dữ liệu nghiệp vụ nằm riêng trên từng máy, mặc định tại `D:\\LOCAL_INVOICE_MANAGER`.
- Không dùng Git để đồng bộ SQLite hoặc hồ sơ hóa đơn giữa các máy.
- ZIP/XML gốc và hồ sơ đã đóng gói phải được bảo toàn; không ghi đè âm thầm.
- Không lưu thông tin đăng nhập, cookie hoặc token vào repository.

## Thiết lập môi trường Windows

Yêu cầu Python 3.12 x64 (khuyến nghị).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Chạy ứng dụng theo lệnh được xác định trong source hiện hành. Không tự giả định module/entrypoint nếu chưa đối chiếu mã nguồn.

## Quy trình đồng bộ giữa các máy

Lần đầu trên máy khác:

```powershell
git clone https://github.com/tialiai360/LOCAL-INVOICE-MANAGER.git
cd LOCAL-INVOICE-MANAGER
```

Mỗi lần bắt đầu làm việc:

```powershell
git pull --rebase
```

Sau khi sửa và kiểm thử:

```powershell
git status
git add .
git commit -m "Describe change"
git push
```

Máy khác lấy thay đổi bằng `git pull --rebase`.

Nếu Git báo conflict, dừng và xử lý conflict; không dùng `reset --hard` hoặc force push để né conflict.

## Nhánh

- `main`: phiên bản ổn định.
- `develop`: tích hợp tính năng.
- `feature/*`: phát triển tính năng.
- `fix/*`: sửa lỗi.

Không commit dữ liệu nghiệp vụ, môi trường ảo, file bí mật hoặc file xuất.

## Quy tắc thu thập hóa đơn đã thống nhất

- Đồng bộ hằng ngày mặc định T-1 (ngày hôm trước).
- Cho phép người dùng chọn ngày bắt đầu và ngày kết thúc.
- Hỗ trợ rà soát lại kỳ cũ để bắt cập nhật muộn.
- Phân trang đầy đủ, checkpoint/resume, chống trùng và không tải lại tệp không đổi.
- Không vượt CAPTCHA hoặc cơ chế xác thực; người dùng thực hiện đăng nhập/CAPTCHA khi cần.
- Chỉ ghi nhận xác minh từ cổng Thuế khi đã nhận được kết quả thực tế; không tạo bằng chứng giả.

## Trạng thái

Repository bootstrap. Source ứng dụng đang vận hành phải được đưa lên từ máy local trước khi thực hiện refactor/feature work trên code hiện hữu.
