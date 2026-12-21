# Cùng phát triển Quản Lý Công Việc

Dự án mở cho mọi người: ai cũng có thể dùng, sửa, thêm tính năng và phát hành lại (giấy phép MIT).

## Bắt đầu

1. Fork kho, tạo nhánh: `git checkout -b tinh-nang/ten-tinh-nang`
2. Chạy kiểm thử trước và sau khi sửa: `py -3 ma_nguon\kiem_tra_qlcv.py` (chạy trên dữ liệu tạm, không đụng dữ liệu thật). Phải ra `ALL OK`.
3. Thêm phép kiểm cho tính năng mới vào `ma_nguon/kiem_tra_qlcv.py`.
4. Mở Pull Request, mô tả ngắn: sửa gì, vì sao, đã thử thế nào.

## Quy ước

- Tên hàm, biến, chú thích viết tiếng Việt không dấu (theo mã hiện có), giao diện viết tiếng Việt có dấu.
- Lõi nằm ở `ma_nguon/cong_viec.py` và chạy ở **cả** bản cài trên máy lẫn bản online (Pyodide): đừng dùng thư viện ngoài thư viện chuẩn trong lõi.
- Bảng dữ liệu cần đồng bộ giữa các máy / bản online phải có cột `sua_luc` và nằm trong `_DB_BANG` hoặc `_DB_SO`.
- Giao diện dùng chung `ma_nguon/ui/app.js` cho cả hai bản; kiểm tra `ON()` khi một tính năng chỉ có ở một bản.
- Không xóa hẳn dữ liệu người dùng: xóa = vào thùng rác / ẩn.

## Góp sức không cần lập trình

Báo lỗi, đề xuất tính năng (nhãn `de-xuat`), viết hướng dẫn, dịch, chia sẻ dự án đều rất quý.
Xem các việc đang cần ở mục **Lộ trình phát triển** trong README.
