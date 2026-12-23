# LOCAL INVOICE MANAGER — Tóm tắt ý tưởng, quy trình và phạm vi sản phẩm

> Tài liệu định hướng sản phẩm. Đây là mục tiêu cần hoàn thiện, không phải tuyên bố rằng mọi chức năng đã được triển khai hoặc kiểm thử xong.

## 1. Ý tưởng

LOCAL INVOICE MANAGER là ứng dụng Windows chạy hoàn toàn cục bộ, hỗ trợ đơn vị/doanh nghiệp quản lý hóa đơn điện tử đầu vào từ Cổng thông tin hóa đơn điện tử của cơ quan Thuế, lưu trữ hồ sơ gốc, theo dõi thanh toán và xuất báo cáo.

Mục tiêu là giảm thao tác thủ công hằng ngày: người dùng mở ứng dụng, chọn kỳ cần đồng bộ, ứng dụng thu thập hóa đơn qua giao diện chính thức của Cổng Thuế, tải tệp XML/ZIP, nhập dữ liệu và quản lý hồ sơ tại máy tính của đơn vị.

## 2. Nguyên tắc bắt buộc

- Local-first: dữ liệu hóa đơn, XML/ZIP/PDF, bảng thanh toán, SQLite, log nghiệp vụ và bản sao lưu chỉ lưu trên máy/ổ dữ liệu được cấu hình.
- GitHub chỉ lưu mã nguồn, tài liệu, cấu hình mẫu và kiểm thử; tuyệt đối không đưa dữ liệu nghiệp vụ, thông tin đăng nhập, cookie, token hoặc tệp hóa đơn lên Git.
- Mặc định lưu dữ liệu tại D:\LOCAL_INVOICE_MANAGER; không âm thầm chuyển sang ổ C khi ổ D không sẵn sàng.
- Tệp gốc được bảo toàn, không ghi đè hoặc xóa âm thầm. Có kiểm tra hash, nhận diện trùng và phát hiện thay đổi.
- Chỉ thao tác Cổng Thuế qua trình duyệt và giao diện chính thức, trong phạm vi tài khoản được cấp quyền.
- Không dò API/backend, không vượt CAPTCHA, không né xác thực, giới hạn truy cập hoặc quyền truy cập. Người dùng tự xử lý đăng nhập/CAPTCHA khi cần.
- Tác vụ tải phải tuần tự, có giới hạn tốc độ, có checkpoint và có thể tiếp tục sau gián đoạn.
- Không tự tạo chứng từ xác minh hoặc kết luận hóa đơn hợp lệ nếu chưa có dữ liệu/bằng chứng thực tế từ nguồn chính thức.

## 3. Quy trình nghiệp vụ chính

### A. Kết nối Cổng Thuế
1. Người dùng bấm Kết nối Cổng Thuế trong ứng dụng.
2. Ứng dụng mở Chromium với hồ sơ trình duyệt cục bộ đã lưu để tái sử dụng phiên.
3. Nếu cần, người dùng đăng nhập và tự xác thực CAPTCHA/OTP.
4. Ứng dụng kiểm tra trạng thái phiên và điều hướng bằng menu hiển thị chính thức đến Tra cứu → Tra cứu hóa đơn.

### B. Tra cứu hóa đơn đầu vào
1. Người dùng chọn ngày bắt đầu và ngày kết thúc; mặc định đồng bộ ngày T-1 theo múi giờ Việt Nam.
2. Mỗi lượt tra cứu không vượt quá khoảng thời gian tối đa 3 tháng theo hướng dẫn của Cổng Thuế; khoảng dài hơn được chia thành các đoạn liên tiếp, không chồng lấn.
3. Tra cứu tuần tự theo ba nhóm:
   - Đã cấp mã hóa đơn.
   - Tổng cục Thuế đã nhận không mã.
   - Tổng cục Thuế đã nhận hóa đơn có mã khởi tạo từ máy tính tiền.
4. Đọc cả hai loại/tab kết quả:
   - Hóa đơn điện tử.
   - Hóa đơn có mã khởi tạo từ máy tính tiền.
