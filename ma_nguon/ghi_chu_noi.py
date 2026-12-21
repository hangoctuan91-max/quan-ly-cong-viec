# -*- coding: utf-8 -*-
"""Ghi chú dán trên màn hình (QuanLyCongViec.exe --ghi-chu): mỗi ghi chú đã GHIM là một ô giấy nhớ không viền trên desktop –
kéo thanh trên để di chuyển, kéo góc dưới phải để đổi cỡ, gõ là tự lưu. Nút: ＋ ghi chú mới · 🎨 đổi màu · 📌 luôn nổi trên cùng ·
✓ xong (bỏ ghim) · ✕ bỏ ghim (ghi chú vẫn còn trong phần mềm). Đọc / ghi cùng CSDL (hoặc qua máy chủ nếu là máy trạm), nên sửa ở
giao diện web hay điện thoại cũng hiện ngay ở đây (mỗi 3 giây)."""
import os
import subprocess
import tkinter as tk

import api
import cong_viec as C

CHU_KY = 3000


def goi(ten, **kw):
    return api.goi_tu_dong(ten, kw, "may_nay")


class O:
    def __init__(self, app, g):
        self.app, self.id, self.g = app, g["id"], g
        w = self.w = tk.Toplevel(app.root)
        w.overrideredirect(True)
        vt = g.get("vi_tri") or {}
        x, y = int(vt.get("x", 80 + 30 * (len(app.o) % 10))), int(vt.get("y", 80 + 30 * (len(app.o) % 10)))
        r, c = int(vt.get("w", 260)), int(vt.get("h", 220))
        w.geometry(f"{r}x{c}+{x}+{y}")
        w.attributes("-topmost", bool(g.get("tren_cung")))
        mau = g.get("mau") or C.MAU_GHI_CHU[0]
        self.thanh = tk.Frame(w, bg=self._dam(mau), height=24, cursor="fleur")
        self.thanh.pack(fill="x")
        self.tieu = tk.Label(self.thanh, text=g.get("tieu_de") or "", bg=self._dam(mau), font=("Segoe UI", 9, "bold"), anchor="w")
        self.tieu.pack(side="left", fill="x", expand=True, padx=4)
        for chu, lenh, goi_y in (("✕", self.bo_ghim, "Bỏ ghim"), ("✓", self.xong, "Xong"), ("📌", self.tren_cung, "Luôn trên cùng"),
                                 ("🎨", self.doi_mau, "Đổi màu"), ("＋", app.moi, "Ghi chú mới")):
            b = tk.Label(self.thanh, text=chu, bg=self._dam(mau), font=("Segoe UI Emoji", 9), cursor="hand2")
            b.pack(side="right", padx=2)
            b.bind("<Button-1>", lambda _e, f=lenh: f())
        self.chu = tk.Text(w, wrap="word", bd=0, bg=mau, font=("Segoe UI", 10), padx=8, pady=6, undo=True)
        self.chu.pack(fill="both", expand=True)
        self.chu.insert("1.0", g.get("noi_dung") or "")
        self.chu.edit_modified(False)
        self.chu.bind("<<Modified>>", self._doi)
        goc = tk.Label(w, text="◢", bg=mau, fg="#888", cursor="size_nw_se", font=("Segoe UI", 8))
        goc.place(relx=1, rely=1, anchor="se")
        goc.bind("<B1-Motion>", self._co)
        goc.bind("<ButtonRelease-1>", lambda _e: self._luu_vi_tri())
        for wd in (self.thanh, self.tieu):
            wd.bind("<Button-1>", self._bat_dau_keo)
            wd.bind("<B1-Motion>", self._keo)
            wd.bind("<ButtonRelease-1>", lambda _e: self._luu_vi_tri())
        self.hen = None
        self.goc = goc

    @staticmethod
    def _dam(m):
        try:
            r, g, b = int(m[1:3], 16), int(m[3:5], 16), int(m[5:7], 16)
            return "#%02x%02x%02x" % (int(r * .9), int(g * .9), int(b * .9))
        except (ValueError, IndexError):
            return "#e6dc9f"

    def _bat_dau_keo(self, e):
        self.dx, self.dy = e.x_root - self.w.winfo_x(), e.y_root - self.w.winfo_y()

    def _keo(self, e):
        self.w.geometry(f"+{e.x_root - self.dx}+{e.y_root - self.dy}")

    def _co(self, e):
        self.w.geometry(f"{max(160, e.x_root - self.w.winfo_x())}x{max(100, e.y_root - self.w.winfo_y())}")

    def _luu_vi_tri(self):
        vt = {"x": self.w.winfo_x(), "y": self.w.winfo_y(), "w": self.w.winfo_width(), "h": self.w.winfo_height()}
        self.app.nen(lambda: goi("sua_ghi_chu", id=self.id, vi_tri=vt))

    def _doi(self, _e=None):
        if not self.chu.edit_modified():
            return
        self.chu.edit_modified(False)
        if self.hen:
            self.w.after_cancel(self.hen)
        self.hen = self.w.after(800, self._luu_chu)

    def _luu_chu(self):
        self.hen = None
        nd = self.chu.get("1.0", "end-1c")
        self.g["noi_dung"] = nd
        self.app.nen(lambda: goi("sua_ghi_chu", id=self.id, noi_dung=nd))

    def cap_nhat(self, g):
        if g.get("noi_dung") != self.g.get("noi_dung") and self.w.focus_get() is not self.chu and not self.hen:
            self.chu.delete("1.0", "end")
            self.chu.insert("1.0", g.get("noi_dung") or "")
            self.chu.edit_modified(False)
        if g.get("mau") != self.g.get("mau"):
            self._to(g.get("mau") or C.MAU_GHI_CHU[0])
        self.tieu.config(text=g.get("tieu_de") or "")
        self.w.attributes("-topmost", bool(g.get("tren_cung")))
        self.g = g

    def _to(self, mau):
        d = self._dam(mau)
        self.chu.config(bg=mau)
        self.goc.config(bg=mau)
        for wd in [self.thanh] + list(self.thanh.winfo_children()):
            wd.config(bg=d)

    def doi_mau(self):
        ds = C.MAU_GHI_CHU
        m = ds[(ds.index(self.g.get("mau")) + 1) % len(ds)] if self.g.get("mau") in ds else ds[0]
        self.g["mau"] = m
        self._to(m)
        self.app.nen(lambda: goi("sua_ghi_chu", id=self.id, mau=m))

    def tren_cung(self):
        v = not self.g.get("tren_cung")
        self.g["tren_cung"] = v
        self.w.attributes("-topmost", v)
        self.app.nen(lambda: goi("sua_ghi_chu", id=self.id, tren_cung=v))

    def bo_ghim(self):
        self.app.dong(self.id)
        self.app.nen(lambda: goi("sua_ghi_chu", id=self.id, ghim=False))

    def xong(self):
        self.app.dong(self.id)
        self.app.nen(lambda: goi("sua_ghi_chu", id=self.id, ghim=False, xong=True))


