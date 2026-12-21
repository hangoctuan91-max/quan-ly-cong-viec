# -*- coding: utf-8 -*-
"""Việc tự động: thẻ việc mang một lệnh cho phần mềm khác (phan_mem + cong_cu + tham_so). Đến hẹn (giờ đặt riêng, không thì
hạn của thẻ; hạn chỉ có ngày thì 08:00) -> phần mềm 6 tự gọi công cụ đó qua bộ não chung (bnc.goi), ghi kết quả vào thẻ,
chạy được thì chuyển thẻ sang Xong (thẻ lặp lại tự sinh kỳ sau, mang theo lệnh).

AN TOÀN: chỉ công cụ xem / tra cứu / kiểm tra / phân tích mới tự chạy. Công cụ ghi – gửi – nộp – xóa – sửa (ghi MISA, xuất
hóa đơn, gửi phiếu lương, nộp tờ khai…) hoặc tham số ghi thật -> đến hẹn chỉ BÁO và chờ một NGƯỜI (không phải nick AI) bấm
Duyệt chạy. Quản trị mở thêm công cụ tự chạy trong cấu hình 'tu_dong_cho_phep' (["phan-mem:cong_cu", …]) – công cụ nguy hiểm
thì không mở được."""
import datetime as dt
import json
import os
import re
import threading

import cong_viec as C

NGUY_HIEM = re.compile(
    r"(ghi|xoa|gui|nop|sua|doi_|dat_|luu|tao_hoa_don|xuat_hoa_don|hoa_don|misa|sql|duyet|tu_choi|cap_nhat|nhap_|dung_lai|"
    r"ap_dung|tao_bang|lap_bang|chi_tra|day_|cai_|sao_luu|khoi_phuc|xuat_to_khai|htkk|ct_pro|ctax|chon_phuong_an|hach_toan|"
    r"cuoi_ky|xuat_kho|kho_sx|ngan_hang|tai_|giao_viec|ai_giao|goi_|lenh|chup|mo_tab|xoa_thong_tin|chuyen|thanh_toan|ky_)", re.I)
AN_TOAN = re.compile(
    r"^(xem_|ds_|danh_sach|tra_cuu|kiem_tra|tom_tat|huong_dan|so_tay|trang_thai|doc_tom_tat|loi_gan_day|s\d{4}_|phan_tich|"
    r"ra_soat|thong_tin_cong_ty|mau_|phieu_luong_xem_truoc|xem_truoc|tong_quan|bao_cao)", re.I)
HANH_DONG_XEM = re.compile(r"^(xem|tra|tra_cuu|ds|danh_sach|tom_tat|kiem_tra|kiem|phan_tich|ma|thong_tin|trang_thai|kien_thuc|viec|"
                           r"loi|tim|doc|liet_ke|bao_cao|tong_hop)$", re.I)
THAM_SO_GHI = re.compile(r"^(ghi_that|that|xac_nhan|confirm|ghi|gui|nop|xoa)$", re.I)
GIO_MAC_DINH = "08:00"
_SAU = "BO_NAO_CHUNG_SAU"   # bộ não chung đặt khi phần mềm này đang được phần mềm khác gọi: không gọi tiếp (chống vòng)
_dang_chay = set()
_khoa = threading.Lock()
AI_LAM = "ai"   # "phần mềm" giả: giao thẻ cho một AI làm
KET_PHUT = 30   # 'đang chạy' lâu hơn (công cụ chờ tối đa 15 phút) = lần chạy đã chết


def _anh_may():
    """Danh sách phần mềm / công cụ / AI máy cài phần mềm 6 đã chụp (bảng may_cong_cu, đồng bộ lên bản online)."""
    r = C._q("SELECT du_lieu FROM may_cong_cu WHERE id='may'", (), True)
    d = r["du_lieu"] if r else []   # _q tự giải JSON cột du_lieu
    return d if isinstance(d, list) else []