5. Đọc danh sách kết quả, tải lần lượt các tệp XML/ZIP qua nút tải chính thức; xử lý phân trang cho đến hết.
6. Nếu phiên hết hạn, CAPTCHA xuất hiện, cảnh báo giới hạn hoặc giao diện không nhận diện chắc chắn: dừng an toàn, thông báo rõ, không tự tìm cách vượt qua.

### C. Nhập và lưu dữ liệu
1. Kiểm tra tệp tải về, cấu trúc ZIP và XML; từ chối đường dẫn nguy hiểm hoặc tệp không hợp lệ.
2. Lưu nguyên bản tệp tải về và tạo hash để kiểm tra toàn vẹn.
3. Phân tích XML, chuẩn hóa thông tin hóa đơn và ghi vào SQLite.
4. Nhận diện trùng theo định danh hóa đơn và hash; không tạo bản ghi trùng không cần thiết.
5. Liên kết bản ghi với tệp gốc, lịch sử nhập và trạng thái xử lý.
6. Ghi checkpoint để khi lỗi/đóng ứng dụng có thể tiếp tục mà không phải tải lại toàn bộ.

### D. Quản lý thanh toán và hồ sơ
1. Nhập dữ liệu thanh toán từ Excel/CSV.
2. Đối chiếu theo MST người bán + ký hiệu hóa đơn + số hóa đơn; kiểm tra thêm số tiền/ngày và cho phép xử lý trường hợp thanh toán một phần hoặc nhiều lần.
3. Theo dõi trạng thái thanh toán, trạng thái hồ sơ và các trường hợp chưa khớp.
4. Đính kèm PDF hóa đơn và PDF xác minh riêng biệt; không đánh đồng hai loại tài liệu.
5. Đóng gói hồ sơ theo từng hóa đơn, giữ nguyên bản gốc và lưu lịch sử thao tác.

### E. Báo cáo và vận hành
- Dashboard: tổng số hóa đơn, số đã có XML, tình trạng thanh toán và tình trạng hồ sơ.
- Tìm kiếm/lọc hóa đơn theo nhà cung cấp, MST, số/ký hiệu, ngày và trạng thái.
- Xuất báo cáo Excel; hỗ trợ báo cáo phục vụ kiểm tra và lưu trữ.
- Sao lưu/khôi phục dữ liệu cục bộ có kiểm tra toàn vẹn.
- Khởi động, dừng, cập nhật ứng dụng; có kiểm tra sức khỏe và thông báo lỗi rõ ràng.
- Định hướng mở rộng: lịch đồng bộ tự động và tích hợp Gmail sau khi luồng cổng Thuế ổn định.

## 4. Các chức năng sản phẩm cần có

### Bắt buộc để có thể vận hành
- Ứng dụng Windows local, cài đặt/khởi động đơn giản.
- Quản lý phiên Chromium persistent, đăng nhập thủ công khi cần.
- Tự điều hướng đến trang tra cứu hóa đơn đầu vào bằng UI chính thức.
- Điền điều kiện tra cứu và thực hiện tìm kiếm thật.
- Hỗ trợ đủ 3 nhóm hóa đơn và 2 tab kết quả.
- Đọc kết quả, phân trang, tải XML/ZIP tuần tự.
- Nhập XML, lưu tệp gốc, hash, chống trùng.
- Lưu tiến độ, tiếp tục sau lỗi/gián đoạn.
- Dashboard và danh sách hóa đơn có thể tìm kiếm/lọc.

### Hoàn thiện nghiệp vụ
- Nhập/đối chiếu thanh toán Excel/CSV.
- Quản lý PDF hóa đơn và PDF xác minh tách biệt.
- Đóng gói hồ sơ, xuất Excel/PDF báo cáo.
- Audit log, sao lưu/khôi phục, kiểm tra dữ liệu.

### Mở rộng sau khi luồng chính ổn định
- Đồng bộ theo lịch, mặc định T-1.
- Theo dõi lỗi/phiên hết hạn và thông báo cho người dùng.
- Tích hợp Gmail để thu thập tài liệu liên quan.
- System tray và cập nhật một lần bấm.

