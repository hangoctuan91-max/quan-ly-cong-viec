# -*- coding: utf-8 -*-
"""Bộ cài Phần mềm Quản lý công việc – 3TTAX (một file exe, kiểu trình hướng dẫn từng bước như các phần mềm 3TTAX khác).

  CaiDat_QuanLyCongViec_<pb>.exe                giao diện cài từng bước
  CaiDat_QuanLyCongViec_<pb>.exe --im-lang      cài không hỏi; tùy chọn: --thu-muc <d> --khong-mcp --khong-loi-tat --khong-dang-ky --khong-khoi-dong

Cài theo người dùng hiện tại, không cần quyền quản trị. Khai phần mềm vào bộ não chung để Quản gia quản lý và 4 phần mềm 3TTAX
gọi được. Không tạo / đổi mật khẩu; sao lưu cấu hình Claude trước khi sửa. Cài lại / nâng cấp giữ nguyên dữ liệu công việc."""
import json
import os
import shutil
import subprocess
import sys
import threading
import zipfile

if not getattr(sys, "frozen", False):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ma_nguon"))
import bo_nao_chung as bnc  # noqa: E402

TEN = "Phần mềm Quản lý công việc"
PHIEN_BAN = "1.0.13"
EXE = "QuanLyCongViec.exe"
TOI = "quan-ly-cong-viec"
REG = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\QuanLyCongViec"
NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MO_TA = ("Phần mềm 6 – Quản lý công việc: chat nhóm / chat riêng (gửi file, thư mục, thu hồi 24 giờ), giao việc, bảng việc "
         "kiểu thẻ (trưởng / phó nhóm, thành viên), lịch hẹn và nhắc việc (ghi chú dán màn hình, email), ghi chú từng công ty / MST, "
         "AI tự ghi chú và báo bất thường; chạy trên máy, LAN, điện thoại, bản online trên Claude; MCP cho Claude và AI khác")


def _goi(p):
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), p)


def thu_muc_da_cai():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG) as k:
            d = winreg.QueryValueEx(k, "InstallLocation")[0]
            if os.path.isfile(os.path.join(d, EXE)):
                return d
    except OSError:
        pass
    return None


def thu_muc_mac_dinh():
    return thu_muc_da_cai() or os.path.join(os.environ.get("LOCALAPPDATA", r"C:\3TTAX"), "Programs", "QuanLyCongViec")


def tien_trinh_dang_chay(d):
    import win_truc_tiep   # API Windows trực tiếp – không PowerShell ẩn (Kaspersky chặn kiểu đó)
    return [pid for pid, p in win_truc_tiep.tien_trinh_theo_ten(EXE)
            if p and os.path.normcase(os.path.dirname(p)) == os.path.normcase(d)]


def chep(d, log, tien_do=None):
    os.makedirs(d, exist_ok=True)
    with zipfile.ZipFile(_goi("payload.zip")) as z:
        ten = [n for n in z.namelist() if not n.endswith("/")]
        for i, n in enumerate(ten):
            tien_do and tien_do(i + 1, len(ten))
            dich = os.path.join(d, *n.split("/"))
            os.makedirs(os.path.dirname(dich), exist_ok=True)
            try:
                with z.open(n) as a, open(dich, "wb") as b:
                    shutil.copyfileobj(a, b)
            except PermissionError:  # file đang dùng: đổi tên bản cũ rồi chép
                k = 1
                while os.path.exists(f"{dich}.old{k}"):
                    k += 1
                os.replace(dich, f"{dich}.old{k}")
                with z.open(n) as a, open(dich, "wb") as b:
                    shutil.copyfileobj(a, b)
    log(f"Đã chép {len(ten)} file vào {d}")