def chup_cong_cu_may():
    """Máy cài phần mềm: chụp ds_cong_cu() vào may_cong_cu (chỉ ghi khi đổi) để bản online đặt được lệnh tự động."""
    ds_moi = ds_cong_cu()
    moi = json.dumps(ds_moi, ensure_ascii=False, sort_keys=True)
    if json.dumps(_anh_may(), ensure_ascii=False, sort_keys=True) != moi:
        C._x("INSERT OR REPLACE INTO may_cong_cu (id, du_lieu, sua_luc) VALUES ('may', ?, ?)", (moi, C.bay_gio()))
        return True
    return False


def ds_ai():
    """AI giao việc được trên máy này (Claude Code, Codex – ChatGPT, Google Antigravity – Gemini) + đã cài chưa."""
    if C.LA_ONLINE:   # bản online: AI của máy cài phần mềm 6 (máy đó chạy khi đến hẹn)
        return next((p["cong_cu"] for p in _anh_may() if p.get("ten") == AI_LAM), None) or [
            {"ten": k, "ten_hien": t, "muc": "tu_chay", "co_cai": None, "mo_ta": f"{t}: chạy trên máy cài Phần mềm 6 khi đến hẹn"}
            for k, t in (("claude", "Claude Code"), ("codex", "Codex (ChatGPT)"), ("antigravity", "Antigravity (Gemini)"))]
    try:
        import ai_khac as K
        out = []
        for k, ten in K.TEN_AI.items():
            co = bool(K.tim_claude() if k == "claude" else K._exe(k))
            out.append({"ten": k, "ten_hien": ten, "muc": "tu_chay", "co_cai": co,
                        "mo_ta": (f"{ten}: đến hẹn tự đọc thẻ, tự chọn phần mềm và công cụ MCP phù hợp để làm" if co else
                                  f"{ten} chưa cài / chưa đăng nhập trên máy này (Cấu hình → Tài khoản AI)")})
        return out
    except Exception:  # noqa: BLE001 – bản online / máy không có ai_khac
        return []


def _yeu_cau_ai(v, td):
    ck = "\n".join(f"  [{'x' if c.get('xong') else ' '}] {c.get('ten', '')}" for c in (v.get("checklist") or []))
    bl = [b for b in (v.get("binh_luan") or []) if b.get("loai") != "trang_thai"][-5:]
    return "\n".join(x for x in [
        f"THẺ VIỆC {v['ma']} (Phần mềm 6 – Quản lý công việc): {v['tieu_de']}",
        f"Công ty: {v.get('cong_ty') or ''} – MST {v.get('mst')}" if v.get("mst") else "",
        f"Hạn: {v.get('han') or 'chưa có'}; ưu tiên: {v.get('uu_tien') or 'vua'}",
        f"Mô tả:\n{v['mo_ta']}" if v.get("mo_ta") else "",
        f"Việc cần làm:\n{ck}" if ck else "",
        ("Trao đổi gần đây:\n" + "\n".join(f"  - {b.get('ten_tu') or b.get('tu')}: {str(b.get('noi_dung'))[:300]}" for b in bl)) if bl else "",
        f"Yêu cầu thêm: {td['tham_so']['yeu_cau']}" if (td.get("tham_so") or {}).get("yeu_cau") else "",
        "CÁCH LÀM: đọc thẻ, TỰ CHỌN phần mềm 3TTAX và công cụ MCP phù hợp (Kết nối Kế toán: hóa đơn, MISA, tờ khai, tra cứu MST; "
        "Bảng lương: lương, BHXH, TNCN; Phân tích rủi ro: BCTC, rủi ro thuế; Quản gia: thông tin công ty, liên thông), rồi làm. "
        "Mọi thao tác ghi / gửi (MISA, HTKK, hóa đơn, email) chỉ CHẠY THỬ / ghi nháp và nói rõ để người duyệt. "
        "Cuối cùng BÁO CÁO ngắn: đã làm gì, kết quả, file ở đâu, việc nào trong danh sách đã xong, điều cần người quyết."] if x)


