# -*- coding: utf-8 -*-
"""Bản quyền Phần mềm 6 – Quản lý công việc – dùng thử 7 ngày, sau đó mỗi máy một seri vĩnh viễn (không giới hạn năm).

- Dùng thử: tính từ lần cài / chạy đầu tiên. Ngày bắt đầu ghi ở 4 nơi NGOÀI thư mục cài (registry HKCU, LocalAppData,
  ProgramData, Documents\\QuanLyCongViec), có chữ ký HMAC theo mã máy: gỡ cài đặt / cài lại không làm mới thời gian dùng thử;
  sửa tay một bản ghi -> coi như hết hạn; lùi đồng hồ máy -> khóa.
- Mã máy = 16 ký tự từ MachineGuid của Windows + tên máy tính (đổi máy / cài lại Windows = mã khác).
- Người dùng nhập email -> phần mềm lập MÃ YÊU CẦU (email + tên máy + mã máy) và gửi tới email chủ phần mềm (EMAIL_CHU).
- Chủ phần mềm dùng công cụ riêng (có KHÓA RIÊNG, không phát hành) ký ra SERI, gửi lại người dùng.
- Phần mềm chỉ chứa KHÓA CÔNG KHAI (Ed25519): không ai tự tạo seri được; seri chỉ chạy đúng email + máy đó (dùng 1 lần cho 1 máy).
Cùng cặp khóa với các phần mềm 3TTAX. Phần mềm này nhận seri của chính nó (QLCV1) hoặc seri Kết nối Kế toán (KNKT1) /
Bảng lương (PML1) đã cấp cho CÙNG email + CÙNG máy (bản quyền bộ 3TTAX); seri đã kích hoạt ở hai phần mềm đó trên máy này được
tự nhận. Mã yêu cầu dùng tiền tố KNKT-YC: để công cụ tạo seri hiện có của chủ phần mềm đọc được."""
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import socket
import sys
import time

EMAIL_CHU = "Hangoctuan91@gmail.com"
KHOA_CONG_KHAI = "d69c9ecd0fac95dda8875d2e9a6c9a12fd22ffe4927beb11e9ad0a27fe3efe82"
PHIEN_BAN = "QLCV1"
SAN_PHAM_NHAN = ("QLCV1", "KNKT1", "PML1")
TIEN_TO = "KNKT-YC:"
SO_NGAY_THU = 7
_HOME = os.path.join(os.path.expanduser("~"), "Documents", "QuanLyCongViec")
_RIENG = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "QuanLyCongViec")
# bản quyền lưu theo máy (LOCALAPPDATA không đồng bộ OneDrive): thư mục dữ liệu dùng chung nhiều máy không ghi đè nhau
FILE = os.path.join(_RIENG, "ban_quyen.json")
_REG = r"Software\QuanLyCongViec\Cfg"
_FILES = [os.path.join(_RIENG, ".cfg"),
          os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), "QuanLyCongViec", ".cfg"),
          None]                                  # file thứ 3 trong thư mục dữ liệu, tên theo máy – đặt ở _ds_file()
if os.environ.get("QLCV_BQ_THU"):                 # chỉ dùng khi kiểm thử: không đụng registry / thư mục thật của máy
    _REG, _FILES = None, [os.path.join(os.environ["QLCV_BQ_THU"], f"bq{k}") for k in range(3)]
    FILE = os.path.join(os.environ["QLCV_BQ_THU"], "ban_quyen.json")


# ---------------------------------------------------------------- mã máy
def _machine_guid():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                            winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)) as k:
            return str(winreg.QueryValueEx(k, "MachineGuid")[0])
    except (OSError, ImportError):        # ImportError: không phải Windows (máy kiểm thử)
        return ""


def ten_may():
    return os.environ.get("COMPUTERNAME") or socket.gethostname()


def ma_may():
    h = hashlib.sha256(f"{_machine_guid().lower()}|{ten_may().upper()}".encode()).hexdigest().upper()[:16]
    return "-".join(h[i:i + 4] for i in range(0, 16, 4))


def chuan_email(e):
    e = (e or "").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e):
        raise ValueError("Email không hợp lệ")
    return e


# ---------------------------------------------------------------- seri
def noi_dung_ky(email, ma, sp=None):
    return f"{sp or PHIEN_BAN}|{chuan_email(email)}|{ma}".encode()


def yeu_cau(email):
    """Mã yêu cầu gửi chủ phần mềm (một dòng, dán vào công cụ tạo seri)."""
    d = {"email": chuan_email(email), "ten_may": ten_may(), "ma_may": ma_may(), "sp": PHIEN_BAN}
    return TIEN_TO + base64.b32encode(json.dumps(d, ensure_ascii=False).encode()).decode().rstrip("=")


def doc_yeu_cau(s):
    s = (s or "").strip()
    s = s.split(TIEN_TO, 1)[1] if TIEN_TO in s else s
    s = re.sub(r"\s", "", s)
    return json.loads(base64.b32decode(s + "=" * (-len(s) % 8)).decode())