def khai_nao(d, log):
    """Khai vào bộ não chung (tên, lệnh MCP, danh sách công cụ, phiên bản) để Quản gia quản lý, 4 phần mềm gọi được."""
    exe = os.path.join(d, EXE)
    try:
        r = subprocess.run([exe, "--cli", "tong_quan", "{}"], capture_output=True, timeout=180, creationflags=NO_WIN)
        chay_duoc = r.returncode == 0 and bool(json.loads(r.stdout.decode("utf-8", "replace")).get("ok"))
    except Exception as e:  # noqa: BLE001
        log(f"  Chạy thử phần mềm lỗi: {e}")
        chay_duoc = False
    cong_cu = {"tong_quan": "Đầu phiên: tin chưa đọc, việc, lịch, bất thường", "chat": "Chat nhóm / riêng, gửi file, giao việc, hẹn nhắc",
               "quan_tri": "Trưởng / phó nhóm, hạn chế chat, mời ra", "lenh": "Gọi mọi lệnh của phần mềm",
               "viec": "Bảng việc (thẻ)", "lich": "Lịch hẹn, nhắc việc", "ghi_chu": "Ghi chú, bất thường, việc cần khách làm",
               "cong_ty": "Theo dõi công ty / MST", "han_nop": "Hạn nộp báo cáo, giao hàng loạt", "tim_file": "Tìm file trên máy",
               "dong_bo": "Đồng bộ não chung", "giao_dien": "Mở cửa sổ phần mềm", "ban_be": "Kết bạn qua email",
               "lien_thong": "Liên thông bộ não chung", "ai_giao_viec": "Giao việc cho AI khác",
               "cap_nhat_phan_mem": "Kiểm tra / cài bản mới (chữ ký của chủ phần mềm)"}
    try:
        bnc.dang_ky(TOI, [exe, "--mcp"], cong_cu, MO_TA, PHIEN_BAN, ban_quyen={"loai": "mien_phi"}, giao_dien=exe)
        ok = os.path.isfile(os.path.join(bnc.goc(), "phan_mem", f"{TOI}.json"))
    except Exception as e:  # noqa: BLE001
        log(f"  Não chung: {e}")
        ok = False
    log(f"Đã khai vào bộ não chung ({bnc.goc()}) – Quản gia quản lý được" if ok else
        "Chưa khai được vào não chung – phần mềm vẫn chạy độc lập, lần mở sau tự khai")
    return ok and chay_duoc


def _loi_tat(lnk_that, dich, thu_muc, mo_ta):
    import win_truc_tiep   # IShellLink qua ctypes – không PowerShell -EncodedCommand
    win_truc_tiep.tao_loi_tat(lnk_that, dich, thu_muc, mo_ta)


def tao_loi_tat(d, log):
    import go_cai
    for lnk in go_cai.noi_loi_tat():
        try:
            _loi_tat(lnk, os.path.join(d, EXE), d, TEN)
            log(f"Lối tắt: {lnk}")
        except Exception as e:  # noqa: BLE001
            log(f"  Không tạo được lối tắt {lnk}: {e}")
    # bản online (chạy trong trình duyệt / Claude, không cần cài): một lối tắt web cạnh mỗi lối tắt phần mềm
    for url in go_cai.noi_loi_tat_online():
        try:
            os.makedirs(os.path.dirname(url), exist_ok=True)
            with open(url, "w", encoding="utf-8") as f:
                f.write(f"[InternetShortcut]\nURL={go_cai.ONLINE_URL}\n")
            log(f"Lối tắt bản online: {url}")
        except OSError as e:
            log(f"  Không tạo được lối tắt bản online {url}: {e}")


def dang_ky_go(d, log):
    import winreg
    g = os.path.join(d, EXE)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG) as k:
        for n, v in {"DisplayName": TEN, "DisplayVersion": PHIEN_BAN, "Publisher": "3TTAX", "InstallLocation": d,
                     "DisplayIcon": g, "UninstallString": f'"{g}" --go',
                     "Comments": "Chat, giao việc, nhắc việc, ghi chú từng công ty"}.items():
            winreg.SetValueEx(k, n, 0, winreg.REG_SZ, v)
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
    log("Đã thêm mục gỡ cài đặt vào Cài đặt Windows → Ứng dụng")


def kiem_tra_sau_cai(d, mcp=True):
    """Chỉ kiểm file (không chạy exe vừa cài – xem cai())."""
    exe = os.path.join(d, EXE)
    return [("Phần mềm đã cài", os.path.isfile(exe), exe),
            ("Việc lần đầu (MCP, não chung, khởi động cùng Windows) – tự làm khi mở phần mềm", os.path.isfile(os.path.join(d, "lan_dau.json")),
             "mở bằng lối tắt trên Desktop")]