def _giao_ai(v, td, boi):
    """Đến hẹn: giao thẻ cho AI đã chọn (chạy ngầm bằng tài khoản AI trên máy). Kết quả lấy ở theo_doi_ai()."""
    import ai_khac as K
    ai = td.get("cong_cu") or "claude"
    try:
        r = K.giao_ai(ai, _yeu_cau_ai(v, td), "quan-ly-cong-viec", "quan-ly-cong-viec", mst=v.get("mst") or None)
    except RuntimeError as e:   # AI đó đang làm việc khác: để lượt sau
        td.update(trang_thai="cho", ghi_chu=f"{C.bay_gio()}: {e} – thử lại lượt sau")
        _luu(v["id"], td)
        return
    except Exception as e:  # noqa: BLE001 – chưa cài / chưa đăng nhập
        td.update(trang_thai="loi", chay_luc=C.bay_gio(), ket_qua=_tom_tat(f"{type(e).__name__}: {e}", 400))
        _luu(v["id"], td)
        C.binh_luan(v["id"], "tu_dong", f"LỖI giao cho AI {K.TEN_AI.get(ai, ai)}: {e}", loai="bao_cao")
        _bao_nguoi(v, f"Việc {v['ma']}: không giao được cho AI {K.TEN_AI.get(ai, ai)} – {_tom_tat(str(e), 150)}")
        return
    td.update(trang_thai="ai_dang_lam", ai_viec_id=r.get("id"), chay_luc=C.bay_gio(), chay_boi=boi or "tu_dong",
              lan_chay=int(td.get("lan_chay") or 0) + 1)
    _luu(v["id"], td)
    C.binh_luan(v["id"], "tu_dong", f"Đã giao cho AI {K.TEN_AI.get(ai, ai)} (việc AI {r.get('id')}) – AI đang đọc thẻ và làm.",
                loai="bao_cao")
    if v.get("cot") != C.XONG:
        try:
            C.sua_viec(v["id"], boi="", cot="dang_lam")
        except Exception:  # noqa: BLE001 – bảng không có cột đang làm
            pass


def theo_doi_ai(vid):
    """AI làm xong thì ghi báo cáo của AI vào thẻ, báo người liên quan. Thẻ để người kiểm rồi tự đánh Xong."""
    import ai_khac as K
    v = C.viec(vid)
    td = dict(v.get("tu_dong") or {})
    if td.get("trang_thai") != "ai_dang_lam" or not td.get("ai_viec_id"):
        return td.get("trang_thai")
    try:
        x = K.xem_viec(td["ai_viec_id"])
    except KeyError:
        x = {"trang_thai": "loi", "ket_qua": "không còn hồ sơ việc AI"}
    if x.get("trang_thai") == "dang_chay":
        return "ai_dang_lam"
    loi = x.get("trang_thai") != "xong"
    kq = (x.get("ket_qua") or "").strip()[-3500:]
    ten = K.TEN_AI.get(td.get("cong_cu"), td.get("cong_cu"))
    td.update(trang_thai="loi" if loi else "xong", xong_luc=C.bay_gio(), ket_qua=_tom_tat(kq, 400))
    _luu(vid, td)
    C.binh_luan(vid, "tu_dong", f"{'LỖI – ' if loi else ''}Báo cáo của AI {ten}:\n{kq or '(AI không để lại báo cáo)'}", loai="bao_cao")
    _bao_nguoi(v, f"Việc {v['ma']}: AI {ten} {'gặp lỗi' if loi else 'đã làm xong – mời bạn kiểm rồi đánh Xong'}: {v['tieu_de']}")
    C.ghi_nhat_ky("tu_dong", "AI làm việc của thẻ", {"id": vid, "ai": td.get("cong_cu"), "loi": loi})
    return td["trang_thai"]


def _bnc():
    import bo_nao_chung as bnc
    return bnc


