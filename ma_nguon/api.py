# -*- coding: utf-8 -*-
"""Một cửa gọi lõi Quản lý công việc – dùng chung cho máy chủ web (giao diện, máy khác trong LAN, điện thoại), MCP và ghi chú
nổi. Người gọi luôn được gắn vào: người dùng thường không giả danh người khác được; quản trị / máy chủ thì được.

Máy trạm (không giữ dữ liệu): %LOCALAPPDATA%\\QuanLyCongViec\\ket_noi.json {"may_chu": "http://<máy chủ>:8770", "token": "…"}
-> mọi lệnh chuyển qua HTTP tới máy chủ."""
import inspect
import json
import os
import urllib.request

import cong_viec as C
import tu_dong as TD

# tên hàm -> (hàm, chỉ quản trị)
HAM = {
    # người dùng, phiên
    "ds_nguoi": (C.ds_nguoi, False), "luu_nguoi": (C.luu_nguoi, True), "ai_nick": (C.ai_nick, False),
    # thông báo
    "ds_thong_bao": (C.ds_thong_bao, False), "doc_thong_bao": (C.doc_thong_bao, False), "hop_thu": (C.hop_thu, False),
    # chat
    "ds_nhom": (C.ds_nhom, False), "tao_nhom": (C.tao_nhom, False), "sua_nhom": (C.sua_nhom, False), "gui": (C.gui, False),
    "doc_tin": (C.doc_tin, False), "thu_hoi": (C.thu_hoi, False),
    "tai_ve_may": (C.tai_ve_may, False), "xoa_tin": (C.xoa_tin, False), "danh_dau_da_tai": (C.danh_dau_da_tai, False), "mo_tep_may": (C.mo_tep_may, False),
    "chup_man_hinh": (C.chup_man_hinh, False),
    "tha_cam_xuc": (C.tha_cam_xuc, False), "cap_nhat_tin": (C.cap_nhat_tin, False),
    "dat_biet_danh": (C.dat_biet_danh, False), "ds_biet_danh": (C.ds_biet_danh, False),
    "tin_moi_man_hinh": (C.tin_moi_man_hinh, False), "trang_thai_mang": (C.trang_thai_mang, False),
    # bảng việc
    "ds_bang": (C.ds_bang, False), "luu_bang": (C.luu_bang, True), "ds_viec": (C.ds_viec, False), "viec": (C.viec, False),
    "tao_viec": (C.tao_viec, False), "sua_viec": (C.sua_viec, False), "xoa_viec": (C.xoa_viec, False),
    "khoi_phuc_viec": (C.khoi_phuc_viec, False), "binh_luan": (C.binh_luan, False), "dem_han": (C.dem_han, False),
    "bao_cao": (C.bao_cao, False), "kpi": (C.kpi, False), "luu_danh_gia": (C.luu_danh_gia, True),
    "ds_danh_gia": (C.ds_danh_gia, False), "nho_viec": (C.nho_viec, False), "thung_rac": (C.thung_rac, False),
    "ds_quy_trinh": (C.ds_quy_trinh, False), "luu_quy_trinh": (C.luu_quy_trinh, True),
    "ds_muc_tieu": (C.ds_muc_tieu, False), "luu_muc_tieu": (C.luu_muc_tieu, False),
    "theo_doi_viec": (C.theo_doi_viec, False), "binh_chon_viec": (C.binh_chon_viec, False), "dinh_kem": (C.dinh_kem, False),
    "sao_chep_viec": (C.sao_chep_viec, False), "them_cot": (C.them_cot, False), "dat_nen_bang": (C.dat_nen_bang, False),
    "nhap_trello": (C.nhap_trello, True), "thanh_vien_nhom": (C.thanh_vien_nhom, False),
    "nen_thu_muc": (C.nen_thu_muc, False), "bo_phieu": (C.bo_phieu, False), "khoa_binh_chon": (C.khoa_binh_chon, False),
    "ghim_tin": (C.ghim_tin, False), "ds_ghim": (C.ds_ghim, False), "bang_tin": (C.bang_tin, False),
    "nhac_man_hinh": (C.nhac_man_hinh, False), "dat_thong_tin_cua_toi": (C.dat_thong_tin_cua_toi, False),
    "tim_theo_email": (C.tim_theo_email, False), "moi_ket_ban": (C.moi_ket_ban, False),
    "chap_nhan_ket_ban": (C.chap_nhan_ket_ban, False), "tu_choi_ket_ban": (C.tu_choi_ket_ban, False), "ds_ban_be": (C.ds_ban_be, False),
    # công ty, hạn nộp
    "ds_cong_ty": (C.ds_cong_ty, False), "luu_cong_ty": (C.luu_cong_ty, False), "theo_doi_cong_ty": (C.theo_doi_cong_ty, False),
    "ds_han_nop": (C.ds_han_nop, False), "luu_han_nop": (C.luu_han_nop, True), "giao_hang_loat": (C.giao_hang_loat, False),
    # ghi chú
    "ds_ghi_chu": (C.ds_ghi_chu, False), "tao_ghi_chu": (C.tao_ghi_chu, False), "sua_ghi_chu": (C.sua_ghi_chu, False),
    "xoa_ghi_chu": (C.xoa_ghi_chu, False), "khoi_phuc_ghi_chu": (C.khoi_phuc_ghi_chu, False),
    "xoa_han_viec": (C.xoa_han_viec, True), "xoa_han_ghi_chu": (C.xoa_han_ghi_chu, True), "don_thung_rac": (C.don_thung_rac, True),
    # lịch
    "lich": (C.lich, False), "tao_su_kien": (C.tao_su_kien, False), "xoa_su_kien": (C.xoa_su_kien, False),
    # khác
    "tong_quan": (C.tong_quan, False), "tim_file": (C.tim_file, False), "noi_tim_mac_dinh": (C.noi_tim_mac_dinh, False),
    "cau_hinh": (C.cau_hinh, False), "dat_cau_hinh": (C.dat_cau_hinh, True), "dat_email": (C.dat_email, True),
    "thong_tin_email": (C.thong_tin_email, False), "doc_nhat_ky": (C.doc_nhat_ky, True),
    # việc tự động: đến hẹn ra lệnh cho phần mềm khác (tu_dong.py)
    "ds_tu_dong": (TD.ds, False), "dat_tu_dong": (TD.dat, False), "chay_tu_dong": (TD.chay, False),
    "cong_cu_tu_dong": (TD.ds_cong_cu, False), "den_hen_tu_dong": (TD.den_hen, True),
    "xuat_dong_bo": (C.xuat_dong_bo, True), "nhap_dong_bo": (C.nhap_dong_bo, True), "dong_bo_online": (C.dong_bo_online, True),
}
# tham số mang nghĩa "người đang gọi"
NGUOI_GOI = ("boi", "tu", "nguoi_giao", "tao_boi", "nguoi_id")
# hàm có tham số nguoi_id nhưng xem chung được (không ép)
XEM_CHUNG = {"ds_ghi_chu", "lich", "tong_quan"}
# báo cáo / KPI / đánh giá: quản trị xem cả nhóm (nguoi_id bỏ trống = mọi người), người khác chỉ xem của mình
XEM_QUAN_TRI = {"bao_cao", "kpi", "ds_danh_gia"}
AI_XEM_DUOC = {"bao_cao", "kpi"}   # AI đọc số liệu để viết nhận xét; lưu đánh giá vẫn chỉ quản trị
CAU_HINH_AN = {"_email_mk"}
# xóa vĩnh viễn: chỉ người (quản trị) bấm, AI không gọi được
KHONG_CHO_AI = {"xoa_han_viec", "xoa_han_ghi_chu", "don_thung_rac"}


