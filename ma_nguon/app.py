# -*- coding: utf-8 -*-
"""Phần mềm 6 – Quản lý công việc – 3TTAX. Chat nhóm / chat riêng, giao việc, bảng việc, nhớ việc, lịch hẹn & nhắc việc,
ghi chú dán màn hình, theo dõi từng công ty, AI tự ghi chú. Chạy trên máy, mạng LAN, điện thoại; MCP cho Claude / AI khác.

  QuanLyCongViec.exe                 mở giao diện (khởi động máy chủ + khay + ghi chú nổi nếu chưa chạy)
  QuanLyCongViec.exe --ngam          chạy ngầm (khởi động cùng Windows): chỉ biểu tượng dưới khay
  QuanLyCongViec.exe --ghi-chu       ghi chú dán màn hình (tiến trình riêng)
  QuanLyCongViec.exe --mcp           máy chủ MCP
  QuanLyCongViec.exe --cli <công cụ> [json]
  QuanLyCongViec.exe --den-hen       một lượt việc tự động đến hẹn (ra lệnh cho phần mềm khác), in kết quả JSON
  QuanLyCongViec.exe --go            gỡ cài đặt"""
import os
import subprocess
import sys
import threading
import time

A = sys.argv[1:2]
if A == ["--mcp"]:
    import mcp_server
    mcp_server.serve()
    sys.exit(0)
if A == ["--cli"]:
    import mcp_server
    sys.exit(mcp_server.cli(sys.argv[2:]))
if A == ["--den-hen"]:   # một lượt việc tự động đến hẹn (Quản gia gọi khi Phần mềm 6 không chạy ngầm)
    import json
    import tu_dong
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    print(json.dumps(tu_dong.den_hen(cho=True), ensure_ascii=False))
    sys.exit(0)
if A == ["--go"]:
    import go_cai
    go_cai.go(os.path.dirname(sys.executable))
    sys.exit(0)
if A == ["--ghi-chu"]:
    import ghi_chu_noi
    ghi_chu_noi.chay()
    sys.exit(0)

import api  # noqa: E402
import cong_viec as C  # noqa: E402
import he_thong as H  # noqa: E402

GOC = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
ICO = os.path.join(GOC, "hinh", "qlcv.ico")
EDGE = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]
CHROME = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
          os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "Application", "chrome.exe")]


def dia_chi():
    kn = api.ket_noi()
    return kn["may_chu"] if kn.get("may_chu") else f"http://127.0.0.1:{C.CONG}"


def mo_cua_so(url=None):
    """Cửa sổ riêng (Edge / Chrome chế độ ứng dụng, hồ sơ riêng của phần mềm); không có thì trình duyệt mặc định."""
    url = url or dia_chi()
    ho_so = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "QuanLyCongViec", "CuaSo")
    for exe in EDGE + CHROME:
        if os.path.isfile(exe):
            subprocess.Popen([exe, f"--app={url}", f"--user-data-dir={ho_so}", "--window-size=1400,900", "--no-first-run",
                              "--no-default-browser-check"], close_fds=True)
            return
    import webbrowser
    webbrowser.open(url)


def chay_ghi_chu():
    return subprocess.Popen(H.lenh_exe() + ["--ghi-chu"], close_fds=True)


def main(ngam=False):
    try:   # việc lần đầu sau cài – làm trước, kể cả khi đã có bản khác đang chạy
        _lan_dau_sau_cai()
    except Exception:  # noqa: BLE001
        pass
    tram = bool(api.ket_noi().get("may_chu"))  # máy trạm: dữ liệu ở máy chủ khác
    if not tram:
        import may_chu
        if may_chu.dang_chay():  # đã có một bản đang chạy: chỉ mở cửa sổ
            if not ngam:
                mo_cua_so()
            return
    khay = None
    try:
        import khay as K
        khay = K.Khay(C.TEN, ICO if os.path.isfile(ICO) else None)
    except Exception:  # noqa: BLE001
        khay = None
    ghi_chu = {"p": None}
    xong = threading.Event()

    def bat_ghi_chu():
        if not ghi_chu["p"] or ghi_chu["p"].poll() is not None:
            ghi_chu["p"] = chay_ghi_chu()

    def tat_ghi_chu():
        if ghi_chu["p"] and ghi_chu["p"].poll() is None:
            ghi_chu["p"].terminate()

    def ghi_chu_moi():
        try:
            api.goi_tu_dong("tao_ghi_chu", {"noi_dung": "", "ghim": True, "tren_cung": True}, "may_nay")
        except Exception:  # noqa: BLE001
            pass
        bat_ghi_chu()

    def thoat():
        tat_ghi_chu()
        xong.set()

    sv = None
    if not tram:
        import may_chu
        sv, _ = may_chu.tao(bao=(lambda t, n: khay.bao(t, n)) if khay else None)
        threading.Thread(target=sv.serve_forever, daemon=True).start()
        threading.Thread(target=_khai_nao, daemon=True).start()
    if khay:
        khay.menu = [("Mở Quản lý công việc", mo_cua_so), ("Ghi chú mới trên màn hình", ghi_chu_moi),
                     ("Hiện ghi chú dán màn hình", bat_ghi_chu), ("Ẩn ghi chú dán màn hình", tat_ghi_chu), None,
                     (f"{'Máy trạm → ' + dia_chi() if tram else 'Máy chủ: ' + dia_chi()}", None), None, ("Thoát", thoat)]
        khay.khi_bam = mo_cua_so
        khay.bat()
    if C.cau_hinh("ghi_chu_noi", True) if not tram else True:
        bat_ghi_chu()
    if not ngam:
        time.sleep(0.4)
        mo_cua_so()
    try:
        while not xong.wait(1):
            pass
    except KeyboardInterrupt:
        pass
    if sv:
        sv.shutdown()
    if khay:
        khay.tat()


def _lan_dau_sau_cai():
    """Bộ cài để lại lan_dau.json (lựa chọn của người dùng). Phần mềm – do người dùng tự mở – làm nốt: nối MCP cho Claude
    Code / Claude Desktop, khởi động cùng Windows; xong thì đổi tên file để không làm lại."""
    if not getattr(sys, "frozen", False):
        return
    d = os.path.dirname(sys.executable)
    p = os.path.join(d, "lan_dau.json")
    if not os.path.isfile(p):
        return
    import json
    try:
        with open(p, encoding="utf-8") as f:
            ld = json.load(f)
    except (OSError, ValueError):
        return
    nk = []
    try:
        if ld.get("mcp_code") or ld.get("mcp_desktop"):
            import ket_noi_claude as K
            K.ket_noi(sys.executable, nk.append, bool(ld.get("mcp_code")), bool(ld.get("mcp_desktop")), ld.get("env") or {})
        if ld.get("khoi_dong"):
            import winreg
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
                winreg.SetValueEx(k, "QuanLyCongViec", 0, winreg.REG_SZ, f'"{sys.executable}" --ngam')
            nk.append("Khởi động cùng Windows: đã đặt")
    except Exception as e:  # noqa: BLE001
        nk.append(f"lỗi: {e}")
    try:
        with open(os.path.join(d, "lan_dau_da_lam.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(map(str, nk)))
        os.replace(p, p + ".xong")
    except OSError:
        pass


def _khai_nao():
    try:
        import mcp_server
        mcp_server.khai_nao()
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    main(ngam=A == ["--ngam"])