def muc_an_toan(phan_mem, cong_cu, tham_so=None):
    """-> ('tu_chay' | 'can_duyet', lý do)."""
    if phan_mem == AI_LAM:
        return "tu_chay", "AI tự chọn phần mềm + công cụ; ghi MISA / HTKK / gửi chỉ CHẠY THỬ, kết quả chờ bạn kiểm"
    if NGUY_HIEM.search(cong_cu or ""):
        return "can_duyet", f"{cong_cu} có thể ghi / gửi / sửa dữ liệu"
    for k, v in (tham_so or {}).items():
        if str(k) in ("hanh_dong", "action", "buoc", "che_do") and v and (NGUY_HIEM.search(str(v)) or not HANH_DONG_XEM.match(str(v))):
            return "can_duyet", f"{k}={v} không phải thao tác chỉ xem"
        if THAM_SO_GHI.match(str(k)) and v not in (False, 0, "", None, "false", "0"):
            return "can_duyet", f"tham số {k}={v} là ghi thật"
    if AN_TOAN.search(cong_cu or "") or f"{phan_mem}:{cong_cu}" in (C.cau_hinh("tu_dong_cho_phep", []) or []):
        return "tu_chay", ""
    return "can_duyet", f"{cong_cu} chưa nằm trong danh sách được tự chạy"


def _la_nguoi_that(nid):
    n = C.nguoi(nid) if nid else None
    return bool(n and n.get("loai") != "ai" and n.get("vai_tro") != "ai")


def _co_quyen(v, boi):
    return (not boi or C.la_quan_tri_viec(v["id"], boi) or boi in (v.get("nguoi_lam") or [])
            or boi == (v.get("nguoi_giao") or ""))


def _luu(vid, td):
    C._x("UPDATE viec SET tu_dong=?, sua_luc=? WHERE id=?", (C._j(td), C.bay_gio(), vid))


def ds_cong_cu():
    """Phần mềm đã khai vào não chung + công cụ của nó + mức tự chạy của từng công cụ (cho giao diện chọn)."""
    out = [{"ten": AI_LAM, "ten_hien": "🤖 AI tự làm (tự chọn phần mềm & MCP)", "cong_cu": ds_ai()}]
    if C.LA_ONLINE:
        return out + [p for p in _anh_may() if p.get("ten") != AI_LAM]
    for p in _bnc().ds_phan_mem():
        if not p.get("da_cai") or p["ten"] == C.TOI:
            continue
        cc = p.get("cong_cu") or {}
        muc = cc.items() if isinstance(cc, dict) else ((x, "") for x in cc)
        out.append({"ten": p["ten"], "ten_hien": C.TEN_PM_NGAN.get(p["ten"], p["ten"]),
                    "cong_cu": [{"ten": k, "mo_ta": str(v if isinstance(v, str) else (v or {}).get("mo_ta", ""))[:160],
                                 "muc": muc_an_toan(p["ten"], k)[0]} for k, v in muc]})
    return out


