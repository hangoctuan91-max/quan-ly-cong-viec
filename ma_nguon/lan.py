# -*- coding: utf-8 -*-
"""Các máy cùng mạng Wi-Fi / LAN tự tìm thấy nhau và làm việc cùng – không cần gõ địa chỉ, PIN.

- Mỗi máy phát tín hiệu UDP (cổng 8771) mỗi 5 giây: mã máy, tên + email chủ máy. Máy khác nghe được -> hiện trong Bạn bè.
- Một bên bấm 'Làm việc cùng' -> bên kia hiện lời mời, bấm 'Đồng ý' -> hai máy trao một khóa chung.
- Từ đó mỗi 10 giây máy này lấy gói thay đổi của máy kia (xuat_dong_bo) qua HTTP /lan/lay (có khóa) và nạp vào
  (nhap_dong_bo – cùng cơ chế với bản online): chat, việc, người dùng, bạn bè, lịch, ghi chú… dùng chung.
- Chủ máy mặc định có mã 'chu' ở mọi máy -> trước khi nối, đổi sang mã riêng u_<mã máy> (gộp người, không mất gì)."""
import json
import secrets
import socket
import threading
import time
import urllib.request

import cong_viec as C

CONG_UDP = 8771
_THAY = {}            # mã máy -> {ip, cong, ten, email, luc}  (nghe được qua UDP)
_TU = {}              # mã máy -> mốc đã lấy (giờ của máy kia); mỗi lần chạy lấy đủ một lần đầu
_LOI = {}             # mã máy -> lỗi lần nối gần nhất
_KHOA = threading.Lock()
CHONG_LECH = 15 * 60  # lấy chồng 15 phút: bản ghi máy kia nhận từ máy thứ ba muộn vẫn tới


def _ds():
    return C.cau_hinh("_lan", {}) or {}


def _luu(ma, gia_tri):
    with _KHOA:
        d = _ds()
        if gia_tri is None:
            d.pop(ma, None)
        else:
            d[ma] = gia_tri
        C.dat_cau_hinh("_lan", d)


def ip_lan():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


def _toi():
    n = C.nguoi(C.cau_hinh("nguoi_may_nay", "chu")) or {}
    return {"ma": C._ma_may(), "ten": n.get("ten") or "", "email": n.get("email") or "", "cong": C.CONG}


# ---------------- tìm nhau (UDP) ----------------
def phat():
    tin = json.dumps(dict(_toi(), qlcv="lan1"), ensure_ascii=False).encode("utf-8")
    ip = ip_lan()
    dich = {"255.255.255.255"}
    if ip.count(".") == 3 and not ip.startswith("127."):
        dich.add(ip.rsplit(".", 1)[0] + ".255")   # shortcut: coi mạng là /24 (Wi-Fi văn phòng); mạng lớn hơn vẫn nhận qua 255.255.255.255
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            s.bind((ip, 0))   # máy nhiều card mạng (WSL, VPN): phát đúng card ra Wi-Fi / LAN
        except OSError:
            pass
        for d in dich:
            try:
                s.sendto(tin, (d, CONG_UDP))
            except OSError:
                pass
    finally:
        s.close()


def nhan_tin(du_lieu, ip):
    """Một gói UDP -> nhớ máy đó (bỏ qua chính mình / gói lạ)."""
    try:
        t = json.loads(du_lieu.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(t, dict) or t.get("qlcv") != "lan1" or not t.get("ma") or t["ma"] == C._ma_may():
        return None
    ma = str(t["ma"])[:20]
    _THAY[ma] = {"ip": ip, "cong": int(t.get("cong") or C.CONG), "ten": str(t.get("ten") or "")[:60],
                 "email": str(t.get("email") or "")[:120], "luc": time.time()}
    b = _ds().get(ma)
    if b and b.get("ip") != ip:   # máy kia đổi IP (router cấp lại) -> nhớ IP mới
        _luu(ma, dict(b, ip=ip))
    return ma


def nghe(dung):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("", CONG_UDP))
    s.settimeout(1)
    while not dung.is_set():
        try:
            b, (ip, _) = s.recvfrom(4096)
        except OSError:
            continue
        nhan_tin(b, ip)