## 5. Kiến trúc dự kiến

- Giao diện: FastAPI + Jinja + HTML/CSS/JavaScript.
- Điều khiển trình duyệt: Playwright Chromium, persistent profile, chỉ thao tác UI.
- Dữ liệu: SQLite cục bộ.
- Xử lý hóa đơn: lxml/XML, ZIP an toàn, hash và quy tắc chống trùng.
- Excel: openpyxl.
- PDF/báo cáo: ReportLab.
- Kiểm thử: unit tests cho xử lý dữ liệu, kiểm thử tích hợp cho luồng tải/nhập, kiểm thử vận hành thực tế trên Windows.

## 6. Chiến lược triển khai để tránh kéo dài

Không xây nhiều lớp kiểm tra rời rạc trước khi có kết quả nghiệp vụ. Ưu tiên một vertical slice chạy xuyên suốt:

**Mở phiên → vào trang tra cứu → nhập một khoảng ngày → tìm kiếm thật → đọc trang kết quả → tải XML/ZIP → nhập SQLite → hiển thị hóa đơn trên dashboard.**

Khi một luồng mẫu đã chạy thành công và có thể lặp lại:
1. Mở rộng sang nhóm hóa đơn và tab còn lại.
2. Hoàn thiện phân trang, chống trùng, checkpoint/resume.
3. Bổ sung thanh toán, hồ sơ, báo cáo.
4. Sau cùng mới bật lịch tự động và tích hợp mở rộng.

Mỗi giai đoạn phải có tiêu chí nghiệm thu cụ thể. Không coi việc viết hàm, dựng UI, lập query plan hoặc kiểm tra DOM là hoàn thành nghiệp vụ nếu chưa có dữ liệu đầu ra thật.

## 7. Tình trạng hiện tại đã biết

Đã có trong mã nguồn:
- Dashboard local, SQLite và danh sách hóa đơn.
- Nhập ZIP, phân tích XML, lưu hồ sơ làm việc.
- Nhập Excel/CSV thanh toán và logic đối chiếu cơ bản.
- Xuất Excel, đính kèm PDF và đóng gói hồ sơ.
- Mở Chromium với persistent profile.
- Một số thao tác điều hướng/kiểm tra giao diện cổng Thuế.
- Hàm lập kế hoạch chia khoảng ngày và kiểm thử cho một số quy tắc.

Chưa được xác nhận hoàn tất:
- Tự động điền biểu mẫu và thực hiện tra cứu thật trên Cổng Thuế.
- Đọc đầy đủ kết quả, phân trang và tải XML/ZIP tự động.
- Luồng end-to-end từ cổng Thuế đến SQLite trên máy Windows.
- Checkpoint/resume thực tế, lịch worker, sao lưu/khôi phục và Gmail.

**Trạng thái sản phẩm:** chưa được xem là vận hành hoàn chỉnh cho đến khi luồng end-to-end nêu trên được kiểm chứng trên máy Windows bằng phiên Cổng Thuế được người dùng cho phép.

## 8. Tiêu chí hoàn thành cốt lõi

Một lần đồng bộ được xem là thành công khi ứng dụng:
- Tra cứu đúng kỳ và đúng nhóm hóa đơn trên giao diện chính thức.
- Lấy hết các trang kết quả trong phạm vi truy vấn.
- Tải được tệp XML/ZIP gốc tương ứng.
- Phân tích và lưu được hóa đơn vào SQLite.
- Không tạo bản ghi trùng khi chạy lại.
- Báo cáo rõ số lượng tìm thấy, đã tải, đã nhập, trùng, bỏ qua và lỗi.
- Có thể tiếp tục an toàn sau gián đoạn mà không mất dữ liệu hoặc làm hỏng hồ sơ.

---
Tài liệu này là định hướng thống nhất cho các thay đổi tiếp theo trong repository. Khi có thay đổi phạm vi hoặc quy trình, cập nhật tài liệu này trước hoặc đồng thời với mã nguồn.