def _seri_bytes(seri):
    s = re.sub(r"[^A-Z2-7]", "", (seri or "").upper())
    return base64.b32decode(s + "=" * (-len(s) % 8))


def dinh_dang_seri(sig):
    s = base64.b32encode(sig).decode().rstrip("=")
    return "-".join(s[i:i + 8] for i in range(0, len(s), 8))


def kiem_seri(email, seri, ma=None):
    # thiếu thư viện cryptography thì báo lỗi rõ (không âm thầm coi mọi seri là sai)
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    k = Ed25519PublicKey.from_public_bytes(bytes.fromhex(KHOA_CONG_KHAI))
    for sp in SAN_PHAM_NHAN:
        try:
            k.verify(_seri_bytes(seri), noi_dung_ky(email, ma or ma_may(), sp))
            return sp
        except Exception:  # noqa – chữ ký sai, seri hỏng, email sai đều là không hợp lệ
            continue
    return False


def _seri_phan_mem_khac():
    """Seri đã kích hoạt ở Kết nối Kế toán / Bảng lương trên máy này (chỉ đọc email + seri)."""
    cho = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "PhanMemLuongData", "ban_quyen.json")]
    for g in (r"C:\KetNoiKeToan", os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "KetNoiKeToan")):
        cho += [os.path.join(g, "du_lieu", "ban_quyen.json"), os.path.join(g, "KetNoiKeToan", "du_lieu", "ban_quyen.json")]
    for p in cho:
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            if d.get("email") and d.get("seri") and kiem_seri(d["email"], d["seri"]):
                return d
        except (OSError, ValueError):
            continue
    return None


def kich_hoat(email, seri):
    email = chuan_email(email)
    if not kiem_seri(email, seri):
        raise ValueError("Seri không đúng với email và máy này (mã máy " + ma_may() + ")")
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump({"email": email, "ten_may": ten_may(), "ma_may": ma_may(), "seri": seri.strip(),
                   "kich_hoat_luc": dt.datetime.now().strftime("%d/%m/%Y %H:%M")}, f, ensure_ascii=False, indent=1)
    _DEM[1] = None
    return trang_thai()


# ---------------------------------------------------------------- dùng thử
def _khoa_hmac():
    # chỉ theo MachineGuid: đổi tên máy không làm hỏng dữ liệu dùng thử
    return hashlib.sha256(f"QLCV-thu|{_machine_guid().lower()}".encode()).digest()


def _ds_file():
    """3 nơi ghi dùng thử. File trong thư mục dữ liệu mang mã riêng của máy: Documents đồng bộ OneDrive giữa
    nhiều máy thì file của máy khác bị bỏ qua (không bị hiểu là dữ liệu bị sửa)."""
    rieng = hashlib.sha256(_khoa_hmac()).hexdigest()[:12]
    return [p if p else os.path.join(_HOME, f".bq_{rieng}") for p in _FILES]


def _dong_goi(t0, t1):
    body = f"{int(t0)}|{int(t1)}"
    sig = hmac.new(_khoa_hmac(), body.encode(), hashlib.sha256).hexdigest()[:24]
    return base64.b64encode(f"{body}|{sig}".encode()).decode()


def _mo_goi(s):
    """-> (bắt đầu, lần cuối) hoặc 'sua' nếu bị sửa tay, None nếu không có."""
    if not s:
        return None
    try:
        t0, t1, sig = base64.b64decode(s).decode().split("|")
        ok = hmac.compare_digest(sig, hmac.new(_khoa_hmac(), f"{t0}|{t1}".encode(), hashlib.sha256).hexdigest()[:24])
        return (int(t0), int(t1)) if ok else "sua"
    except Exception:  # noqa
        return "sua"


def _doc_tat_ca():
    ds = []
    try:
        import winreg
        if not _REG:
            raise OSError
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REG) as k:
            ds.append(_mo_goi(winreg.QueryValueEx(k, "id")[0]))
    except (OSError, ImportError):
        pass
    for p in _ds_file():
        try:
            ds.append(_mo_goi(open(p, encoding="utf-8").read().strip()))
        except OSError:
            pass
    return [x for x in ds if x]


def _ghi_tat_ca(t0, t1):
    s = _dong_goi(t0, t1)
    try:
        import winreg
        if not _REG:
            raise OSError
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _REG) as k:
            winreg.SetValueEx(k, "id", 0, winreg.REG_SZ, s)
    except (OSError, ImportError):
        pass
    for p in _ds_file():
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(s)
        except OSError:
            pass