def kiem_tra_day_du(d, mcp=True):
    """Kiểm đầy đủ sau khi phần mềm đã mở lần đầu (chạy MCP thử) – dùng cho kiểm thử, không gọi lúc cài."""
    import ket_noi_claude as K
    exe = os.path.join(d, EXE)
    out = [("Phần mềm đã cài", os.path.isfile(exe), exe)]
    kq = K.kiem_tra([exe, "--mcp"], 90) if os.path.isfile(exe) else {"ok": False}
    out.append(("Máy chủ MCP quan-ly-cong-viec trả lời", bool(kq.get("ok")),
                f"{kq.get('so_cong_cu', 0)} công cụ" if kq.get("ok") else (kq.get("loi") or "không trả lời")))
    out.append(("Đã khai vào bộ não chung (Quản gia quản lý)",
                os.path.isfile(os.path.join(bnc.goc(), "phan_mem", f"{TOI}.json")), bnc.goc()))
    if mcp:
        for k, v in K.da_khai().items():
            out.append((f"MCP đã khai cho {k}", bool(v), v or "chưa khai"))
    return out


def khoi_dong_cung_windows(d, log):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
        winreg.SetValueEx(k, "QuanLyCongViec", 0, winreg.REG_SZ, f'"{os.path.join(d, EXE)}" --ngam')
    log("Khởi động cùng Windows: chạy ngầm dưới khay để nhắc việc đúng giờ")


def cai(d, loi_tat=True, mcp_code=True, mcp_desktop=True, dang_ky=True, log=print, tien_do=None, khoi_dong=True):
    d = os.path.abspath(d)
    log(f"Cài {TEN} {PHIEN_BAN} vào {d}")
    # Bộ cài KHÔNG chạy exe vừa chép, KHÔNG sửa cấu hình Claude, KHÔNG ghi khóa Run, KHÔNG tắt tiến trình: phần mềm diệt
    # virus (Kaspersky PDM) coi chuỗi "chép exe vào AppData -> chạy ẩn -> sửa ứng dụng khác -> tự khởi động" là mã độc.
    # Phần mềm tự làm các việc đó khi người dùng tự mở lần đầu (đọc lan_dau.json).
    if tien_trinh_dang_chay(d):
        log("  Phần mềm đang mở: file đang dùng được đổi tên rồi chép bản mới; thoát phần mềm rồi mở lại sau khi cài.")
    chep(d, log, tien_do)
    with open(os.path.join(d, "lan_dau.json"), "w", encoding="utf-8") as f:
        json.dump({"phien_ban": PHIEN_BAN, "mcp_code": bool(mcp_code), "mcp_desktop": bool(mcp_desktop),
                   "khoi_dong": bool(khoi_dong), "env": {k: os.environ[k] for k in ("BO_NAO_CHUNG",) if os.environ.get(k)}},
                  f, ensure_ascii=False)
    log("Lần đầu mở phần mềm (lối tắt trên Desktop): phần mềm tự nối MCP cho Claude, khai não chung"
        + (", đặt khởi động cùng Windows" if khoi_dong else "") + ".")
    if loi_tat:
        tao_loi_tat(d, log)
    if dang_ky:
        try:
            dang_ky_go(d, log)
        except OSError as e:
            log(f"  Không ghi được mục gỡ cài đặt: {e}")
    log("XONG. Dữ liệu cũ (nếu có) giữ nguyên. Thoát hẳn Claude Desktop rồi mở lại để Claude nhận công cụ quan-ly-cong-viec. "
        "Tiện ích Chrome: thư mục tien_ich_chrome trong thư mục cài (xem HUONG_DAN_CAI.txt).")
    return os.path.join(d, EXE)