def dat(vid, boi="", phan_mem="", cong_cu="", tham_so=None, gio=""):
    """Gắn lệnh tự động vào thẻ. gio = 'YYYY-MM-DD HH:MM' (bỏ trống = theo hạn của thẻ). phan_mem rỗng = gỡ lệnh."""
    v = C.viec(vid)
    if not _co_quyen(v, boi):
        raise PermissionError("chỉ người giao, người làm hoặc trưởng / phó nhóm của thẻ mới đặt được lệnh tự động")
    if not phan_mem:
        _luu(v["id"], {})
        C._hoat_dong(v["id"], boi, "gỡ lệnh tự động")
        return C.viec(v["id"])
    if phan_mem == C.TOI:
        raise ValueError("lệnh tự động dành cho phần mềm khác")
    if phan_mem == AI_LAM:
        ten_ai = {x["ten"]: x for x in ds_ai()}
        if cong_cu not in ten_ai:
            raise ValueError("chọn AI: " + " | ".join(ten_ai))
        if isinstance(tham_so, str):
            tham_so = json.loads(tham_so) if tham_so.strip() else {}
        if gio:
            gio = C._ngay(gio)
            if len(gio) <= 10:
                gio += " " + GIO_MAC_DINH
        _luu(v["id"], {"phan_mem": AI_LAM, "cong_cu": cong_cu, "tham_so": dict(tham_so or {}), "gio": gio, "muc": "tu_chay",
                       "ly_do": muc_an_toan(AI_LAM, cong_cu)[1], "dat_boi": boi, "dat_luc": C.bay_gio(), "trang_thai": "cho"})
        C._hoat_dong(v["id"], boi, f"giao cho AI {ten_ai[cong_cu]['ten_hien']} – đến hẹn AI tự đọc thẻ và làm")
        return C.viec(v["id"])
    if C.LA_ONLINE:
        pm = next(({"da_cai": True, "cong_cu": [c["ten"] for c in p["cong_cu"]]} for p in _anh_may() if p.get("ten") == phan_mem), None)
    else:
        pm = next((p for p in _bnc().ds_phan_mem() if p["ten"] == phan_mem), None)
    if not pm or not pm.get("da_cai"):
        raise ValueError(f"phần mềm {phan_mem} chưa cài / chưa khai vào bộ não chung")
    if pm.get("cong_cu") and cong_cu not in pm["cong_cu"]:
        raise ValueError(f"{phan_mem} không có công cụ {cong_cu}")
    if isinstance(tham_so, str):
        tham_so = json.loads(tham_so) if tham_so.strip() else {}
    if tham_so is not None and not isinstance(tham_so, dict):
        raise ValueError("tham_so phải là đối tượng JSON {…}")
    tham_so = dict(tham_so or {})
    if v.get("mst") and "mst" not in tham_so:
        tham_so["mst"] = v["mst"]
    if gio:
        gio = C._ngay(gio)
        if len(gio) <= 10:
            gio += " " + GIO_MAC_DINH
    muc, ly_do = muc_an_toan(phan_mem, cong_cu, tham_so)
    _luu(v["id"], {"phan_mem": phan_mem, "cong_cu": cong_cu, "tham_so": tham_so, "gio": gio, "muc": muc, "ly_do": ly_do,
                   "dat_boi": boi, "dat_luc": C.bay_gio(), "trang_thai": "cho"})
    C._hoat_dong(v["id"], boi, f"đặt lệnh tự động: {C.TEN_PM_NGAN.get(phan_mem, phan_mem)} → {cong_cu}"
                 + (" (cần người duyệt khi đến hẹn)" if muc == "can_duyet" else ""))
    return C.viec(v["id"])