def dung_thu(bay_gio=None):
    """Ghi nhận / đọc thời gian dùng thử. -> {"bat_dau", "con_ngay", "het_han", "ly_do"}."""
    now = int(bay_gio if bay_gio is not None else time.time())
    ds = _doc_tat_ca()
    if "sua" in ds:
        return {"bat_dau": "", "con_ngay": 0, "het_han": True, "ly_do": "Dữ liệu dùng thử bị sửa"}
    t0 = min([x[0] for x in ds], default=now)
    t1 = max([x[1] for x in ds], default=now)
    if now < t1 - 2 * 3600:                    # đồng hồ máy bị lùi quá 2 giờ so với lần chạy gần nhất
        return {"bat_dau": dt.datetime.fromtimestamp(t0).strftime("%d/%m/%Y"), "con_ngay": 0, "het_han": True,
                "ly_do": "Đồng hồ máy tính bị lùi"}
    _ghi_tat_ca(t0, max(t1, now))             # ghi lại cả những nơi bị xóa
    con = SO_NGAY_THU - (now - t0) / 86400
    return {"bat_dau": dt.datetime.fromtimestamp(t0).strftime("%d/%m/%Y %H:%M"), "con_ngay": max(0, int(con + 0.999)),
            "het_han": con <= 0, "ly_do": "Hết thời gian dùng thử" if con <= 0 else f"Dùng thử còn {int(con + 0.999)} ngày"}


# ---------------------------------------------------------------- trạng thái
def trang_thai():
    """-> {"hop_le": bool (được dùng phần mềm), "ban_quyen": bool, "dung_thu": {...}, "email", "ma_may", "ten_may", "ly_do"}."""
    out = {"hop_le": False, "ban_quyen": False, "ma_may": ma_may(), "ten_may": ten_may(), "email": "", "email_chu": EMAIL_CHU}
    try:
        d = json.load(open(FILE, encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    if not (d.get("seri") and kiem_seri(d.get("email"), d.get("seri"))):
        d = _seri_phan_mem_khac() or d
    if d.get("seri") and kiem_seri(d.get("email"), d.get("seri")):
        return {**out, "hop_le": True, "ban_quyen": True, "email": d["email"], "ly_do": "Bản quyền vĩnh viễn",
                "kich_hoat_luc": d.get("kich_hoat_luc")}
    t = dung_thu()
    ly_do = t["ly_do"] if not d.get("seri") else "Bản quyền không khớp máy này (đổi máy / cài lại Windows?) – cần seri mới"
    return {**out, "hop_le": not t["het_han"], "dung_thu": t, "email": d.get("email", ""), "ly_do": ly_do}


_DEM = [0.0, None]


def hop_le():
    """Kiểm tra trước mỗi chức năng – nhớ kết quả 60 giây (không ghi file dùng thử mỗi lần bấm)."""
    if _DEM[1] is None or time.time() - _DEM[0] > 60:
        _DEM[:] = [time.time(), trang_thai()["hop_le"]]
    return _DEM[1]


def loi_khoa():
    t = trang_thai()
    return ("Phần mềm đã bị khóa: " + t["ly_do"] + ". Vào mục Bản quyền, nhập email để gửi mã yêu cầu tới " + EMAIL_CHU +
            ", nhận seri rồi kích hoạt. Mã máy: " + t["ma_may"])


# ---------------------------------------------------------------- gửi mã yêu cầu
def thu_yeu_cau(email):
    yc = yeu_cau(email)
    chu = f"Yêu cầu bản quyền Phần mềm Quản lý công việc – {chuan_email(email)} – {ten_may()}"
    than = (f"Email đăng nhập: {chuan_email(email)}\nTên máy: {ten_may()}\nMã máy: {ma_may()}\n\n"
            f"Mã yêu cầu (dán vào công cụ tạo seri):\n{yc}\n")
    return chu, than


def gui_yeu_cau(email):
    """Gửi mã yêu cầu tới EMAIL_CHU: đã cấu hình email nhắc việc -> gửi thẳng; chưa -> mở thư soạn sẵn trên Gmail."""
    chu, than = thu_yeu_cau(email)
    try:
        import cong_viec as C
        C.gui_email([EMAIL_CHU], chu, than)
        return {"cach": "smtp", "den": EMAIL_CHU}
    except Exception:  # noqa: BLE001 – chưa cấu hình email: mở trình duyệt
        pass
    import urllib.parse
    import webbrowser
    url = ("https://mail.google.com/mail/?view=cm&fs=1&to=" + urllib.parse.quote(EMAIL_CHU) + "&su=" + urllib.parse.quote(chu)
           + "&body=" + urllib.parse.quote(than))
    webbrowser.open(url)
    return {"cach": "trinh_duyet", "den": EMAIL_CHU, "ma_yeu_cau": yeu_cau(email)}


if __name__ == "__main__":
    if sys.argv[1:2] == ["dung-thu"]:          # bộ cài gọi khi cài: ghi nhận ngày bắt đầu dùng thử
        print(dung_thu())
        sys.exit(0)
    yc = yeu_cau("thu@vi.du")
    assert doc_yeu_cau(yc)["ma_may"] == ma_may() and len(ma_may()) == 19
    assert not kiem_seri("thu@vi.du", "AAAA-BBBB")
    assert _mo_goi(_dong_goi(1, 2)) == (1, 2) and _mo_goi(_dong_goi(1, 2)[:-4] + "AAAA") == "sua"
    print("OK ban_quyen", ma_may(), ten_may())