class Nhac:
    """Giấy nhớ NHẮC VIỆC: tự bật lên góc phải màn hình khi đến lịch hẹn / hạn việc, luôn nổi trên cùng, kêu chuông.
    Nút: Mở (mở đúng việc / nhóm chat trong phần mềm) · Báo lại 10 phút · Đã xem."""
    MAU, DAM = "#ffd6d6", "#e8a0a0"

    def __init__(self, app, tb, so):
        self.app, self.tb = app, tb
        w = self.w = tk.Toplevel(app.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        r, c = 320, 150
        x = w.winfo_screenwidth() - r - 24
        y = w.winfo_screenheight() - (c + 16) * (so + 1) - 48
        w.geometry(f"{r}x{c}+{x}+{max(y, 10)}")
        thanh = tk.Frame(w, bg=self.DAM, height=26)
        thanh.pack(fill="x")
        la_tin = tb.get("loai") == "tin"
        if la_tin:
            self.MAU, self.DAM = "#dff3ff", "#9fd0f0"
            thanh.configure(bg=self.DAM)
        tk.Label(thanh, text=("💬 Tin nhắn mới  " if la_tin else "⏰ Nhắc việc  ") + (tb.get("luc") or "")[11:16], bg=self.DAM, font=("Segoe UI", 9, "bold"),
                 anchor="w").pack(side="left", padx=6)
        x_ = tk.Label(thanh, text="✕", bg=self.DAM, font=("Segoe UI", 9), cursor="hand2")
        x_.pack(side="right", padx=6)
        x_.bind("<Button-1>", lambda _e: self.da_xem())
        tk.Message(w, text=tb.get("noi_dung") or "", bg=self.MAU, width=r - 20, font=("Segoe UI", 10), anchor="nw").pack(
            fill="both", expand=True, padx=4, pady=4)
        hang = tk.Frame(w, bg=self.MAU)
        hang.pack(fill="x", pady=(0, 6))
        nut = (("Mở chat", self.mo), ("Đã xem", self.da_xem)) if la_tin else (("Mở", self.mo), ("Báo lại 10 phút", self.bao_lai),
                                                                         ("Đã xem", self.da_xem))
        for chu, lenh in nut:
            b = tk.Label(hang, text=chu, bg="#ffffff", relief="groove", padx=8, pady=2, cursor="hand2", font=("Segoe UI", 9))
            b.pack(side="left", padx=4)
            b.bind("<Button-1>", lambda _e, f=lenh: f())
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:  # noqa: BLE001 – không có âm thanh vẫn hiện nhắc
            pass

    def dong(self):
        self.app.nhac.pop(self.tb["id"], None)
        self.w.destroy()

    def da_xem(self):
        self.dong()
        if self.tb.get("loai") != "tin":
            self.app.nen(lambda: goi("doc_thong_bao", id=self.tb["id"]))

    def bao_lai(self):
        self.dong()
        self.app.nen(lambda: goi("nhac_man_hinh", bao_lai=self.tb["id"], phut=10))

    def mo(self):
        lk = self.tb.get("lien_ket") or ""
        self.da_xem()
        kn = api.ket_noi()
        url = (kn["may_chu"] if kn.get("may_chu") else f"http://127.0.0.1:{C.CONG}") + "/#" + lk.replace(":", "/", 1)
        try:  # mở bằng cửa sổ riêng của phần mềm nếu có Edge / Chrome
            for exe in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                        r"C:\Program Files\Google\Chrome\Application\chrome.exe"):
                if os.path.isfile(exe):
                    ho_so = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "QuanLyCongViec", "CuaSo")
                    subprocess.Popen([exe, f"--app={url}", f"--user-data-dir={ho_so}", "--window-size=1400,900"], close_fds=True)
                    return
            import webbrowser
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass


class GhiChuNoi:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.o = {}
        self.nhac = {}
        self.viec = []
        self.lam_moi()

    def nen(self, f):
        try:
            f()
        except Exception:  # noqa: BLE001 – lưu lỗi (mất kết nối máy chủ): lần làm mới sau sẽ hiện lại trạng thái thật
            pass

    def moi(self):
        try:
            g = goi("tao_ghi_chu", noi_dung="", tieu_de="", ghim=True, tren_cung=True)
        except Exception:  # noqa: BLE001
            return
        self.o[g["id"]] = O(self, g)
        self.o[g["id"]].chu.focus_set()

    def dong(self, gid):
        o = self.o.pop(gid, None)
        if o:
            o.w.destroy()

    def lam_moi(self):
        try:
            ds = {g["id"]: g for g in goi("ds_ghi_chu", ghim=True, ca_xong=False)}
        except Exception:  # noqa: BLE001
            ds = None
        if ds is not None:
            for gid in list(self.o):
                if gid not in ds:
                    self.dong(gid)
            for gid, g in ds.items():
                if gid in self.o:
                    self.o[gid].cap_nhat(g)
                else:
                    self.o[gid] = O(self, g)
        try:
            for tb in goi("nhac_man_hinh") + goi("tin_moi_man_hinh"):
                if tb["id"] not in self.nhac:
                    self.nhac[tb["id"]] = Nhac(self, tb, len(self.nhac))
        except Exception:  # noqa: BLE001 – mất kết nối máy chủ: lần sau thử lại
            pass
        self.root.after(CHU_KY, self.lam_moi)

    def chay(self):
        self.root.mainloop()


def chay():
    GhiChuNoi().chay()


if __name__ == "__main__":
    chay()