def gio_chay(v):
    td = v.get("tu_dong") or {}
    g = td.get("gio") or v.get("han") or ""
    if not g:
        return None
    try:
        return dt.datetime.strptime(g[:16], "%Y-%m-%d %H:%M") if len(g) > 10 else \
            dt.datetime.strptime(g[:10] + " " + GIO_MAC_DINH, "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def ds(chi_den_hen=False):
    """Thẻ có lệnh tự động (chưa xong, chưa xóa)."""
    out = []
    for r in C._q("SELECT id FROM viec WHERE da_xoa=0 AND cot!=? AND tu_dong LIKE '%phan_mem%'", (C.XONG,)):
        v = C.viec(r["id"])
        g = gio_chay(v)
        if chi_den_hen and not (g and g <= dt.datetime.now()):
            continue
        out.append({**C._gon_viec(v), "tu_dong": v.get("tu_dong"), "gio_chay": g.strftime("%Y-%m-%d %H:%M") if g else ""})
    return out


def _bao_nguoi(v, noi_dung, loai="tu_dong"):
    ds_n = C._nguoi_quan_tam(v) or {a["id"] for a in C._q("SELECT id FROM nguoi WHERE vai_tro='quan_tri' AND an=0")} or {"chu"}
    for x in ds_n:
        C.bao(x, noi_dung, loai, f"viec:{v['id']}")


def _tom_tat(kq, n=1500):
    s = kq if isinstance(kq, str) else json.dumps(kq, ensure_ascii=False, default=str)
    return s if len(s) <= n else s[:n] + " …"


def _chay(vid, boi):
    """Gọi công cụ, ghi kết quả. Chạy trong luồng riêng (một công cụ có thể mất vài phút)."""
    try:
        v = C.viec(vid)
        td = dict(v.get("tu_dong") or {})
        if td.get("phan_mem") == AI_LAM:
            return _giao_ai(v, td, boi)
        ten = C.TEN_PM_NGAN.get(td["phan_mem"], td["phan_mem"])
        try:
            r = _bnc().goi(td["phan_mem"], td["cong_cu"], td.get("tham_so") or {}, cho_toi_da=900)
            loi, kq = r.get("loi"), r.get("ket_qua")
            if isinstance(kq, dict) and kq.get("ok") is False:
                loi = True
        except Exception as e:  # noqa: BLE001
            loi, kq = True, f"{type(e).__name__}: {e}"
        td.update(trang_thai="loi" if loi else "xong", chay_luc=C.bay_gio(), chay_boi=boi or "tu_dong",
                  lan_chay=int(td.get("lan_chay") or 0) + 1, ket_qua=_tom_tat(kq, 400))
        _luu(vid, td)
        C.binh_luan(vid, "tu_dong", f"{'LỖI' if loi else 'Đã chạy'} {ten} → {td['cong_cu']}:\n{_tom_tat(kq)}", loai="bao_cao")
        if loi:
            _bao_nguoi(v, f"Việc tự động {v['ma']} LỖI ({ten} → {td['cong_cu']}): {_tom_tat(kq, 150)}")
        else:
            C.sua_viec(vid, boi="", cot=C.XONG)
            _bao_nguoi(v, f"Việc tự động {v['ma']} đã chạy xong ({ten} → {td['cong_cu']}): {v['tieu_de']}")
        C.ghi_nhat_ky(boi or "tu_dong", "chạy việc tự động", {"id": vid, "phan_mem": td["phan_mem"], "cong_cu": td["cong_cu"],
                                                               "loi": bool(loi)})
    finally:
        with _khoa:
            _dang_chay.discard(vid)


def chay(vid, boi="", duyet=False, cho=False):
    """Chạy ngay lệnh của thẻ. Công cụ 'can_duyet' chỉ chạy khi duyet=True và boi là NGƯỜI có quyền trên thẻ."""
    v = C.viec(vid)
    td = dict(v.get("tu_dong") or {})
    if not td.get("phan_mem"):
        raise ValueError("thẻ này chưa có lệnh tự động")
    if C.LA_ONLINE:   # bản online: ghi yêu cầu vào thẻ, máy cài phần mềm 6 chạy ở lượt nền kế tiếp (≤ 1 phút)
        if td.get("muc") == "can_duyet" and duyet and not (_la_nguoi_that(boi) and _co_quyen(v, boi)):
            raise PermissionError("lệnh ghi / gửi dữ liệu chỉ NGƯỜI có quyền trên thẻ duyệt được")
        if boi and not _co_quyen(v, boi):
            raise PermissionError("bạn không có quyền trên thẻ này")
        td["yeu_cau_chay"] = {"boi": boi, "duyet": bool(duyet), "luc": C.bay_gio()}
        _luu(v["id"], td)
        C._hoat_dong(v["id"], boi, "yêu cầu chạy lệnh tự động (máy cài phần mềm sẽ chạy)")
        return {"cho_may": True, "id": v["id"]}
    if os.environ.get(_SAU):
        raise PermissionError("Phần mềm 6 đang được phần mềm khác gọi nên không gọi tiếp được (chống vòng) – "
                              "để Phần mềm 6 / Quản gia tự chạy khi đến hẹn, hoặc bấm Chạy trong Phần mềm 6")
    if v.get("cot") == C.XONG:
        raise ValueError("thẻ đã xong")
    muc, ly_do = muc_an_toan(td["phan_mem"], td["cong_cu"], td.get("tham_so"))
    if muc == "can_duyet":
        if not duyet:
            raise PermissionError(f"cần người duyệt: {ly_do}")
        if not _la_nguoi_that(boi) or not _co_quyen(v, boi):
            raise PermissionError("lệnh ghi / gửi dữ liệu chỉ NGƯỜI có quyền trên thẻ duyệt được (nick AI không duyệt thay)")
        td["duyet_boi"], td["duyet_luc"] = boi, C.bay_gio()
    elif boi and not _co_quyen(v, boi):
        raise PermissionError("bạn không có quyền trên thẻ này")
    with _khoa:
        if v["id"] in _dang_chay:
            return {"dang_chay": True, "id": v["id"]}
        _dang_chay.add(v["id"])
    td["trang_thai"], td["bat_dau"] = "dang_chay", C.bay_gio()
    _luu(v["id"], td)
    if cho:
        _chay(v["id"], boi)
        return C.viec(v["id"])
    threading.Thread(target=_chay, args=(v["id"], boi), daemon=True).start()
    return {"dang_chay": True, "id": v["id"]}


def den_hen(cho=False):
    """Một lượt của bộ chạy nền: thẻ đến hẹn -> tự chạy (công cụ an toàn) hoặc báo chờ duyệt (một lần)."""
    dem = {"chay": 0, "cho_duyet": 0}
    if os.environ.get(_SAU):   # đang được phần mềm khác gọi: bỏ lượt này (không đánh LỖI thẻ), lượt sau chạy
        return dict(dem, bo_qua="đang được phần mềm khác gọi (chống vòng)")
    ket = (dt.datetime.now() - dt.timedelta(minutes=KET_PHUT)).strftime("%Y-%m-%d %H:%M:%S")
    for x in ds():
        td = x["tu_dong"] or {}
        yc = td.pop("yeu_cau_chay", None)
        if yc:   # yêu cầu "Chạy ngay / Duyệt chạy" bấm ở bản online
            _luu(x["id"], td)
            try:
                chay(x["id"], yc.get("boi") or "", bool(yc.get("duyet")), cho=cho)
                dem["chay"] += 1
            except Exception as e:  # noqa: BLE001
                C.binh_luan(x["id"], "tu_dong", f"Không chạy được yêu cầu từ bản online: {e}", loai="bao_cao")
            continue
        if td.get("trang_thai") == "ai_dang_lam":
            theo_doi_ai(x["id"])
        elif td.get("trang_thai") == "dang_chay" and td.get("bat_dau") and td["bat_dau"] < ket and x["id"] not in _dang_chay:
            td.update(trang_thai="cho", ghi_chu=f"{C.bay_gio()}: lần chạy lúc {td['bat_dau']} không kết thúc (phần mềm bị tắt?) – chạy lại")
            _luu(x["id"], td)
    for x in ds(chi_den_hen=True):
        td = x["tu_dong"] or {}
        if td.get("trang_thai") in ("dang_chay", "xong", "loi", "ai_dang_lam"):
            continue
        if muc_an_toan(td["phan_mem"], td["cong_cu"], td.get("tham_so"))[0] == "tu_chay":
            chay(x["id"], cho=cho)
            dem["chay"] += 1
        elif td.get("trang_thai") != "cho_duyet":
            td["trang_thai"] = "cho_duyet"
            _luu(x["id"], td)
            v = C.viec(x["id"])
            _bao_nguoi(v, f"Đến hẹn việc {v['ma']}: {v['tieu_de']} – lệnh {C.TEN_PM_NGAN.get(td['phan_mem'], td['phan_mem'])} → "
                          f"{td['cong_cu']} cần bạn bấm 'Duyệt chạy' ({td.get('ly_do') or 'ghi dữ liệu'})", "giao")
            dem["cho_duyet"] += 1
    return dem
