# -*- coding: utf-8 -*-
"""Máy chủ web Quản lý công việc: giao diện (ui/), API JSON, tải lên / tải về file, nhắc việc chạy nền.

- Cổng 8770. Mặc định chỉ máy này (127.0.0.1); Cấu hình → 'Cho máy khác trong mạng LAN / điện thoại dùng' -> 0.0.0.0.
- Người ngồi trước máy chủ = người dùng 'máy này' (mặc định quản trị 'chu'). Máy khác / điện thoại: đăng nhập tên + mã PIN.
- Nền: mỗi phút nhắc lịch hẹn / hạn việc / ghi chú theo ngày (thông báo trong phần mềm, khay đồng hồ, email);
  mỗi 5 phút đọc bộ não chung -> ghi chú AI hạch toán, bài học theo từng công ty."""
import json
import mimetypes
import os
import socket
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import api
import cong_viec as C

GOC = os.path.dirname(os.path.abspath(__file__))
UI = os.path.join(getattr(sys, "_MEIPASS", GOC), "ui")
TOI_DA_TEP = 200 * 1024 * 1024
KHONG_CAN_DANG_NHAP = {"dang_nhap", "ds_ten", "thong_tin"}
_DIA_PHUONG = {"127.0.0.1", "::1", "::ffff:127.0.0.1"}


def ip_lan():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