def goi(ten, tham_so=None, nguoi=None):
    """nguoi = {"id", "vai_tro"} của người đang gọi (None = máy chủ / hệ thống)."""
    if ten not in HAM:
        raise ValueError(f"không có lệnh {ten}")
    f, chi_qt = HAM[ten]
    kw = dict(tham_so or {})
    la_qt = nguoi is None or nguoi.get("vai_tro") == "quan_tri"
    if chi_qt and not la_qt:
        # người dùng tự đổi PIN / thông tin của mình được
        if not (ten == "luu_nguoi" and kw.get("id") == nguoi["id"] and not {"vai_tro", "an", "loai"} & set(kw)):
            raise PermissionError("chỉ người quản trị làm được việc này")
    if ten in KHONG_CHO_AI and nguoi is not None and nguoi.get("vai_tro") == "ai":
        raise PermissionError("xóa hẳn chỉ người quản trị tự bấm trong phần mềm – AI không được xóa hẳn")
    if ten == "dat_cau_hinh" and str(kw.get("k", "")).startswith("_"):
        raise PermissionError("khóa cấu hình riêng")
    ts = inspect.signature(f).parameters
    if nguoi is not None:
        for k in NGUOI_GOI:
            if k == "nguoi_id" and ten in XEM_QUAN_TRI:
                if not la_qt and not (nguoi.get("vai_tro") == "ai" and ten in AI_XEM_DUOC):
                    kw[k] = nguoi["id"]
                continue
            if k in ts:
                if not la_qt and kw.get(k) not in (None, "", nguoi["id"]) and not (k == "nguoi_id" and ten in XEM_CHUNG):
                    raise PermissionError(f"không làm thay người khác ({k})")
                if k == "nguoi_id" and ten in XEM_CHUNG:
                    kw.setdefault(k, nguoi["id"])
                elif not kw.get(k):
                    kw[k] = nguoi["id"]
    if ten in ("hop_thu", "ds_thong_bao", "doc_thong_bao") and nguoi is not None and not la_qt:
        kw["nguoi_id"] = nguoi["id"]
    if ten in ("doc_tin", "ds_nhom", "hop_thu", "ds_thong_bao", "doc_thong_bao") and "nguoi_id" not in kw and nguoi is not None:
        kw["nguoi_id"] = nguoi["id"]
    la = set(kw) - set(ts) if not any(p.kind == p.VAR_KEYWORD for p in ts.values()) else set()
    if la:
        raise ValueError(f"{ten}: tham số không hiểu: {', '.join(sorted(la))}")
    return f(**kw)


