# -*- coding: utf-8 -*-
"""BỘ NÃO CHUNG – cho các phần mềm cùng máy (1 Bảng lương, 2 Kết nối Kế toán, 3 Phân tích thuế – tài chính – rủi ro)
hiểu nhau, chia sẻ thông tin và giao việc cho nhau. Chỉ dùng thư viện chuẩn: chép nguyên file này vào phần mềm nào cũng chạy.

Một thư mục chung: %ProgramData%\\BoNaoChung (đặt biến BO_NAO_CHUNG để đổi):
  phan_mem/<ten>.json   mỗi phần mềm tự khai: mô tả, lệnh chạy máy chủ MCP, danh sách công cụ (dang_ky)
  cong_ty/<MST>.json    thẻ công ty gộp từ mọi phần mềm, mỗi phần mềm một mục "nguon" (cap_nhat_cong_ty)
  kien_thuc/<MST>.jsonl sổ tay kiến thức về công ty, phần mềm nào ghi cũng thấy (ghi_kien_thuc)
  viec/<id>.json        nhật ký việc giao giữa các phần mềm: cho -> dang_lam -> xong|loi (giao_viec, nhan_viec, xong_viec)

Gọi trực tiếp công cụ phần mềm khác: goi(ten, cong_cu, tham_so) chạy máy chủ MCP của phần mềm đó (lệnh nó đã khai) và gọi.
Phần mềm mới (vd số 3) chỉ cần: chép file này, gọi dang_ky(...) khi khởi động máy chủ MCP, thêm công cụ lien_thong.
Không bao giờ lưu mật khẩu/khóa ở đây: trường có tên giống mật khẩu bị bỏ khi ghi."""
import glob
import json
from datetime import datetime, timedelta
import os
import re
import subprocess
import threading
import time
import uuid

GOC_MAC_DINH = os.path.join(os.environ.get("PROGRAMDATA") or r"C:\ProgramData", "BoNaoChung")
TEN_NAO = "BoNaoChung"  # thư mục não chung nằm trong thư mục lưu trữ chung: <lưu trữ>\BoNaoChung


def _tro_luu_tru():
    """File con trỏ 'thư mục lưu trữ chung' – MỘT file cố định cho cả 4 phần mềm trên máy (đổi ở phần mềm nào cũng thế).
    Bản thử (đặt BO_NAO_CHUNG) dùng con trỏ riêng trong não thử, không bao giờ đụng con trỏ thật."""
    if os.environ.get("BO_LUU_TRU_TRO"):
        return os.environ["BO_LUU_TRU_TRO"]
    that = os.path.join(os.environ.get("PROGRAMDATA") or r"C:\ProgramData", "3TTAX", "thu_muc_luu_tru.json")
    if os.environ.get("BO_NAO_CHUNG"):
        g = os.environ["BO_NAO_CHUNG"]
        # Biến BO_NAO_CHUNG trỏ ĐÚNG não chung trong thư mục lưu trữ thật (<lưu trữ>\BoNaoChung – bộ cài cũ có thể đã đặt):
        # đó là não thật, dùng con trỏ thật; não thử ở thư mục khác vẫn dùng con trỏ riêng.
        try:
            with open(that, encoding="utf-8") as h:
                lt = (json.load(h) or {}).get("thu_muc") or ""
            if lt and os.path.normcase(os.path.abspath(os.path.join(lt, TEN_NAO))) == os.path.normcase(os.path.abspath(g)):
                return that
        except (OSError, ValueError):
            pass
        return os.path.join(g, "_tro_luu_tru.json")
    return that


_TRO_NHO = {"p": None, "mt": None, "luc": 0.0, "goc": ""}


def _doc_tro():
    """-> thư mục lưu trữ chung đang đặt ('' nếu chưa). Đọc lại file con trỏ tối đa 2 giây/lần: phần mềm khác đổi là thấy ngay."""
    p = _tro_luu_tru()
    if _TRO_NHO["p"] == p and time.time() - _TRO_NHO["luc"] < 2:
        return _TRO_NHO["goc"]
    try:
        mt = os.path.getmtime(p)
    except OSError:
        mt = None
    if _TRO_NHO["p"] != p or mt != _TRO_NHO["mt"]:
        goc = ""
        if mt is not None:
            try:
                with open(p, encoding="utf-8") as f:
                    goc = str((json.load(f) or {}).get("thu_muc") or "").strip()
            except (OSError, ValueError):
                goc = _TRO_NHO["goc"] if _TRO_NHO["p"] == p else ""
        _TRO_NHO.update(p=p, mt=mt, goc=goc)
    _TRO_NHO["luc"] = time.time()
    return _TRO_NHO["goc"]


def _tinh_goc():
    if os.environ.get("BO_NAO_CHUNG"):
        return os.environ["BO_NAO_CHUNG"]
    lt = _doc_tro()
    return os.path.join(lt, TEN_NAO) if lt else GOC_MAC_DINH


GOC = _tinh_goc()
_GOC_DA_TINH = [GOC]


def _G():
    """Thư mục não chung hiện tại. Người dùng đổi thư mục lưu trữ chung ở một phần mềm -> mọi phần mềm đang chạy tự theo
    (đọc lại con trỏ). Gán tay bo_nao_chung.GOC (bộ thử) thì giữ giá trị gán."""
    global GOC
    if GOC != _GOC_DA_TINH[0]:
        return GOC
    GOC = _GOC_DA_TINH[0] = _tinh_goc()
    return GOC
PHAN_MEM = {"bang-luong": "Phần mềm 1 – Bảng lương (lương, BHXH, TNCN, 05/KK, quyết toán, bút toán lương MISA)",
            "ketnoi-ketoan": "Phần mềm 2 – Kết nối Kế toán (MISA SQL, CT PRO, hạch toán, sổ sách, tờ khai, HTKK)",
            "phan-tich-rui-ro": "Phần mềm 3 – Phân tích thuế, tài chính, nhận định rủi ro (soát xét BCTC – skill 0000)",
            "quan-ly-cong-viec": "Phần mềm 6 – Quản lý công việc (giao việc, bảng việc, chat nhóm, lịch hẹn – nhắc việc, ghi chú theo công ty, cần báo khách)"}
_BI_MAT = re.compile(r"(^|_)(mk|mat_khau|pass|password|pwd|token|key|khoa|seri|secret)($|_)", re.I)
_SAU = "BO_NAO_CHUNG_SAU"  # chống vòng: phần mềm được gọi không gọi tiếp sang phần mềm khác