class XuLy(BaseHTTPRequestHandler):
    server_version = "QuanLyCongViec/" + C.PHIEN_BAN

    def log_message(self, *a):  # không in log ra màn hình
        pass

    # ---------- tiện ích ----------
    def _gui(self, ma, du_lieu, loai="application/json; charset=utf-8", them=None):
        b = du_lieu if isinstance(du_lieu, bytes) else json.dumps(du_lieu, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(ma)
        self.send_header("Content-Type", loai)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (them or {}).items():
            self.send_header(k, v)
        if self._tien_ich():
            self.send_header("Access-Control-Allow-Origin", self.headers.get("Origin"))
            self.send_header("Vary", "Origin")
        self.end_headers()
        self.wfile.write(b)

    def _dia_phuong(self):
        return self.client_address[0] in _DIA_PHUONG

    def _tien_ich(self):
        return (self.headers.get("Origin") or "").startswith("chrome-extension://")

    def _ngoai_bi_chan(self):
        """Máy khác trong mạng chỉ dùng được giao diện khi bật 'Cho máy khác trong mạng LAN'; còn lại chỉ /lan/* (có khóa)."""
        return not self._dia_phuong() and not C.cau_hinh("cho_lan", False)

    def _hop_le(self):
        """Chặn trang web lạ: Host phải là máy này / IP LAN; có Origin thì phải cùng nguồn hoặc là tiện ích Chrome."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        if host not in ("127.0.0.1", "localhost", "::1", "") and host != ip_lan():
            return False
        o = self.headers.get("Origin")
        if not o:
            return True
        return self._tien_ich() or o == "http://" + (self.headers.get("Host") or "")

    def do_OPTIONS(self):
        if not self._tien_ich() or not self._hop_le():
            return self._gui(403, {"ok": False, "loi": "không cho phép"})
        self._gui(204, b"", them={"Access-Control-Allow-Methods": "GET, POST", "Access-Control-Allow-Headers": "Content-Type, X-Token",
                                  "Access-Control-Max-Age": "600"})

    def _token(self):
        tk = self.headers.get("X-Token") or ""
        if not tk:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            tk = (q.get("tk") or [""])[0]
        return tk

    def _nguoi(self):
        n = C.tu_phien(self._token())
        if n:
            return n
        if self._dia_phuong() and not self._tien_ich():   # tiện ích Chrome luôn phải đăng nhập
            return C.nguoi(C.cau_hinh("nguoi_may_nay", "chu")) or C.nguoi("chu")
        return None

    # ---------- GET ----------
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        p = u.path
        if not self._hop_le() or self._ngoai_bi_chan():
            return self._gui(403, {"ok": False, "loi": "không cho phép"})
        try:
            if p in ("/", "/index.html"):
                return self._tinh("index.html")
            if p.startswith("/ui/"):
                return self._tinh(p[4:])
            if p.startswith("/tep/"):
                n = self._nguoi()
                if not n:
                    return self._gui(401, {"ok": False, "loi": "cần đăng nhập"})
                t = C.tep(p[5:].split("/")[0])
                if not t or not os.path.isfile(t["duong_day_du"]):
                    return self._gui(404, {"ok": False, "loi": "không có file"})
                with open(t["duong_day_du"], "rb") as f:
                    b = f.read()
                loai = mimetypes.guess_type(t["ten"])[0] or "application/octet-stream"
                xem = urllib.parse.parse_qs(u.query).get("xem") == ["1"] and loai.startswith(("image/", "application/pdf", "text/"))
                return self._gui(200, b, loai, {"Content-Disposition": ("inline" if xem else "attachment") +
                                                "; filename*=UTF-8''" + urllib.parse.quote(t["ten"])})
            if p == "/suc_khoe":
                return self._gui(200, {"ok": True, "phan_mem": C.TOI, "phien_ban": C.PHIEN_BAN})
            self._gui(404, {"ok": False, "loi": "không có"})
        except Exception as e:  # noqa: BLE001
            self._gui(500, {"ok": False, "loi": str(e)})

    def _tinh(self, ten):
        p = os.path.normpath(os.path.join(UI, ten))
        if not p.startswith(os.path.normpath(UI)) or not os.path.isfile(p):
            return self._gui(404, {"ok": False, "loi": "không có"})
        with open(p, "rb") as f:
            b = f.read()
        self._gui(200, b, (mimetypes.guess_type(p)[0] or "application/octet-stream") +
                  ("; charset=utf-8" if p.endswith((".html", ".js", ".css")) else ""))

    # ---------- POST ----------
    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        p = u.path
        if p.startswith("/lan/"):   # máy cùng mạng gọi nhau (không qua trình duyệt -> không có Origin)
            return self._lan(p[5:])
        if not self._hop_le() or self._ngoai_bi_chan():
            return self._gui(403, {"ok": False, "loi": "không cho phép (trang web khác không được gọi phần mềm)"})
        try:
            dai = int(self.headers.get("Content-Length") or 0)
            if p == "/api/tai_len":
                n = self._nguoi()
                if not n:
                    return self._gui(401, {"ok": False, "loi": "cần đăng nhập"})
                if dai > TOI_DA_TEP:
                    return self._gui(413, {"ok": False, "loi": "file quá 200 MB"})
                ten = urllib.parse.parse_qs(u.query).get("ten", ["tep"])[0]
                return self._gui(200, {"ok": True, "ket_qua": C.luu_tep(ten, self.rfile.read(dai), n["id"])})
            if dai > 20 * 1024 * 1024:
                return self._gui(413, {"ok": False, "loi": "yêu cầu quá lớn"})
            body = json.loads(self.rfile.read(dai).decode("utf-8") or "{}") if dai else {}
            if not p.startswith("/api/"):
                return self._gui(404, {"ok": False, "loi": "không có"})
            ten = p[5:]
            self._gui(200, {"ok": True, "ket_qua": self._lenh(ten, body)})
        except PermissionError as e:
            self._gui(403, {"ok": False, "loi": str(e)})
        except Exception as e:  # noqa: BLE001
            C.ghi_nhat_ky("may_chu", "lỗi API", {"lenh": p, "loi": str(e), "vet": traceback.format_exc()[-800:]})
            self._gui(200, {"ok": False, "loi": str(e)})

    def _lan(self, lenh):
        import lan
        dai = int(self.headers.get("Content-Length") or 0)
        if self.headers.get("Origin") or dai > 1024 * 1024:
            return self._gui(403, {"ok": False, "loi": "không cho phép"})
        try:
            body = json.loads(self.rfile.read(dai).decode("utf-8") or "{}") if dai else {}
            self._gui(200, {"ok": True, "ket_qua": lan.xu_ly(lenh, body, self.client_address[0])})
        except Exception as e:  # noqa: BLE001
            self._gui(200, {"ok": False, "loi": str(e)})

    def _lenh(self, ten, body):
        if ten == "thong_tin":
            return {"phan_mem": C.TEN, "phien_ban": C.PHIEN_BAN, "dia_phuong": self._dia_phuong(),
                    "lan": f"http://{ip_lan()}:{C.CONG}" if C.cau_hinh("cho_lan", False) else ""}
        if ten == "ds_ten":
            return [{"id": n["id"], "ten": n["ten"]} for n in C.ds_nguoi() if n["loai"] == "nguoi"]
        if ten == "dang_nhap":
            return C.dang_nhap(body.get("ten"), body.get("pin", ""))
        n = self._nguoi()
        if not n:
            raise PermissionError("cần đăng nhập (tên + mã PIN)")
        if ten == "toi":
            return dict(n, dia_phuong=self._dia_phuong())
        if ten == "dang_xuat":
            return C.dang_xuat(self._token())
        if ten.startswith("he_thong/"):
            import he_thong as H
            lenh = ten.split("/", 1)[1]
            if lenh not in H.LENH:
                raise ValueError(f"không có lệnh {lenh}")
            if lenh in H.CHI_MAY_NAY and not self._dia_phuong():
                raise PermissionError("chỉ làm được trên chính máy chủ (máy cài phần mềm)")
            if lenh in H.CHI_MAY_NAY and n.get("vai_tro") != "quan_tri":
                raise PermissionError("chỉ người quản trị làm được việc này")
            return H.LENH[lenh](**body)
        if ten in ("tai_ve_may", "mo_tep_may", "chup_man_hinh") and not self._dia_phuong():
            raise PermissionError("tải / mở tệp trên máy chỉ làm ở chính máy cài phần mềm; máy khác tải qua trình duyệt")
        if ten == "dong_bo_nao":
            return C.dong_bo_nao_chung()
        if ten == "gui_email_thu":
            if n.get("vai_tro") != "quan_tri":
                raise PermissionError("chỉ người quản trị")
            return C.gui_email([body.get("den") or n.get("email")], "Thử email nhắc việc – " + C.TEN,
                               "Email nhắc việc của Phần mềm Quản lý công việc đã hoạt động.")
        if ten in ("lan_ds", "lan_moi", "lan_dong_y", "lan_ngat"):
            if not self._dia_phuong():
                raise PermissionError("chỉ làm trên chính máy này")
            import lan
            return lan.ds() if ten == "lan_ds" else getattr(lan, ten[4:])(str(body.get("ma") or ""))
        if ten == "cho_lan":
            if not self._dia_phuong() or n.get("vai_tro") != "quan_tri":
                raise PermissionError("chỉ người quản trị trên máy chủ")
            C.dat_cau_hinh("cho_lan", bool(body.get("bat")))
            return {"cho_lan": bool(body.get("bat")), "can_khoi_dong_lai": True, "dia_chi": f"http://{ip_lan()}:{C.CONG}"}
        return api.goi(ten, body, n)


# ---------------- chạy nền ----------------
class Nen:
    """Nhắc việc + đồng bộ não chung. bao(tieu_de, noi_dung) – hiện ở khay đồng hồ (máy chủ)."""

    def __init__(self, bao=None):
        self.bao = bao
        self.dung = threading.Event()

    def chay(self):
        lan = 0
        while not self.dung.is_set():
            try:
                self.mot_luot(lan % 5 == 0)
            except Exception as e:  # noqa: BLE001
                try:
                    C.ghi_nhat_ky("nen", "lỗi chạy nền", {"loi": str(e)})
                except Exception:  # noqa: BLE001
                    pass
            lan += 1
            self.dung.wait(60)

    def cau_noi(self):
        """Mỗi 10 giây: trao gói với bản online (nếu bản online cài thành ứng dụng đang chạy trên máy này). Mất mạng thì gói
        cứ nằm chờ, có mạng bản online tự lấy – như Zalo."""
        while not self.dung.is_set():
            try:
                if C.cau_hinh("tu_dong_bo_online", True):
                    C.cau_noi_mot_luot()
            except Exception as e:  # noqa: BLE001
                try:
                    C.ghi_nhat_ky("nen", "cầu nối online lỗi", {"loi": str(e)})
                except Exception:  # noqa: BLE001
                    pass
            self.dung.wait(10)

    def mot_luot(self, nao=True):
        if nao:
            try:
                C.don_tep_chat_het_han()
            except Exception as e:  # noqa: BLE001
                C.ghi_nhat_ky("nen", "dọn tệp chat hết hạn lỗi", {"loi": str(e)})
        nhac = C.can_nhac()
        try:
            C.nhac_cai_online()
        except Exception as e:  # noqa: BLE001
            C.ghi_nhat_ky("nen", "nhắc đặt bản online lỗi", {"loi": str(e)})
        for x in nhac:
            if x.get("email"):
                den = [n["email"] for n in (C.nguoi(i) for i in x["nguoi"]) if n and n.get("email")]
                if den and (C.cau_hinh("email") or {}).get("bat"):
                    try:
                        C.gui_email(den, x["tieu_de"], f"{x['noi_dung']}\n\n— {C.TEN}")
                    except Exception as e:  # noqa: BLE001
                        C.ghi_nhat_ky("nen", "gửi email nhắc lỗi", {"loi": str(e), "khoa": x["khoa"]})
        if nao:
            try:
                C.dong_bo_nao_chung()
            except Exception as e:  # noqa: BLE001
                C.ghi_nhat_ky("nen", "đọc não chung lỗi", {"loi": str(e)})
        for ten, ham in (("email chủ máy theo Claude Code", C.dat_email_chu_may), ("nhắc bản online ngừng", C.nhac_cau_noi_ngung)):
            try:
                ham()
            except Exception as e:  # noqa: BLE001
                C.ghi_nhat_ky("nen", f"{ten} lỗi", {"loi": str(e)})
        try:   # việc tự động đến hẹn -> ra lệnh cho phần mềm khác (công cụ ghi / gửi thì chỉ báo chờ người duyệt)
            import tu_dong
            if nao:
                tu_dong.chup_cong_cu_may()   # bản online đặt được lệnh tự động với đúng phần mềm / AI của máy này
            tu_dong.den_hen()
        except Exception as e:  # noqa: BLE001
            C.ghi_nhat_ky("nen", "việc tự động lỗi", {"loi": str(e)})
        if self.bao:
            for tb in C.thong_bao_cho_khay(C.cau_hinh("nguoi_may_nay", "chu")):
                self.bao(C.TEN, tb["noi_dung"])
        return nhac


def tao(cong=None, bao=None, nen=True):
    """-> (server, nen). Gọi server.serve_forever() trong luồng riêng."""
    lan_bat = C.cau_hinh("lan_tu_tim", True)   # máy cùng mạng tự tìm thấy nhau (lan.py)
    host = "0.0.0.0" if C.cau_hinh("cho_lan", False) or lan_bat else "127.0.0.1"
    sv = ThreadingHTTPServer((host, int(cong or C.CONG)), XuLy)
    sv.daemon_threads = True
    n = Nen(bao)
    if nen:
        threading.Thread(target=n.chay, daemon=True).start()
        threading.Thread(target=n.cau_noi, daemon=True).start()
        if lan_bat:
            import lan
            threading.Thread(target=lan.chay, args=(n.dung,), daemon=True).start()
    return sv, n


def dang_chay(cong=None, cho=1.5):
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{cong or C.CONG}/suc_khoe", timeout=cho) as r:
            return json.loads(r.read().decode("utf-8")).get("phan_mem") == C.TOI
    except Exception:  # noqa: BLE001
        return False


if __name__ == "__main__":
    s, _ = tao()
    print(f"Quản lý công việc: http://127.0.0.1:{C.CONG}")
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        time.sleep(0)
