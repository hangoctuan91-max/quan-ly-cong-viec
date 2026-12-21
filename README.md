# Quản lý công việc – 3TTAX (Phần mềm 6)

Phần mềm quản lý công việc cho văn phòng kế toán – thuế: bảng việc kiểu Kanban, chat nhóm / chat riêng, giao việc,
lịch hẹn và nhắc việc, ghi chú dán màn hình, theo dõi từng công ty (MST), việc tự động khi đến hẹn, và máy chủ MCP
để Claude / AI khác làm việc cùng.

- **Bản cài trên máy (Windows):** máy chủ HTTP cục bộ + giao diện web, biểu tượng khay, chạy được trong mạng LAN và trên điện thoại.
- **Bản online:** chạy đúng lõi Python đó trong trình duyệt (Pyodide) trên Claude Artifacts; đăng nhập bằng tài khoản Claude,
  dữ liệu nhóm đồng bộ qua kho db của trang và tự trao dữ liệu với bản cài trên máy.
- **Tiện ích Chrome:** xem nhanh việc, thông báo.

## Thư mục

| Thư mục | Nội dung |
|---|---|
| `ma_nguon/` | Lõi (`cong_viec.py`), API, máy chủ, MCP (`mcp_server.py`), việc tự động (`tu_dong.py`), giao diện `ui/`, kiểm thử `kiem_tra_qlcv.py` |
| `ban_online/nguon/` | Vỏ trang online (`vo.html`, `cau_noi.js`), `dung.py` dựng bản online vào `ban_online/xuat/` |
| `bo_cai/` | `build.py`: kiểm thử → PyInstaller → bộ cài `CaiDat_QuanLyCongViec_<phiên bản>.exe` |
| `tien_ich_chrome/` | Tiện ích Chrome |

## Chạy từ mã nguồn

Cần Python 3.12+ trên Windows.

```powershell
py -3 -m pip install cryptography pyinstaller
py -3 ma_nguon\kiem_tra_qlcv.py      # kiểm thử trên dữ liệu tạm
py -3 ma_nguon\app.py                # mở phần mềm
py -3 bo_cai\build.py                # build bộ cài vào bo_cai\dist
```

Bản online cần bộ chạy Pyodide 0.27.7 chính thức trong `ban_online/pyodide/` (không đưa vào kho): tải
`pyodide.js`, `pyodide.asm.js`, `pyodide.asm.wasm`, `pyodide-lock.json`, `python_stdlib.zip`,
`sqlite3-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl` từ `https://cdn.jsdelivr.net/pyodide/v0.27.7/full/`
(mã sha256 nằm ở `SHA256_PYODIDE` trong `ma_nguon/cong_viec.py`), rồi chạy `py -3 ban_online\nguon\dung.py`.

## Bản quyền

Mã nguồn phát hành theo giấy phép MIT (xem `LICENSE`). Bộ cài chính thức của 3TTAX có dùng thử 7 ngày và seri theo máy
(`ma_nguon/ban_quyen.py`, kiểm chữ ký Ed25519 bằng khóa công khai; khóa riêng không nằm trong kho).