def _p(*a):
    p = os.path.join(_G(), *a)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def _doc(p, mac_dinh=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return mac_dinh


def _ghi(p, d):
    tam = f"{p}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tam, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1, default=str)
    for i in range(20):  # ghi trọn rồi mới thay: phần mềm khác không bao giờ đọc file dở
        try:
            os.replace(tam, p)
            return
        except PermissionError:  # Windows: phần mềm khác đang mở đọc đúng lúc -> chờ chút rồi thay lại
            time.sleep(0.05 * (i + 1))
    try:
        os.remove(tam)  # không để sót file .tmp rác trong thư mục chung
    except OSError:
        pass
    raise PermissionError(f"không ghi được {p} (file đang bị khóa)")


def _don_tmp():
    """Xóa file .tmp sót lại quá 10 phút (do bản cũ bị ngắt giữa chừng)."""
    for r, _, fs in os.walk(_G()) if os.path.isdir(_G()) else []:
        for f in fs:
            if f.endswith(".tmp"):
                q = os.path.join(r, f)
                try:
                    if time.time() - os.path.getmtime(q) > 600:
                        os.remove(q)
                except OSError:
                    pass


def ghi_nhat_ky(nguon, noi_dung, loai="", mst=None, du_lieu=None):
    """Nhật ký chung (ai làm/sửa gì, lúc nào) – chia theo tháng: nhat_ky/YYYY-MM.jsonl."""
    dong = {"luc": _bay_gio(), "nguon": nguon, "loai": loai, "mst": mst or "", "noi_dung": str(noi_dung)[:2000]}
    if du_lieu:
        dong["du_lieu"] = _sach(du_lieu) if isinstance(du_lieu, dict) else str(du_lieu)[:2000]
    with open(_p("nhat_ky", time.strftime("%Y-%m") + ".jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(dong, ensure_ascii=False, default=str) + "\n")
    return dong


def ghi_chu_khach(nguon, mst, noi_dung, can_lam="", han="", du_lieu=None):
    """Điều CẦN NOTE CHO KHÁCH (thiếu chứng từ, khách phải ký / nộp tiền / bổ sung hồ sơ, nhắc khách…) do phần mềm hoặc AI phát
    hiện khi làm việc. Ghi vào nhật ký chung loai='ghi_chu_khach'; phần mềm Quản lý công việc tự lưu thành ghi chú của công ty (MST)."""
    if not str(noi_dung or "").strip():
        raise ValueError("noi_dung trống")
    d = dict(du_lieu or {})
    if can_lam:
        d["can_lam"] = can_lam
    if han:
        d["han"] = han
    return ghi_nhat_ky(nguon, noi_dung, "ghi_chu_khach", mst, d or None)


def doc_nhat_ky(thang=None, mst=None, nguon=None, n=50):
    try:
        with open(os.path.join(_G(), "nhat_ky", (thang or time.strftime("%Y-%m")) + ".jsonl"), encoding="utf-8") as f:
            ds = [json.loads(x) for x in f if x.strip()]
    except (OSError, ValueError):
        return []
    return [x for x in ds if (not mst or x.get("mst") == mst) and (not nguon or x.get("nguon") == nguon)][-int(n):]


def _bay_gio():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _mst(mst):
    m = re.sub(r"[^0-9\-]", "", str(mst or ""))
    if not m:
        raise ValueError("thiếu mst")
    return m


def _sach(d):
    """bỏ trường bí mật (mật khẩu, khóa…) và giá trị rỗng"""
    return {k: v for k, v in (d or {}).items() if not _BI_MAT.search(str(k)) and v not in (None, "", [], {})}


# ---------------- phần mềm ----------------
BAN_THU_BO_QUA = False
_DAU_HIEU_THU = ("\\temp\\", "\\tmp\\", "\\_thu_cai", "\\_thu_", "\\scratchpad\\", "\\dist\\", "\\_build\\", "\\build\\")


def _la_ban_thu(lenh):
    """lệnh chạy từ thư mục tạm / thư mục cài thử / bản build chưa cài, hoặc chạy bằng python từ mã nguồn"""
    lenh = [str(x) for x in (lenh or [])]
    if not lenh:
        return False
    dau = os.path.abspath(lenh[0]).lower().replace("/", "\\")
    if any(k in dau + "\\" for k in _DAU_HIEU_THU):
        return True
    return os.path.basename(dau).startswith("python") and any(x.lower().endswith(".py") for x in lenh[1:])


def _khong_ghi_de_ban_that(lenh, cu):
    """Não chung THẬT (không đặt BO_NAO_CHUNG) đang trỏ tới exe đã cài còn tồn tại -> bản thử không được ghi đè.
    Lỗi 13/12/2026: lần cài thử 1.3.8 khai đè, phần mềm khác gọi nhầm exe thư mục thử (trỏ CSDL đã xóa)."""
    if os.environ.get("BO_NAO_CHUNG") or not _la_ban_thu(lenh):
        return False
    lenh_cu = [str(x) for x in (cu.get("lenh") or [])]
    return bool(lenh_cu) and not _la_ban_thu(lenh_cu) and os.path.isfile(lenh_cu[0])


def dang_ky(ten, lenh, cong_cu, mo_ta=None, phien_ban="", env=None, ban_quyen=None, giao_dien=None):
    """lenh: list lệnh chạy máy chủ MCP (stdio); cong_cu: {tên: mô tả ngắn}; env: biến môi trường máy chủ MCP cần (không bí mật).
    ban_quyen: {"loai": "ban_quyen"|"dung_thu", "con_ngay": n, "het_han": bool} để Quản gia hiện hạn dùng thử (không seri).
    giao_dien: đường dẫn exe giao diện (Quản gia mở phần mềm/tab)."""
    global BAN_THU_BO_QUA
    _don_tmp()
    cu = _doc(os.path.join(_G(), "phan_mem", f"{ten}.json"), {}) or {}
    if _khong_ghi_de_ban_that(lenh, cu):
        BAN_THU_BO_QUA = True  # bản cài thử / chạy từ mã nguồn: không ghi đè bản thật, không ghi thẻ công ty
        return
    bq = _sach(ban_quyen) if isinstance(ban_quyen, dict) else cu.get("ban_quyen")
    _ghi(_p("phan_mem", f"{ten}.json"), {"ten": ten, "mo_ta": mo_ta or PHAN_MEM.get(ten, ten), "lenh": list(lenh),
                                         "env": {k: str(v) for k, v in _sach(env).items()},
                                         "cong_cu": {k: str(v)[:300] for k, v in cong_cu.items()},
                                         "phien_ban": phien_ban or cu.get("phien_ban", ""), "cap_nhat": _bay_gio(),
                                         "ban_quyen": bq, "giao_dien": giao_dien or cu.get("giao_dien")})


def ds_phan_mem():
    """-> mọi phần mềm (kể cả chưa cài: da_cai=False) với mô tả và công cụ."""
    out = {t: {"ten": t, "mo_ta": m, "da_cai": False} for t, m in PHAN_MEM.items()}
    d = os.path.join(_G(), "phan_mem")
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        x = _doc(os.path.join(d, f)) if f.endswith(".json") else None
        if x:
            out[x["ten"]] = {**x, "da_cai": True}
    return list(out.values())


# ---------------- công ty ----------------
NAO_CHUNG = "quan-gia"  # nguồn "hồ sơ gốc" do Phần mềm Quản gia giữ: bản chuẩn, thắng mọi nguồn khác khi lệch


def cap_nhat_cong_ty(mst, nguon, du_lieu):
    if BAN_THU_BO_QUA:  # bản thử bị chặn khai não: thẻ công ty có thể trỏ CSDL thử
        return None
    p = _p("cong_ty", f"{_mst(mst)}.json")
    the = _doc(p, {"mst": _mst(mst), "nguon": {}})
    cu = {k: v for k, v in the["nguon"].get(nguon, {}).items() if k != "cap_nhat"}
    moi = _sach(du_lieu)
    the["nguon"][nguon] = {**(cu if nguon == NAO_CHUNG else {}), **moi, "cap_nhat": _bay_gio()}
    _ghi(p, the)
    doi = {k: v for k, v in moi.items() if cu.get(k) != v}
    if doi:
        try:
            ghi_nhat_ky(nguon, f"sửa thông tin công ty {_mst(mst)}: {', '.join(doi)}", "cong_ty", _mst(mst), doi)
        except OSError:
            pass
    return cong_ty(mst)


def cong_ty(mst=None):
    """mst -> thẻ gộp (hồ sơ gốc của Quản gia thắng; còn lại theo nguồn cập nhật gần nhất) + từng nguồn + "lech" (trường
    phần mềm khác ghi khác hồ sơ gốc, để báo người dùng – không tự ghi đè); không mst -> danh sách MST, tên."""
    if not mst:
        d = os.path.join(_G(), "cong_ty")
        return [{"mst": x["mst"], "ten": x.get("ten"), "phan_mem": sorted(x["nguon"])}
                for x in (cong_ty(f[:-5]) for f in sorted(os.listdir(d)) if f.endswith(".json")) if x] if os.path.isdir(d) else []
    the = _doc(os.path.join(_G(), "cong_ty", f"{_mst(mst)}.json"))
    if not the:
        return None
    return _gop_the(the)


def _gop_the(the):
    gop = {}
    for _n, v in sorted(the["nguon"].items(), key=lambda kv: (kv[0] == NAO_CHUNG, kv[1].get("cap_nhat", ""))):
        gop.update({k: x for k, x in v.items() if k != "cap_nhat"})
    goc = {k: v for k, v in the["nguon"].get(NAO_CHUNG, {}).items() if k != "cap_nhat"}
    lech = [{"truong": k, "nao_chung": goc[k], "phan_mem": n, "gia_tri": v[k]}
            for n, v in the["nguon"].items() if n != NAO_CHUNG for k in goc if k in v and str(v[k]).strip() != str(goc[k]).strip()]
    out = {**gop, "mst": the["mst"], "nguon": the["nguon"]}
    if lech:
        out["lech"] = lech
    return out


# ---------------- sổ tay kiến thức ----------------
def ghi_kien_thuc(mst, nguon, noi_dung, chu_de=""):
    if not str(noi_dung or "").strip():
        raise ValueError("noi_dung trống")
    dong = {"luc": _bay_gio(), "nguon": nguon, "chu_de": chu_de, "noi_dung": str(noi_dung).strip()}
    with open(_p("kien_thuc", f"{_mst(mst)}.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(dong, ensure_ascii=False) + "\n")
    return dong


def doc_kien_thuc(mst, chu_de=None, tu_khoa=None, n=30):
    """n ghi nhận mới nhất của công ty, lọc theo chủ đề / từ khóa."""
    try:
        with open(os.path.join(_G(), "kien_thuc", f"{_mst(mst)}.jsonl"), encoding="utf-8") as f:
            ds = [json.loads(x) for x in f if x.strip()]
    except OSError:
        return []
    if chu_de:
        ds = [x for x in ds if x.get("chu_de") == chu_de]
    if tu_khoa:
        ds = [x for x in ds if str(tu_khoa).lower() in (x["noi_dung"] + x.get("chu_de", "")).lower()]
    return ds[-int(n):]


# ---------------- việc giao nhau ----------------
def giao_viec(tu, den, viec, mst=None, du_lieu=None):
    if den not in PHAN_MEM and not os.path.exists(os.path.join(_G(), "phan_mem", f"{den}.json")):
        raise ValueError(f"không có phần mềm {den}; có: {list(PHAN_MEM)}")
    if not str(viec or "").strip():
        raise ValueError("viec trống")
    v = {"id": time.strftime("%Y%m%d%H%M%S-") + uuid.uuid4().hex[:6], "tu": tu, "den": den, "mst": mst and _mst(mst),
         "viec": viec, "du_lieu": du_lieu or {}, "trang_thai": "cho", "tao_luc": _bay_gio()}
    _ghi(_p("viec", v["id"] + ".json"), v)
    return v


def ds_viec(den=None, tu=None, trang_thai=None, mst=None):
    d = os.path.join(_G(), "viec")
    out = [x for x in (_doc(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".json"))] if os.path.isdir(d) else []
    return [x for x in out if x and (not den or x["den"] == den) and (not tu or x["tu"] == tu)
            and (not trang_thai or x["trang_thai"] == trang_thai) and (not mst or x.get("mst") == _mst(mst))]


def _sua_viec(vid, **them):
    p = os.path.join(_G(), "viec", f"{os.path.basename(str(vid or ''))}.json")
    v = _doc(p)
    if not v:
        raise ValueError(f"không có việc {vid}")
    v.update(them)
    _ghi(p, v)
    return v


def nhan_viec(vid, ai="AI"):
    return _sua_viec(vid, trang_thai="dang_lam", nguoi_lam=ai, nhan_luc=_bay_gio())


def xong_viec(vid, ket_qua=None, loi=None):
    return _sua_viec(vid, trang_thai="loi" if loi else "xong", ket_qua=ket_qua, loi=loi, xong_luc=_bay_gio())


# ---------------- gọi thẳng công cụ của phần mềm khác ----------------
def goi(ten, cong_cu, tham_so=None, cho_toi_da=600):
    """Chạy máy chủ MCP của phần mềm `ten` (lệnh nó đã khai), gọi `cong_cu`, trả kết quả. Không gọi lồng nhiều tầng."""
    if os.environ.get(_SAU):
        raise PermissionError("phần mềm đang được phần mềm khác gọi thì không gọi tiếp (chống vòng) – dùng giao_viec")
    pm = _doc(os.path.join(_G(), "phan_mem", f"{os.path.basename(str(ten or ''))}.json"))
    if not pm:
        raise ValueError(f"phần mềm {ten} chưa khai vào bộ não chung (chưa cài hoặc chưa chạy lần nào)")
    if pm.get("cong_cu") and cong_cu not in pm["cong_cu"]:
        raise ValueError(f"{ten} không có công cụ {cong_cu}; có: {list(pm['cong_cu'])}")
    p = subprocess.Popen(pm["lenh"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         env={**os.environ, **pm.get("env", {}), _SAU: "1"}, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    hen = threading.Timer(cho_toi_da, p.kill)
    hen.start()
    try:
        def gui(d):
            p.stdin.write((json.dumps(d, ensure_ascii=False) + "\n").encode("utf-8"))
            p.stdin.flush()

        def cho(i):
            for dong in iter(p.stdout.readline, b""):
                try:
                    m = json.loads(dong)
                except ValueError:
                    continue
                if m.get("id") == i:
                    if "error" in m:
                        raise RuntimeError(f"{ten}: {m['error'].get('message')}")
                    return m["result"]
            raise RuntimeError(f"{ten} dừng giữa chừng hoặc quá {cho_toi_da} giây")
        gui({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "bo-nao-chung", "version": "1"}}})
        cho(1)
        gui({"jsonrpc": "2.0", "method": "notifications/initialized"})
        gui({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": cong_cu, "arguments": tham_so or {}}})
        r = cho(2)
    finally:
        hen.cancel()
        p.kill()
    chu = "".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
    try:
        kq = json.loads(chu)
    except ValueError:
        kq = chu
    return {"phan_mem": ten, "cong_cu": cong_cu, "loi": bool(r.get("isError")), "ket_qua": kq}


# ---------------- HỌC – DẠY: một quy tắc chung cho cả 4 phần mềm (Quản gia, Kế toán, Bảng lương, Phân tích rủi ro) ----------
# Cùng một bộ hàm chạy trên hai "gốc": não chung (_G()) khi dùng được, không thì NÃO RIÊNG của chính phần mềm (cùng cấu trúc
# hoc_tap/). Não riêng luôn có: bản quy tắc này (quy_tac_hoc_day.md), bản sao bài học đã xác nhận cho phần mềm này, bài học /
# trường hợp lạ / nhật ký học tập tự ghi khi mất não chung (đánh dấu cho_dong_bo) -> phần mềm tự học, tự dùng khi chạy một mình;
# dong_bo() đẩy lên não chung khi có lại.
QUY_TAC_HOC_DAY = (
    "QUY TẮC HỌC – DẠY (chung 4 phần mềm và não riêng của từng phần mềm; AI là thầy – phần mềm là trò, mỗi việc AI chỉ nghĩ "
    "một lần): "
    "(1) Gặp việc: tra bai_hoc (đã xác nhận) + script đã học + tri thức riêng; có thì phần mềm tự làm, KHÔNG gọi AI. "
    "(2) Chưa có / khác lạ: truong_hop_la rồi mới nhờ AI. "
    "(3) AI xử lý xong: ghi_hoc (tình huống, cách làm, căn cứ – điều luật/chứng từ, kết quả). "
    "(4) AI viết bài học: de_xuat_bai_hoc = quy tắc rõ ràng và/hoặc script chạy được + ví dụ kiểm tra (phần mềm có định dạng quy tắc "
    "riêng, vd Kết nối Kế toán: dieu_kien, thì kèm du_lieu.quy_tac để phần mềm tự áp dụng sau khi duyệt – bài chỉ có chữ phần mềm chỉ đọc); phần mềm tự rút bài học sau "
    "mỗi việc (chỗ sai, cách sửa) cũng đề xuất như vậy. "
    "(5) Mức 'đề xuất' (mới gặp 1 lần): chưa tự động, phần mềm hỏi lại khi gặp. Người dùng duyệt (Quản gia hoặc cửa sổ bài học của "
    "từng phần mềm) hoặc đúng đủ số lần (bao_ket_qua_bai_hoc dung=true, mặc định 3 lần, chưa sai lần nào) -> 'đã xác nhận': tự "
    "áp dụng. Bài AI đề xuất: phần mềm hiện hộp hỏi người dùng 60 giây – CÓ = duyệt, KHÔNG = từ chối, không trả lời = TỰ DUYỆT (người dùng đã giao quyền cho AI); AI cũng gọi được duyet_bai_hoc / tu_choi_bai_hoc (id) – vẫn qua hộp hỏi 60 giây. "
    "(6) Xác nhận xong: bài học phát cho mọi phần mềm cần biết (tri thức chung chu_de=bai_hoc) + một dòng ở tom_tat. AI đọc "
    "tom_tat trước, chỉ mở nhật ký đầy đủ khi không đủ; phần mềm đọc hết quy tắc, script liên quan. "
    "(7) Dạy MCP: công cụ hay bị dùng sai/thiếu -> day_mcp (ten=phần mềm, cong_cu, noi_dung=hướng dẫn); hướng dẫn kèm mỗi lần "
    "gọi công cụ đó. "
    "(8) Phần mềm dạy nhau: bài học ghi phan_mem=[các phần mềm liên quan] để phần mềm kia cũng dùng. "
    "(9) Không xóa bài học cũ: quy định mới -> de_xuat_bai_hoc thay_cho=<id cũ>; bài cũ ghi 'hết hiệu lực từ ngày …'. "
    "(10) Nhật ký chia theo tháng; mỗi mục: ngày, phần mềm, tình huống, cách xử lý, căn cứ, kết quả, trạng thái. "
    "(11) Điều chỉ một phần mềm cần (định dạng file, bước tạm) -> ghi_rieng ở não riêng; từ 2 phần mềm trở lên cần -> não chung. "
    "(12) CHẠY ĐỘC LẬP: không có Quản gia / não chung thì não riêng của phần mềm làm trọn (1)–(11) như trên: tra bài học đã "
    "xác nhận từ bản sao, ghi đề xuất – trường hợp lạ – nhật ký vào não riêng, tự xác nhận theo số lần đúng, người dùng duyệt "
    "ngay trong phần mềm; có lại não chung thì tự đồng bộ (dong_bo), não chung thắng khi lệch. "
    "(13) NGANG HÀNG khi không có Quản gia: 3 phần mềm tự giao lưu trực tiếp qua thư mục chung (phần mềm nào cũng tự tạo được) – "
    "chia sẻ thẻ công ty (ghi_cong_ty), kiến thức (ghi_kien_thuc), bài học (de_xuat_bai_hoc phan_mem=[…]); hỏi nhau (hoi: tra "
    "kiến thức + bài học của mọi phần mềm, chưa có thì gửi câu hỏi thành việc cho phần mềm biết); gọi công cụ của nhau (goi); "
    "giao việc và nhờ kiểm tra chéo (giao_viec den=…, viec='kiểm tra chéo: …'). Quản gia chỉ thêm hồ sơ gốc, chia việc, theo dõi.")
TU_DUYET_MAC_DINH = 3
TEN_PM = {"ketnoi-ketoan": "Kế toán", "bang-luong": "Bảng lương", "phan-tich-rui-ro": "Phân tích rủi ro", "quan-gia": "Quản gia"}


CHUNG = "*nao_chung*"  # hàng chờ ghi ký hiệu này, không ghi đường dẫn lúc mất kết nối


def _goc_hoc(goc=None):
    """Gốc để GHI học tập: chỉ định sẵn, hoặc não chung nếu ghi được, không thì não riêng."""
    if goc == CHUNG:
        return _G()
    return goc or (_G() if chung_san_sang() else nao_rieng())


def _rieng(goc):
    return os.path.abspath(goc) != os.path.abspath(_G())


def _hp(goc, *a):
    p = os.path.join(goc, "hoc_tap", *a)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def _ghi_txt(p, noi_dung, che_do="a"):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, che_do, encoding="utf-8") as f:
        f.write(noi_dung)


def _ma(tien_to):
    return tien_to + time.strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:4]


def _cac_goc():
    """Thứ tự đọc: não chung (nếu dùng được) rồi não riêng."""
    return ([_G()] if chung_san_sang() else []) + [nao_rieng()]


def ghi_hoc(nguon, tinh_huong, cach_xu_ly, can_cu="", ket_qua="", trang_thai="đã xử lý", mst="", ma=None, goc=None):
    """Nhật ký học tập đầy đủ, chia theo tháng (hoc_tap/nhat_ky/YYYY-MM.md). Mất não chung -> ghi não riêng + xếp hàng."""
    g, ma = _goc_hoc(goc), ma or _ma("NK")
    p = _hp(g, "nhat_ky", time.strftime("%Y-%m") + ".md")
    if not os.path.isfile(p):
        _ghi_txt(p, f"# Nhật ký học tập {time.strftime('%m/%Y')}\n")
    _ghi_txt(p, f"\n## {ma} · {_bay_gio()} · {nguon}{' · MST ' + mst if mst else ''}\n- Tình huống: {tinh_huong}\n"
                f"- Cách xử lý: {cach_xu_ly}\n- Căn cứ: {can_cu or '—'}\n- Kết quả: {ket_qua or '—'}\n- Trạng thái: {trang_thai}\n")
    if _rieng(g) and goc != CHUNG:
        _xep_hang("ghi_hoc", (nguon, tinh_huong, cach_xu_ly, can_cu, ket_qua, trang_thai, mst), {"ma": ma, "goc": CHUNG})
    return {"ma": ma, "file": p, **({"nao_rieng": True} if _rieng(g) else {})}


def tom_tat_hoc(n=None):
    """Tóm tắt bài học (AI đọc trước). Não chung + phần não riêng chưa đồng bộ."""
    dong = []
    for g in _cac_goc():
        try:
            with open(os.path.join(g, "hoc_tap", "tom_tat.md"), encoding="utf-8") as f:
                dong += [x for x in f.read().splitlines() if x.startswith("- ") and x not in dong]
        except OSError:
            pass
    if not dong:
        return "(chưa có bài học)"
    return "# Tóm tắt bài học\n" + "\n".join(dong[-int(n):] if n else dong)


def _them_tom_tat(dong, goc=None):
    p = _hp(_goc_hoc(goc), "tom_tat.md")
    if not os.path.isfile(p):
        _ghi_txt(p, "# Tóm tắt bài học (AI đọc file này trước; chi tiết ở hoc_tap/nhat_ky/)\n\n")
    _ghi_txt(p, dong.rstrip() + "\n")


# --- trường hợp lạ ---
def _ds_th(goc):
    return _doc(os.path.join(goc, "hoc_tap", "truong_hop_la.json"), []) or []


def _luu_th(goc, ds):
    _ghi(_hp(goc, "truong_hop_la.json"), ds)
    _ghi_txt(_hp(goc, "truong_hop_la.md"), "# Trường hợp khác lạ\n\n" + "\n".join(
        f"- [{'x' if x['trang_thai'] != 'cho_xu_ly' else ' '}] {x['id']} · {x['luc']} · {x['phan_mem']}"
        f"{' · ' + x['mst'] if x.get('mst') else ''}: {x['mo_ta']}" + (f" → {x.get('ket_luan')}" if x.get("ket_luan") else "")
        for x in ds) + "\n", "w")


def them_truong_hop_la(nguon, mo_ta, mst="", du_lieu=None):
    """Phần mềm gặp việc chưa có quy tắc / khác lạ -> ghi lại rồi mới nhờ AI."""
    g = _goc_hoc()
    x = {"id": _ma("TH"), "luc": _bay_gio(), "phan_mem": nguon, "mst": mst or "", "mo_ta": str(mo_ta),
         "du_lieu": _sach(du_lieu) if isinstance(du_lieu, dict) else du_lieu, "trang_thai": "cho_xu_ly"}
    if _rieng(g):
        x["cho_dong_bo"] = True
    _luu_th(g, _ds_th(g) + [x])
    ghi_nhat_ky(nguon, f"trường hợp lạ: {str(mo_ta)[:120]}", "truong_hop_la", mst)
    return x


def ds_truong_hop_la(chi_cho=True, phan_mem=None):
    ds, co = [], set()
    for g in _cac_goc():
        for x in _ds_th(g):
            if x["id"] not in co:
                co.add(x["id"])
                ds.append(x)
    return [x for x in ds if (not chi_cho or x["trang_thai"] == "cho_xu_ly") and (not phan_mem or x["phan_mem"] == phan_mem)]


def xu_ly_truong_hop_la(id, ket_luan, bai_hoc_id=""):
    for g in _cac_goc():
        ds = _ds_th(g)
        for x in ds:
            if x["id"] == id:
                x.update(trang_thai="da_xu_ly", ket_luan=ket_luan, bai_hoc=bai_hoc_id, xu_ly_luc=_bay_gio())
                if _rieng(g):
                    x["cho_dong_bo"] = True
                _luu_th(g, ds)
                return x
    raise ValueError(f"không có trường hợp {id}")


# --- bài học ---
def _bh_p(goc, id):
    return os.path.join(goc, "hoc_tap", "quy_tac", f"{os.path.basename(str(id))}.json")


def _tim_bh(id):
    """-> (gốc, bài học): não chung trước, không có thì não riêng."""
    for g in _cac_goc():
        x = _doc(_bh_p(g, id))
        if x:
            return g, x
    raise ValueError(f"không có bài học {id}")


def _luu_bh(goc, x):
    if _rieng(goc) and not x.get("ban_sao"):
        x["cho_dong_bo"] = True
    _ghi(_hp(goc, "quy_tac", f"{x['id']}.json"), x)
    if not _rieng(goc) and TOI and (not x.get("phan_mem") or TOI in x["phan_mem"]):
        try:  # bản sao ở não riêng: phần mềm vẫn dùng được bài học khi mất não chung
            _ghi(_hp(nao_rieng(), "quy_tac", f"{x['id']}.json"), {**x, "ban_sao": True})
        except OSError:
            pass


KIEM_QUY_TAC = None  # phần mềm chủ gán hàm kiểm(quy_tac, phan_mem[]) một quy tắc {loai, khoa, gia_tri} (ném ValueError khi sai)


def chuan_quy_tac(quy_tac):
    """Phần quy tắc CÓ CẤU TRÚC của bài học (phần mềm tự làm theo, không chỉ đọc): [{loai, khoa, gia_tri, ly_do?}, ...].
    Kết nối Kế toán: loai dieu_kien (khoa {nhom, neu} -> gia_tri {thi}) hoặc ma_hang, nhom_hd, tk_doi_tuong, ma_phan_tich, khach_le."""
    if quy_tac in (None, "", []):
        return []
    if isinstance(quy_tac, str):
        try:
            quy_tac = json.loads(quy_tac)
        except ValueError:
            raise ValueError("quy_tac phải là JSON: [{loai, khoa, gia_tri}]") from None
    if isinstance(quy_tac, dict):
        quy_tac = [quy_tac]
    ra = []
    for i, q in enumerate(quy_tac):
        if not isinstance(q, dict) or not q.get("loai") or not isinstance(q.get("khoa"), dict) or not isinstance(q.get("gia_tri"), dict):
            raise ValueError(f"quy_tac[{i}]: cần {{loai, khoa: {{...}}, gia_tri: {{...}}}}")
        ra.append({k: q[k] for k in ("loai", "khoa", "gia_tri", "ly_do") if k in q})
    return ra


def de_xuat_bai_hoc(tac_gia, noi_dung, phan_mem=None, mst="", tinh_huong="", can_cu="", vi_du="", script="", ten_script="",
                    thay_cho="", quy_tac=None):
    """Bài học mức 'đề xuất': quy tắc rõ ràng và/hoặc script chạy được, kèm ví dụ kiểm tra (AI viết, hoặc phần mềm tự rút ra).
    quy_tac: phần có cấu trúc (chuan_quy_tac) – duyệt xong phần mềm nhận TỰ ÁP DỤNG; chỉ có chữ thì phần mềm chỉ đọc."""
    qt = chuan_quy_tac(quy_tac)
    pm = [phan_mem] if isinstance(phan_mem, str) and phan_mem else list(phan_mem or [])
    if qt and KIEM_QUY_TAC:  # phần mềm chủ (vd Kết nối Kế toán) kiểm đúng định dạng ngay lúc đề xuất
        for i, q in enumerate(qt):
            try:
                KIEM_QUY_TAC(q, pm)
            except ValueError as e:
                raise ValueError(f"quy_tac[{i}]: {e}") from None
    if not str(noi_dung or "").strip() and qt:
        noi_dung = "; ".join(json.dumps(q, ensure_ascii=False) for q in qt)
    if not str(noi_dung or "").strip():
        raise ValueError("noi_dung trống")
    g, qid = _goc_hoc(), _ma("BH")
    pm = [phan_mem] if isinstance(phan_mem, str) and phan_mem else list(phan_mem or [])
    x = {"id": qid, "luc": _bay_gio(), "tac_gia": tac_gia, "phan_mem": pm, "mst": _mst(mst) if mst else "", "tinh_huong": tinh_huong,
         "noi_dung": str(noi_dung).strip(), "can_cu": can_cu, "vi_du": vi_du, "muc": "de_xuat", "so_lan_dung": 0}
    if script:
        ten = re.sub(r"[^\w\-.]", "_", ten_script or f"{qid}.py")
        _ghi_txt(_hp(g, "script", ten), script, "w")
        x["script"] = f"hoc_tap/script/{ten}"
    if thay_cho:
        x["thay_cho"] = thay_cho
    if qt:
        x["quy_tac"] = qt
    elif not script:  # bài có script: phần mềm chạy script sau khi duyệt – không phải "chỉ có chữ"
        can = [t for t in (pm or list(DINH_DANG_QUY_TAC)) if t in DINH_DANG_QUY_TAC]
        if can:
            x["luu_y"] = ("Bài học chỉ có chữ: " + ", ".join(can) + " KHÔNG tự làm theo. Thêm quy_tac theo định dạng: "
                          + " | ".join(f"{t}: {DINH_DANG_QUY_TAC[t]}" for t in can) + " – phần mềm tự áp dụng sau khi người dùng duyệt.")
    x["nhat_ky"] = ghi_hoc(", ".join(pm) or tac_gia, tinh_huong or x["noi_dung"][:120], x["noi_dung"], can_cu, vi_du, "chờ duyệt",
                           x["mst"], goc=g)["ma"]
    _luu_bh(g, x)
    ghi_nhat_ky(tac_gia, f"đề xuất bài học {qid}: {x['noi_dung'][:120]}", "bai_hoc", x["mst"])
    return {**x, **({"nao_rieng": True} if _rieng(g) else {})}


def ds_bai_hoc(muc=None, phan_mem=None, mst=None, con_hieu_luc=True, tu_khoa=None):
    """Não chung (bản chuẩn) + não riêng (bản sao + bài tự học chưa đồng bộ); trùng id thì não chung thắng."""
    ds, co = [], set()
    for g in _cac_goc():
        d = os.path.join(g, "hoc_tap", "quy_tac")
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            x = _doc(os.path.join(d, f)) if f.endswith(".json") else None
            if x and x.get("id") not in co:
                co.add(x.get("id"))
                ds.append(x)
    return [x for x in ds if (not muc or x.get("muc") == muc) and (not phan_mem or not x.get("phan_mem") or phan_mem in x["phan_mem"])
            and (not mst or x.get("mst") in ("", None, mst)) and (not con_hieu_luc or not x.get("het_hieu_luc"))
            and (not tu_khoa or str(tu_khoa).lower() in json.dumps(x, ensure_ascii=False).lower())]


# Định dạng quy_tac mà từng phần mềm TỰ LÀM THEO được (bài học chỉ có chữ thì phần mềm chỉ đọc)
DINH_DANG_QUY_TAC = {
    "ketnoi-ketoan": "[{loai: dieu_kien, khoa: {nhom: [mua_hang|mua_dv|ban_hang|ban_dv|thu_nh|chi_nh|nhap_khau], neu: [[truong, phep, "
                     "gia_tri]]}, gia_tri: {thi: {cột: giá trị}}}] hoặc loai ma_hang/nhom_hd/tk_doi_tuong/ma_phan_tich (đặc tả: so_tay ketnoi-ketoan)",
    "phan-tich-rui-ro": "[{loai: dinh_khoan|ma_ncc|trang_thai_nnt|mapping_cot|kinh_nghiem, khoa: {skill: '0104', ...điều kiện: tu_khoa+loai "
                        "Chi/Thu | ten_ncc | mst}, gia_tri: {...kết quả: tk, ma, ten | ma | trang_thai | noi_dung}}]",
    "bang-luong": "[{loai: quy_dinh, khoa: {ma: <mã tham số lương>}, gia_tri: {gia_tri: số (tỷ lệ thập phân), hieu_luc_tu: "
                  "'dd/mm/yyyy', can_cu: 'văn bản', nguon_url}} | {loai: ghep_ten, khoa: {ten}, gia_tri: {cccd}} | {loai: cot_bang_chi, "
                  "khoa: {truong: so_tien|ten|cccd|stk}, gia_tri: {tieu_de}} | {loai: cach_dung, khoa: {cccd: '*'|CCCD}, gia_tri: {...}} | "
                  "{loai: qtt_thang, khoa: {cccd}, gia_tri: {tu, den}} | {loai: qtt_ghep_bh, khoa: {cccd}, gia_tri: {sobh}}] (khoa thêm mst nếu riêng công ty)",
}


def bai_chi_chu(phan_mem, mst=None):
    """Bài học ĐÃ XÁC NHẬN cho phan_mem nhưng chỉ có chữ (không quy_tac) -> phần mềm không tự làm được; AI cần viết lại kèm quy_tac."""
    ds = [x for x in ds_bai_hoc("da_xac_nhan", phan_mem, mst, True) if not x.get("quy_tac") and not x.get("script")]
    return {"so": len(ds), "bai_hoc": [{k: x.get(k) for k in ("id", "noi_dung", "mst", "phan_mem", "tinh_huong", "can_cu")} for x in ds[:30]],
            "dinh_dang": DINH_DANG_QUY_TAC.get(phan_mem, ""),
            "huong_dan": ("Đọc từng bài, chuyển thành quy_tac đúng định dạng (thử trước trên dữ liệu nếu phần mềm có công cụ thử) rồi "
                          "lien_thong de_xuat_bai_hoc thay_cho=<id> noi_dung=<giữ ý cũ> du_lieu.quy_tac=[...]. Người dùng duyệt bài mới -> "
                          "phần mềm tự làm theo; bài cũ tự hết hiệu lực. Bài không thể viết thành quy tắc (chỉ là lưu ý) thì để nguyên.")
            if ds else ""}


def nhap_quy_tac(phan_mem, mst, da_nhap, them, go=None):
    """Bộ nhập chung cho mọi phần mềm: bài học ĐÃ XÁC NHẬN cho phan_mem (đúng mst hoặc chung) có quy_tac -> them(q, khoa_bh, bai)
    cho từng quy tắc chưa nhập (khoa_bh = '<id>#<thứ tự>', da_nhap = tập khoa_bh đã nhập); bài đã nhập nay hết hiệu lực / bị từ chối
    -> go(khoa_bh). them ném ValueError = quy tắc sai định dạng. -> {them, go, chi_chu, loi}."""
    kq = {"them": [], "go": [], "chi_chu": [], "loi": []}
    con = set()
    for b in ds_bai_hoc(None, phan_mem, mst or None, False):
        if not b.get("phan_mem") and not b.get("quy_tac"):
            continue
        hieu_luc = b.get("muc") == "da_xac_nhan" and not b.get("het_hieu_luc")
        for i, q in enumerate(b.get("quy_tac") or []):
            k = f"{b['id']}#{i}"
            if hieu_luc:
                con.add(k)
                if k not in da_nhap:
                    try:
                        kq["them"].append(them(q, k, b))
                    except ValueError as e:
                        kq["loi"].append(f"{k}: {e}")
        if hieu_luc and not b.get("quy_tac") and not b.get("script") and b.get("phan_mem"):
            kq["chi_chu"].append(b["id"])
    for k in sorted(set(da_nhap) - con):
        if go:
            go(k)
            kq["go"].append(k)
    return kq


def bai_hoc_da_xac_nhan(phan_mem=None, mst=None, tu_khoa=None):
    """Bài học phần mềm được TỰ ÁP DỤNG (không cần AI). Đọc từ não chung thì làm mới luôn bản sao ở não riêng."""
    ds = ds_bai_hoc("da_xac_nhan", phan_mem, mst, True, tu_khoa)
    if chung_san_sang() and phan_mem and not (mst or tu_khoa):
        for x in ds:
            if not x.get("cho_dong_bo"):
                try:
                    _ghi(_hp(nao_rieng(phan_mem), "quy_tac", f"{x['id']}.json"), {**x, "ban_sao": True})
                except OSError:
                    pass
    return ds


def _phat(x, goc):
    pm = ", ".join(TEN_PM.get(t, t) for t in x.get("phan_mem") or []) or "mọi phần mềm"
    if not _rieng(goc):
        ghi_kien_thuc(x.get("mst") or "0000000000", x.get("duyet_boi") or "quan-gia", f"[Bài học {x['id']} – đã xác nhận – {pm}] "
                      f"{x['noi_dung']}" + (f" | Script: {x['script']}" if x.get("script") else ""), "bai_hoc")
    _them_tom_tat(f"- {x['id']} [{pm}{' · ' + x['mst'] if x.get('mst') else ''}] {x['noi_dung'][:160]} → nhat_ky "
                  f"{x.get('nhat_ky', '')}", goc)
    return pm


def duyet_bai_hoc(id, ai="nguoi_dung"):
    """Chỉ người dùng (Quản gia hoặc cửa sổ bài học của phần mềm) hoặc tự xác nhận theo số lần đúng được duyệt -> 'đã xác nhận'.
    Mất não chung: xác nhận ở não riêng, phần mềm dùng ngay; đồng bộ lên não chung sau."""
    if ai not in ("nguoi_dung", "quan-gia", "tu_dong", AI_HET_GIO):
        raise PermissionError("chỉ người dùng duyệt bài học (AI không tự duyệt)")
    g, x = _tim_bh(id)
    if x.get("ban_sao"):
        g = nao_rieng()
        x.pop("ban_sao")
    x.update(muc="da_xac_nhan", duyet_boi=ai, duyet_luc=_bay_gio())
    if x.get("script"):
        x.pop("luu_y", None)  # nhãn "chỉ có chữ" gắn nhầm cho bài có script (bản não trước 11/12/2026)
    _luu_bh(g, x)
    if x.get("thay_cho"):
        try:
            het_hieu_luc(x["thay_cho"], time.strftime("%d/%m/%Y"), id)
        except ValueError:
            pass
    pm = _phat(x, g)
    ghi_nhat_ky(ai, f"xác nhận bài học {id}; đã phát cho {pm}", "bai_hoc", x.get("mst"))
    return x


def tu_choi_bai_hoc(id, ly_do="", ai="nguoi_dung"):
    if ai not in ("nguoi_dung", "quan-gia", AI_HET_GIO):
        raise PermissionError("chỉ người dùng từ chối bài học")
    g, x = _tim_bh(id)
    if x.get("ban_sao"):
        g = nao_rieng()
        x.pop("ban_sao")
    x.update(muc="tu_choi", ly_do_tu_choi=ly_do, tu_choi_luc=_bay_gio())
    _luu_bh(g, x)
    return x


def dong_bo_script(phan_mem, ten_script, dang_dung, ai="nguoi_dung", ly_do=""):
    """Phần mềm đã duyệt / tắt một script AI dạy NGAY TRONG phần mềm (hộp hỏi 60 giây của chính nó) -> bài học có script đó
    ở não chung (đang 'đề xuất') chuyển theo: dang_dung=True -> đã xác nhận, False -> từ chối. Không tìm thấy / đã xử lý
    -> None. ai: nguoi_dung | AI_HET_GIO (người dùng không trả lời)."""
    ten = os.path.basename(str(ten_script or ""))
    if not ten:
        return None
    for x in ds_bai_hoc("de_xuat", phan_mem, None, False):
        if os.path.basename(str(x.get("script") or "")) == ten:
            if dang_dung:
                return duyet_bai_hoc(x["id"], ai)
            return tu_choi_bai_hoc(x["id"], ly_do or "đã tắt trong phần mềm", ai)
    return None


def het_hieu_luc(id, tu_ngay, thay_bang=""):
    g, x = _tim_bh(id)
    x["het_hieu_luc"] = f"hết hiệu lực từ ngày {tu_ngay}" + (f", xem {thay_bang}" if thay_bang else "")
    if x.get("ban_sao"):
        g = nao_rieng()
        x.pop("ban_sao")
    _luu_bh(g, x)
    _them_tom_tat(f"- {id}: {x['het_hieu_luc']}", g)
    return x


def _nguong():
    for g in _cac_goc():
        c = _doc(os.path.join(g, "cau_hinh.json"))
        if c and "tu_duyet_khi_dung_lan" in c:
            if not _rieng(g):
                try:
                    _ghi(os.path.join(nao_rieng(), "cau_hinh.json"), {"tu_duyet_khi_dung_lan": c["tu_duyet_khi_dung_lan"]})
                except OSError:
                    pass
            return c["tu_duyet_khi_dung_lan"]
    return TU_DUYET_MAC_DINH


def bao_ket_qua_bai_hoc(id, dung=True, nguon=""):
    """Phần mềm báo đã áp dụng bài học đúng/sai. Đúng đủ số lần (cau_hinh.json tu_duyet_khi_dung_lan, mặc định 3), chưa sai lần
    nào -> tự lên 'đã xác nhận'. Mất não chung: cộng vào não riêng (them_dung/them_sai), đồng bộ cộng dồn sau."""
    g, x = _tim_bh(id)
    k = "so_lan_dung" if dung else "so_lan_sai"
    x[k] = int(x.get(k, 0)) + 1
    if x.get("ban_sao"):  # bài của não chung nhưng đang mất não chung: ghi phần cộng thêm ở não riêng
        g = nao_rieng()
        x.pop("ban_sao")
        x["la_ban_sao_chung"] = True
    if x.get("la_ban_sao_chung"):
        kt = "them_dung" if dung else "them_sai"
        x[kt] = int(x.get(kt, 0)) + 1
    _luu_bh(g, x)
    n = _nguong()
    if dung and n and x["muc"] == "de_xuat" and x["so_lan_dung"] >= int(n) and not x.get("so_lan_sai"):
        return duyet_bai_hoc(id, "tu_dong")
    if not dung:
        ghi_nhat_ky(nguon or TOI or "?", f"bài học {id} áp dụng SAI – cần AI xem lại", "bai_hoc", x.get("mst"))
    return x


# --- AI hỏi duyệt 60 giây (người dùng giao quyền 09/12/2026) ---
# Mọi quy định / quy tắc / bài học AI đề xuất: hiện hộp CÓ/KHÔNG trên màn hình. CÓ -> duyệt, KHÔNG -> từ chối,
# không trả lời trong HOI_DUYET_GIAY giây -> TỰ DUYỆT (ghi người duyệt = AI_HET_GIO). Hộp hỏi lần lượt từng cái.
HOI_DUYET_GIAY = 60
AI_HET_GIO = "ai_het_gio"  # duyệt thay khi người dùng không trả lời
_KHOA_HOI = threading.Lock()


def _giay_hoi(giay=None):
    try:
        return max(5, int(giay or os.environ.get("BO_NAO_HOI_DUYET_GIAY") or HOI_DUYET_GIAY))
    except ValueError:
        return HOI_DUYET_GIAY


def hoi_nguoi_dung(noi_dung, tieu_de="Duyệt đề xuất của AI", giay=None, viec="duyệt", het_gio_tu_lam=True):
    """Hộp CÓ/KHÔNG luôn nổi trên cùng. -> 'co' | 'khong' | 'het_gio' (không trả lời / không hiện được hộp).
    BO_NAO_HOI_DUYET=co|khong|het_gio: trả lời giả (kiểm thử)."""
    gia = os.environ.get("BO_NAO_HOI_DUYET", "").strip().lower()
    if gia in ("co", "khong", "het_gio"):
        return gia
    giay = _giay_hoi(giay)
    if os.name != "nt":
        return "het_gio"
    import ctypes
    hoi = (f"{str(noi_dung)[:2500]}\n\nCÓ = {viec}  ·  KHÔNG = {'từ chối' if viec == 'duyệt' else 'không ' + viec}.\n"
           + (f"Không trả lời trong {giay} giây: phần mềm TỰ {viec.upper()} (anh/chị đã giao quyền cho AI)." if het_gio_tu_lam
              else f"Không trả lời trong {giay} giây = KHÔNG {viec}."))
    with _KHOA_HOI:
        r = ctypes.windll.user32.MessageBoxTimeoutW(None, hoi, tieu_de, 0x4 | 0x20 | 0x40000 | 0x10000, 0, giay * 1000)
    return "co" if r == 6 else "khong" if r == 7 else "het_gio"


def hoi_duyet(noi_dung, lam, tieu_de="Duyệt đề xuất của AI", giay=None, nguon="", viec="duyệt"):
    """Hỏi người dùng rồi gọi lam(dong_y: bool, ai: 'nguoi_dung' | AI_HET_GIO). Hỏi trong luồng nền (AI không phải chờ);
    BO_NAO_HOI_DUYET đặt giá trị giả / =bo_qua (không hỏi, để chờ duyệt như cũ) thì chạy ngay. -> mô tả cho AI."""
    gia = os.environ.get("BO_NAO_HOI_DUYET", "").strip().lower()
    if gia == "bo_qua":
        return {"hoi_duyet": "bỏ qua (BO_NAO_HOI_DUYET=bo_qua) – chờ người dùng duyệt trong phần mềm"}
    kq = {}

    def chay():
        tl = hoi_nguoi_dung(noi_dung, tieu_de, giay, viec)
        kq["tra_loi"] = tl
        try:
            kq["ket_qua"] = lam(tl != "khong", "nguoi_dung" if tl in ("co", "khong") else AI_HET_GIO)
            kq["trang_thai"] = f"đã {viec}" if tl != "khong" else f"không {viec}"
            try:
                ghi_nhat_ky(nguon or TOI or "?", f"hỏi duyệt: {str(noi_dung)[:100]} -> "
                            f"{ {'co': 'người dùng CÓ', 'khong': 'người dùng KHÔNG', 'het_gio': 'không trả lời – AI tự duyệt'}[tl]}",
                            "duyet")
            except Exception:  # noqa: BLE001 – nhật ký là phụ
                pass
        except Exception as e:  # noqa: BLE001
            kq["loi"] = str(e)
            try:
                ghi_nhat_ky(nguon or TOI or "?", f"hỏi duyệt LỖI: {e}", "duyet")
            except Exception:  # noqa: BLE001
                pass
    if gia in ("co", "khong", "het_gio"):
        chay()
        return {"hoi_duyet": kq.get("trang_thai") or kq.get("loi"), "tra_loi": kq.get("tra_loi"), **({"loi_duyet": kq["loi"]} if kq.get("loi") else {})}
    threading.Thread(target=chay, daemon=False, name="hoi_duyet").start()
    return {"hoi_duyet": f"Đang hỏi người dùng trên màn hình: CÓ = duyệt, KHÔNG = từ chối, không trả lời {_giay_hoi(giay)} giây = "
                         f"tự duyệt. Xem lại trạng thái sau {_giay_hoi(giay)} giây."}


def _hoi_duyet_bh(toi, x, tu_choi=False):
    pm = ", ".join(TEN_PM.get(t, t) for t in x.get("phan_mem") or []) or "mọi phần mềm"
    qt = "".join(f"\n  • {json.dumps(q, ensure_ascii=False)[:200]}" for q in (x.get("quy_tac") or [])[:5])
    nd = (f"AI ({TEN_PM.get(toi, toi)}) {'đề nghị TỪ CHỐI' if tu_choi else 'đề xuất'} bài học {x['id']} cho {pm}"
          f"{' – MST ' + x['mst'] if x.get('mst') else ''}:\n{x['noi_dung'][:900]}" + (f"\nQuy tắc:{qt}" if qt else "")
          + (f"\n(thay cho {x['thay_cho']})" if x.get("thay_cho") else ""))
    if tu_choi:
        def lam(ok, ai):
            if _tim_bh(x["id"])[1].get("muc") != "de_xuat":  # người dùng đã xử lý trong lúc hộp đang hỏi
                return _tim_bh(x["id"])[1]
            return tu_choi_bai_hoc(x["id"], "AI đề nghị từ chối" + (" – người dùng đồng ý" if ai == "nguoi_dung" else " – không trả lời"), ai) \
                if ok else _tim_bh(x["id"])[1]
        return hoi_duyet(nd, lam, "Từ chối bài học do AI đề nghị", nguon=toi, viec="từ chối")

    def lam(ok, ai):
        if _tim_bh(x["id"])[1].get("muc") != "de_xuat":  # người dùng đã duyệt/từ chối trong lúc hộp đang hỏi -> giữ quyết định đó
            return _tim_bh(x["id"])[1]
        return duyet_bai_hoc(x["id"], ai) if ok else tu_choi_bai_hoc(x["id"], "người dùng bấm KHÔNG", "nguoi_dung")
    return hoi_duyet(nd, lam, "Duyệt bài học AI đề xuất", nguon=toi)


# --- dạy MCP ---
def day_mcp(nguon, phan_mem, cong_cu, huong_dan, goc=None):
    """Công cụ MCP hay bị dùng sai/thiếu -> hướng dẫn mới (day_mcp/<phần mềm>.json|md); kèm mỗi lần gọi công cụ đó."""
    if not str(huong_dan or "").strip():
        raise ValueError("huong_dan trống")
    g = _goc_hoc(goc)
    _ghi_txt(_hp(g, "day_mcp", f"{phan_mem}.md"), f"\n## {cong_cu} · {_bay_gio()} · {nguon}\n{huong_dan.strip()}\n")
    ds = _doc(os.path.join(g, "hoc_tap", "day_mcp", f"{phan_mem}.json"), {}) or {}
    ds[cong_cu] = {"huong_dan": huong_dan.strip(), "luc": _bay_gio(), "tac_gia": nguon}
    _ghi(_hp(g, "day_mcp", f"{phan_mem}.json"), ds)
    if _rieng(g):
        if goc != CHUNG:
            _xep_hang("day_mcp", (nguon, phan_mem, cong_cu, huong_dan), {"goc": CHUNG})
    else:
        ghi_kien_thuc("0000000000", nguon, f"[Dạy MCP {phan_mem}.{cong_cu}] {huong_dan.strip()}", "day_mcp")
    return {"phan_mem": phan_mem, "cong_cu": cong_cu, "ok": True, **({"nao_rieng": True} if _rieng(g) else {})}


def huong_dan_mcp(phan_mem, cong_cu=None):
    ds = {}
    for g in reversed(_cac_goc()):  # não riêng trước, não chung đè sau cùng: thắng khi lệch
        ds.update(_doc(os.path.join(g, "hoc_tap", "day_mcp", f"{phan_mem}.json"), {}) or {})
    return ds.get(cong_cu) if cong_cu else ds


def kem_huong_dan(phan_mem, cong_cu, ket_qua):
    """Máy chủ MCP của phần mềm gọi sau mỗi công cụ: có hướng dẫn đã dạy thì kèm vào kết quả."""
    try:
        h = huong_dan_mcp(phan_mem, cong_cu)
    except OSError:
        h = None
    if h and isinstance(ket_qua, dict):
        ket_qua = {**ket_qua, "huong_dan_da_day": h["huong_dan"]}
    return ket_qua


# --- đồng bộ học tập từ não riêng lên não chung ---
def _dong_bo_hoc():
    r = nao_rieng()
    n = 0
    d = os.path.join(r, "hoc_tap", "quy_tac")
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        x = _doc(os.path.join(d, f)) if f.endswith(".json") else None
        if not x or not x.get("cho_dong_bo"):
            continue
        chung = _doc(_bh_p(_G(), x["id"]))
        if chung:  # bài có sẵn ở não chung: cộng dồn số lần, giữ mức cao hơn
            chung["so_lan_dung"] = int(chung.get("so_lan_dung", 0)) + int(x.get("them_dung", 0))
            chung["so_lan_sai"] = int(chung.get("so_lan_sai", 0)) + int(x.get("them_sai", 0))
            for k in ("het_hieu_luc", "duyet_boi", "duyet_luc", "ly_do_tu_choi"):
                if x.get(k) and not chung.get(k):
                    chung[k] = x[k]
            moi_xn = x.get("muc") in ("da_xac_nhan", "tu_choi") and chung.get("muc") == "de_xuat"
            if moi_xn:
                chung["muc"] = x["muc"]
            moi = chung
        else:
            moi_xn = x.get("muc") == "da_xac_nhan"
            moi = {k: v for k, v in x.items() if k not in ("cho_dong_bo", "them_dung", "them_sai", "la_ban_sao_chung")}
            if x.get("script"):
                nguon_sc = os.path.join(r, *x["script"].split("/"))
                if os.path.isfile(nguon_sc):
                    with open(nguon_sc, encoding="utf-8") as f2:
                        _ghi_txt(_hp(_G(), "script", os.path.basename(nguon_sc)), f2.read(), "w")
        _ghi(_hp(_G(), "quy_tac", f"{moi['id']}.json"), moi)
        if moi_xn and moi.get("muc") == "da_xac_nhan":
            _phat(moi, _G())
        _ghi(os.path.join(d, f), {**moi, "ban_sao": True})
        n += 1
    ds = _ds_th(r)
    if any(x.get("cho_dong_bo") for x in ds):
        chung = {x["id"]: x for x in _ds_th(_G())}
        for x in ds:
            if x.pop("cho_dong_bo", None):
                chung[x["id"]] = dict(x)
                n += 1
        _luu_th(_G(), list(chung.values()))
        _luu_th(r, ds)
    return n


def cua_so_bai_hoc(cha=None, phan_mem=None):
    """Cửa sổ nhỏ (tkinter) để NGƯỜI DÙNG duyệt / không duyệt bài học ngay trong phần mềm – dùng được cả khi không cài Quản gia."""
    import tkinter as tk
    from tkinter import messagebox, ttk
    w = tk.Toplevel(cha) if cha else tk.Tk()
    w.title("Bài học chờ duyệt" + (f" – {TEN_PM.get(phan_mem, phan_mem)}" if phan_mem else ""))
    w.geometry("900x420")
    cay = ttk.Treeview(w, columns=("id", "pm", "nd", "dung"), show="headings")
    for c, t, r in (("id", "Mã", 150), ("pm", "Phần mềm", 140), ("nd", "Nội dung", 500), ("dung", "Đúng", 60)):
        cay.heading(c, text=t)
        cay.column(c, width=r, anchor="w")
    cay.pack(fill="both", expand=True, padx=8, pady=8)

    def nap():
        cay.delete(*cay.get_children())
        for x in ds_bai_hoc("de_xuat", phan_mem):
            cay.insert("", "end", iid=x["id"], values=(x["id"], ", ".join(x.get("phan_mem") or []) or "chung",
                                                      x["noi_dung"][:200], x.get("so_lan_dung", 0)))

    def lam(ham):
        for i in cay.selection():
            try:
                ham(i)
            except Exception as e:
                messagebox.showerror("Bài học", str(e), parent=w)
        nap()
    h = tk.Frame(w)
    h.pack(fill="x", padx=8, pady=(0, 8))
    tk.Button(h, text="Duyệt (đã xác nhận)", command=lambda: lam(lambda i: duyet_bai_hoc(i, "nguoi_dung"))).pack(side="left")
    tk.Button(h, text="Không duyệt", command=lambda: lam(lambda i: tu_choi_bai_hoc(i, "người dùng không duyệt"))).pack(side="left",
                                                                                                                      padx=6)
    tk.Button(h, text="Tải lại", command=nap).pack(side="left")
    tk.Label(h, text="Bài AI đề xuất: hỏi 60 giây, không trả lời = tự duyệt. Bài đã xác nhận: phần mềm tự áp dụng.", fg="#555").pack(side="right")
    nap()
    return w


def hoi_nhau(toi, cau_hoi, mst=None, den=None):
    """Phần mềm hỏi các phần mềm khác: tìm trong kiến thức chung (công ty + 0000000000), bài học đã xác nhận, tri thức riêng
    của mình; chưa có -> gửi câu hỏi thành việc cho phần mềm 'den' (hoặc phần mềm phù hợp đã cài) – nó trả lời bằng xong_viec."""
    tu = [w for w in re.findall(r"\w{3,}", str(cau_hoi or "").lower())][:6]
    def khop(x):
        t = json.dumps(x, ensure_ascii=False).lower()
        return sum(w in t for w in tu) >= max(1, min(2, len(tu)))
    kt = [x for m in dict.fromkeys([mst, "0000000000"]) if m for x in doc_kien_thuc(m, n=500) if khop(x)]
    bh = [x for x in ds_bai_hoc("da_xac_nhan", mst=mst) if khop(x)]
    rg = [x for x in doc_rieng(mst or "", n=500) if khop(x)]
    if kt or bh or rg:
        return {"tra_loi_tu": "nao", "kien_thuc": kt[-10:], "bai_hoc": bh[:10], "tri_thuc_rieng": rg[-10:]}
    if not den:
        da_cai = [x["ten"] for x in (ds_phan_mem() if chung_san_sang() else []) if x.get("da_cai") and x["ten"] not in (toi, "quan-gia")]
        den = da_cai[0] if len(da_cai) == 1 else None
    if not den:
        return {"tra_loi_tu": None, "can_hoi_nguoi_dung": True, "goi_y": "chưa phần mềm nào biết – truyền den=<phần mềm> để hỏi, "
                "hoặc nhờ AI/người dùng rồi ghi_kien_thuc để phần mềm khác cùng biết"}
    v = giao_viec(toi, den, f"HỎI: {cau_hoi}", mst, {"loai": "hoi", "tra_loi_bang": "xong_viec ket_qua={tra_loi, can_cu}"})
    return {"tra_loi_tu": None, "da_hoi": den, "viec": v}


# ---------------- não riêng: mỗi phần mềm chạy độc lập, tư duy riêng ----------------
# Thứ tự đọc: não chung trước (bản chuẩn) -> não riêng (bản sao trên máy + điều phần mềm tự học) -> hỏi người dùng.
# Không cài Quản gia / hai phần mềm kia / thư mục chung không ghi được: phần mềm vẫn chạy đủ nghiệp vụ riêng; việc ghi lên
# não chung xếp vào hàng chờ của não riêng và tự đồng bộ khi não chung trở lại (dong_bo). Não chung thắng khi lệch.
TOI = os.environ.get("BO_NAO_TOI", "")


def nao_rieng(ten=None):
    d = os.environ.get("BO_NAO_RIENG") or os.path.join(_goc_rieng(), re.sub(r"[^\w\-]", "_", ten or TOI or "chung"))
    os.makedirs(d, exist_ok=True)
    if not os.path.isfile(os.path.join(d, "quy_tac_hoc_day.md")):
        _chep_quy_tac(d)
    return d


def _chep_quy_tac(d):
    """Não riêng giữ bản quy tắc học – dạy để phần mềm tự học, tự dạy khi chạy một mình."""
    try:
        _ghi_txt(os.path.join(d, "quy_tac_hoc_day.md"), "# Quy tắc học – dạy (bản trong não riêng)\n\n" +
                 "\n".join(re.split(r" (?=\(\d+\) )", QUY_TAC_HOC_DAY)) + "\n", "w")
    except OSError:
        pass


_SAN_SANG = {}


def chung_san_sang():
    """Não chung (thư mục chung) đọc/ghi được không. Nhớ kết quả 3 giây để không ghi file thử liên tục."""
    da = _SAN_SANG.get(_G())
    if da and time.time() - da[1] < 3:
        return da[0]
    try:
        os.makedirs(_G(), exist_ok=True)
        t = os.path.join(_G(), f".kiem_{os.getpid()}_{threading.get_ident()}")
        with open(t, "w") as f:
            f.write("1")
        os.remove(t)
        ok = True
    except OSError:
        ok = False
    _SAN_SANG[_G()] = (ok, time.time())
    return ok


def _sao_rieng(loai, khoa, du):
    try:
        p = os.path.join(nao_rieng(), "ban_sao", loai, re.sub(r"[^\w\-]", "_", str(khoa)) + ".json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"luc": _bay_gio(), "du_lieu": du}, f, ensure_ascii=False, default=str)
    except OSError:
        pass


def _ban_sao(loai, khoa):
    x = _doc(os.path.join(nao_rieng(), "ban_sao", loai, re.sub(r"[^\w\-]", "_", str(khoa)) + ".json"))
    return (x or {}).get("du_lieu")


def _xep_hang(ten_ham, a, kw):
    with open(os.path.join(nao_rieng(), "hang_cho.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"luc": _bay_gio(), "ham": ten_ham, "a": list(a), "kw": kw}, ensure_ascii=False, default=str) + "\n")


def hang_cho():
    try:
        with open(os.path.join(nao_rieng(), "hang_cho.jsonl"), encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    except (OSError, ValueError):
        return []


def dong_bo():
    """Đẩy hàng chờ của não riêng lên não chung (khi não chung trở lại). Trả số việc đã đẩy / còn lại."""
    ds = hang_cho()
    if not chung_san_sang():
        return {"da_dong_bo": 0, "con_cho": len(ds)}
    try:
        hoc = _dong_bo_hoc()
    except OSError:
        hoc = 0
    if not ds:
        return {"da_dong_bo": 0, "con_cho": 0, **({"hoc_tap": hoc} if hoc else {})}
    con = []
    for x in ds:
        try:
            getattr(globals()[x["ham"]], "__wrapped__", globals()[x["ham"]])(*x["a"], **x["kw"])
        except Exception:
            con.append(x)
    p = os.path.join(nao_rieng(), "hang_cho.jsonl")
    with open(p + ".moi", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(x, ensure_ascii=False, default=str) + "\n" for x in con)
    os.replace(p + ".moi", p)
    return {"da_dong_bo": len(ds) - len(con), "con_cho": len(con), **({"hoc_tap": hoc} if hoc else {})}


def _ben_vung(ham):
    """Ghi lên não chung lỗi (không có / không ghi được) -> xếp hàng chờ ở não riêng, phần mềm chạy tiếp bình thường."""
    def boc(*a, **kw):
        try:
            return ham(*a, **kw)
        except OSError as e:
            _xep_hang(ham.__name__, a, kw)
            return {"cho_dong_bo": True, "nao_rieng": nao_rieng(), "ly_do": f"não chung chưa ghi được ({e}) – đã lưu não riêng"}
    boc.__name__, boc.__doc__, boc.__wrapped__ = ham.__name__, ham.__doc__, ham
    return boc


cap_nhat_cong_ty = _ben_vung(cap_nhat_cong_ty)
ghi_kien_thuc = _ben_vung(ghi_kien_thuc)
giao_viec = _ben_vung(giao_viec)
ghi_nhat_ky = _ben_vung(ghi_nhat_ky)
_cong_ty_chung, _doc_kien_thuc_chung = cong_ty, doc_kien_thuc


def _goc_rieng():
    """Gốc các não riêng: <lưu trữ chung>\\NaoRieng (đã chọn lưu trữ, bản cài thật – tự chép từ chỗ cũ) hoặc %LOCALAPPDATA%\\BoNaoRieng."""
    e = os.environ.get("BO_NAO_RIENG_GOC")
    if e:
        return e
    cu = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "BoNaoRieng")
    try:
        return chuyen_vao_luu_tru(cu, THU_MUC_CON["nao_rieng"]) or cu
    except Exception:  # noqa: BLE001 – lưu trữ chung hỏng: não riêng chỗ cũ vẫn chạy
        return cu


def _cac_nao_rieng():
    """Não riêng của MỌI phần mềm trên máy (kể cả của mình) – để các phần mềm ngang hàng chia sẻ cho nhau."""
    g = _goc_rieng()
    ds = [os.path.join(g, x) for x in sorted(os.listdir(g))] if os.path.isdir(g) else []
    ds = [d for d in ds if os.path.isdir(d)]
    try:
        toi = nao_rieng()
        if os.path.normcase(os.path.abspath(toi)) not in [os.path.normcase(os.path.abspath(d)) for d in ds]:
            ds.append(toi)
    except OSError:
        pass
    return ds


def _the_ngang_hang(chi_hang_cho=False):
    """{mst: {"mst", "nguon": {phần mềm: {..., cap_nhat}}}} gộp từ bản sao + hàng chờ cap_nhat_cong_ty của mọi não riêng."""
    out = {}

    def them(m, nguon, du, luc):
        m = _mst(m)
        t = out.setdefault(m, {"mst": m, "nguon": {}})
        cu = t["nguon"].get(nguon) or {}
        if str(luc) >= str(cu.get("cap_nhat", "")):
            t["nguon"][nguon] = {**({k: v for k, v in cu.items() if k != "cap_nhat"} if nguon == NAO_CHUNG else {}),
                                 **_sach(du or {}), "cap_nhat": str(luc)}
    for d in _cac_nao_rieng():
        if not chi_hang_cho:
            bsd = os.path.join(d, "ban_sao", "cong_ty")
            for f in sorted(os.listdir(bsd)) if os.path.isdir(bsd) else []:
                du = (_doc(os.path.join(bsd, f)) or {}).get("du_lieu") if f.endswith(".json") and f != "_ds.json" else None
                if isinstance(du, dict) and du.get("mst"):
                    for n, v in (du.get("nguon") or {}).items():
                        them(du["mst"], n, {k: x for k, x in v.items() if k != "cap_nhat"}, v.get("cap_nhat", ""))
        try:
            with open(os.path.join(d, "hang_cho.jsonl"), encoding="utf-8") as fh:
                hc = [json.loads(x) for x in fh if x.strip()]
        except (OSError, ValueError):
            hc = []
        for x in hc:
            if x.get("ham") == "cap_nhat_cong_ty":
                ts = dict(zip(("mst", "nguon", "du_lieu"), x.get("a") or []))
                ts.update(x.get("kw") or {})
                if ts.get("mst") and ts.get("nguon"):
                    them(ts["mst"], ts["nguon"], ts.get("du_lieu"), x.get("luc", ""))
    return out


def cong_ty_ngang_hang(mst=None):
    """Thẻ công ty gộp từ não riêng của mọi phần mềm trên máy – các phần mềm chia sẻ thông tin công ty cho nhau
    cả khi không có Quản gia / mất não chung. Hồ sơ gốc (quan-gia) vẫn thắng khi lệch; không có mật khẩu."""
    ds = _the_ngang_hang()
    if not mst:
        return [{"mst": m, "ten": g.get("ten"), "phan_mem": sorted(t["nguon"])} for m, t in sorted(ds.items()) for g in [_gop_the(t)]]
    t = ds.get(_mst(mst))
    return _gop_the(t) if t else None


def cong_ty(mst=None):  # noqa: F811 – não chung trước; mất não chung thì gộp não riêng của mọi phần mềm (ngang hàng)
    try:
        kq = _cong_ty_chung(mst)
    except OSError:
        kq = None
    if kq:
        _sao_rieng("cong_ty", mst or "_ds", kq)
        if mst and isinstance(kq, dict):  # phần mềm khác còn thông tin chưa đồng bộ (hàng chờ) -> vẫn cho thấy, chỉ đọc
            try:
                cho = _the_ngang_hang(chi_hang_cho=True).get(_mst(mst))
            except OSError:
                cho = None
            moi = {n: v for n, v in ((cho or {}).get("nguon") or {}).items()
                   if str(v.get("cap_nhat", "")) > str((kq.get("nguon") or {}).get(n, {}).get("cap_nhat", ""))}
            if moi:
                kq = {**_gop_the({"mst": kq["mst"], "nguon": {**kq["nguon"], **moi}}), "cho_dong_bo_tu": sorted(moi)}
        return kq
    if not chung_san_sang():
        try:
            ng = cong_ty_ngang_hang(mst)
        except OSError:
            ng = None
        if ng:
            return {**ng, "tu_nao_rieng": True, "ngang_hang": True} if isinstance(ng, dict) else ng
    bs = _ban_sao("cong_ty", mst or "_ds")
    if bs is not None and not chung_san_sang():
        return {**bs, "tu_nao_rieng": True} if isinstance(bs, dict) else bs
    return kq


def doc_kien_thuc(mst, chu_de=None, tu_khoa=None, n=30):  # noqa: F811
    kq = _doc_kien_thuc_chung(mst, chu_de, tu_khoa, n)
    if kq or chung_san_sang():
        if kq and not (chu_de or tu_khoa):
            _sao_rieng("kien_thuc", mst, kq)
        return kq
    bs = _ban_sao("kien_thuc", mst) or []
    return [x for x in bs if (not chu_de or x.get("chu_de") == chu_de)
            and (not tu_khoa or str(tu_khoa).lower() in (x.get("noi_dung", "") + x.get("chu_de", "")).lower())][-int(n):]


def ghi_rieng(noi_dung, mst="", chu_de="", ten=None):
    """Tư duy riêng: điều chỉ phục vụ nghiệp vụ của phần mềm này (cách định dạng file, bước xử lý tạm…) – lưu não riêng."""
    dong = {"luc": _bay_gio(), "chu_de": chu_de, "noi_dung": str(noi_dung).strip()}
    p = os.path.join(nao_rieng(ten), "tri_thuc", (re.sub(r"[^\w\-]", "_", mst) if mst else "chung") + ".jsonl")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(dong, ensure_ascii=False) + "\n")
    return dong


def doc_rieng(mst="", chu_de=None, tu_khoa=None, n=30, ten=None):
    try:
        with open(os.path.join(nao_rieng(ten), "tri_thuc", (re.sub(r"[^\w\-]", "_", mst) if mst else "chung") + ".jsonl"),
                  encoding="utf-8") as f:
            ds = [json.loads(x) for x in f if x.strip()]
    except (OSError, ValueError):
        return []
    return [x for x in ds if (not chu_de or x.get("chu_de") == chu_de)
            and (not tu_khoa or str(tu_khoa).lower() in (x["noi_dung"] + x.get("chu_de", "")).lower())][-int(n):]


def tra_cuu(mst, truong=None, tu_khoa=None):
    """Thứ tự ưu tiên khi đọc: (1) não chung – bản chuẩn; (2) não riêng; (3) không có -> hỏi người dùng/tự xác định, rồi
    nếu phần mềm khác cũng cần thì đẩy lên não chung (ghi_cong_ty / ghi_kien_thuc)."""
    if truong:
        the = cong_ty(mst) or {}
        if the.get(truong) not in (None, ""):
            return {"gia_tri": the[truong], "nguon": "nao_rieng" if the.get("tu_nao_rieng") else "nao_chung",
                    "lech": [x for x in the.get("lech", []) if x["truong"] == truong]}
        r = doc_rieng(mst, chu_de=truong, n=1)
        if r:
            return {"gia_tri": r[-1]["noi_dung"], "nguon": "nao_rieng"}
        return {"gia_tri": None, "nguon": None, "can_hoi_nguoi_dung": True,
                "goi_y": "hỏi người dùng; nếu phần mềm khác cũng cần thì ghi_cong_ty lên não chung, không thì ghi_rieng"}
    chung, rieng = doc_kien_thuc(mst, tu_khoa=tu_khoa), doc_rieng(mst, tu_khoa=tu_khoa)
    return {"nao_chung": chung, "nao_rieng": rieng, "can_hoi_nguoi_dung": not (chung or rieng)}


def trang_thai_nao(ten=None):
    return {"nao_chung": _G(), "nao_chung_san_sang": chung_san_sang(), "nao_rieng": nao_rieng(ten), "hang_cho": len(hang_cho()),
            "quan_gia_da_cai": os.path.isfile(os.path.join(_G(), "phan_mem", "quan-gia.json")),
            "quy_tac_hoc_day": os.path.join(nao_rieng(ten), "quy_tac_hoc_day.md")}


_dang_ky_chung = dang_ky


def dang_ky(ten, *a, **kw):  # noqa: F811 – khai + đặt tên não riêng + đẩy hàng chờ
    global TOI
    TOI = TOI or ten
    _chep_quy_tac(nao_rieng(ten))
    try:
        _dang_ky_chung(ten, *a, **kw)
    except OSError as e:
        return {"cho_dong_bo": True, "ly_do": str(e)}
    try:
        return dong_bo()
    except OSError:
        return None


# ---------------- một công cụ MCP cho mọi phần mềm ----------------
MO_TA_CONG_CU = ("LIÊN THÔNG giữa các phần mềm (1 Bảng lương, 2 Kết nối Kế toán, 3 Phân tích thuế – tài chính – rủi ro) qua bộ não "
                 "chung (một thư mục). hanh_dong: phan_mem (phần mềm nào có, làm được gì) | goi (ten, cong_cu, tham_so: gọi thẳng "
                 "công cụ của phần mềm khác, vd ketnoi-ketoan so_sach / bang-luong tom_tat_bang_luong) | cong_ty (mst: thẻ công ty "
                 "gộp mọi phần mềm; không mst: danh sách) | ghi_cong_ty (mst, du_lieu) | kien_thuc (mst, chu_de, tu_khoa: sổ tay "
                 "kiến thức chung về công ty) | ghi_kien_thuc (mst, noi_dung, chu_de: điều đã kiểm chứng cần phần mềm khác biết, vd "
                 "lương tháng 10 đã hạch toán, rủi ro thuế phát hiện) | giao_viec (den, viec, mst, du_lieu) | viec (việc giao cho/từ "
                 "phần mềm này) | nhan_viec (id) | xong_viec (id, ket_qua | loi) | nhat_ky (mst: ai sửa gì, lúc nào) | ghi_nhat_ky "
                 "(noi_dung, mst) | ghi_chu_khach (mst, noi_dung, du_lieu: can_lam, han – MỌI ĐIỀU CẦN NOTE CHO KHÁCH khi làm việc: thiếu "
                 "chứng từ / hóa đơn, khách cần ký, nộp tiền, bổ sung hồ sơ, xác nhận số liệu… -> tự lưu vào phần mềm Quản lý công "
                 "việc, ghi chú của công ty) | bai_hoc (mst, tu_khoa: quy tắc Quản gia đã duyệt – có thì tự làm, không cần AI). Đầu phiên làm "
                 "việc với một công ty nên đọc kien_thuc, bai_hoc và viec. Thẻ công ty có 'lech' = phần mềm ghi khác hồ sơ gốc của "
                 "Quản gia: hồ sơ gốc thắng, báo người dùng, không tự ghi đè. NÃO RIÊNG (phần mềm chạy độc lập khi không có Quản "
                 "gia/phần mềm khác): tra_cuu (mst, ten=trường: não chung trước, não riêng sau, không có thì hỏi người dùng) | "
                 "ghi_rieng (noi_dung, mst, chu_de: điều chỉ phần mềm này cần) | nao_rieng (trạng thái, hàng chờ, tri thức riêng) | "
                 "dong_bo (đẩy hàng chờ lên não chung). HỌC – DẠY (chạy được cả khi chỉ có não riêng): quy_tac_hoc_day | tom_tat "
                 "(đọc trước) | truong_hop_la (noi_dung, mst, du_lieu) | ds_truong_hop_la | xu_ly_truong_hop_la (id, noi_dung=kết "
                 "luận) | ghi_hoc (mst, du_lieu: tinh_huong, cach_xu_ly, can_cu, ket_qua) | de_xuat_bai_hoc (noi_dung, mst, "
                 "du_lieu: phan_mem[], tinh_huong, can_cu, vi_du, script, ten_script, thay_cho, quy_tac=[{loai, khoa, gia_tri}] – PHẦN PHẦN MỀM TỰ LÀM THEO; Kết nối Kế toán chỉ áp dụng bài học CÓ quy_tac, vd {loai: dieu_kien, khoa: {nhom: [chi_nh], neu: [[dien_giai, chua, phi sms]]}, gia_tri: {thi: {TK: 6427}}}; bài chỉ có chữ thì phần mềm chỉ đọc) | bai_hoc_cho_duyet | "
                 "bao_ket_qua_bai_hoc (id, trang_thai=dung|sai) | day_mcp (ten=phần mềm, cong_cu, noi_dung) | huong_dan_mcp (ten, "
                 "cong_cu). NGANG HÀNG: hoi (noi_dung=câu hỏi, mst, den: hỏi phần mềm khác). DUYỆT: de_xuat_bai_hoc tự hiện hộp hỏi người dùng 60 giây (CÓ = duyệt, KHÔNG = từ chối, không trả lời = tự duyệt – người dùng đã giao quyền cho AI); duyet_bai_hoc / tu_choi_bai_hoc (id) cũng qua hộp hỏi đó. Không truyền mật khẩu. Ghi dữ liệu thật vẫn qua chạy "
                 "thử và xác nhận của phần mềm nhận. LƯU TRỮ CHUNG (4 phần mềm lưu vào MỘT thư mục người dùng chọn): luu_tru (mst: thư "
                 "mục công ty) | quet_luu_tru (mst, tu_khoa, du_lieu: loai cong_ty|sao_luu|phan_mem|nao, ngay, n – file mới trước; đọc "
                 "MUC_LUC.md trước) | thong_bao (noi_dung, du_lieu.muc thong_tin|canh_bao|loi|quan_trong: báo cả hệ thống) | ds_thong_bao | "
                 "tinh_trang_tab (ten, du_lieu.chi_loi: tab nào của phần mềm nào đang lỗi) | claude_dang_dung (cả 4 phần mềm dùng một tài "
                 "khoản Claude, mỗi lúc một việc). " + QUY_TAC_HOC_DAY)
THAM_SO = {k: {"type": t} for k, t in (("hanh_dong", "string"), ("ten", "string"), ("cong_cu", "string"), ("tham_so", "object"),
                                        ("mst", "string"), ("du_lieu", "object"), ("noi_dung", "string"), ("chu_de", "string"),
                                        ("tu_khoa", "string"), ("den", "string"), ("viec", "string"), ("id", "string"),
                                        ("ket_qua", "object"), ("loi", "string"), ("trang_thai", "string"))}


def lien_thong(toi, hanh_dong="phan_mem", ten=None, cong_cu=None, tham_so=None, mst=None, du_lieu=None, noi_dung=None,
               chu_de=None, tu_khoa=None, den=None, viec=None, id=None, ket_qua=None, loi=None, trang_thai=None):
    """toi = tên phần mềm đang gọi."""
    global TOI
    TOI = TOI or toi
    if hanh_dong == "phan_mem":
        return {"thu_muc_chung": _G(), "phan_mem": ds_phan_mem() if chung_san_sang() else [], "toi": toi, **trang_thai_nao(toi)}
    if hanh_dong == "nao_rieng":
        return {**trang_thai_nao(toi), "tri_thuc_rieng": doc_rieng(mst or "", chu_de, tu_khoa, ten=toi)}
    if hanh_dong == "ghi_rieng":
        return ghi_rieng(noi_dung, mst or "", chu_de or "", ten=toi)
    if hanh_dong == "dong_bo":
        return dong_bo()
    if hanh_dong == "tra_cuu":
        return tra_cuu(mst, (du_lieu or {}).get("truong") or ten, tu_khoa)
    if hanh_dong == "goi":
        if ten == toi:
            raise ValueError("công cụ của chính phần mềm này: gọi trực tiếp, không qua lien_thong")
        kq = goi(ten, cong_cu, tham_so)
        try:  # luật giao tiếp trực tiếp: kết quả trao đổi ghi về nhật ký để phần mềm thứ ba cũng biết
            ghi_nhat_ky(toi, f"gọi {ten}.{cong_cu}" + (" – LỖI" if kq.get("loi") else ""), "goi", mst or (tham_so or {}).get("mst"))
        except (OSError, AttributeError):
            pass
        return kq
    if hanh_dong == "nhat_ky":
        return doc_nhat_ky(mst=mst, nguon=ten)
    if hanh_dong == "ghi_nhat_ky":
        return ghi_nhat_ky(toi, noi_dung, chu_de or "", mst, du_lieu)
    if hanh_dong == "ghi_chu_khach":
        d = du_lieu or {}
        return ghi_chu_khach(toi, mst, noi_dung, d.get("can_lam", ""), d.get("han", ""), d)
    if hanh_dong == "bai_hoc":  # bài học đã xác nhận (quy tắc/script) – phần mềm tự làm không cần AI; mất não chung: bản sao
        return bai_hoc_da_xac_nhan(toi, mst, tu_khoa)
    dl = du_lieu or {}
    if hanh_dong == "quy_tac_hoc_day":
        return {"quy_tac": QUY_TAC_HOC_DAY, "tom_tat": tom_tat_hoc(30), **trang_thai_nao(toi)}
    if hanh_dong == "tom_tat":
        return tom_tat_hoc(dl.get("n"))
    if hanh_dong == "truong_hop_la":
        return them_truong_hop_la(toi, noi_dung or viec, mst or "", du_lieu)
    if hanh_dong == "ds_truong_hop_la":
        return ds_truong_hop_la(trang_thai != "tat_ca", ten)
    if hanh_dong == "xu_ly_truong_hop_la":
        return xu_ly_truong_hop_la(id, noi_dung, dl.get("bai_hoc", ""))
    if hanh_dong == "ghi_hoc":
        return ghi_hoc(dl.get("nguon") or toi, dl.get("tinh_huong") or noi_dung or "", dl.get("cach_xu_ly", ""),
                       dl.get("can_cu", ""), dl.get("ket_qua", ""), dl.get("trang_thai", "đã xử lý"), mst or "")
    if hanh_dong == "de_xuat_bai_hoc":
        x = de_xuat_bai_hoc(dl.get("tac_gia") or f"AI qua {toi}", noi_dung, dl.get("phan_mem") or [toi], mst or "",
                            dl.get("tinh_huong", ""), dl.get("can_cu", ""), dl.get("vi_du", ""), dl.get("script", ""),
                            dl.get("ten_script", ""), dl.get("thay_cho", ""), dl.get("quy_tac"))
        h = _hoi_duyet_bh(toi, x)
        return {**(_tim_bh(x["id"])[1] if h.get("tra_loi") else x), **h}
    if hanh_dong == "bai_hoc_cho_duyet":
        return ds_bai_hoc("de_xuat", ten or toi, mst, True, tu_khoa)
    if hanh_dong == "bao_ket_qua_bai_hoc":
        return bao_ket_qua_bai_hoc(id, str(trang_thai or dl.get("dung", "dung")).lower() not in ("sai", "false", "0"), toi)
    if hanh_dong == "day_mcp":
        return day_mcp(f"AI qua {toi}", ten or toi, cong_cu, noi_dung)
    if hanh_dong == "huong_dan_mcp":
        return huong_dan_mcp(ten or toi, cong_cu)
    if hanh_dong == "hoi":  # hỏi các phần mềm khác (ngang hàng, không cần Quản gia)
        return hoi_nhau(toi, noi_dung or viec, mst, den)
    if hanh_dong in ("duyet_bai_hoc", "tu_choi_bai_hoc"):  # AI được giao quyền – vẫn qua hộp hỏi người dùng 60 giây
        x = _tim_bh(id)[1]
        if x.get("muc") != "de_xuat":
            return {**x, "hoi_duyet": f"bài học đang ở mức {x.get('muc')} – không cần duyệt"}
        h = _hoi_duyet_bh(toi, x, hanh_dong == "tu_choi_bai_hoc")
        return {**(_tim_bh(id)[1] if h.get("tra_loi") else x), **h}
    if hanh_dong == "luu_tru":  # thư mục lưu trữ chung của 4 phần mềm (chỉ người dùng đổi được, trong phần mềm)
        return {**thong_tin_luu_tru(), **({"thu_muc_cong_ty": thu_muc_cong_ty(mst, tao=False)} if mst else {})}
    if hanh_dong == "quet_luu_tru":
        return quet_luu_tru(mst, tu_khoa, dl.get("loai"), dl.get("n", 300), dl.get("ngay"))
    if hanh_dong == "thong_bao":  # ghi thông báo chung cho mọi phần mềm
        return thong_bao(toi, noi_dung, dl.get("muc") or trang_thai or "thong_tin", dl.get("tab", ""), mst or "")
    if hanh_dong == "ds_thong_bao":
        return ds_thong_bao(dl.get("ngay", 7), dl.get("muc"), ten, dl.get("n", 100))
    if hanh_dong == "tinh_trang_tab":
        return tinh_trang_tab(ten, bool(dl.get("chi_loi")))
    if hanh_dong == "claude_dang_dung":
        return claude_dang_dung() or {"ranh": True}
    if hanh_dong == "cong_ty":
        return cong_ty(mst) or {"mst": mst, "chua_co": True}
    if hanh_dong == "ghi_cong_ty":
        return cap_nhat_cong_ty(mst, toi, du_lieu)
    if hanh_dong == "bai_chu":  # bài học đã duyệt chỉ có chữ -> AI viết lại kèm quy_tac để phần mềm tự làm
        return bai_chi_chu(ten or toi, mst)
    if hanh_dong == "kien_thuc":
        kq = doc_kien_thuc(mst, chu_de, tu_khoa)
        try:  # đầu phiên: nhắc AI viết lại bài học đã duyệt nhưng chỉ có chữ (phần mềm chưa tự làm được)
            bc = bai_chi_chu(toi, mst) if not chu_de and not tu_khoa else {"so": 0}
            if bc["so"]:
                kq = [*kq, {"chu_de": "nhac_viec", "tac_gia": "bo_nao_chung",
                            "noi_dung": f"{bc['so']} bài học đã duyệt cho {toi} chỉ có chữ – phần mềm KHÔNG tự làm theo. Gọi lien_thong "
                                        f"bai_chu để xem và viết lại kèm quy_tac (thay_cho=<id>).", "bai_hoc": [x["id"] for x in bc["bai_hoc"]]}]
        except Exception:  # noqa: BLE001 – nhắc là phụ
            pass
        return kq
    if hanh_dong == "ghi_kien_thuc":
        return ghi_kien_thuc(mst, toi, noi_dung, chu_de or "")
    if hanh_dong == "giao_viec":
        return giao_viec(toi, den, viec, mst, du_lieu)
    if hanh_dong == "viec":
        return {"giao_cho_toi": ds_viec(den=toi, trang_thai=trang_thai, mst=mst), "toi_da_giao": ds_viec(tu=toi, trang_thai=trang_thai, mst=mst)}
    if hanh_dong == "nhan_viec":
        return nhan_viec(id, toi)
    if hanh_dong == "xong_viec":
        return xong_viec(id, ket_qua, loi)
    raise ValueError("hanh_dong: phan_mem | goi | cong_ty | ghi_cong_ty | kien_thuc | ghi_kien_thuc | giao_viec | viec | nhan_viec | "
                     "xong_viec | nhat_ky | ghi_nhat_ky | bai_hoc | nao_rieng | ghi_rieng | dong_bo | tra_cuu | quy_tac_hoc_day | "
                     "tom_tat | truong_hop_la | ds_truong_hop_la | xu_ly_truong_hop_la | ghi_hoc | de_xuat_bai_hoc | "
                     "bai_hoc_cho_duyet | duyet_bai_hoc | tu_choi_bai_hoc | bao_ket_qua_bai_hoc | day_mcp | huong_dan_mcp | hoi | "
                     "luu_tru | quet_luu_tru | thong_bao | ds_thong_bao | tinh_trang_tab | claude_dang_dung")


if __name__ == "__main__":
    import sys
    import tempfile
    GOC = tempfile.mkdtemp()
    os.environ["BO_NAO_RIENG"] = tempfile.mkdtemp()  # không đụng não riêng thật của máy
    os.environ["BO_NAO_HOI_DUYET"] = "bo_qua"  # phần kiểm cũ: đề xuất để chờ duyệt; phần hỏi 60 giây kiểm riêng ở cuối
    dang_ky("ketnoi-ketoan", [sys.executable, "-c", "print(1)"], {"so_tay": "x"})
    assert "(12) CHẠY ĐỘC LẬP" in open(os.path.join(nao_rieng(), "quy_tac_hoc_day.md"), encoding="utf-8").read()
    assert [x["ten"] for x in ds_phan_mem() if x["da_cai"]] == ["ketnoi-ketoan"] and len(ds_phan_mem()) == 3
    cap_nhat_cong_ty("0109947416", "bang-luong", {"ten": "CTY A", "vung": "I", "mat_khau": "x", "etax_mk": "y"})
    t = cap_nhat_cong_ty("0109947416", "ketnoi-ketoan", {"ten": "CÔNG TY A", "sql_db": "A_2026"})
    assert t["ten"] == "CÔNG TY A" and t["vung"] == "I" and "mat_khau" not in str(t) and "etax_mk" not in str(t), t
    assert cong_ty()[0]["phan_mem"] == ["bang-luong", "ketnoi-ketoan"]
    ghi_kien_thuc("0109947416", "bang-luong", "Lương T10 đã ghi MISA", "luong")
    assert doc_kien_thuc("0109947416", tu_khoa="t10")[0]["nguon"] == "bang-luong"
    v = lien_thong("bang-luong", "giao_viec", den="ketnoi-ketoan", viec="hạch toán lương T10", mst="0109947416")
    assert lien_thong("ketnoi-ketoan", "viec")["giao_cho_toi"][0]["id"] == v["id"]
    lien_thong("ketnoi-ketoan", "nhan_viec", id=v["id"])
    assert lien_thong("ketnoi-ketoan", "xong_viec", id=v["id"], ket_qua={"so_ct": 3})["trang_thai"] == "xong"
    # goi: máy chủ MCP giả trả lời initialize + tools/call
    gia = ("import sys,json\nfor l in sys.stdin:\n m=json.loads(l)\n if 'id' not in m: continue\n"
           " r={'content':[{'type':'text','text':json.dumps({'nhan':m['params'].get('arguments')})}]} if m['method']=='tools/call' else {}\n"
           " print(json.dumps({'jsonrpc':'2.0','id':m['id'],'result':r}),flush=True)\n")
    gia = gia.replace("'nhan':m['params'].get('arguments')", "'nhan':m['params'].get('arguments'),'env':__import__('os').environ.get('BL_X')")
    dang_ky("bang-luong", [sys.executable, "-c", gia], {"tom_tat_bang_luong": "x"}, env={"BL_X": "1", "api_key": "bi_mat"})
    assert "bi_mat" not in open(os.path.join(_G(), "phan_mem", "bang-luong.json"), encoding="utf-8").read()
    assert goi("bang-luong", "tom_tat_bang_luong", {"mst": "1"})["ket_qua"] == {"nhan": {"mst": "1"}, "env": "1"}
    lien_thong("ketnoi-ketoan", "goi", ten="bang-luong", cong_cu="tom_tat_bang_luong", tham_so={"mst": "1"})
    assert any("tom_tat_bang_luong" in x["noi_dung"] for x in doc_nhat_ky()), "goi phải ghi nhật ký"
    # hồ sơ gốc Quản gia thắng, chỗ lệch được báo
    cap_nhat_cong_ty("0109947416", "quan-gia", {"ten": "CÔNG TY A (chuẩn)", "dia_chi": "Hà Nội"})
    cap_nhat_cong_ty("0109947416", "ketnoi-ketoan", {"ten": "CTY A sai", "sql_db": "A_2026"})
    t = cong_ty("0109947416")
    assert t["ten"] == "CÔNG TY A (chuẩn)" and t["sql_db"] == "A_2026" and {x["phan_mem"] for x in t["lech"]} == {"ketnoi-ketoan", "bang-luong"}, t
    dang_ky("bang-luong", [sys.executable], {"x": "y"}, ban_quyen={"loai": "dung_thu", "con_ngay": 3, "seri": "BI_MAT"})
    assert ds_phan_mem() and "BI_MAT" not in json.dumps(ds_phan_mem()) and \
        [x for x in ds_phan_mem() if x["ten"] == "bang-luong"][0]["ban_quyen"]["con_ngay"] == 3
    os.makedirs(os.path.join(_G(), "hoc_tap", "quy_tac"))
    _ghi(os.path.join(_G(), "hoc_tap", "quy_tac", "q1.json"), {"id": "q1", "muc": "da_xac_nhan", "noi_dung": "NCC X -> 6422"})
    _ghi(os.path.join(_G(), "hoc_tap", "quy_tac", "q2.json"), {"id": "q2", "muc": "de_xuat", "noi_dung": "chưa duyệt"})
    assert [x["id"] for x in lien_thong("bang-luong", "bai_hoc")] == ["q1"]
    # HỌC – DẠY khi có não chung: đề xuất -> đúng 3 lần -> tự xác nhận -> phát + tóm tắt + bản sao não riêng
    b = lien_thong("bang-luong", "de_xuat_bai_hoc", noi_dung="Phụ cấp ăn ca ≤ 730k không tính TNCN", mst="0109947416",
                   du_lieu={"tinh_huong": "phụ cấp ăn ca", "can_cu": "TT 111/2013", "phan_mem": ["bang-luong", "phan-tich-rui-ro"]})
    assert b["muc"] == "de_xuat" and not b.get("nao_rieng") and lien_thong("bang-luong", "bai_hoc_cho_duyet")[0]["id"] == b["id"]
    for _ in range(3):
        kq = lien_thong("bang-luong", "bao_ket_qua_bai_hoc", id=b["id"], trang_thai="dung")
    assert kq["muc"] == "da_xac_nhan" and kq["duyet_boi"] == "tu_dong", kq
    assert b["id"] in lien_thong("phan-tich-rui-ro", "tom_tat") and doc_kien_thuc("0109947416", chu_de="bai_hoc")
    assert b["id"] in [x["id"] for x in lien_thong("phan-tich-rui-ro", "bai_hoc")]
    th = lien_thong("ketnoi-ketoan", "truong_hop_la", noi_dung="hóa đơn ngoại tệ không có tỷ giá", mst="0109947416")
    assert lien_thong("ketnoi-ketoan", "ds_truong_hop_la")[0]["id"] == th["id"]
    lien_thong("ketnoi-ketoan", "xu_ly_truong_hop_la", id=th["id"], noi_dung="lấy tỷ giá NHNN ngày hóa đơn")
    assert not lien_thong("ketnoi-ketoan", "ds_truong_hop_la")
    lien_thong("ketnoi-ketoan", "day_mcp", cong_cu="so_sach", noi_dung="luôn truyền mst")
    assert lien_thong("quan-gia", "huong_dan_mcp", ten="ketnoi-ketoan", cong_cu="so_sach")["huong_dan"] == "luôn truyền mst"
    assert kem_huong_dan("ketnoi-ketoan", "so_sach", {"ok": 1})["huong_dan_da_day"] == "luôn truyền mst"
    assert "QUY TẮC HỌC" in lien_thong("bang-luong", "quy_tac_hoc_day")["quy_tac"] and "(12)" in MO_TA_CONG_CU
    # não riêng: không có não chung vẫn chạy, ghi xếp hàng, có lại thì đồng bộ
    assert tra_cuu("0109947416", "ten")["nguon"] == "nao_chung"
    goc_that = _G()
    GOC = os.path.join(tempfile.mkdtemp(), "la_file")
    open(_G(), "w").close()  # thư mục chung hỏng/không ghi được
    assert not chung_san_sang()
    assert cong_ty("0109947416")["tu_nao_rieng"] and tra_cuu("0109947416", "ten")["nguon"] == "nao_rieng"
    assert ghi_kien_thuc("0109947416", "bang-luong", "ghi lúc mất não chung", "x")["cho_dong_bo"]
    assert lien_thong("bang-luong", "ghi_rieng", noi_dung="file chấm công cột 3 là mã NV", chu_de="dinh_dang")["chu_de"] == "dinh_dang"
    assert lien_thong("bang-luong", "nao_rieng")["hang_cho"] == 1
    # HỌC – DẠY CHỈ VỚI NÃO RIÊNG: bài học cũ vẫn dùng được (bản sao); đề xuất, trường hợp lạ, nhật ký, dạy MCP, tự xác nhận,
    # người dùng duyệt trong phần mềm – tất cả ghi não riêng
    assert b["id"] in [x["id"] for x in lien_thong("bang-luong", "bai_hoc")], "bài đã xác nhận phải còn trong não riêng"
    r1 = lien_thong("bang-luong", "de_xuat_bai_hoc", noi_dung="NV thử việc < 3 tháng khấu trừ 10%", du_lieu={"script": "print(1)"})
    r2 = lien_thong("bang-luong", "de_xuat_bai_hoc", noi_dung="Ngày lễ 2/9 nghỉ 2 ngày")
    assert r1["nao_rieng"] and os.path.isfile(os.path.join(nao_rieng(), "hoc_tap", "script", f"{r1['id']}.py"))
    for _ in range(3):
        lien_thong("bang-luong", "bao_ket_qua_bai_hoc", id=r1["id"], trang_thai="dung")
    assert r1["id"] in [x["id"] for x in lien_thong("bang-luong", "bai_hoc")], "tự xác nhận ngay ở não riêng"
    duyet_bai_hoc(r2["id"])  # người dùng bấm Duyệt trong cửa sổ bài học của phần mềm
    lien_thong("bang-luong", "bao_ket_qua_bai_hoc", id=b["id"], trang_thai="dung")  # bài của não chung, đếm thêm ở não riêng
    th2 = lien_thong("bang-luong", "truong_hop_la", noi_dung="bảng chấm công mẫu lạ")
    lien_thong("bang-luong", "day_mcp", cong_cu="tom_tat_bang_luong", noi_dung="truyền thang dạng MM/YYYY")
    assert lien_thong("bang-luong", "huong_dan_mcp", cong_cu="tom_tat_bang_luong")["huong_dan"].startswith("truyền")
    assert r2["id"] in lien_thong("bang-luong", "tom_tat") and lien_thong("bang-luong", "ds_truong_hop_la")[0]["id"] == th2["id"]
    GOC = goc_that
    kq = dong_bo()
    assert kq["con_cho"] == 0 and kq["da_dong_bo"] >= 1 and kq["hoc_tap"] >= 4, kq
    assert {r1["id"], r2["id"]} <= {x["id"] for x in ds_bai_hoc("da_xac_nhan")} and \
        os.path.isfile(os.path.join(_G(), "hoc_tap", "script", f"{r1['id']}.py"))
    assert _doc(_bh_p(_G(), b["id"]))["so_lan_dung"] == 4, "đếm ở não riêng cộng dồn lên não chung"
    assert th2["id"] in [x["id"] for x in _ds_th(_G())] and huong_dan_mcp("bang-luong", "tom_tat_bang_luong")
    assert r2["id"] in open(os.path.join(_G(), "hoc_tap", "tom_tat.md"), encoding="utf-8").read()
    assert dong_bo()["con_cho"] == 0 and not dong_bo().get("hoc_tap"), "đồng bộ lần hai không lặp"
    assert doc_kien_thuc("0109947416", tu_khoa="mất não chung")
    assert tra_cuu("0109947416", "dinh_dang")["can_hoi_nguoi_dung"] and doc_rieng(chu_de="dinh_dang")
    try:
        goi("bang-luong", "xoa_het")
        raise AssertionError("phải chặn công cụ không có")
    except ValueError:
        pass
    # NGANG HÀNG: não chung mới, KHÔNG có Quản gia – 3 phần mềm tự giao lưu, học hỏi, chia sẻ
    GOC = tempfile.mkdtemp()
    os.environ["BO_NAO_RIENG"] = tempfile.mkdtemp()
    for t in ("ketnoi-ketoan", "bang-luong", "phan-tich-rui-ro"):
        dang_ky(t, [sys.executable, "-c", gia], {"x": "y"})
    assert not os.path.isfile(os.path.join(_G(), "phan_mem", "quan-gia.json")) and not trang_thai_nao()["quan_gia_da_cai"]
    lien_thong("ketnoi-ketoan", "ghi_cong_ty", mst="0101010101", du_lieu={"ten": "CTY NGANG HANG", "ky_gtgt": "quy"})
    assert lien_thong("bang-luong", "cong_ty", mst="0101010101")["ky_gtgt"] == "quy", "chia sẻ thẻ công ty"
    lien_thong("bang-luong", "ghi_kien_thuc", mst="0101010101", noi_dung="Lương tháng 11 đã chốt 250 triệu", chu_de="luong")
    kq = lien_thong("phan-tich-rui-ro", "hoi", noi_dung="lương tháng 11 bao nhiêu", mst="0101010101")
    assert kq["tra_loi_tu"] == "nao" and "250" in kq["kien_thuc"][0]["noi_dung"], kq
    kq = lien_thong("phan-tich-rui-ro", "hoi", noi_dung="tỷ lệ khấu hao xe tải", mst="0101010101", den="ketnoi-ketoan")
    v = kq["viec"]
    assert kq["da_hoi"] == "ketnoi-ketoan" and lien_thong("ketnoi-ketoan", "viec")["giao_cho_toi"][0]["id"] == v["id"]
    lien_thong("ketnoi-ketoan", "xong_viec", id=v["id"], ket_qua={"tra_loi": "10 năm", "can_cu": "TT 45/2013"})
    assert lien_thong("phan-tich-rui-ro", "viec")["toi_da_giao"][0]["ket_qua"]["tra_loi"] == "10 năm", "nhận câu trả lời"
    b = lien_thong("ketnoi-ketoan", "de_xuat_bai_hoc", noi_dung="Hóa đơn tiền điện -> 6427",
                   du_lieu={"phan_mem": ["ketnoi-ketoan", "phan-tich-rui-ro"]})
    for _ in range(3):
        lien_thong("ketnoi-ketoan", "bao_ket_qua_bai_hoc", id=b["id"], trang_thai="dung")
    assert b["id"] in [x["id"] for x in lien_thong("phan-tich-rui-ro", "bai_hoc")], "phần mềm dạy nhau không cần Quản gia"
    assert b["id"] not in [x["id"] for x in lien_thong("bang-luong", "bai_hoc")], "bài không liên quan thì không phát"
    k = lien_thong("ketnoi-ketoan", "giao_viec", den="phan-tich-rui-ro", viec="kiểm tra chéo: tờ khai GTGT Q4", mst="0101010101")
    assert lien_thong("phan-tich-rui-ro", "viec")["giao_cho_toi"][0]["id"] == k["id"], "nhờ kiểm tra chéo ngang hàng"
    assert lien_thong("bang-luong", "goi", ten="ketnoi-ketoan", cong_cu="x", tham_so={"mst": "1"})["ket_qua"]["nhan"] == {"mst": "1"}
    assert "(13) NGANG HÀNG" in MO_TA_CONG_CU
    # NGANG HÀNG KHI MẤT NÃO CHUNG: thông tin công ty chia sẻ qua não riêng của mọi phần mềm trên máy
    gr = tempfile.mkdtemp()
    os.environ["BO_NAO_RIENG_GOC"] = gr
    GOC = os.path.join(tempfile.mkdtemp(), "khong_co", "nao_chung")
    open(os.path.dirname(os.path.dirname(_G())) + os.sep + "khong_co", "w").close()  # não chung không tạo được
    for t, du in (("ketnoi-ketoan", {"ten": "CTY NH", "dia_chi": "HN", "mat_khau": "x"}), ("bang-luong", {"so_nv": 9})):
        os.environ["BO_NAO_RIENG"] = os.path.join(gr, t)
        assert cap_nhat_cong_ty("0202020202", t, du)["cho_dong_bo"], "mất não chung -> hàng chờ não riêng"
    os.environ["BO_NAO_RIENG"] = os.path.join(gr, "phan-tich-rui-ro")
    c = cong_ty("0202020202")
    assert c and c["ten"] == "CTY NH" and c["so_nv"] == 9 and c.get("ngang_hang") and "mat_khau" not in json.dumps(c), c
    assert [x["mst"] for x in lien_thong("phan-tich-rui-ro", "cong_ty")] == ["0202020202"], "danh sách công ty ngang hàng"
    _b1 = de_xuat_bai_hoc("AI", "Luôn kiểm tra hợp đồng lao động trước khi tính lương", ["bang-luong"], "0109947416")
    assert "bang-luong" in _b1.get("luu_y", "")
    duyet_bai_hoc(_b1["id"], "nguoi_dung")
    _bc = bai_chi_chu("bang-luong", "0109947416")
    assert _b1["id"] in [x["id"] for x in _bc["bai_hoc"]] and _bc["dinh_dang"], _bc
    _kt = lien_thong("bang-luong", "kien_thuc", mst="0109947416")
    assert _kt and _kt[-1].get("chu_de") == "nhac_viec", _kt
    _b2 = de_xuat_bai_hoc("AI", "Lương tối thiểu vùng 1", ["bang-luong"], "0109947416",
                          quy_tac=[{"loai": "quy_dinh", "khoa": {"ma": "LTTV1"}, "gia_tri": {"gia_tri": 1}}])
    _da = set()
    assert nhap_quy_tac("bang-luong", "0109947416", _da, lambda q, k, b: k)["them"] == []  # chưa duyệt
    duyet_bai_hoc(_b2["id"], "nguoi_dung")
    _r = nhap_quy_tac("bang-luong", "0109947416", _da, lambda q, k, b: k)
    assert _r["them"] == [f"{_b2['id']}#0"] and _b1["id"] in _r["chi_chu"], _r
    _da.update(_r["them"])
    _b3 = de_xuat_bai_hoc("AI", "LTTV1 mới", ["bang-luong"], "0109947416", thay_cho=_b2["id"],
                          quy_tac=[{"loai": "quy_dinh", "khoa": {"ma": "LTTV1"}, "gia_tri": {"gia_tri": 2}}])
    duyet_bai_hoc(_b3["id"], "nguoi_dung")
    _go = []
    _r = nhap_quy_tac("bang-luong", "0109947416", _da, lambda q, k, b: k, _go.append)
    assert _go == [f"{_b2['id']}#0"] and _r["them"] == [f"{_b3['id']}#0"], (_r, _go)
    # AI hỏi duyệt 60 giây: CÓ -> duyệt, KHÔNG -> từ chối, không trả lời -> tự duyệt (ai_het_gio); AI gọi duyet_bai_hoc cũng hỏi
    for _tl, _muc, _boi in (("co", "da_xac_nhan", "nguoi_dung"), ("khong", "tu_choi", None), ("het_gio", "da_xac_nhan", AI_HET_GIO)):
        os.environ["BO_NAO_HOI_DUYET"] = _tl
        _x = lien_thong("bang-luong", "de_xuat_bai_hoc", noi_dung=f"thử hỏi {_tl}", mst="0109947416")
        assert _x["muc"] == _muc and _x.get("tra_loi") == _tl and (_boi is None or _x["duyet_boi"] == _boi), _x
    os.environ["BO_NAO_HOI_DUYET"] = "bo_qua"
    _x = lien_thong("bang-luong", "de_xuat_bai_hoc", noi_dung="thử AI tự gọi duyệt", mst="0109947416")
    assert _x["muc"] == "de_xuat"
    os.environ["BO_NAO_HOI_DUYET"] = "het_gio"
    assert lien_thong("bang-luong", "duyet_bai_hoc", id=_x["id"])["duyet_boi"] == AI_HET_GIO
    _y = de_xuat_bai_hoc("AI", "thử AI đề nghị từ chối", ["bang-luong"])
    assert lien_thong("bang-luong", "tu_choi_bai_hoc", id=_y["id"])["muc"] == "tu_choi"
    _z = de_xuat_bai_hoc("AI", "người dùng từ chối trong lúc hộp đang hỏi", ["bang-luong"])
    tu_choi_bai_hoc(_z["id"], "tự từ chối")
    assert _hoi_duyet_bh("bang-luong", _z) and _tim_bh(_z["id"])[1]["muc"] == "tu_choi", "hết giờ không được duyệt đè"
    os.environ["BO_NAO_HOI_DUYET"] = "khong"
    _y = de_xuat_bai_hoc("AI", "thử AI đề nghị từ chối – người dùng KHÔNG", ["bang-luong"])
    assert lien_thong("bang-luong", "tu_choi_bai_hoc", id=_y["id"])["muc"] == "de_xuat"
    # bài có script: không gắn nhãn "chỉ có chữ"; phần mềm duyệt/tắt script trong chính nó -> não chung theo (11/12/2026)
    os.environ["BO_NAO_HOI_DUYET"] = "bo_qua"
    _s1 = de_xuat_bai_hoc("AI", "[tab 1009] script thử", ["phan-tich-rui-ro"], script="def chay(*a): return {}", ten_script="1009_aa11.py")
    _s2 = de_xuat_bai_hoc("AI", "[tab 1009] script thử 2", ["phan-tich-rui-ro"], script="def chay(*a): return {}", ten_script="1009_bb22.py")
    assert "luu_y" not in _s1 and "luu_y" in de_xuat_bai_hoc("AI", "chỉ chữ", ["phan-tich-rui-ro"]), _s1
    assert dong_bo_script("phan-tich-rui-ro", "1009_aa11.py", True, AI_HET_GIO)["muc"] == "da_xac_nhan"
    assert dong_bo_script("phan-tich-rui-ro", "hoc_tap/script/1009_bb22.py", False)["muc"] == "tu_choi"
    assert dong_bo_script("phan-tich-rui-ro", "1009_aa11.py", True) is None  # đã xử lý -> không làm lại
    print("OK bo_nao_chung")


# ---------------- nguồn cập nhật chung (một thư mục cho cả 4 phần mềm) ----------------
# Bố cục: <nguồn>\<tên phần mềm>\cap_nhat.json + bộ cài .exe (bản tin có chữ ký Ed25519 của chủ phần mềm).
# Thư mục có thể là OneDrive / ổ mạng LAN; phần mềm nào chưa đặt link riêng thì dùng nguồn chung này.
def nguon_cap_nhat(ten=None):
    """-> thư mục nguồn cập nhật chung (ten=None) hoặc thư mục của một phần mềm; '' nếu chưa đặt."""
    d = ((_doc(os.path.join(_G(), "cau_hinh.json"), {}) or {}).get("nguon_cap_nhat") or "").strip()
    return os.path.join(d, ten) if d and ten else d


def dat_nguon_cap_nhat(thu_muc):
    p = os.path.join(_G(), "cau_hinh.json")
    c = _doc(p, {}) or {}
    c["nguon_cap_nhat"] = (thu_muc or "").strip()
    _ghi(p, c)
    return c["nguon_cap_nhat"]


def tep_cuc_bo(link, goc=None, ten_file="cap_nhat.json"):
    """link là đường dẫn trên máy / mạng LAN (không phải http) -> đường dẫn file có thật, không thì None.
    Thư mục -> <thư mục>\\cap_nhat.json; tên tương đối (link bộ cài trong bản tin) -> tính từ thư mục goc của bản tin."""
    link = (link or "").strip().strip('"')
    if not link or "://" in link:
        return None
    if not os.path.isabs(link) and not link.startswith("\\\\"):
        if not goc:
            return None
        link = os.path.join(goc, link)
    if os.path.isdir(link):
        link = os.path.join(link, ten_file)
    return link if os.path.isfile(link) else None


# ---------------- lỗi tập trung (Quản gia hiện "Lỗi 7 ngày qua") ----------------
def ghi_loi(ten, noi_dung, chi_tiet=""):
    """Phần mềm ghi lỗi của mình vào não chung (loi/<tháng>.jsonl). Lỗi trùng (cùng phần mềm + dòng đầu) trong ngày chỉ đếm."""
    try:
        thang = datetime.now().strftime("%Y-%m")
        d = os.path.join(_G(), "loi")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, f"{thang}.jsonl")
        khoa = f"{ten}|{str(noi_dung).strip().splitlines()[0][:200] if str(noi_dung).strip() else ''}"
        ngay = datetime.now().strftime("%Y-%m-%d")
        dong = []
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                dong = [json.loads(x) for x in f if x.strip()]
        for x in dong:
            if x.get("khoa") == khoa and x.get("ngay") == ngay:
                x["so_lan"] = x.get("so_lan", 1) + 1
                x["lan_cuoi"] = _bay_gio()
                break
        else:
            dong.append({"khoa": khoa, "ngay": ngay, "phan_mem": ten, "loi": str(noi_dung)[:500], "chi_tiet": str(chi_tiet)[-1500:],
                         "so_lan": 1, "lan_dau": _bay_gio(), "lan_cuoi": _bay_gio()})
        tmp = p + f".{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in dong[-2000:]))
        os.replace(tmp, p)
        return True
    except Exception:  # noqa: BLE001 – ghi lỗi không bao giờ được làm hỏng phần mềm
        return False


def ds_loi(ngay=7, ten=None):
    """Lỗi trong <ngay> ngày gần nhất, mới trước; ten: lọc theo phần mềm."""
    tu = (datetime.now() - timedelta(days=ngay)).strftime("%Y-%m-%d")
    out = []
    d = os.path.join(_G(), "loi")
    for f in sorted(glob.glob(os.path.join(d, "*.jsonl")))[-2:]:
        with open(f, encoding="utf-8") as fh:
            for x in fh:
                try:
                    x = json.loads(x)
                except ValueError:
                    continue
                if x.get("ngay", "") >= tu and (not ten or x.get("phan_mem") == ten):
                    out.append(x)
    return sorted(out, key=lambda x: x.get("lan_cuoi", ""), reverse=True)


# =====================================================================================================================
# THƯ MỤC LƯU TRỮ CHUNG (16/12/2026) – 4 phần mềm lưu vào MỘT thư mục do người dùng chọn. Đổi ở một phần mềm -> mọi phần
# mềm khác tự theo (một file con trỏ chung, đọc lại mỗi 2 giây). AI / MCP / phần mềm quét được mọi thứ ở đó (MUC_LUC.md).
#   <lưu trữ>\BoNaoChung\              não chung (trước ở %ProgramData%\BoNaoChung – tự chép sang khi đặt)
#   <lưu trữ>\CongTy\<MST>\            thư mục công ty mặc định (đầu vào + kết quả của Kế toán, Phân tích, Bảng lương)
#   <lưu trữ>\SaoLuu\<phần mềm>\       file .zip sao lưu toàn bộ dữ liệu (xuat_zip) – chép sang máy mới rồi nhap_zip
#   <lưu trữ>\PhanMem\<phần mềm>\      dữ liệu riêng phần mềm muốn để chung (vd bảng lương xuất Excel hằng tháng)
#   <lưu trữ>\MUC_LUC.md, MUC_LUC.json mục lục cho AI/MCP đọc trước khi quét
# =====================================================================================================================
THU_MUC_CON = {"nao": TEN_NAO, "cong_ty": "CongTy", "sao_luu": "SaoLuu", "phan_mem": "PhanMem", "nao_rieng": "NaoRieng"}
# Bản cài THẬT mới chuyển dữ liệu vào lưu trữ chung (exe đóng gói; Bảng lương chạy python trong thư mục cài tự đặt True).
# Chạy từ mã nguồn / thư mục tạm không chuyển – tránh trộn dữ liệu thử vào dữ liệu thật. Phép thử: đặt BO_LUU_TRU_TRO.
import sys as _sys
BAN_THAT = bool(getattr(_sys, "frozen", False))
_DA_CHUYEN = {}
F_CHUYEN = "_CHUYEN_TU.json"
F_DA_CHUYEN = "_DA_CHUYEN_SANG.txt"
_BO_LUON = re.compile(r"(\.bak[^\\/]*|\.tmp|\.log|\.lock)$|^\.kiem|^__pycache__$|^" + re.escape(F_CHUYEN) + "$|^" + re.escape(F_DA_CHUYEN) + "$", re.I)


def _duoc_chuyen(cu):
    """Chỉ bản cài thật chuyển dữ liệu thật. Đang thử (BO_LUU_TRU_TRO): CHỈ chuyển dữ liệu nằm trong thư mục tạm – không bao giờ
    chép/ghi chú vào thư mục thật của máy (vd %LOCALAPPDATA%\\BoNaoRieng, du_lieu của mã nguồn)."""
    import tempfile
    t = os.path.normcase(os.path.abspath(tempfile.gettempdir()))
    o_tam = os.path.normcase(os.path.abspath(cu)).startswith(t)
    if os.environ.get("BO_LUU_TRU_TRO"):
        return o_tam
    return BAN_THAT and not o_tam


def _khop(ten, mau):
    import fnmatch
    return any(fnmatch.fnmatch(ten.lower(), m.lower()) for m in mau)


def _ds_mst_tep(p):
    """Tệp JSON danh sách công ty ([{mst…}…]) -> tập MST thật (bỏ công ty mẫu 0000000000); không phải -> None."""
    if not p.lower().endswith(".json") or os.path.getsize(p) > 20 * 1024 * 1024:
        return None
    try:
        with open(p, encoding="utf-8-sig") as h:
            d = json.load(h)
    except (OSError, ValueError):
        return None
    if not isinstance(d, list) or not d or not all(isinstance(x, dict) and "mst" in x for x in d):
        return None
    return {str(x.get("mst")) for x in d} - {"0000000000", ""}


def _mat_cong_ty(nguon, dich):
    """Chép `nguon` đè `dich` có làm MẤT công ty không (danh sách mới thiếu MST mà bản đang có) – vd phần mềm tạm không thấy thư mục
    lưu trữ chung, ghi danh sách chỉ có 'Công ty mẫu' vào chỗ cũ. Mất -> True (không chép)."""
    a, b = _ds_mst_tep(nguon), _ds_mst_tep(dich)
    return a is not None and b is not None and bool(b - a)


def _chuyen(cu, moi, chi=None, bo=()):
    """Chép dữ liệu từ chỗ cũ sang chỗ mới trong lưu trữ chung. Lần đầu: mọi file (chỉ các mục `chi` ở cấp đầu nếu có, trừ `bo`,
    .bak/.tmp/.log); các lần sau: chỉ file ở chỗ cũ sửa SAU lần chuyển (phần mềm bản cũ còn ghi vào đó) và mới hơn bản chung.
    Không xóa chỗ cũ: để lại _DA_CHUYEN_SANG.txt. -> số file chép."""
    import shutil
    os.makedirs(moi, exist_ok=True)
    if not os.path.isdir(cu) or os.path.normcase(os.path.abspath(cu)) == os.path.normcase(os.path.abspath(moi)):
        return 0
    pm = os.path.join(os.path.dirname(moi), F_CHUYEN)  # ghi nhận ở thư mục cha: không lẫn vào dữ liệu
    ds = _doc(pm, {}) or {}
    khoa = os.path.normcase(os.path.abspath(cu)) + " -> " + os.path.basename(moi)
    tu = (ds.get(khoa) or {}).get("luc_so")
    n = 0
    for r, dirs, fs in os.walk(cu):
        rel = os.path.relpath(r, cu)
        if rel == ".":
            dirs[:] = [x for x in dirs if not _BO_LUON.search(x) and not _khop(x, bo) and (chi is None or _khop(x, chi))]
            fs = [x for x in fs if chi is None or _khop(x, chi)]
        else:
            dirs[:] = [x for x in dirs if not _BO_LUON.search(x)]
        for f in fs:
            if _BO_LUON.search(f) or (rel == "." and _khop(f, bo)):
                continue
            a, b = os.path.join(r, f), os.path.normpath(os.path.join(moi, rel, f))
            try:
                ma = os.path.getmtime(a)
                if tu is not None and ma <= tu:
                    continue
                if os.path.isfile(b) and os.path.getmtime(b) >= ma:
                    continue
                if os.path.isfile(b) and _mat_cong_ty(a, b):
                    continue
                os.makedirs(os.path.dirname(b), exist_ok=True)
                t = f"{b}.{os.getpid()}.tmp"
                shutil.copy2(a, t)
                os.replace(t, b)
                n += 1
            except OSError:
                pass
    if tu is None:
        ds[khoa] = {"tu": cu, "luc": _bay_gio(), "luc_so": time.time(), "so_file": n}
        try:
            _ghi(pm, ds)
            _ghi_txt(os.path.join(cu, F_DA_CHUYEN), f"{_bay_gio()}: dữ liệu ở đây đã chuyển sang {moi} (thư mục lưu trữ chung). "
                     "Phần mềm dùng bản ở đó; thư mục này chỉ còn là bản cũ – đừng sửa ở đây.\n")
        except OSError:
            pass
    return n


def chuyen_vao_luu_tru(cu, *duong, chi=None, bo=(), that=None):
    """Thư mục `cu` của phần mềm -> <lưu trữ chung>\\<duong…> (tự chép sang một lần mỗi tiến trình, xem _chuyen).
    '' nếu chưa chọn lưu trữ chung hoặc không phải bản cài thật (that=None: tự xét)."""
    lt = thu_muc_luu_tru()
    if not lt or not (_duoc_chuyen(cu) if that is None else that):
        return ""
    moi = os.path.join(lt, *duong)
    k = (os.path.normcase(os.path.abspath(cu)), os.path.normcase(moi))
    if k not in _DA_CHUYEN:
        _DA_CHUYEN[k] = _chuyen(cu, moi, chi, bo)
    return moi


def du_lieu_chung(ten, cu, con="DuLieu", chi=None, bo=(), that=None):
    """Dữ liệu nghiệp vụ của phần mềm `ten`: <lưu trữ>\\PhanMem\\<ten>\\<con>. '' = dùng chỗ cũ `cu`."""
    return chuyen_vao_luu_tru(cu, THU_MUC_CON["phan_mem"], re.sub(r"[^\w\-]", "_", ten), con, chi=chi, bo=bo, that=that)


def duong_du_lieu_chung(ten, con="DuLieu"):
    """Đường dẫn dữ liệu chung của phần mềm khác (chỉ đọc, không chuyển) – '' nếu chưa có."""
    lt = thu_muc_luu_tru()
    p = os.path.join(lt, THU_MUC_CON["phan_mem"], re.sub(r"[^\w\-]", "_", ten), con) if lt else ""
    return p if p and os.path.isdir(p) else ""


def goc():
    """Thư mục não chung hiện tại (luôn mới – dùng thay bo_nao_chung.GOC ở phần mềm khác)."""
    return _G()


def thu_muc_luu_tru(moi=False):
    """-> thư mục lưu trữ chung ('' = chưa chọn). moi=True: đọc lại con trỏ ngay."""
    if moi:
        _TRO_NHO["luc"] = 0.0
    return _doc_tro()


def thong_tin_luu_tru():
    lt = thu_muc_luu_tru(True)
    tro = _doc(_tro_luu_tru(), {}) or {}
    return {"thu_muc": lt, "da_chon": bool(lt), "con_tro": _tro_luu_tru(), "nao_chung": _G(),
            "dat_boi": tro.get("dat_boi", ""), "luc": tro.get("luc", ""),
            "ton_tai": bool(lt) and os.path.isdir(lt),
            "thu_muc_con": {k: os.path.join(lt, v) for k, v in THU_MUC_CON.items()} if lt else {}}


def _kiem_ghi(d):
    os.makedirs(d, exist_ok=True)
    t = os.path.join(d, f".kiem_ghi_{os.getpid()}")
    with open(t, "w") as f:
        f.write("1")
    os.remove(t)


def _chep_gop(nguon, dich):
    """Chép thư mục nguồn sang đích: file đích chưa có hoặc cũ hơn mới chép (không xóa gì ở nguồn). -> số file chép."""
    import shutil
    n = 0
    for r, ds, fs in os.walk(nguon):
        ds[:] = [x for x in ds if x != "__pycache__"]
        rel = os.path.relpath(r, nguon)
        for f in fs:
            if f.endswith(".tmp") or f.startswith(".kiem"):
                continue
            a, b = os.path.join(r, f), os.path.normpath(os.path.join(dich, rel, f))
            try:
                if os.path.isfile(b) and (os.path.getmtime(b) >= os.path.getmtime(a) or _mat_cong_ty(a, b)):
                    continue
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copy2(a, b)
                n += 1
            except OSError:
                pass
    return n


def dat_thu_muc_luu_tru(thu_muc, nguon="", chuyen_nao=True):
    """Đặt / đổi thư mục lưu trữ chung cho CẢ 4 phần mềm. Não chung cũ được chép gộp sang <thư mục>\\BoNaoChung (không xóa bản
    cũ, để lại ghi chú _DA_CHUYEN_SANG.txt). Thông báo chung cho mọi phần mềm. -> thong_tin_luu_tru()."""
    d = os.path.normpath(os.path.abspath(str(thu_muc or "").strip().strip('"')))
    if not str(thu_muc or "").strip():
        raise ValueError("chưa chọn thư mục lưu trữ chung")
    if os.path.splitdrive(d)[1] in ("\\", "/", ""):
        raise ValueError("không chọn gốc ổ đĩa – hãy tạo một thư mục riêng, vd D:\\3TTAX_DuLieu")
    _kiem_ghi(d)
    for v in THU_MUC_CON.values():
        os.makedirs(os.path.join(d, v), exist_ok=True)
    cu_lt, cu_nao = thu_muc_luu_tru(True), _G()
    if cu_lt and os.path.normcase(os.path.abspath(cu_lt)) != os.path.normcase(d) and os.path.isdir(cu_lt):
        for k in ("cong_ty", "phan_mem", "nao_rieng"):  # đổi thư mục: mang dữ liệu chung sang chỗ mới (không xóa chỗ cũ)
            if os.path.isdir(os.path.join(cu_lt, THU_MUC_CON[k])):
                _chep_gop(os.path.join(cu_lt, THU_MUC_CON[k]), os.path.join(d, THU_MUC_CON[k]))
    moi_nao = os.environ.get("BO_NAO_CHUNG") or os.path.join(d, TEN_NAO)
    da_chep = 0
    if chuyen_nao and os.path.normcase(cu_nao) != os.path.normcase(moi_nao) and os.path.isdir(cu_nao):
        da_chep = _chep_gop(cu_nao, moi_nao)
        try:
            _ghi_txt(os.path.join(cu_nao, "_DA_CHUYEN_SANG.txt"),
                     f"{_bay_gio()}: não chung đã chép sang {moi_nao} (thư mục lưu trữ chung {d}). Thư mục này chỉ còn là bản cũ.\n")
        except OSError:
            pass
    p = _tro_luu_tru()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    cu = _doc(p, {}) or {}
    ls = (cu.get("lich_su") or [])[-19:] + ([{"thu_muc": cu_lt, "den_luc": _bay_gio()}] if cu_lt else [])
    _ghi(p, {"thu_muc": d, "dat_boi": nguon or TOI, "luc": _bay_gio(), "lich_su": ls})
    _TRO_NHO["luc"] = 0.0
    if GOC == _GOC_DA_TINH[0]:
        _G()
    _viet_muc_luc(d)
    if os.path.normcase(cu_lt or "") != os.path.normcase(d):
        thong_bao(nguon or TOI, f"Thư mục lưu trữ chung của 4 phần mềm {'đổi từ ' + cu_lt + ' sang' if cu_lt else 'đặt là'} {d} "
                  f"(não chung: {moi_nao}; đã chép {da_chep} file). Mọi phần mềm tự dùng thư mục mới.", "quan_trong")
        try:
            ghi_nhat_ky(nguon or TOI, f"đặt thư mục lưu trữ chung {d}", "luu_tru", du_lieu={"cu": cu_lt, "da_chep": da_chep})
        except OSError:
            pass
    return {**thong_tin_luu_tru(), "da_chep_nao": da_chep}


def luu_tru(loai, ten=None, mst=None, tao=True):
    """Đường dẫn trong thư mục lưu trữ chung: loai = nao | cong_ty (mst) | sao_luu (ten) | phan_mem (ten). '' nếu chưa chọn."""
    lt = thu_muc_luu_tru()
    if not lt:
        return ""
    if loai == "nao":
        return _G()
    p = os.path.join(lt, THU_MUC_CON[loai])
    if loai == "cong_ty" and mst:
        p = os.path.join(p, _mst(mst))
    elif loai in ("sao_luu", "phan_mem") and (ten or TOI):
        p = os.path.join(p, re.sub(r"[^\w\-]", "_", ten or TOI))
    if tao:
        try:
            os.makedirs(p, exist_ok=True)
        except OSError:
            pass
    return p


def thu_muc_cong_ty(mst, tao=True):
    """Thư mục công ty mặc định trong lưu trữ chung: <lưu trữ>\\CongTy\\<MST> ('' nếu chưa chọn lưu trữ chung)."""
    return luu_tru("cong_ty", mst=mst, tao=tao)


def _viet_muc_luc(d=None):
    d = d or thu_muc_luu_tru()
    if not d:
        return None
    cty = []
    for m in sorted(os.listdir(os.path.join(d, "CongTy"))) if os.path.isdir(os.path.join(d, "CongTy")) else []:
        the = None
        try:
            the = _doc(os.path.join(_G(), "cong_ty", f"{_mst(m)}.json"))
        except ValueError:
            pass
        ten = _gop_the(the).get("ten", "") if the else ""
        cty.append({"mst": m, "ten": ten, "thu_muc": os.path.join(d, "CongTy", m)})
    ml = {"cap_nhat": _bay_gio(), "thu_muc_luu_tru": d, "thu_muc_con": {k: os.path.join(d, v) for k, v in THU_MUC_CON.items()},
          "cong_ty": cty, "phan_mem": sorted(PHAN_MEM) + [NAO_CHUNG]}
    try:
        _ghi(os.path.join(d, "MUC_LUC.json"), ml)
        _ghi_txt(os.path.join(d, "MUC_LUC.md"), "\n".join([
            "# Thư mục lưu trữ chung – 4 phần mềm 3TTAX", "",
            f"Cập nhật: {ml['cap_nhat']}. AI/MCP: đọc file này trước, rồi gọi lien_thong hanh_dong=quet_luu_tru (mst, tu_khoa).", "",
            "| Thư mục | Nội dung |", "|---|---|",
            f"| {TEN_NAO} | Não chung: thẻ công ty, kiến thức, bài học (hoc_tap), việc giao nhau, nhật ký, lỗi, thông báo, tình trạng tab |",
            "| CongTy\\<MST> | Thư mục từng công ty: đầu vào + kết quả của Kế toán, Phân tích rủi ro, Bảng lương |",
            "| SaoLuu\\<phần mềm> | File zip sao lưu toàn bộ dữ liệu – sang máy mới chép thư mục này rồi Nạp dữ liệu từ zip |",
            "| PhanMem\\<phần mềm>\\DuLieu | Dữ liệu nghiệp vụ của từng phần mềm (danh sách công ty, lịch, quy tắc, bảng lương…) – tự chuyển từ chỗ cũ |",
            "| NaoRieng\\<phần mềm> | Não riêng: bài học, tri thức, hàng chờ của từng phần mềm |",
            "| (ở lại trên máy) | Bản quyền, cấu hình máy (đường dẫn exe, cổng, mã API), phiên đăng nhập web, nhật ký lỗi |", "",
            "## Công ty", ""] + [f"- {c['mst']} {c['ten']}" for c in cty]) + "\n", "w")
    except OSError:
        return None
    return ml


def quet_luu_tru(mst=None, tu_khoa=None, loai=None, n=300, ngay=None):
    """Quét thư mục lưu trữ chung cho AI/MCP: file mới trước (đường dẫn, cỡ, lúc sửa). loai = cong_ty | sao_luu | phan_mem | nao;
    mst: chỉ thư mục công ty đó; tu_khoa: lọc theo tên file; ngay: chỉ file sửa trong n ngày."""
    lt = thu_muc_luu_tru(True)
    if not lt:
        return {"da_chon": False, "loi": "chưa chọn thư mục lưu trữ chung (Kết nối Kế toán → Thông tin công ty, hoặc Quản gia)"}
    goc_q = thu_muc_cong_ty(mst, tao=False) if mst else (os.path.join(lt, THU_MUC_CON[loai]) if loai else lt)
    tu = time.time() - float(ngay) * 86400 if ngay else 0
    kq = []
    for r, ds, fs in os.walk(goc_q) if os.path.isdir(goc_q) else []:
        ds[:] = [x for x in ds if x not in ("__pycache__",) and not x.startswith(".")]
        for f in fs:
            if f.endswith(".tmp") or (tu_khoa and str(tu_khoa).lower() not in f.lower()):
                continue
            p = os.path.join(r, f)
            try:
                st = os.stat(p)
            except OSError:
                continue
            if st.st_mtime >= tu:
                kq.append({"file": os.path.relpath(p, lt), "co": st.st_size, "luc": time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))})
    kq.sort(key=lambda x: x["luc"], reverse=True)
    _viet_muc_luc(lt)
    return {"da_chon": True, "thu_muc_luu_tru": lt, "quet": goc_q, "so_file": len(kq), "file": kq[:int(n or 300)],
            "muc_luc": os.path.join(lt, "MUC_LUC.md")}


# ---------------- thông báo chung cho cả hệ thống ----------------
MUC_THONG_BAO = ("thong_tin", "canh_bao", "loi", "quan_trong")


def thong_bao(nguon, noi_dung, muc="thong_tin", tab="", mst="", du_lieu=None):
    """Thông báo cho MỌI phần mềm (hiện ở biểu tượng khay đồng hồ của từng phần mềm + tab Quản gia)."""
    dong = {"id": time.strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:6], "luc": _bay_gio(), "nguon": nguon or TOI,
            "muc": muc if muc in MUC_THONG_BAO else "thong_tin", "tab": tab or "", "mst": mst or "", "noi_dung": str(noi_dung)[:1500]}
    if du_lieu:
        dong["du_lieu"] = _sach(du_lieu) if isinstance(du_lieu, dict) else str(du_lieu)[:1500]
    try:
        with open(_p("thong_bao", time.strftime("%Y-%m") + ".jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(dong, ensure_ascii=False, default=str) + "\n")
    except OSError:
        _xep_hang("thong_bao", [nguon, noi_dung, muc, tab, mst], {})
    return dong


def ds_thong_bao(ngay=7, muc=None, nguon=None, n=100):
    tu = (datetime.now() - timedelta(days=float(ngay or 7))).strftime("%Y-%m-%d %H:%M:%S")
    out = []
    for f in sorted(glob.glob(os.path.join(_G(), "thong_bao", "*.jsonl")))[-2:]:
        try:
            with open(f, encoding="utf-8") as fh:
                for x in fh:
                    try:
                        x = json.loads(x)
                    except ValueError:
                        continue
                    if x.get("luc", "") >= tu and (not muc or x.get("muc") == muc) and (not nguon or x.get("nguon") == nguon):
                        out.append(x)
        except OSError:
            pass
    return sorted(out, key=lambda x: x.get("luc", ""), reverse=True)[:int(n)]


def thong_bao_moi(ten, danh_dau=True):
    """Thông báo phần mềm `ten` chưa xem (mọi phần mềm, cũ trước). danh_dau: ghi đã xem (lúc mới nhất + id cùng lúc đó)."""
    p = os.path.join(_G(), "thong_bao", "_da_xem", f"{re.sub(r'[^\w\-]', '_', ten)}.json")
    da = _doc(p) or {"luc": (datetime.now() - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"), "id": []}  # lần đầu: 1 giờ qua
    moi = [x for x in ds_thong_bao(2, n=500) if x.get("luc", "") > da["luc"] or (x.get("luc") == da["luc"] and x.get("id") not in da["id"])]
    if danh_dau and moi:
        cuoi = max(x["luc"] for x in moi)
        ids = [x["id"] for x in moi if x["luc"] == cuoi] + (da["id"] if cuoi == da["luc"] else [])
        try:
            _ghi(_p("thong_bao", "_da_xem", f"{re.sub(r'[^\w\-]', '_', ten)}.json"), {"luc": cuoi, "id": ids[-200:]})
        except OSError:
            pass
    return list(reversed(moi))


# ---------------- tình trạng từng tab (Quản gia biết tab nào lỗi) ----------------
def bao_tab(ten, tab, ok=True, loi="", chi_tiet="", ten_tab=""):
    """Phần mềm báo một tab chạy được / lỗi. Lần đầu lỗi -> ghi_loi + thông báo chung; chạy lại được -> thông báo đã hết lỗi."""
    p = _p("tinh_trang", f"{re.sub(r'[^\w\-]', '_', ten)}.json")
    d = _doc(p, {}) or {}
    cu = d.get(tab) or {}
    x = {"ten_tab": ten_tab or cu.get("ten_tab") or tab, "ok": bool(ok), "luc": _bay_gio(),
         "so_lan_loi": 0 if ok else int(cu.get("so_lan_loi", 0)) + 1}
    if not ok:
        x.update(loi=str(loi)[:500], lan_loi_cuoi=_bay_gio())
    elif cu.get("lan_loi_cuoi"):
        x["lan_loi_cuoi"] = cu["lan_loi_cuoi"]
    d[tab] = x
    try:
        _ghi(p, d)
    except OSError:
        return x
    if not ok and cu.get("ok", True):
        ghi_loi(ten, f"[tab {x['ten_tab']}] {loi}", chi_tiet)
        thong_bao(ten, f"{TEN_PM.get(ten, ten)} – tab '{x['ten_tab']}' lỗi, không hoạt động: {str(loi)[:300]}", "loi", tab)
    elif ok and cu and not cu.get("ok", True):
        thong_bao(ten, f"{TEN_PM.get(ten, ten)} – tab '{x['ten_tab']}' đã chạy lại bình thường.", "thong_tin", tab)
    return x


def bao_tabs(ten, ds):
    """Báo nhiều tab một lần (lúc mở phần mềm): ds = {tab: (ok, loi, ten_tab)}. Chỉ tab đổi trạng thái mới gọi bao_tab
    (ghi lỗi + thông báo); còn lại ghi gộp một lần."""
    p = _p("tinh_trang", f"{re.sub(r'[^\w\-]', '_', ten)}.json")
    d = _doc(p, {}) or {}
    doi = 0
    for tab, (ok, loi, ten_tab) in (ds or {}).items():
        cu = d.get(tab) or {}
        if bool(ok) != bool(cu.get("ok", True)) or not ok:
            bao_tab(ten, tab, ok, loi, ten_tab=ten_tab)
            d = _doc(p, {}) or {}
        else:
            x = dict(cu, ten_tab=ten_tab or cu.get("ten_tab") or tab, ok=True, luc=_bay_gio(), so_lan_loi=0)
            d[tab] = x
            doi += 1
    if doi:
        try:
            _ghi(p, d)
        except OSError:
            pass
    return len(ds or {})


def tinh_trang_tab(ten=None, chi_loi=False):
    """-> {phần mềm: {tab: {ten_tab, ok, luc, loi, so_lan_loi}}}."""
    out = {}
    for f in sorted(glob.glob(os.path.join(_G(), "tinh_trang", "*.json"))):
        t = os.path.basename(f)[:-5]
        if ten and t != ten:
            continue
        d = _doc(f, {}) or {}
        out[t] = {k: v for k, v in d.items() if not chi_loi or not v.get("ok", True)}
    return out


# ---------------- Quản gia sửa thông tin công ty -> phần mềm khác tự nhận ----------------
def cong_ty_can_ap(ten):
    """Hồ sơ gốc (Quản gia) mới hơn lần phần mềm `ten` nhận gần nhất và khác dữ liệu của nó -> [{mst, truong: {k: v}, luc}].
    Phần mềm ghi các trường mình có vào dữ liệu riêng rồi gọi da_ap_cong_ty."""
    da = _doc(os.path.join(_G(), "cong_ty_ap", f"{ten}.json"), {}) or {}
    out = []
    d = os.path.join(_G(), "cong_ty")
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        the = _doc(os.path.join(d, f)) if f.endswith(".json") else None
        goc_ = ((the or {}).get("nguon") or {}).get(NAO_CHUNG) or {}
        luc = goc_.get("cap_nhat", "")
        if not goc_ or luc <= da.get(the["mst"], ""):
            continue
        cua_toi = the["nguon"].get(ten) or {}
        doi = {k: v for k, v in goc_.items() if k != "cap_nhat" and v not in (None, "", [])
               and str(cua_toi.get(k, "")).strip() != str(v).strip()}
        out.append({"mst": the["mst"], "truong": doi, "luc": luc, "ten": goc_.get("ten") or cua_toi.get("ten", "")})
    return out


def da_ap_cong_ty(ten, mst, luc, da_ghi=None):
    """Phần mềm `ten` đã nhận hồ sơ gốc lúc `luc`; da_ghi = các trường đã ghi vào dữ liệu riêng (cập nhật thẻ nguồn của nó)."""
    p = _p("cong_ty_ap", f"{ten}.json")
    da = _doc(p, {}) or {}
    da[_mst(mst)] = luc or _bay_gio()
    _ghi(p, da)
    if da_ghi:
        cap_nhat_cong_ty(mst, ten, da_ghi)
        ghi_nhat_ky(ten, f"nhận sửa thông tin công ty {_mst(mst)} từ Quản gia: {', '.join(da_ghi)}", "cong_ty", _mst(mst))
    return da[_mst(mst)]


# ---------------- sao lưu / chuyển máy: toàn bộ dữ liệu một phần mềm ra MỘT file zip ----------------
# Không đưa vào zip sao lưu: hồ sơ trình duyệt (cookie, mật khẩu đã lưu), phiên đăng nhập, bản quyền theo máy.
_TEP_KHONG_ZIP = {"ban_quyen.json", "login data", "login data-journal", "login data for account", "cookies", "cookies-journal",
                  "web data", "web data-journal", "local state"}
_KHOA_BI_MAT = ("token", "mat_khau", "matkhau", "password", "passwd", "secret", "cookie", "api_key", "apikey")


def _la_ho_so_trinh_duyet(d):
    try:
        return os.path.isfile(os.path.join(d, "Local State")) or (
            os.path.isfile(os.path.join(d, "Preferences")) and os.path.isdir(os.path.join(d, "Network")))
    except OSError:
        return False


def _bo_khoi_zip(f):
    t = os.path.basename(f).lower()
    return t in _TEP_KHONG_ZIP or (t.endswith(".json") and "phien" in t)


def _xoa_bi_mat(x):
    if isinstance(x, dict):
        return {k: ("" if any(s in str(k).lower() for s in _KHOA_BI_MAT) and isinstance(v, (str, int, float)) and v != ""
                    else _xoa_bi_mat(v)) for k, v in x.items()}
    if isinstance(x, list):
        return [_xoa_bi_mat(v) for v in x]
    return x


def _ghi_tep_zip(z, f, ten_trong_zip):
    """Thêm một tệp vào zip; tệp cấu hình JSON: xóa trắng giá trị khóa bí mật (token, mật khẩu…) trước khi ghi."""
    t = os.path.basename(f).lower()
    if t.endswith(".json") and ("cau_hinh" in t or "config" in t or "cfg" in t):
        try:
            with open(f, encoding="utf-8-sig") as h:
                d = json.load(h)
            s = _xoa_bi_mat(d)
            if s != d:
                return z.writestr(ten_trong_zip, json.dumps(s, ensure_ascii=False, indent=1))
        except (OSError, ValueError):
            pass
    z.write(f, ten_trong_zip)


def _giu_bi_mat_may_nay(p, du_lieu):
    """Nạp tệp cấu hình JSON từ zip (khóa bí mật đã bị xóa trắng khi xuất): giữ token / mật khẩu đang có trên máy này."""
    t = os.path.basename(p).lower()
    if not (t.endswith(".json") and ("cau_hinh" in t or "config" in t or "cfg" in t) and os.path.isfile(p)):
        return du_lieu
    try:
        moi = json.loads(du_lieu.decode("utf-8-sig"))
        with open(p, encoding="utf-8-sig") as h:
            cu = json.load(h)
    except (OSError, ValueError):
        return du_lieu

    def tron(m, c):
        if isinstance(m, dict) and isinstance(c, dict):
            return {k: (c[k] if v == "" and k in c and any(s in str(k).lower() for s in _KHOA_BI_MAT) else tron(v, c.get(k)))
                    for k, v in m.items()}
        return m
    return json.dumps(tron(moi, cu), ensure_ascii=False, indent=1).encode("utf-8")


def _ds_tep(goc_, bo_qua=()):
    g = os.path.normcase(os.path.abspath(goc_)).rstrip(os.sep) + os.sep
    bo = [os.path.normcase(os.path.abspath(x)) for x in bo_qua if x]
    bo = [x for x in bo if (x.rstrip(os.sep) + os.sep).startswith(g) and x.rstrip(os.sep) + os.sep != g]  # chỉ thư mục NẰM TRONG gốc
    for r, ds, fs in os.walk(goc_):
        ds[:] = [x for x in ds if x != "__pycache__" and not _la_ho_so_trinh_duyet(os.path.join(r, x)) and not any(
            (os.path.normcase(os.path.abspath(os.path.join(r, x))) + os.sep).startswith(b.rstrip(os.sep) + os.sep) for b in bo)]
        for f in fs:  # bỏ đúng thư mục đó và thư mục con của nó (không so tiền tố tên); bỏ hồ sơ trình duyệt + tệp bí mật
            if f.endswith((".tmp", ".lock")) or f.startswith(".kiem") or f.lower().endswith(".zip.tmp") or _bo_khoi_zip(f):
                continue
            yield os.path.join(r, f)


def xuat_zip(ten, thu_muc=None, dich=None, kem_nao_chung=True, ghi_chu="", phien_ban=""):
    """Xuất TOÀN BỘ dữ liệu đã làm và đang làm của phần mềm `ten` ra một file zip: thu_muc = {nhãn: thư mục dữ liệu riêng},
    kèm não riêng (bài học, tri thức, hàng chờ) và não chung (thẻ công ty, kiến thức, bài học, việc, nhật ký).
    dich: file .zip hoặc thư mục (trống = <lưu trữ>\\SaoLuu\\<ten>, chưa chọn lưu trữ -> não riêng\\sao_luu). -> {file, so_file, co}."""
    import zipfile
    ts = time.strftime("%Y%m%d_%H%M%S")
    if not dich:
        dich = luu_tru("sao_luu", ten) or os.path.join(nao_rieng(ten), "sao_luu")
    if not str(dich).lower().endswith(".zip"):
        os.makedirs(dich, exist_ok=True)
        dich = os.path.join(dich, f"{re.sub(r'[^\w\-]', '_', ten)}_{ts}{'_' + re.sub(r'[^\w\-]', '_', ghi_chu) if ghi_chu else ''}.zip")
    os.makedirs(os.path.dirname(os.path.abspath(dich)), exist_ok=True)
    bo_qua = [os.path.dirname(os.path.abspath(dich)), luu_tru("sao_luu", tao=False) and os.path.join(thu_muc_luu_tru(), THU_MUC_CON["sao_luu"])]
    nguon = [(f"phan_mem/{re.sub(r'[^\w\-]', '_', k)}", v) for k, v in (thu_muc or {}).items() if v and os.path.isdir(v)]
    dang_ky_thu_muc(ten, thu_muc)  # để phần mềm khác sao lưu TOÀN BỘ 4 phần mềm hộ
    nguon.append(("nao_rieng", nao_rieng(ten)))
    if kem_nao_chung and os.path.isdir(_G()):
        nguon.append(("nao_chung", _G()))
    so, co = 0, 0
    tam = dich + ".tmp"
    with zipfile.ZipFile(tam, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for nhan, d in nguon:
            for f in _ds_tep(d, bo_qua + ([os.path.join(_G(), "sao_luu")] if nhan == "nao_chung" else [])):
                try:
                    _ghi_tep_zip(z, f, f"{nhan}/{os.path.relpath(f, d).replace(os.sep, '/')}")
                    so += 1
                    co += os.path.getsize(f)
                except (OSError, ValueError):
                    pass
        z.writestr("MANIFEST.json", json.dumps({"phan_mem": ten, "phien_ban": phien_ban, "luc": _bay_gio(),
                                                "may": os.environ.get("COMPUTERNAME", ""), "ghi_chu": ghi_chu, "so_file": so,
                                                "thu_muc": {k: v for k, v in (thu_muc or {}).items()},
                                                "thu_muc_luu_tru": thu_muc_luu_tru(), "kem_nao_chung": bool(kem_nao_chung)},
                                               ensure_ascii=False, indent=1))
    os.replace(tam, dich)
    try:
        ghi_nhat_ky(ten, f"xuất toàn bộ dữ liệu ra {dich} ({so} file)", "sao_luu")
    except OSError:
        pass
    return {"file": dich, "so_file": so, "co": co}


def doc_zip(file):
    import zipfile
    with zipfile.ZipFile(file) as z:
        try:
            m = json.loads(z.read("MANIFEST.json").decode("utf-8"))
        except KeyError:
            m = {}
        m["nhom"] = sorted({n.split("/")[0] if not n.startswith("phan_mem/") else "/".join(n.split("/")[:2]) for n in z.namelist()})
    return m


def nhap_zip(file, ten, thu_muc=None, ghi_de=False, sao_luu_truoc=True):
    """Nạp file zip của xuat_zip (máy mới / mất dữ liệu): phan_mem/<nhãn> -> thu_muc[nhãn], não riêng, não chung.
    ghi_de=False: file đang có mà mới hơn bản trong zip thì giữ. Trước khi nạp tự sao lưu bản hiện tại (ghi_chu truoc_khi_nap).
    Mật khẩu mã hóa Windows của máy cũ không mở được trên máy mới -> nhập lại ở Thông tin công ty.
    Zip TOÀN BỘ 4 phần mềm (xuat_zip_tat_ca) -> tự chuyển sang nhap_zip_tat_ca (một nút nạp cho cả hai loại)."""
    import zipfile
    if doc_zip(file).get("loai") in ("tat_ca", "cong_ty"):
        return nhap_zip_tat_ca(file, ten, thu_muc, ghi_de=ghi_de, sao_luu_truoc=sao_luu_truoc)
    truoc = xuat_zip(ten, thu_muc, ghi_chu="truoc_khi_nap") if sao_luu_truoc else None
    dich_nhom = {f"phan_mem/{re.sub(r'[^\w-]', '_', k)}": v for k, v in (thu_muc or {}).items() if v}
    dich_nhom["nao_rieng"] = nao_rieng(ten)
    dich_nhom["nao_chung"] = _G()
    da, giu, bo = 0, 0, 0
    with zipfile.ZipFile(file) as z:
        for i in z.infolist():
            if i.is_dir() or i.filename == "MANIFEST.json":
                continue
            ts = i.filename.split("/")
            nhom = "/".join(ts[:2]) if ts[0] == "phan_mem" else ts[0]
            rel = ts[2:] if ts[0] == "phan_mem" else ts[1:]
            goc_d = dich_nhom.get(nhom)
            if not goc_d or not rel or any(x in ("..", "") for x in rel):
                bo += 1
                continue
            p = os.path.normpath(os.path.join(goc_d, *rel))
            if not os.path.normcase(p).startswith(os.path.normcase(os.path.abspath(goc_d))):
                bo += 1  # chống zip-slip
                continue
            lz = time.mktime(i.date_time + (0, 0, -1))
            if os.path.isfile(p) and not ghi_de and os.path.getmtime(p) > lz + 2:
                giu += 1
                continue
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with z.open(i) as a, open(p + ".nap", "wb") as b:
                b.write(_giu_bi_mat_may_nay(p, a.read()))
            os.replace(p + ".nap", p)
            os.utime(p, (lz, lz))
            da += 1
    try:
        ghi_nhat_ky(ten, f"nạp dữ liệu từ {file}: {da} file, giữ {giu} file mới hơn", "sao_luu")
        thong_bao(ten, f"{TEN_PM.get(ten, ten)} đã nạp dữ liệu từ {os.path.basename(file)} ({da} file). Mở lại phần mềm để dùng dữ liệu mới.",
                  "quan_trong")
    except OSError:
        pass
    return {"da_nap": da, "giu_ban_moi_hon": giu, "bo_qua": bo, "sao_luu_truoc": (truoc or {}).get("file")}


# ---------------- sao lưu / nạp TOÀN BỘ 4 phần mềm, mọi công ty (một file zip, chuyển máy) ----------------
def _tep_thu_muc_pm(ten):
    d = os.path.join(_goc_rieng(), re.sub(r"[^\w\-]", "_", ten))
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "thu_muc_du_lieu.json")


def dang_ky_thu_muc(ten, thu_muc):
    """Phần mềm `ten` báo các thư mục dữ liệu riêng của nó (nhãn -> đường dẫn) để phần mềm khác sao lưu toàn bộ hộ."""
    d = {k: os.path.abspath(v) for k, v in (thu_muc or {}).items() if v and os.path.isdir(v)}
    try:
        if d != _doc(_tep_thu_muc_pm(ten), {}):
            _ghi(_tep_thu_muc_pm(ten), d)
    except OSError:
        pass
    return d


def thu_muc_cac_phan_mem(ten=None, thu_muc=None):
    """{phần mềm: {nhãn: thư mục}} của các phần mềm đã chạy trên máy này (đã đăng ký); `ten` + `thu_muc` = phần mềm đang gọi."""
    out = {}
    goc = _goc_rieng()
    for pm in sorted(os.listdir(goc)) if os.path.isdir(goc) else []:
        d = _doc(os.path.join(goc, pm, "thu_muc_du_lieu.json"), {}) or {}
        d = {k: v for k, v in d.items() if v and os.path.isdir(v)}
        if d:
            out[pm] = d
    if ten and thu_muc:
        out[re.sub(r"[^\w\-]", "_", ten)] = dang_ky_thu_muc(ten, thu_muc)
    return out


def xuat_zip_tat_ca(ten, thu_muc=None, dich=None, ghi_chu="", phien_ban=""):
    """MỘT file zip chứa TOÀN BỘ dữ liệu của cả 4 phần mềm, mọi công ty: thư mục lưu trữ chung (não chung, CongTy\\<MST> của mọi
    công ty, não riêng, PhanMem… – trừ SaoLuu) + thư mục dữ liệu riêng trên máy của từng phần mềm đã đăng ký + của phần mềm đang gọi.
    Chưa chọn lưu trữ chung: não chung + não riêng các phần mềm. dich: file .zip hoặc thư mục (trống = <lưu trữ>\\SaoLuu\\tat_ca)."""
    import zipfile
    ts = time.strftime("%Y%m%d_%H%M%S")
    lt = thu_muc_luu_tru()
    if not dich:
        dich = luu_tru("sao_luu", "tat_ca") or os.path.join(_goc_rieng(), "sao_luu_tat_ca")
    if not str(dich).lower().endswith(".zip"):
        os.makedirs(dich, exist_ok=True)
        dich = os.path.join(dich, f"TOAN_BO_4_PHAN_MEM_{ts}{'_' + re.sub(r'[^\w\-]', '_', ghi_chu) if ghi_chu else ''}.zip")
    os.makedirs(os.path.dirname(os.path.abspath(dich)), exist_ok=True)
    bo_qua = [os.path.dirname(os.path.abspath(dich)), os.path.join(_G(), "sao_luu"), os.path.join(_goc_rieng(), "sao_luu_tat_ca")]
    if os.path.isdir(_goc_rieng()):  # zip sao lưu cũ để trong não riêng (khi chưa chọn lưu trữ) không gói lại
        bo_qua += [os.path.join(_goc_rieng(), x, "sao_luu") for x in os.listdir(_goc_rieng())]
    nguon = []
    if lt and os.path.isdir(lt):
        bo_qua.append(os.path.join(lt, THU_MUC_CON["sao_luu"]))
        nguon.append(("luu_tru", lt))
        for nhan, d in (("nao_chung", _G()), ("nao_rieng_goc", _goc_rieng())):  # não đặt ngoài lưu trữ (biến môi trường cũ)
            if os.path.isdir(d) and not os.path.normcase(os.path.abspath(d)).startswith(os.path.normcase(os.path.abspath(lt)) + os.sep):
                nguon.append((nhan, d))
    else:
        nguon += [("nao_chung", _G()), ("nao_rieng_goc", _goc_rieng())]
    pms = thu_muc_cac_phan_mem(ten, thu_muc)
    da_co = [os.path.normcase(os.path.abspath(d)) for _, d in nguon]
    for pm, ds in pms.items():
        for nhan, d in ds.items():
            a = os.path.normcase(os.path.abspath(d))
            if any(a == x or a.startswith(x + os.sep) for x in da_co):
                continue  # đã nằm trong lưu trữ chung
            nguon.append((f"pm/{pm}/{re.sub(r'[^\w-]', '_', nhan)}", d))
    so, co, theo = 0, 0, {}
    tam = dich + ".tmp"
    with zipfile.ZipFile(tam, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for nhan, d in nguon:
            n0 = so
            for f in _ds_tep(d, bo_qua):
                try:
                    _ghi_tep_zip(z, f, f"{nhan}/{os.path.relpath(f, d).replace(os.sep, '/')}")
                    so += 1
                    co += os.path.getsize(f)
                except (OSError, ValueError):
                    pass
            theo[nhan] = so - n0
        cty = sorted(x for x in os.listdir(os.path.join(lt, THU_MUC_CON["cong_ty"]))) if lt and os.path.isdir(
            os.path.join(lt, THU_MUC_CON["cong_ty"])) else []
        z.writestr("MANIFEST.json", json.dumps({"loai": "tat_ca", "phan_mem": ten, "phien_ban": phien_ban, "luc": _bay_gio(),
                                                "may": os.environ.get("COMPUTERNAME", ""), "ghi_chu": ghi_chu, "so_file": so,
                                                "thu_muc_luu_tru": lt, "nao_chung": _G(), "nao_rieng_goc": _goc_rieng(),
                                                "phan_mem_thu_muc": pms, "cong_ty": cty, "so_file_theo_nhom": theo},
                                               ensure_ascii=False, indent=1))
    os.replace(tam, dich)
    try:
        ghi_nhat_ky(ten, f"xuất TOÀN BỘ 4 phần mềm ra {dich} ({so} file, {len(cty)} công ty)", "sao_luu")
    except OSError:
        pass
    return {"file": dich, "so_file": so, "co": co, "so_cong_ty": len(cty), "theo_nhom": theo, "phan_mem": sorted(pms)}


def _thuoc_cong_ty(rel, mst):
    """Tệp thuộc riêng công ty `mst`: một thư mục trên đường dẫn đúng bằng MST, hoặc tên tệp bắt đầu bằng MST."""
    ts = [x for x in re.split(r"[\\/]", rel) if x]
    return any(x == mst or x.startswith(mst + "_") or x.startswith(mst + "-") for x in ts[:-1]) or (
        bool(ts) and (os.path.splitext(ts[-1])[0] == mst or ts[-1].startswith(mst + "_") or ts[-1].startswith(mst + ".")))


def _loc_dong_cong_ty(f, mst, toi_da=50 * 1024 * 1024):
    """Tệp .jsonl dùng chung nhiều công ty (nhật ký, việc, bài học…): chỉ lấy các dòng của công ty `mst`. -> bytes | None."""
    if not f.lower().endswith(".jsonl") or os.path.getsize(f) > toi_da:
        return None
    ra, mau = [], re.compile(r'"mst"\s*:\s*"' + re.escape(mst) + '"')
    with open(f, encoding="utf-8", errors="replace") as h:
        for d in h:
            if mau.search(d):
                ra.append(d if d.endswith("\n") else d + "\n")
    return "".join(ra).encode("utf-8") if ra else None


def xuat_zip_cong_ty(ten, mst, thu_muc=None, dich=None, ghi_chu="", phien_ban=""):
    """MỘT công ty (mst) của CẢ 4 phần mềm ra một file zip: thư mục CongTy\\<MST>, thẻ công ty + kiến thức + tri thức riêng của MST
    trong não chung / não riêng, các dòng của MST trong nhật ký / việc / bài học dùng chung, thư mục dữ liệu riêng của MST mà từng
    phần mềm đã đăng ký. Nạp lại bằng nút Nạp dữ liệu từ zip (dòng nhật ký… được gộp, không ghi đè dòng của công ty khác)."""
    import zipfile
    m = _mst(mst)
    if not m or m == "0000000000":
        raise ValueError("mst: mã số thuế công ty cần xuất")
    ts = time.strftime("%Y%m%d_%H%M%S")
    lt = thu_muc_luu_tru()
    if not dich:
        dich = luu_tru("sao_luu", "cong_ty") or os.path.join(_goc_rieng(), "sao_luu_tat_ca")
    if not str(dich).lower().endswith(".zip"):
        os.makedirs(dich, exist_ok=True)
        dich = os.path.join(dich, f"CONG_TY_{m}_{ts}{'_' + re.sub(r'[^\w\-]', '_', ghi_chu) if ghi_chu else ''}.zip")
    os.makedirs(os.path.dirname(os.path.abspath(dich)), exist_ok=True)
    bo_qua = [os.path.dirname(os.path.abspath(dich)), os.path.join(_G(), "sao_luu"), os.path.join(_goc_rieng(), "sao_luu_tat_ca")]
    if os.path.isdir(_goc_rieng()):
        bo_qua += [os.path.join(_goc_rieng(), x, "sao_luu") for x in os.listdir(_goc_rieng())]
    nguon = []
    if lt and os.path.isdir(lt):
        bo_qua.append(os.path.join(lt, THU_MUC_CON["sao_luu"]))
        nguon.append(("luu_tru", lt))
        for nhan, d in (("nao_chung", _G()), ("nao_rieng_goc", _goc_rieng())):
            if os.path.isdir(d) and not os.path.normcase(os.path.abspath(d)).startswith(os.path.normcase(os.path.abspath(lt)) + os.sep):
                nguon.append((nhan, d))
    else:
        nguon += [("nao_chung", _G()), ("nao_rieng_goc", _goc_rieng())]
    pms = thu_muc_cac_phan_mem(ten, thu_muc)
    da_co = [os.path.normcase(os.path.abspath(d)) for _, d in nguon]
    ca_thu_muc = set()  # nhãn thư mục riêng của chính công ty này (vd cong_ty_<MST>): lấy cả thư mục
    for pm, ds in pms.items():
        for nhan, d in ds.items():
            a = os.path.normcase(os.path.abspath(d))
            if any(a == x or a.startswith(x + os.sep) for x in da_co):
                continue
            k = f"pm/{pm}/{re.sub(r'[^\w-]', '_', nhan)}"
            nguon.append((k, d))
            if m in nhan:
                ca_thu_muc.add(k)
    so, co, theo, gop = 0, 0, {}, []
    tam = dich + ".tmp"
    with zipfile.ZipFile(tam, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for nhan, d in nguon:
            n0 = so
            for f in _ds_tep(d, bo_qua):
                rel = os.path.relpath(f, d)
                ten_z = f"{nhan}/{rel.replace(os.sep, '/')}"
                try:
                    if nhan in ca_thu_muc or _thuoc_cong_ty(rel, m):
                        _ghi_tep_zip(z, f, ten_z)
                        co += os.path.getsize(f)
                    else:
                        dong = _loc_dong_cong_ty(f, m)
                        if dong is None:
                            continue
                        z.writestr(ten_z, dong)
                        gop.append(ten_z)
                        co += len(dong)
                    so += 1
                except (OSError, ValueError):
                    pass
            theo[nhan] = so - n0
        the = cong_ty(m) or {}
        z.writestr("MANIFEST.json", json.dumps({"loai": "cong_ty", "mst": m, "ten_cong_ty": the.get("ten", ""), "phan_mem": ten,
                                                "phien_ban": phien_ban, "luc": _bay_gio(), "may": os.environ.get("COMPUTERNAME", ""),
                                                "ghi_chu": ghi_chu, "so_file": so, "thu_muc_luu_tru": lt, "nao_chung": _G(),
                                                "nao_rieng_goc": _goc_rieng(), "phan_mem_thu_muc": pms, "cong_ty": [m],
                                                "gop_dong": gop, "so_file_theo_nhom": theo}, ensure_ascii=False, indent=1))
    os.replace(tam, dich)
    try:
        ghi_nhat_ky(ten, f"xuất công ty {m} (cả 4 phần mềm) ra {dich} ({so} file)", "sao_luu", m)
    except OSError:
        pass
    return {"file": dich, "mst": m, "ten_cong_ty": the.get("ten", ""), "so_file": so, "co": co, "theo_nhom": theo,
            "dong_gop": len(gop)}


def nhap_zip_tat_ca(file, ten, thu_muc=None, ghi_de=False, sao_luu_truoc=True, xem_truoc=False):
    """Nạp file zip của xuat_zip_tat_ca (máy mới): luu_tru -> thư mục lưu trữ chung trên máy này (chưa chọn: chọn trước, hoặc
    dùng lại đường dẫn cũ nếu ổ còn), não, thư mục riêng từng phần mềm -> thư mục đã đăng ký trên máy này / đường dẫn cũ (ổ còn) /
    <lưu trữ>\\PhanMem\\<phần mềm>\\<nhãn>. ghi_de=False: file đang có mà mới hơn thì giữ. xem_truoc=True: chỉ báo sẽ nạp gì."""
    import zipfile
    with zipfile.ZipFile(file) as z:
        try:
            m = json.loads(z.read("MANIFEST.json").decode("utf-8"))
        except KeyError:
            m = {}
        if m.get("loai") not in ("tat_ca", "cong_ty"):
            raise ValueError("không phải file zip TOÀN BỘ 4 phần mềm / một công ty – zip của một phần mềm dùng Nạp dữ liệu từ zip")
        gop = set(m.get("gop_dong") or [])  # zip một công ty: dòng của công ty trong tệp dùng chung -> gộp, không ghi đè
        lt = thu_muc_luu_tru()
        if not lt:
            cu = m.get("thu_muc_luu_tru") or ""
            if cu and os.path.isdir(os.path.splitdrive(cu)[0] + os.sep):
                lt = cu
        pms = thu_muc_cac_phan_mem(ten, thu_muc)
        dich = {"nao_chung": _G(), "nao_rieng_goc": _goc_rieng()}
        if lt:
            dich["luu_tru"] = lt
        ke = {}
        for pm, ds in (m.get("phan_mem_thu_muc") or {}).items():
            for nhan, cu in ds.items():
                k = f"pm/{pm}/{re.sub(r'[^\w-]', '_', nhan)}"
                d = (pms.get(pm) or {}).get(nhan)
                if not d and cu and os.path.isdir(os.path.splitdrive(cu)[0] + os.sep):
                    d = cu
                if not d and lt:
                    d = os.path.join(lt, THU_MUC_CON["phan_mem"], pm, re.sub(r"[^\w-]", "_", nhan))
                if d:
                    dich[k] = d
                    ke[k] = d
        if xem_truoc:
            dem = {}
            for n in z.namelist():
                ts = n.split("/")
                k = "/".join(ts[:3]) if ts[0] == "pm" else ts[0]
                dem[k] = dem.get(k, 0) + 1
            return {"xem_truoc": True, "manifest": {k: m.get(k) for k in ("luc", "may", "phien_ban", "so_file", "cong_ty", "ghi_chu")},
                    "se_nap": {k: {"vao": dich.get(k, "(BỎ QUA – chưa chọn thư mục lưu trữ chung)"), "so_file": v}
                               for k, v in dem.items() if k != "MANIFEST.json"}}
        if "luu_tru" not in dich:
            raise ValueError("Máy này chưa chọn thư mục lưu trữ chung – chọn trước (Lưu trữ chung > Chọn) rồi nạp lại")
        truoc = None
        if sao_luu_truoc:
            truoc = (xuat_zip_cong_ty(ten, m["mst"], thu_muc, ghi_chu="truoc_khi_nap") if m.get("loai") == "cong_ty" and
                     m.get("mst") else xuat_zip_tat_ca(ten, thu_muc, ghi_chu="truoc_khi_nap"))
        da, giu, bo = 0, 0, 0
        for i in z.infolist():
            if i.is_dir() or i.filename == "MANIFEST.json":
                continue
            ts = i.filename.split("/")
            k, rel = ("/".join(ts[:3]), ts[3:]) if ts[0] == "pm" else (ts[0], ts[1:])
            goc_d = dich.get(k)
            if rel and rel[-1] == "thu_muc_du_lieu.json":  # đường dẫn của máy cũ: giữ đăng ký của máy này
                continue
            if not goc_d or not rel or any(x in ("..", "") for x in rel):
                bo += 1
                continue
            p = os.path.normpath(os.path.join(goc_d, *rel))
            if not os.path.normcase(p).startswith(os.path.normcase(os.path.abspath(goc_d)) + os.sep):
                bo += 1  # chống zip-slip
                continue
            if i.filename in gop:  # gộp dòng: thêm dòng chưa có, giữ nguyên các dòng khác của tệp
                os.makedirs(os.path.dirname(p), exist_ok=True)
                co_san = set()
                if os.path.isfile(p):
                    with open(p, encoding="utf-8", errors="replace") as h:
                        co_san = {x.rstrip("\n") for x in h}
                moi = [x for x in z.read(i).decode("utf-8", "replace").splitlines() if x.strip() and x not in co_san]
                if moi:
                    with open(p, "a", encoding="utf-8") as h:
                        h.write("".join(x + "\n" for x in moi))
                    da += 1
                else:
                    giu += 1
                continue
            lz = time.mktime(i.date_time + (0, 0, -1))
            if os.path.isfile(p) and not ghi_de and os.path.getmtime(p) > lz + 2:
                giu += 1
                continue
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with z.open(i) as a, open(p + ".nap", "wb") as b:
                b.write(_giu_bi_mat_may_nay(p, a.read()))
            os.replace(p + ".nap", p)
            os.utime(p, (lz, lz))
            da += 1
    if lt and not thu_muc_luu_tru():
        try:
            dat_thu_muc_luu_tru(lt, nguon=ten, chuyen_nao=False)
        except Exception:  # noqa: BLE001 – không đặt được con trỏ thì người dùng chọn tay
            pass
    try:
        pv = f"công ty {m.get('mst')} {m.get('ten_cong_ty') or ''}".strip() if m.get("loai") == "cong_ty" else "TOÀN BỘ 4 phần mềm"
        ghi_nhat_ky(ten, f"nạp {pv} từ {file}: {da} file, giữ {giu} file mới hơn", "sao_luu", m.get("mst") or None)
        thong_bao(ten, f"Đã nạp dữ liệu {pv} từ {os.path.basename(file)} ({da} file). Mở lại các phần mềm để dùng dữ liệu mới.",
                  "quan_trong")
    except OSError:
        pass
    return {"da_nap": da, "giu_ban_moi_hon": giu, "bo_qua": bo, "luu_tru": lt, "thu_muc_phan_mem": ke,
            "sao_luu_truoc": (truoc or {}).get("file"),
            "ghi_chu": "Mật khẩu mã hóa của máy cũ không mở được trên máy mới -> nhập lại ở Thông tin công ty."}


MO_TA_MCP_SAO_LUU_ZIP = ("Sao lưu / nạp lại TOÀN BỘ dữ liệu bằng một file zip (sang máy mới, mất dữ liệu). hanh_dong: xuat (pham_vi=tat_ca MẶC "
                         "ĐỊNH: cả 4 phần mềm, MỌI công ty – thư mục lưu trữ chung, não chung, não riêng, thư mục dữ liệu riêng của từng phần mềm; "
                         "pham_vi=phan_mem: mọi công ty của phần mềm này + não; pham_vi=cong_ty + mst: MỘT công ty, dữ liệu của công ty đó ở cả 4 "
                         "phần mềm; file = đường dẫn .zip hoặc thư mục, trống = <lưu trữ>\\SaoLuu) | ds (các "
                         "file zip đã có) | xem (file: zip chứa gì, sẽ nạp vào đâu) | nap (file: nạp lại; nap_that=false MẶC ĐỊNH chỉ xem trước; "
                         "true chỉ khi người dùng xác nhận – tự sao lưu bản hiện tại trước khi nạp; ghi_de=true ghi đè cả file đang có mới hơn). "
                         "Nút 'Nạp dữ liệu từ zip…' ở phần mềm nào cũng nhận cả hai loại zip.")
SCHEMA_MCP_SAO_LUU_ZIP = {"type": "object", "properties": {
    "hanh_dong": {"type": "string", "enum": ["xuat", "ds", "xem", "nap"]},
    "pham_vi": {"type": "string", "enum": ["tat_ca", "phan_mem", "cong_ty"]}, "mst": {"type": "string"}, "file": {"type": "string"},
    "ghi_de": {"type": "boolean"}, "nap_that": {"type": "boolean"}}, "required": ["hanh_dong"]}


def mcp_sao_luu_zip(ten, thu_muc, hanh_dong, pham_vi="tat_ca", file=None, ghi_de=False, nap_that=False, phien_ban="", mst=None):
    """Thân công cụ MCP sao_luu_zip – giống nhau ở cả 4 phần mềm (mỗi phần mềm chỉ truyền tên + thư mục dữ liệu của mình)."""
    dang_ky_thu_muc(ten, thu_muc)
    if hanh_dong == "xuat":
        if pham_vi == "phan_mem":
            return xuat_zip(ten, thu_muc, file or None, phien_ban=phien_ban)
        if pham_vi == "cong_ty":
            if not mst:
                raise ValueError("pham_vi=cong_ty cần mst")
            return xuat_zip_cong_ty(ten, mst, thu_muc, file or None, phien_ban=phien_ban)
        return xuat_zip_tat_ca(ten, thu_muc, file or None, phien_ban=phien_ban)
    if hanh_dong == "ds":
        out = []
        for d in {luu_tru("sao_luu", "tat_ca", tao=False), luu_tru("sao_luu", ten, tao=False), luu_tru("sao_luu", "cong_ty", tao=False),
                  os.path.join(nao_rieng(ten), "sao_luu"),
                  os.path.join(_goc_rieng(), "sao_luu_tat_ca")} - {""}:
            if os.path.isdir(d):
                out += [{"file": os.path.join(d, f), "co": os.path.getsize(os.path.join(d, f)),
                         "luc": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(os.path.join(d, f))))}
                        for f in os.listdir(d) if f.lower().endswith(".zip")]
        return {"file_zip": sorted(out, key=lambda x: x["luc"], reverse=True)[:100]}
    if not file or not os.path.isfile(file):
        raise ValueError("file: đường dẫn file .zip sao lưu (lấy ở hanh_dong=ds)")
    m = doc_zip(file)
    if hanh_dong == "xem" or (hanh_dong == "nap" and not nap_that):
        out = {"loai": "TOÀN BỘ 4 phần mềm" if m.get("loai") == "tat_ca" else f"một công ty ({m.get('mst')} {m.get('ten_cong_ty') or ''}, "
               "cả 4 phần mềm)" if m.get("loai") == "cong_ty" else f"một phần mềm ({m.get('phan_mem')})",
               "manifest": {k: m.get(k) for k in ("phan_mem", "phien_ban", "luc", "may", "so_file", "cong_ty", "nhom", "ghi_chu") if m.get(k)}}
        if m.get("loai") in ("tat_ca", "cong_ty"):
            out["se_nap"] = nhap_zip_tat_ca(file, ten, thu_muc, xem_truoc=True)["se_nap"]
        if hanh_dong == "nap":
            out["tiep_theo"] = "Hỏi người dùng; đồng ý thì gọi lại nap_that=true (tự sao lưu bản hiện tại trước khi nạp)."
        return out
    if hanh_dong == "nap":  # AI ra lệnh nạp thật: người dùng phải bấm CÓ trên màn hình (không trả lời = không nạp)
        if hoi_nguoi_dung(f"AI đề nghị NẠP dữ liệu từ file zip:\n{file}\n\nvào {TEN_PM.get(ten, ten)}"
                          + (" (GHI ĐÈ cả file trên máy mới hơn)" if ghi_de else " (giữ file trên máy mới hơn)")
                          + ". Bản hiện tại được sao lưu trước khi nạp.", "Xác nhận nạp dữ liệu từ zip", 120, "nạp",
                          het_gio_tu_lam=False) != "co":
            return {"ket_qua": "KHÔNG NẠP – người dùng không bấm CÓ (từ chối hoặc hết giờ)", "file": file}
        return nhap_zip(file, ten, thu_muc, ghi_de=bool(ghi_de))
    raise ValueError("hanh_dong: xuat | ds | xem | nap")


# ---------------- chọn AI cho mọi nút AI của 4 phần mềm: Claude Code | Codex (ChatGPT) | Google Antigravity ----------------
DONG_CO_AI = {"claude": "Claude Code", "codex": "Codex (ChatGPT)", "antigravity": "Google Antigravity"}


def _tep_dong_co():
    return _p("ai", "dong_co.json")


def ai_dang_chon(ten=None):
    """AI mà nút AI của phần mềm `ten` dùng: riêng phần mềm (nếu đặt) > chung cả máy > claude."""
    d = _doc(_tep_dong_co(), {}) or {}
    v = (d.get("theo_phan_mem") or {}).get(ten or "") or d.get("mac_dinh") or "claude"
    return v if v in DONG_CO_AI else "claude"


def chon_ai(ai, ten=None):
    """Đặt AI cho các nút AI: ten=None -> chung cả 4 phần mềm trên máy; ten = một phần mềm -> riêng phần mềm đó
    (ai='' xóa đặt riêng, theo chung). Mỗi AI một tài khoản trên máy, 4 phần mềm dùng chung."""
    if ai and ai not in DONG_CO_AI:
        raise ValueError("ai: " + " | ".join(DONG_CO_AI))
    p = _tep_dong_co()
    d = _doc(p, {}) or {}
    if ten:
        tp = d.setdefault("theo_phan_mem", {})
        if ai:
            tp[ten] = ai
        else:
            tp.pop(ten, None)
    else:
        d["mac_dinh"] = ai or "claude"
    d["luc"] = _bay_gio()
    _ghi(p, d)
    return {"mac_dinh": d.get("mac_dinh", "claude"), "theo_phan_mem": d.get("theo_phan_mem", {})}


# ---------------- một tài khoản mỗi AI cho cả 4 phần mềm, một việc tại một thời điểm ----------------
def _pid_song(pid):
    try:
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        ma = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(ma))
        ctypes.windll.kernel32.CloseHandle(h)
        return ma.value == 259  # STILL_ACTIVE
    except Exception:  # noqa: BLE001 – không phải Windows
        try:
            os.kill(int(pid), 0)
            return True
        except OSError:
            return False


def _tep_khoa_ai(ai="claude"):
    return ("claude", "dang_dung.json" if ai in ("", None, "claude") else f"dang_dung_{ai}.json")


def claude_dang_dung(ai="claude"):
    """-> {phan_mem, viec, pid, luc} nếu một phần mềm đang chạy AI `ai` (tiến trình còn sống), không thì None."""
    x = _doc(os.path.join(_G(), *_tep_khoa_ai(ai)))
    if x and _pid_song(x.get("pid", 0)):
        return x
    return None


_DEM_CLAUDE = [0]


class dung_claude:
    """with bo_nao_chung.dung_claude("bang-luong", "nhờ Claude lập bảng lương"): ... – cả 4 phần mềm dùng chung MỘT tài khoản
    Claude Code trên máy, mỗi lúc một việc: phần mềm khác đang dùng thì chờ (tối đa cho_toi_da giây, 0 = không chờ -> lỗi)."""

    def __init__(self, ten, viec="", cho_toi_da=1800, bao=None, ai=None):
        self.ten, self.viec, self.cho, self.bao = ten, viec, cho_toi_da, bao
        self.ai = ai or ai_dang_chon(ten)  # khóa theo AI đang chọn: Claude, Codex, Antigravity mỗi AI một khóa

    def __enter__(self):
        p = _p(*_tep_khoa_ai(self.ai))
        het = time.time() + float(self.cho or 0)
        da_bao = False
        ten_ai = DONG_CO_AI.get(self.ai, self.ai)
        while True:
            x = claude_dang_dung(self.ai)
            if not x or int(x.get("pid", 0)) == os.getpid():
                break
            if time.time() >= het:
                raise RuntimeError(f"{ten_ai} đang bận việc của {TEN_PM.get(x.get('phan_mem'), x.get('phan_mem'))}: {x.get('viec', '')} "
                                   f"(từ {x.get('luc')}) – một máy chỉ dùng một tài khoản {ten_ai}, mỗi lúc một việc. Thử lại sau "
                                   "hoặc chọn AI khác cho các nút AI.")
            if self.bao and not da_bao:
                self.bao(f"Đang chờ {TEN_PM.get(x.get('phan_mem'), x.get('phan_mem'))} dùng xong {ten_ai} ({x.get('viec', '')})…")
                da_bao = True
            time.sleep(2)
        try:
            _ghi(p, {"phan_mem": self.ten, "viec": str(self.viec)[:200], "pid": os.getpid(), "luc": _bay_gio()})
        except OSError:
            pass
        _DEM_CLAUDE[0] += 1
        return self

    def __exit__(self, *a):
        _DEM_CLAUDE[0] = max(0, _DEM_CLAUDE[0] - 1)
        if _DEM_CLAUDE[0]:  # cùng tiến trình còn việc Claude khác đang chạy -> giữ khóa
            return False
        p = os.path.join(_G(), *_tep_khoa_ai(self.ai))
        x = _doc(p)
        if x and int(x.get("pid", 0)) == os.getpid():
            try:
                os.remove(p)
            except OSError:
                pass
        return False


thong_bao = _ben_vung(thong_bao)
