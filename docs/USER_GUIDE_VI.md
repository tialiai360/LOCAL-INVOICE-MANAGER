# Hướng dẫn nhanh

## Cài đặt lần đầu
1. Giải nén gói phần mềm vào thư mục làm việc trên máy Windows.
2. Chạy `scripts\install_windows.bat` bằng tài khoản Windows được phép cài Python packages.
3. Chạy `scripts\start.bat`.
4. Truy cập `http://127.0.0.1:8765`.

## Nhập một hóa đơn mẫu
1. Vào khu vực **Nhập ZIP hóa đơn**.
2. Chọn ZIP tải từ cổng Thuế.
3. Hệ thống đọc XML, tạo bản ghi và lưu ZIP/XML/tài nguyên trong Working.
4. Dùng nút PDF hóa đơn và PDF kiểm tra ở dòng hóa đơn để đính kèm PDF đã tải/in từ cổng.
5. Chỉ bấm **Đóng gói** khi đã có PDF kiểm tra. Bản Packaged được tạo riêng, không ghi đè bản đã có.

## Nhập danh sách thanh toán
1. Chuẩn bị XLSX có hàng tiêu đề. Các tên cột được nhận diện gồm MST/mã số thuế, tên nhà cung cấp, ký hiệu hóa đơn, số hóa đơn, ngày hóa đơn, số tiền thanh toán, ngày thanh toán, mã giao dịch/số chứng từ, nội dung.
2. Chọn file trong khu vực Thanh toán & đối chiếu.
3. Hệ thống lưu từng dòng thanh toán riêng; nhiều lần thanh toán một hóa đơn được cộng dồn để phân loại PAID/PARTIAL/UNMATCHED.

## Sao lưu
Sao lưu toàn bộ `D:\LOCAL_INVOICE_MANAGER` sang vùng lưu trữ được đơn vị phê duyệt. Không đặt bản backup duy nhất cùng ổ vật lý với dữ liệu gốc.

## Lưu ý
Bản hiện tại chưa tự đăng nhập/thu thập dữ liệu trực tiếp từ cổng Thuế và chưa tự tạo PDF kiểm tra từ trang đọc XML. Các PDF cần được người dùng lấy từ cổng rồi đính kèm. Không dùng số liệu demo để quyết định thanh toán.
