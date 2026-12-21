# 📋 Quản Lý Công Việc — Một nơi cho mọi việc

> **Giao việc, trao đổi, ghi chú và theo dõi tiến độ ở cùng một chỗ, không phải nhảy qua lại giữa nhiều ứng dụng.**

Hôm nay một đầu việc có thể nằm rải rác ở nhiều nơi: ghi chú ở **Note**, trao đổi qua **Zalo**, danh sách việc trong **To Do**, tiến độ trên **Trello**, còn hồ sơ và phiếu lương thì đi qua **Email**. Thông tin bị phân mảnh như vậy nên dễ sót việc, khó tìm lại, và mất thời gian chuyển qua chuyển lại giữa các ứng dụng.

**Quản Lý Công Việc** là phần mềm mã nguồn mở gom những thứ đó về một chỗ.

---

## ✨ Tính năng hiện có

| Lấy cảm hứng từ | Tính năng trong phần mềm |
|---|---|
| 📝 **Note** | Ghi chú nhanh, ghi chú gắn với công việc, khách hàng, công ty |
| 💬 **Zalo** | Chat cá nhân và nhóm, danh bạ bạn bè và đồng nghiệp |
| ✅ **To Do** | Danh sách việc cần làm, hạn chót, nhắc việc |
| 📌 **Trello** | Bảng Kanban, kéo thả trạng thái công việc |
| 🏢 **Quản trị** | Quản lý nhiều công ty, phân quyền, giao việc cho thành viên |
| 📅 **Lịch** | Lịch công việc, hạn nộp, lịch nhắc tự động |
| 🔄 **Đồng bộ** | Đồng bộ dữ liệu giữa các máy, liên thông với các phần mềm khác |

---

## 🚧 Lộ trình phát triển (Roadmap)

Đây là những tính năng **chưa có** mà dự án muốn làm tiếp, và rất cần cộng đồng chung tay:

- [ ] 📞 **Gọi thoại, gọi video và họp nhóm** như Zoom, ngay trong cuộc trò chuyện hoặc trong thẻ công việc
- [ ] 📔 **Nhật ký công việc**: viết, đăng và chia sẻ nhật ký cho cá nhân, nhóm hoặc công ty
- [ ] 📥 **Hộp thư hợp nhất**: nhận **công việc**, **phiếu lương** và **mail** ở cùng một nơi
- [ ] ✉️ **Thay thế một phần email**: gửi văn bản, hồ sơ, thông báo nội bộ mà không cần mở email
- [ ] 🧩 **Gộp tất cả vào một**: chat, việc, ghi chú, lịch, file, cuộc gọi nằm chung một luồng để công việc không bị phân mảnh

> 💡 Bạn có ý tưởng khác? Hãy mở một [Issue](../../issues) với nhãn `de-xuat`.

---

## 📣 Gửi Zalo, Telegram và các nền tảng nhắn tin

Dự án này ra đời từ nhu cầu thực tế của người đi làm ở Việt Nam. Chúng tôi mong **Zalo**, **Telegram** và các nền tảng nhắn tin khác cân nhắc bổ sung những tính năng sau:

1. **Giao việc ngay trong tin nhắn**: biến một tin nhắn thành công việc, có người nhận, hạn chót và trạng thái
2. **Bảng Kanban cho nhóm chat**, để cả nhóm thấy ai đang làm gì
3. **Nhật ký và ghi chú gắn với công việc**, không bị trôi theo dòng chat
4. **Hộp thư cho văn bản chính thức** như phiếu lương, thông báo, hồ sơ, để thay một phần email
5. **API mở**, để các phần mềm quản lý công việc kết nối được

Mã nguồn dự án để mở. Mọi nền tảng đều có thể tham khảo, góp ý hoặc hợp tác.

---

## 🚀 Cài đặt

**Người dùng Windows:** tải bộ cài `CaiDat_QuanLyCongViec_<phiên bản>.exe` ở mục [Releases](../../releases), chạy và làm theo hướng dẫn.
Phần mềm miễn phí hoàn toàn: không dùng thử, không seri.

**Chạy từ mã nguồn** (Windows, Python 3.12+):

```powershell
git clone https://github.com/hangoctuan91-max/quan-ly-cong-viec.git
cd quan-ly-cong-viec
py -3 -m pip install cryptography pyinstaller
py -3 ma_nguon\kiem_tra_qlcv.py      # kiểm thử trên dữ liệu tạm
py -3 ma_nguon\app.py                # mở phần mềm
py -3 bo_cai\build.py                # build bộ cài vào bo_cai\dist
```

### Cấu trúc thư mục

| Thư mục | Nội dung |
|---|---|
| `ma_nguon/` | Lõi (`cong_viec.py`), API, máy chủ cục bộ, máy chủ MCP cho Claude / AI khác (`mcp_server.py`), việc tự động (`tu_dong.py`), giao diện `ui/`, kiểm thử `kiem_tra_qlcv.py` |
| `ban_online/nguon/` | Bản online chạy trên Claude Artifacts: cùng lõi Python chạy trong trình duyệt bằng Pyodide; `dung.py` dựng ra `ban_online/xuat/` |
| `bo_cai/` | `build.py`: kiểm thử → PyInstaller → bộ cài |
| `tien_ich_chrome/` | Tiện ích Chrome xem nhanh việc, thông báo |

Bản online cần bộ chạy Pyodide 0.27.7 chính thức trong `ban_online/pyodide/` (không có trong kho): tải `pyodide.js`,
`pyodide.asm.js`, `pyodide.asm.wasm`, `pyodide-lock.json`, `python_stdlib.zip`, `sqlite3-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl`
từ `https://cdn.jsdelivr.net/pyodide/v0.27.7/full/` (mã sha256 ở `SHA256_PYODIDE` trong `ma_nguon/cong_viec.py`), rồi chạy
`py -3 ban_online\nguon\dung.py`.

---

## 🤝 Đóng góp

Mọi đóng góp đều được hoan nghênh, dù lớn hay nhỏ:

1. **Fork** dự án
2. Tạo nhánh mới: `git checkout -b tinh-nang/ten-tinh-nang`
3. Commit thay đổi: `git commit -m "Thêm tính năng ..."`
4. Đẩy lên: `git push origin tinh-nang/ten-tinh-nang`
5. Mở **Pull Request**

Xem hướng dẫn chi tiết ở [CONTRIBUTING.md](CONTRIBUTING.md). Bạn không biết lập trình? Bạn vẫn có thể góp sức bằng cách **báo lỗi**, **đề xuất tính năng**, **viết hướng dẫn** hoặc **chia sẻ dự án**.

---

## 📄 Giấy phép

Dự án phát hành theo giấy phép **MIT**: bạn được tự do sử dụng, chỉnh sửa và phân phối. Xem file [LICENSE](LICENSE).

---

## 📬 Liên hệ

- Tác giả: **Hà Ngọc Tuấn (3TTAX)**
- Góp ý, báo lỗi: mở một [Issue](../../issues)

⭐ **Nếu thấy dự án hữu ích, hãy tặng một ngôi sao để nhiều người biết đến hơn!**