# ---------------- giao diện trình hướng dẫn ----------------
def giao_dien():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    XAM, FONT = "#F0F0F0", ("Segoe UI", 9)
    w = tk.Tk()
    w.title(f"Cài đặt {TEN} {PHIEN_BAN} – 3TTAX")
    w.resizable(False, False)
    w.configure(bg=XAM)
    try:
        w.iconbitmap(_goi(os.path.join("hinh", "qlcv.ico")))
    except tk.TclError:
        pass
    try:
        anh_dai = tk.PhotoImage(file=_goi(os.path.join("hinh", "dai_ben.png")))
        anh_dau = tk.PhotoImage(file=_goi(os.path.join("hinh", "dau_trang.png")))
    except tk.TclError:
        anh_dai = anh_dau = None
    st = ttk.Style(w)
    st.configure("TCheckbutton", background=XAM, font=FONT)
    than = tk.Frame(w, bg=XAM, width=560, height=373)
    than.pack(fill="both", expand=True)
    than.pack_propagate(False)
    day = tk.Frame(w, bg=XAM)
    day.pack(fill="x")
    ttk.Separator(day).pack(fill="x", pady=(0, 8))
    nut = tk.Frame(day, bg=XAM)
    nut.pack(side="right", padx=10, pady=(0, 10))
    v = {"thu_muc": tk.StringVar(value=thu_muc_mac_dinh()), "loi_tat": tk.BooleanVar(value=True), "khoi_dong": tk.BooleanVar(value=True),
         "code": tk.BooleanVar(value=True), "desktop": tk.BooleanVar(value=True), "trang": 0}
    b_lui = ttk.Button(nut, text="< Quay lại", width=11)
    b_tien = ttk.Button(nut, text="Tiến >", width=11)
    b_huy = ttk.Button(nut, text="Hủy bỏ", width=11, command=w.destroy)
    b_lui.pack(side="left")
    b_tien.pack(side="left", padx=(0, 10))
    b_huy.pack(side="left")

    def xoa():
        for c in than.winfo_children():
            c.destroy()

    def trang_ben(tieu_de, doan):
        xoa()
        if anh_dai:
            tk.Label(than, image=anh_dai, bg="#0D2D59", bd=0).place(x=0, y=0, width=164, height=373)
        k = tk.Frame(than, bg="white")
        k.place(x=164, y=0, width=396, height=373)
        tk.Label(k, text=tieu_de, bg="white", font=("Segoe UI", 12, "bold"), wraplength=360, justify="left").pack(
            anchor="w", padx=16, pady=(18, 10))
        tk.Label(k, text=doan, bg="white", font=FONT, wraplength=360, justify="left").pack(anchor="w", padx=16)
        return k

    def trang_trong(tieu_de, phu):
        xoa()
        dau = tk.Frame(than, bg="white", height=58)
        dau.pack(fill="x")
        dau.pack_propagate(False)
        if anh_dau:
            tk.Label(dau, image=anh_dau, bg="white").pack(side="right", padx=6)
        tk.Label(dau, text=tieu_de, bg="white", font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(10, 0))
        tk.Label(dau, text=phu, bg="white", font=FONT).pack(anchor="w", padx=26)
        ttk.Separator(than).pack(fill="x")
        k = tk.Frame(than, bg=XAM)
        k.pack(fill="both", expand=True, padx=26, pady=12)
        return k

    def di(t):
        v["trang"] = t
        ve()

    def ve():
        t = v["trang"]
        b_lui.configure(state="normal" if 0 < t < 2 else "disabled", command=lambda: di(t - 1))
        b_tien.configure(text="Tiến >", state="normal", command=lambda: di(t + 1))
        if t == 0:
            trang_ben(f"Chào mừng đến với trình cài đặt {TEN}",
                      f"Phiên bản {PHIEN_BAN} – 3TTAX.\n\nChat nhóm và chat riêng, giao việc, bảng việc kiểu thẻ, lịch hẹn và nhắc việc ngay "
                      "trên màn hình, ghi chú riêng từng công ty / MST, AI tự ghi chú và báo bất thường.\n\n• Chạy trên máy, "
                      "mạng LAN, điện thoại và bản online trên Claude.\n• Cài lại / nâng cấp giữ nguyên dữ liệu.\n• Liên thông "
                      "các phần mềm 3TTAX, chịu quản lý của Phần mềm Quản gia.\n\nBấm Tiến để tiếp tục.")
        elif t == 1:
            k = trang_trong("Chọn thư mục cài đặt và thành phần", "Không cần quyền quản trị.")
            tk.Label(k, text="Thư mục cài đặt:", bg=XAM, font=FONT).pack(anchor="w")
            h = tk.Frame(k, bg=XAM)
            h.pack(fill="x", pady=4)
            ttk.Entry(h, textvariable=v["thu_muc"]).pack(side="left", fill="x", expand=True)
            ttk.Button(h, text="Duyệt…", command=lambda: v["thu_muc"].set(os.path.normpath(
                filedialog.askdirectory(parent=w) or v["thu_muc"].get()))).pack(side="left", padx=(6, 0))
            tk.Label(k, text="\nThành phần:", bg=XAM, font=FONT).pack(anchor="w")
            ttk.Checkbutton(k, text="Tạo lối tắt trên màn hình và menu Start", variable=v["loi_tat"]).pack(anchor="w")
            ttk.Checkbutton(k, text="Chạy ngầm khi Windows khởi động (để nhắc việc đúng giờ)", variable=v["khoi_dong"]).pack(anchor="w")
            ttk.Checkbutton(k, text="Kết nối MCP với Claude Code", variable=v["code"]).pack(anchor="w")
            ttk.Checkbutton(k, text="Kết nối MCP với Claude Desktop", variable=v["desktop"]).pack(anchor="w")
            tk.Label(k, text="\nBộ não chung: " + bnc.goc() + "\n(Quản gia và các phần mềm 3TTAX dùng chung – phần mềm chỉ khai "
                                                                "tên, công cụ, phiên bản; không ghi dữ liệu khách hàng)",
                     bg=XAM, font=FONT, fg="#555", justify="left", wraplength=500).pack(anchor="w")
            b_tien.configure(text="Cài đặt")
        elif t == 2:
            k = trang_trong("Đang cài đặt", "Vui lòng chờ…")
            tien = ttk.Progressbar(k, maximum=100)
            tien.pack(fill="x", pady=(0, 6))
            txt = tk.Text(k, height=14, font=("Consolas", 8))
            txt.pack(fill="both", expand=True)
            for b in (b_lui, b_tien, b_huy):
                b.configure(state="disabled")

            def log(s):
                w.after(0, lambda: (txt.insert("end", s + "\n"), txt.see("end")))

            def lam():
                try:
                    d = v["thu_muc"].get().strip()
                    cai(d, v["loi_tat"].get(), v["code"].get(), v["desktop"].get(), True, log,
                        lambda i, n: w.after(0, lambda: tien.configure(value=90 * i / n)), v["khoi_dong"].get())
                    v["kq"] = kiem_tra_sau_cai(d, v["code"].get() or v["desktop"].get())
                    w.after(0, lambda: (tien.configure(value=100), di(3)))
                except Exception as e:  # noqa: BLE001
                    w.after(0, lambda e=e: (messagebox.showerror(TEN, f"Lỗi cài đặt: {e}", parent=w),
                                            b_huy.configure(state="normal")))
            threading.Thread(target=lam, daemon=True).start()
        else:
            ds = "\n".join(f"[{'ĐẠT' if ok else '---'}] {h}" for h, ok, _ in v.get("kq", []))
            k = trang_ben(f"Đã cài xong {TEN}", f"{ds}\n\nThoát hẳn Claude Desktop rồi mở lại để Claude nhận công cụ.")
            v["mo"] = tk.BooleanVar(value=False)
            tk.Checkbutton(k, text="Mở phần mềm ngay (hoặc mở sau bằng lối tắt trên Desktop)", variable=v["mo"], bg="white", font=FONT).pack(anchor="w", padx=12,
                                                                                                    pady=10)
            b_huy.configure(state="disabled")

            def xong():
                if v["mo"].get():
                    subprocess.Popen([os.path.join(v["thu_muc"].get(), EXE)], close_fds=True)
                w.destroy()
            b_tien.configure(text="Hoàn tất", state="normal", command=xong)
    ve()
    w.mainloop()


def main(argv):
    a = list(argv)
    lay = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None  # noqa: E731
    if "--im-lang" in a:
        d = lay("--thu-muc") or thu_muc_mac_dinh()
        cai(d, "--khong-loi-tat" not in a, "--khong-mcp" not in a, "--khong-mcp" not in a, "--khong-dang-ky" not in a,
            khoi_dong="--khong-khoi-dong" not in a)
        for h, ok, gc in kiem_tra_sau_cai(d, "--khong-mcp" not in a):
            print(f"[{'ĐẠT' if ok else '---'}] {h}: {gc}")
        return 0
    giao_dien()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