# ---------------- máy trạm: gọi qua máy chủ ----------------
def _tep_ket_noi():
    return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "QuanLyCongViec", "ket_noi.json")


def ket_noi():
    try:
        with open(_tep_ket_noi(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def luu_ket_noi(may_chu=None, token=None):
    p = _tep_ket_noi()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    d = {"may_chu": (may_chu or "").rstrip("/"), "token": token or ""} if may_chu else {}
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    return d


def goi_xa(may_chu, ten, tham_so=None, token="", cho=30):
    rq = urllib.request.Request(f"{may_chu}/api/{ten}", json.dumps(tham_so or {}, ensure_ascii=False).encode("utf-8"),
                                {"Content-Type": "application/json", "X-Token": token or ""})
    try:
        with urllib.request.urlopen(rq, timeout=cho) as r:
            d = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        d = json.loads(e.read().decode("utf-8") or "{}")
    if not d.get("ok"):
        raise RuntimeError(d.get("loi") or "máy chủ báo lỗi")
    return d.get("ket_qua")


def goi_tu_dong(ten, tham_so=None, nguoi=None):
    """Máy trạm (có ket_noi.json) -> máy chủ; còn lại -> CSDL trên máy này."""
    kn = ket_noi()
    if kn.get("may_chu"):
        return goi_xa(kn["may_chu"], ten, tham_so, kn.get("token", ""))
    if nguoi == "may_nay":  # người ngồi trước máy chủ
        nguoi = C.nguoi(C.cau_hinh("nguoi_may_nay", "chu")) or C.nguoi("chu")
    return goi(ten, tham_so, nguoi)