# ---------------- gọi máy kia ----------------
def _goi(ip, cong, lenh, body, cho=8):
    rq = urllib.request.Request(f"http://{ip}:{cong}/lan/{lenh}", data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                                headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(rq, timeout=cho) as r:  # noqa: S310 – chỉ http tới máy trong LAN
        d = json.loads(r.read().decode("utf-8"))
    if not d.get("ok"):
        raise ValueError(d.get("loi") or "máy kia từ chối")
    return d.get("ket_qua")


def doi_ma_chu():
    """Chủ máy còn mã 'chu' (giống mọi máy) -> chuyển sang u_<mã máy>, gộp hết việc / tin nhắn sang mã mới."""
    n = C._q("SELECT * FROM nguoi WHERE id='chu' AND an=0", (), True)
    if not n:
        return None
    moi = "u_" + C._ma_may()
    if not C._q("SELECT 1 FROM nguoi WHERE id=?", (moi,), True):
        r = dict(n, id=moi, sua_luc=C.bay_gio())
        C._x(f"INSERT INTO nguoi ({', '.join(r)}) VALUES ({', '.join('?' * len(r))})", tuple(r.values()))
    C.gop_nguoi(moi, "chu")
    return moi


def xuat_cho_may_khac(tu_luc=None):
    """Gói đồng bộ cho máy khác: không gửi người 'chu' (mã đó ở máy kia là chủ máy kia)."""
    g = C.xuat_dong_bo(tu_luc or None)
    g["nguoi"] = [r for r in g.get("nguoi") or [] if r.get("id") != "chu"]
    g["ket_ban"] = [r for r in g.get("ket_ban") or [] if "chu" not in (r.get("a"), r.get("b"))]
    return g


# ---------------- máy kia gọi tới (/lan/<lenh>) ----------------
def xu_ly(lenh, body, ip):
    ma = str(body.get("ma") or "")[:20]
    if not ma or ma == C._ma_may():
        raise ValueError("thiếu mã máy")
    b = _ds().get(ma)
    if lenh == "moi":
        khoa = str(body.get("khoa") or "")
        if len(khoa) < 32:
            raise ValueError("khóa không hợp lệ")
        if b and b.get("trang_thai") == "ok":
            if b.get("khoa") == khoa:
                return {"da_noi": True}
            raise ValueError("máy này đã nối với bạn – ngắt rồi mời lại")
        ten, email = str(body.get("ten") or "")[:60], str(body.get("email") or "")[:120]
        _luu(ma, {"ip": ip, "cong": int(body.get("cong") or C.CONG), "ten": ten, "email": email, "khoa": khoa,
                  "trang_thai": "moi_den", "luc": C.bay_gio()})
        C.bao(C.cau_hinh("nguoi_may_nay", "chu"), f"📡 {ten or 'Một máy'} ({email or ip}) cùng mạng muốn làm việc cùng bạn – "
                                                    "bấm vào đây rồi bấm Đồng ý.", "nhac", "ban_be")
        return {"cho_dong_y": True}
    if not b or not secrets.compare_digest(str(b.get("khoa") or ""), str(body.get("khoa") or "")):
        raise PermissionError("máy chưa được đồng ý làm việc cùng")
    if lenh == "dong_y":
        if b.get("trang_thai") != "cho":
            raise ValueError("không có lời mời đang chờ")
        doi_ma_chu()
        _luu(ma, dict(b, trang_thai="ok", ip=ip))
        C.bao(C.cau_hinh("nguoi_may_nay", "chu"), f"📡 {b.get('ten') or ip} đã đồng ý – hai máy bắt đầu làm việc cùng.", "nhac", "ban_be")
        return {"ok": True}
    if lenh == "ngat":
        _luu(ma, None)
        return {"ok": True}
    if lenh == "lay":
        if b.get("trang_thai") != "ok":
            raise PermissionError("chưa đồng ý")
        return xuat_cho_may_khac(body.get("tu_luc"))
    raise ValueError(f"không có lệnh {lenh}")


# ---------------- chủ máy bấm (giao diện) ----------------
def ds():
    bay = time.time()
    luu = _ds()
    out = []
    for ma in set(_THAY) | set(luu):
        t, b = _THAY.get(ma) or {}, luu.get(ma) or {}
        song = bay - t.get("luc", 0) < 30
        if not song and not b:
            continue
        out.append({"ma": ma, "ten": b.get("ten") or t.get("ten") or "", "email": t.get("email") or b.get("email") or "",
                    "ip": t.get("ip") or b.get("ip") or "", "trang_thai": b.get("trang_thai") or "chua",
                    "truc_tuyen": song, "loi": _LOI.get(ma, "")})
    return sorted(out, key=lambda x: ({"moi_den": 0, "ok": 1, "cho": 2}.get(x["trang_thai"], 3), x["ten"]))


def moi(ma):
    t = _THAY.get(ma)
    if not t:
        raise ValueError("không thấy máy này trong mạng – bật phần mềm ở máy đó rồi thử lại")
    doi_ma_chu()
    khoa = secrets.token_hex(24)
    kq = _goi(t["ip"], t["cong"], "moi", dict(_toi(), khoa=khoa))
    _luu(ma, {"ip": t["ip"], "cong": t["cong"], "ten": t["ten"], "email": t["email"], "khoa": khoa,
              "trang_thai": "ok" if (kq or {}).get("da_noi") else "cho", "luc": C.bay_gio()})
    return {"ok": True, "cho_dong_y": not (kq or {}).get("da_noi")}


def dong_y(ma):
    b = _ds().get(ma)
    if not b or b.get("trang_thai") != "moi_den":
        raise ValueError("không có lời mời của máy này")
    doi_ma_chu()
    _goi(b["ip"], b.get("cong") or C.CONG, "dong_y", {"ma": C._ma_may(), "khoa": b["khoa"]})
    _luu(ma, dict(b, trang_thai="ok"))
    return {"ok": True}


def ngat(ma):
    b = _ds().get(ma)
    if b:
        try:
            _goi(b["ip"], b.get("cong") or C.CONG, "ngat", {"ma": C._ma_may(), "khoa": b.get("khoa")}, cho=3)
        except Exception:  # noqa: BLE001 – máy kia tắt: vẫn ngắt phía này
            pass
    _luu(ma, None)
    _TU.pop(ma, None)
    return {"ok": True}


def _thanh_ban(ma):
    """Hai máy đã đồng ý làm việc cùng -> hai chủ máy là bạn bè luôn (không phải kết bạn lại bằng email)."""
    toi, kia = C.cau_hinh("nguoi_may_nay", "chu"), "u_" + ma
    if toi == "chu" or not C._q("SELECT 1 FROM nguoi WHERE id=? AND an=0", (kia,), True):
        return
    a, b = C._cap(toi, kia)
    k = C._q("SELECT trang_thai FROM ket_ban WHERE a=? AND b=?", (a, b), True)
    if k and k["trang_thai"] == "ban":
        return
    n = C.bay_gio()
    if k:
        C._x("UPDATE ket_ban SET trang_thai='ban', luc=?, sua_luc=? WHERE a=? AND b=?", (n, n, a, b))
    else:
        C._x("INSERT INTO ket_ban (a, b, trang_thai, moi_boi, loi_nhan, luc, id, sua_luc) VALUES (?,?,?,?,?,?,?,?)",
             (a, b, "ban", toi, "Cùng mạng Wi-Fi / LAN", n, f"{a}|{b}", n))


def dong_bo_mot_luot():
    """Lấy thay đổi từ mọi máy đã đồng ý -> {mã máy: số bản ghi nhận}."""
    kq = {}
    for ma, b in _ds().items():
        if b.get("trang_thai") != "ok":
            continue
        t = _THAY.get(ma) or {}
        ip, cong = t.get("ip") or b.get("ip"), t.get("cong") or b.get("cong") or C.CONG
        try:
            g = _goi(ip, cong, "lay", {"ma": C._ma_may(), "khoa": b["khoa"], "tu_luc": _TU.get(ma, "")}, cho=20)
            n = C.nhap_dong_bo(g, "lan")["da_nhap"]
            _thanh_ban(ma)
            luc = time.strptime(g["luc"][:19], "%Y-%m-%d %H:%M:%S")
            _TU[ma] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.mktime(luc) - CHONG_LECH))
            _LOI.pop(ma, None)
            kq[ma] = sum(n.values())
        except Exception as e:  # noqa: BLE001 – máy kia tắt / mất mạng: lần sau lấy tiếp
            _LOI[ma] = str(e)[:200]
    return kq


def chay(dung):
    """Luồng nền: nghe + phát mỗi 5 giây + lấy gói mỗi 10 giây."""
    threading.Thread(target=nghe, args=(dung,), daemon=True).start()
    lan = 0
    while not dung.is_set():
        try:
            phat()
            if lan % 2 == 0:
                dong_bo_mot_luot()
        except Exception as e:  # noqa: BLE001
            try:
                C.ghi_nhat_ky("lan", "lỗi tự tìm máy cùng mạng", {"loi": str(e)})
            except Exception:  # noqa: BLE001
                pass
        lan += 1
        dung.wait(5)
