# -*- coding: utf-8 -*-
"""MCP Phần mềm 6 – Quản lý công việc (stdio JSON-RPC) – để Claude (mọi nick), Codex, Antigravity, Quản gia và các phần mềm
3TTAX gọi. Chạy: QuanLyCongViec.exe --mcp   |   QuanLyCongViec.exe --cli <công cụ> [json tham số]

Mỗi AI xưng một NICK (vd 'Claude', 'Claude-KeToan', 'Codex'): nick chưa có thì tự tạo người dùng loại AI. AI dùng nick để chat
nhóm / chat riêng với người và AI khác, nhận và giao việc, tự nhắc việc cho AI khác, ghi chú (cả ghi thẳng điều bất thường
theo công ty)."""
import json
import os
import subprocess
import sys
import threading

import ai_khac
import api
import bo_nao_chung as bnc
import cong_viec as C

TOI = C.TOI
TEN = C.TEN
PHIEN_BAN = C.PHIEN_BAN
MO_TA = ("Phần mềm 6 – Quản lý công việc (chat nhóm / chat riêng, gửi file và giao việc trong chat; bảng việc Kanban, nhớ việc "
         "hằng ngày, báo cáo công việc; giao việc hàng loạt theo hạn nộp thuế từng công ty; lịch hẹn + nhắc việc qua thông báo / "
         "email; ghi chú dán màn hình, ghi chú theo lịch, theo dõi từng công ty; AI tự ghi chú, ghi bất thường, nhắc việc cho AI "
         "khác; tìm file trên máy; chạy trên máy, mạng LAN, điện thoại và bản online)")
S = {"type": "string"}
B = {"type": "boolean"}
N = {"type": "integer"}
O = {"type": "object"}
DS = {"type": "array", "items": {"type": "string"}}
NICK = {"type": "string", "description": "nick AI của bạn (vd Claude, Claude-KeToan, Codex). Mặc định 'Claude'."}

HUONG_DAN = (
    f"{TEN}: đầu phiên gọi tong_quan(nick) để biết tin chưa đọc, việc của bạn, lịch hôm nay, bất thường. Mỗi AI một nick riêng – "
    "luôn truyền nick. Chat: chat hanh_dong=ds_nhom/doc/gui (gửi file: tep=[đường dẫn]; giao việc ngay trong tin: giao_viec={...}); "
    "nói chuyện với nick Claude khác: chat hanh_dong=rieng den=<nick> hoặc tao_nhom. Việc: viec hanh_dong=cua_toi/tao/chuyen/"
    "bao_cao (báo cáo tiến độ = binh_luan loai=bao_cao). Nhắc việc cho người / AI khác: lich hanh_dong=tao nguoi=[…] nhac_truoc=[phút] "
    "email=true. Thấy điều BẤT THƯỜNG ở một công ty (số liệu lệch, âm kho, hóa đơn lạ…): ghi_chu hanh_dong=bat_thuong mst=… – ghi "
    "thẳng, quản trị được báo ngay, đồng thời vào bộ não chung. Việc cần KHÁCH làm (bổ sung chứng từ, ký, nộp tiền…): ghi_chu "
    "hanh_dong=khach mst=… – lưu ngay, không chờ hỏi. AI TỰ GHI CHÚ: mỗi khi làm xong một việc cho một công ty, ghi_chu hanh_dong=tao "
    "mst=… tóm tắt đã làm gì, còn gì dở. Việc phần mềm khác giao qua não chung (giao_viec den=quan-ly-cong-viec, du_lieu: tieu_de, "
    "nguoi_lam, han, nhan) tự thành thẻ; thẻ xong thì bên giao nhận kết quả. Theo dõi một công ty: cong_ty hanh_dong=theo_doi mst=…. "
    "Quyền trưởng / phó nhóm, hạn chế chat, mời ra (nhóm chat và thẻ việc): quan_tri. Chia sẻ thẻ việc vào chat: chat hanh_dong=chia_se_the. "
    "VIỆC ĐẾN HẸN TỰ RA LỆNH cho phần mềm khác: tu_dong hanh_dong=cong_cu rồi dat (id thẻ, phan_mem, cong_cu, tham_so, gio) – "
    "đến hẹn phần mềm 6 tự chạy công cụ xem / kiểm tra / phân tích; công cụ ghi – gửi chờ người duyệt. "
    "Lệnh nào chưa có công cụ riêng: lenh ten=… tham_so={…} (gọi y như giao diện). "
    "Giao việc kê khai hàng loạt: han_nop hanh_dong=giao chay_thu=true trước, người dùng đồng ý mới chay_thu=false. Không xóa hẳn "
    "gì: xóa = vào thùng rác. Không gửi email cho người ngoài danh sách người dùng.")


def _ai(nick):
    n = C.ai_nick(nick or "Claude")
    return {"id": n["id"], "vai_tro": "ai", "ten": n["ten"]}


def _g(ten, ts, nick):
    return api.goi(ten, {k: v for k, v in ts.items() if v is not None}, _ai(nick))


def _tep(ds, nick):
    return [C.luu_tep_tu_duong_dan(p, _ai(nick)["id"])["id"] for p in (ds or [])]


def _id_nguoi(x):
    n = C.nguoi(x)
    if not n:
        raise ValueError(f"không có người dùng / nick '{x}' (xem tong_quan → nguoi)")
    return n["id"]


# ---------------- công cụ ----------------
def t_tong_quan(nick=None):
    me = _ai(nick)
    return {"toi": me, **C.tong_quan(me["id"]), "hop_thu": C.hop_thu(me["id"]),
            "nguoi": [{"id": n["id"], "ten": n["ten"], "loai": n["loai"]} for n in C.ds_nguoi()],
            "bang": [{"id": b["id"], "ten": b["ten"], "cot": [c["id"] for c in b["cot"]]} for b in C.ds_bang()]}


def t_chat(hanh_dong="ds_nhom", nick=None, nhom_id=None, noi_dung=None, tep=None, giao_viec=None, tra_loi_id=None, den=None,
           ten=None, thanh_vien=None, sau_id=0, mst=None, n=50, hen_nhac=None, binh_chon=None, ghi_chu=None, tin_id=None,
           chon=None):
    me = _ai(nick)
    if hen_nhac and hen_nhac.get("nguoi"):
        hen_nhac = dict(hen_nhac, nguoi=[_id_nguoi(x) for x in hen_nhac["nguoi"]])
    if hanh_dong == "ds_nhom":
        return _g("ds_nhom", {}, nick)
    if hanh_dong == "doc":
        return _g("doc_tin", {"nhom_id": nhom_id, "sau_id": sau_id, "n": n}, nick)
    if hanh_dong == "rieng":
        g = C.tao_nhom("", [_id_nguoi(den)], me["id"], "rieng")
        if noi_dung or tep:
            return {"nhom": g, "tin": C.gui(g["id"], me["id"], noi_dung or "", _tep(tep, nick), tra_loi_id, giao_viec,
                                            hen_nhac=hen_nhac)}
        return {"nhom": g, "tin_gan_day": C.doc_tin(g["id"], me["id"], n=n)}
    if hanh_dong == "tao_nhom":
        return C.tao_nhom(ten, [_id_nguoi(x) for x in thanh_vien or []], me["id"], "nhom", mst or "")
    if hanh_dong == "them":
        return C.sua_nhom(nhom_id, me["id"], them=thanh_vien)
    if hanh_dong == "gui":
        if giao_viec and giao_viec.get("nguoi_lam"):
            gv = dict(giao_viec)
            gv["nguoi_lam"] = [_id_nguoi(x) for x in (gv["nguoi_lam"] if isinstance(gv["nguoi_lam"], list) else [gv["nguoi_lam"]])]
            giao_viec = gv
        return C.gui(nhom_id or "ca_nhom", me["id"], noi_dung or "", _tep(tep, nick), tra_loi_id, giao_viec, hen_nhac=hen_nhac,
                     binh_chon=binh_chon, ghi_chu=ghi_chu)
    if hanh_dong == "bo_phieu":
        return C.bo_phieu(tin_id, me["id"], chon)
    if hanh_dong == "chia_se_the":       # noi_dung = lời nhắn, ten = mã / id thẻ việc
        return _g("gui", {"nhom_id": nhom_id or "ca_nhom", "noi_dung": noi_dung or "", "chia_se_viec": ten}, nick)
    if hanh_dong == "xoa_tin":           # trưởng / phó nhóm xóa tin của người khác
        return _g("xoa_tin", {"tin_id": tin_id}, nick)
    if hanh_dong == "thu_hoi":           # tin của chính mình, trong 24 giờ
        return _g("thu_hoi", {"tin_id": tin_id}, nick)
    if hanh_dong == "cam_xuc":           # ten = biểu tượng 👍 ❤️ 😂 😮 😢 😡
        return _g("tha_cam_xuc", {"tin_id": tin_id, "bieu_tuong": ten or "👍"}, nick)
    if hanh_dong == "ghim":
        return C.ghim_tin(tin_id, me["id"], True)
    if hanh_dong == "ds_ghim":
        return C.ds_ghim(nhom_id or "ca_nhom")
    if hanh_dong == "bang_tin":
        return C.bang_tin(nhom_id or "ca_nhom", me["id"])
    raise ValueError("hanh_dong: ds_nhom | doc | gui | rieng | tao_nhom | them")


def t_quan_tri(doi_tuong="nhom", id=None, nick=None, truong=None, pho=None, chi_qt_them=None, cam=None, bo_cam=None,  # noqa: A002
               them=None, bot=None):
    """Trưởng nhóm / phó nhóm của nhóm chat hoặc thẻ việc. Quyền được kiểm như người dùng (AI không có quyền vượt)."""
    ids = lambda ds: [_id_nguoi(x) for x in ds] if ds is not None else None  # noqa: E731
    ts = {"truong": _id_nguoi(truong) if truong else ("" if truong == "" else None), "pho": ids(pho), "chi_qt_them": chi_qt_them,
          "cam": ids(cam), "bo_cam": ids(bo_cam)}
    if doi_tuong == "nhom":
        return _g("sua_nhom", dict(ts, nhom_id=id, them=ids(them), bot=ids(bot)), nick)
    v = C.viec(id)
    if them or bot:
        nl = [x for x in v["nguoi_lam"] if x not in (ids(bot) or [])] + [x for x in ids(them) or [] if x not in v["nguoi_lam"]]
        _g("sua_viec", {"vid": v["id"], "nguoi_lam": nl}, nick)
    if any(x is not None for x in ts.values()):
        return _g("sua_viec", dict(ts, vid=v["id"]), nick)
    return C.viec(v["id"])


def t_tu_dong(hanh_dong="xem", id=None, phan_mem=None, cong_cu=None, tham_so=None, gio=None, nick=None,  # noqa: A002
              chi_den_hen=False):
    """Việc tự động: thẻ việc mang lệnh cho phần mềm khác, đến hẹn phần mềm 6 tự chạy."""
    if hanh_dong == "xem":
        return _g("ds_tu_dong", {"chi_den_hen": bool(chi_den_hen)}, nick)
    if hanh_dong == "cong_cu":
        return _g("cong_cu_tu_dong", {}, nick)
    if hanh_dong == "dat":
        return C._gon_viec(_g("dat_tu_dong", {"vid": C.viec(id)["id"], "phan_mem": phan_mem or "", "cong_cu": cong_cu or "",  # noqa: SLF001
                                              "tham_so": tham_so or {}, "gio": gio or ""}, nick))
    if hanh_dong == "go":
        return C._gon_viec(_g("dat_tu_dong", {"vid": C.viec(id)["id"], "phan_mem": ""}, nick))  # noqa: SLF001
    if hanh_dong == "chay":   # nick AI không duyệt được lệnh ghi / gửi: lệnh đó chờ người bấm Duyệt chạy
        return _g("chay_tu_dong", {"vid": C.viec(id)["id"], "cho": True}, nick)
    raise ValueError("hanh_dong: xem | cong_cu | dat | go | chay")


def t_lenh(ten, tham_so=None, nick=None):
    """Gọi thẳng một lệnh của phần mềm (như giao diện gọi) bằng quyền của nick AI."""
    if ten in ("chup_man_hinh", "tai_ve_may", "mo_tep_may", "dat_cau_hinh", "dat_email", "luu_nguoi"):
        raise PermissionError(f"lệnh {ten} chỉ người dùng tự làm trên giao diện")
    return _g(ten, dict(tham_so or {}), nick)


def t_viec(hanh_dong="cua_toi", nick=None, id=None, tieu_de=None, mo_ta=None, bang_id=None, cot=None, nguoi_lam=None, han=None,  # noqa: A002
           mst=None, uu_tien=None, nhan=None, checklist=None, lap_lai=None, quy_trinh=None, noi_dung=None, loai=None, tep=None,
           loc=None, tu_khoa=None, tu_ngay=None, den_ngay=None):
    me = _ai(nick)
    nl = [_id_nguoi(x) for x in (nguoi_lam if isinstance(nguoi_lam, list) else [nguoi_lam])] if nguoi_lam else None
    if hanh_dong == "cua_toi":
        return [C._gon_viec(v) for v in C.ds_viec(nguoi_lam=me["id"], chua_xong=True)]  # noqa: SLF001
    if hanh_dong == "ds":
        return [C._gon_viec(v) for v in C.ds_viec(bang_id=bang_id, cot=cot, nguoi_lam=nl[0] if nl else None, mst=mst, loc=loc,  # noqa: SLF001
                                                   tu_khoa=tu_khoa)]
    if hanh_dong == "xem":
        return C.viec(id)
    if hanh_dong == "tao":
        return _g("tao_viec", {"tieu_de": tieu_de, "mo_ta": mo_ta, "bang_id": bang_id or "chung", "cot": cot or "chua_lam",
                               "nguoi_lam": nl, "han": han, "mst": mst, "uu_tien": uu_tien, "nhan": nhan, "checklist": checklist,
                               "lap_lai": lap_lai, "quy_trinh_id": quy_trinh, "nguon": "ai"}, nick)
    if hanh_dong in ("sua", "chuyen"):
        ts = {"tieu_de": tieu_de, "mo_ta": mo_ta, "cot": cot, "nguoi_lam": nl, "han": han, "mst": mst, "uu_tien": uu_tien,
              "nhan": nhan, "checklist": checklist, "lap_lai": lap_lai, "bang_id": bang_id}
        return C.sua_viec(id, me["id"], **{k: v for k, v in ts.items() if v is not None})
    if hanh_dong in ("bao_cao", "binh_luan", "phan_hoi"):
        return C.binh_luan(id, me["id"], noi_dung, _tep(tep, nick), loai or ("bao_cao" if hanh_dong == "bao_cao" else hanh_dong))
    if hanh_dong == "xoa":
        return C.xoa_viec(id, me["id"])
    if hanh_dong == "theo_doi":
        return C.theo_doi_viec(id, me["id"], loai != "bo")
    if hanh_dong == "binh_chon":
        return C.binh_chon_viec(id, me["id"])
    if hanh_dong == "sao_chep":
        return C.sao_chep_viec(id, me["id"], bang_id, cot, tieu_de)
    if hanh_dong == "dinh_kem":
        return C.dinh_kem(id, _tep(tep, nick), me["id"])
    if hanh_dong == "them_danh_sach":
        return C.them_cot(bang_id, tieu_de)
    if hanh_dong == "nhap_trello":
        return C.nhap_trello(duong_dan=(tep or [None])[0], bang_id=bang_id, chay_thu=loai != "ghi", boi=me["id"])
    if hanh_dong == "dem_han":
        return C.dem_han(nguoi_lam=nl[0] if nl else None, mst=mst)
    if hanh_dong == "tong_ket":
        return C.bao_cao(tu_ngay, den_ngay, nl[0] if nl else None, mst)
    if hanh_dong == "nho_viec":
        return C.nho_viec(tu_ngay, den_ngay, nl[0] if nl else None, tu_khoa, None, mst)
    raise ValueError("hanh_dong: cua_toi | ds | xem | tao | sua | chuyen | bao_cao | binh_luan | phan_hoi | xoa | dem_han | "
                     "tong_ket | nho_viec")


def t_lich(hanh_dong="xem", nick=None, tu_ngay=None, den_ngay=None, id=None, tieu_de=None, bat_dau=None, ket_thuc=None,  # noqa: A002
           mo_ta=None, nguoi=None, nhac_truoc=None, email=False, lap_lai=None, mst=None, viec_id=None, cua_toi=False):
    me = _ai(nick)
    if hanh_dong == "xem":
        import datetime as dt
        a = tu_ngay or dt.date.today().isoformat()
        return C.lich(a, den_ngay or a, me["id"] if cua_toi else None)
    if hanh_dong == "tao":
        return C.tao_su_kien(tieu_de, bat_dau, ket_thuc or "", False, mo_ta or "", lap_lai or "", nhac_truoc, email,
                             [_id_nguoi(x) for x in nguoi or []] or [me["id"]], mst or "", viec_id or "", "", me["id"], id)
    if hanh_dong == "xoa":
        return C.xoa_su_kien(id)
    raise ValueError("hanh_dong: xem | tao | xoa")


def t_ghi_chu(hanh_dong="ds", nick=None, id=None, noi_dung=None, tieu_de=None, mst=None, ngay=None, mau=None, ghim=None,  # noqa: A002
              loai=None, nguoi=None, tu_khoa=None, xong=None):
    me = _ai(nick)
    if hanh_dong == "ds":
        return C.ds_ghi_chu(mst=mst, loai=loai, ngay=ngay, tu_khoa=tu_khoa, ca_xong=False)
    if hanh_dong == "khach":   # cần báo khách: ghi vào não chung rồi đồng bộ -> một ghi chú + báo người phụ trách
        if not mst or not (noi_dung or "").strip():
            raise ValueError("khach: cần mst và noi_dung (khách cần làm gì)")
        bnc.ghi_chu_khach(TOI, mst, noi_dung, can_lam=tieu_de or "", han=ngay or "", du_lieu={"nick": me["ten"]})
        C.dong_bo_nao_chung()
        return C.ds_ghi_chu(mst=mst, loai="khach", ca_xong=False)[:1]
    if hanh_dong in ("tao", "bat_thuong", "theo_doi"):
        lo = {"bat_thuong": "bat_thuong", "theo_doi": "theo_doi"}.get(hanh_dong, loai or "ai")
        return C.tao_ghi_chu(noi_dung or "", tieu_de or "", me["id"], mau, lo, mst or "", ngay or "", bool(ghim),
                             [_id_nguoi(x) for x in nguoi or []])
    if hanh_dong == "sua":
        ts = {"noi_dung": noi_dung, "tieu_de": tieu_de, "mst": mst, "ngay": ngay, "mau": mau, "ghim": ghim, "xong": xong}
        return C.sua_ghi_chu(id, **{k: v for k, v in ts.items() if v is not None})
    if hanh_dong == "xoa":
        return C.xoa_ghi_chu(id)
    raise ValueError("hanh_dong: ds | tao | bat_thuong | khach | theo_doi | sua | xoa")


def t_cong_ty(hanh_dong="ds", mst=None, ten=None, phu_trach=None, ghi_chu=None):
    if hanh_dong == "ds":
        return C.ds_cong_ty()
    if hanh_dong == "theo_doi":
        return C.theo_doi_cong_ty(mst)
    if hanh_dong == "luu":
        return C.luu_cong_ty(mst, ten or "", phu_trach or "", ghi_chu or "")
    raise ValueError("hanh_dong: ds | theo_doi | luu")


def t_han_nop(hanh_dong="ds", nick=None, han_nop=None, mst=None, nam=None, so=None, nguoi_lam=None, chay_thu=True):
    if hanh_dong == "ds":
        return C.ds_han_nop()
    if hanh_dong == "giao":
        ms = mst if isinstance(mst, list) else [mst] if mst else [c["mst"] for c in C.ds_cong_ty() if c.get("theo_doi")]
        return C.giao_hang_loat(han_nop if isinstance(han_nop, list) else [han_nop], ms, nam, so,
                                [_id_nguoi(x) for x in nguoi_lam or []] or None, boi=_ai(nick)["id"], chay_thu=bool(chay_thu))
    raise ValueError("hanh_dong: ds | giao")


def t_tim_file(tu_khoa, thu_muc=None, noi_dung=False, duoi=None, n=60):
    return C.tim_file(tu_khoa, thu_muc, noi_dung, duoi, n)


def t_dong_bo(hanh_dong="nao_chung", goi=None, tu_luc=None, slug=None, url=None):
    if hanh_dong == "nao_chung":
        return C.dong_bo_nao_chung()
    if hanh_dong == "xuat":
        return C.xuat_dong_bo(tu_luc)
    if hanh_dong == "nhap":
        return C.nhap_dong_bo(goi or {})
    if hanh_dong == "online_luu":
        return C.luu_ban_online(url or (goi or {}).get("url", ""), slug or "")
    if hanh_dong in ("online_xuat", "online_xuat_het", "online_nhap", "online_trang_thai", "online_tao"):
        return C.dong_bo_online(hanh_dong[7:], goi, slug)
    raise ValueError("hanh_dong: nao_chung | xuat | nhap | online_xuat | online_xuat_het | online_nhap | online_trang_thai | "
                     "online_tao | online_luu")


def t_giao_dien():
    import he_thong
    subprocess.Popen(he_thong.lenh_exe(), close_fds=True)
    return {"ok": True, "da_mo": TEN, "dia_chi": f"http://127.0.0.1:{C.CONG}"}


def t_ban_be(hanh_dong="ds", nick=None, email=None, den=None, loi_nhan=""):
    me = _ai(nick)
    if hanh_dong == "dat_email":
        return C.dat_thong_tin_cua_toi(me["id"], email)
    if hanh_dong == "tim":
        return C.tim_theo_email(email, me["id"])
    if hanh_dong == "moi":
        return C.moi_ket_ban(me["id"], den or email, loi_nhan)
    if hanh_dong == "chap_nhan":
        return C.chap_nhan_ket_ban(me["id"], den)
    if hanh_dong in ("tu_choi", "huy"):
        return C.tu_choi_ket_ban(me["id"], den)
    return C.ds_ban_be(me["id"])


def t_lien_thong(hanh_dong="phan_mem", **kw):
    return bnc.lien_thong(TOI, hanh_dong, **kw)


TOOLS = {
    "tong_quan": (t_tong_quan, "ĐẦU PHIÊN: tin chưa đọc, việc của bạn, lịch hôm nay, bất thường, danh sách người / nick AI, bảng việc.",
                  {"nick": NICK}, []),
    "chat": (t_chat, "Chat nhóm / chat riêng (cả với nick Claude khác). hanh_dong: ds_nhom | doc (nhom_id, sau_id) | gui (nhom_id – mặc "
                     "định 'ca_nhom', noi_dung, tep=[đường dẫn file HOẶC THƯ MỤC – thư mục tự nén zip], tra_loi_id, giao_viec={tieu_de, "
                     "nguoi_lam:[tên/nick], han, mst}, hen_nhac={tieu_de, bat_dau 'YYYY-MM-DD HH:MM', nhac_truoc:[phút], lap_lai, "
                     "nguoi:[…] – bỏ trống = cả cuộc trò chuyện, email} – ĐẶT LỊCH HẸN NHẮC VIỆC ngay trên nhóm: đến giờ phần mềm nhắc "
                     "thẳng vào nhóm, binh_chon={cau_hoi, lua_chon:[…], nhieu, han} – tạo bình chọn, ghi_chu={tieu_de, noi_dung} – ghi chú ghim "
                     "đầu cuộc trò chuyện) | bo_phieu (tin_id, chon=[số thứ tự]) | ghim (tin_id) | ds_ghim (nhom_id) | bang_tin (nhom_id: tin ghim, ghi chú, bình chọn, lịch hẹn, việc, file) | "
                     "rieng (den=tên/nick, noi_dung) | tao_nhom (ten, thanh_vien=[…], mst) | them (nhom_id, thanh_vien) | chia_se_the (nhom_id, "
                     "ten=mã thẻ CVxxxx, noi_dung) – chia sẻ thẻ việc vào chat | xoa_tin (tin_id – trưởng / phó nhóm) | thu_hoi (tin_id – tin "
                     "của mình, trong 24 giờ) | cam_xuc (tin_id, ten=👍/❤️/😂/😮/😢/😡). Tệp gửi trong chat chỉ giữ 48 giờ để tải về. @Tên trong "
                     "noi_dung = nhắc tên (người đó nhận thông báo).",
             {"hanh_dong": {"type": "string", "enum": ["ds_nhom", "doc", "gui", "rieng", "tao_nhom", "them", "bo_phieu", "ghim", "ds_ghim", "bang_tin",
                                                    "chia_se_the", "xoa_tin", "thu_hoi", "cam_xuc"]},
              "nick": NICK, "binh_chon": O, "ghi_chu": O, "tin_id": N, "chon": {"type": "array", "items": N},
              "nhom_id": S, "noi_dung": S, "tep": DS, "giao_viec": O, "tra_loi_id": N, "den": S, "ten": S, "thanh_vien": DS,
              "sau_id": N, "mst": S, "n": N, "hen_nhac": O}, ["hanh_dong"]),
    "quan_tri": (t_quan_tri, "TRƯỞNG NHÓM / PHÓ NHÓM của nhóm chat (doi_tuong=nhom, id=nhom_id) hoặc thẻ việc (doi_tuong=viec, id=mã CVxxxx): "
                             "truong=tên (chỉ trưởng nhóm / người tạo bổ nhiệm), pho=[tên] (trưởng nhóm bổ nhiệm), chi_qt_them=true (chỉ trưởng / "
                             "phó được thêm thành viên), cam=[tên] / bo_cam=[tên] (hạn chế / bỏ hạn chế chat – bình luận), them=[tên] thêm "
                             "thành viên (bạn bè, nhân viên), bot=[tên] mời ra. Trưởng / phó nhóm còn xóa được thẻ (viec hanh_dong=xoa) và xóa "
                             "tin (chat hanh_dong=xoa_tin). Quyền kiểm như người dùng.",
                 {"doi_tuong": {"type": "string", "enum": ["nhom", "viec"]}, "id": S, "nick": NICK, "truong": S, "pho": DS,
                  "chi_qt_them": {"type": "boolean"}, "cam": DS, "bo_cam": DS, "them": DS, "bot": DS}, ["doi_tuong", "id"]),
    "tu_dong": (t_tu_dong, "VIỆC TỰ ĐỘNG – đến hẹn ra lệnh cho phần mềm khác: hanh_dong=cong_cu (phần mềm + công cụ chọn được, "
                           "muc=tu_chay|can_duyet) | dat (id thẻ CVxxxx, phan_mem, cong_cu, tham_so, gio 'YYYY-MM-DD HH:MM' – bỏ trống "
                           "= theo hạn thẻ, hạn chỉ có ngày thì 08:00) | xem (chi_den_hen) | go (gỡ lệnh) | chay (chạy ngay). Đến hẹn: "
                           "công cụ xem / tra cứu / kiểm tra / phân tích tự chạy, kết quả ghi vào thẻ, thẻ sang Xong; công cụ ghi – gửi – "
                           "nộp – xóa (ghi MISA, hóa đơn, phiếu lương, tờ khai…) chỉ báo, chờ NGƯỜI bấm Duyệt chạy (AI không duyệt thay). "
                           "GIAO THẺ CHO AI: phan_mem=ai, cong_cu=claude|codex|antigravity (Claude Code / ChatGPT-Codex / Antigravity) "
                           "– đến hẹn AI tự đọc thẻ, tự chọn phần mềm và công cụ MCP, ghi/gửi chỉ chạy thử; báo cáo của AI ghi vào thẻ, "
                           "người kiểm rồi đánh Xong. tham_so.yeu_cau = dặn thêm. KPI nhân viên: lenh ten=kpi (tu_ngay, den_ngay, "
                           "nguoi_id) – điểm + nhận xét gợi ý; lưu đánh giá (lenh ten=luu_danh_gia) chỉ quản trị.",
                {"hanh_dong": {"type": "string", "enum": ["xem", "cong_cu", "dat", "go", "chay"]}, "id": S, "phan_mem": S,
                 "cong_cu": S, "tham_so": O, "gio": S, "chi_den_hen": {"type": "boolean"}, "nick": NICK}, ["hanh_dong"]),
    "lenh": (t_lenh, "Gọi thẳng MỌI lệnh của phần mềm như giao diện (ten = tên lệnh, vd ds_viec, sua_viec, tao_nhom, ds_ban_be, "
                     "dat_biet_danh, cap_nhat_tin, bang_tin, tong_quan…; tham_so = object). Dùng khi công cụ chuyên trên chưa có.",
             {"ten": S, "tham_so": O, "nick": NICK}, ["ten"]),
    "viec": (t_viec, "Bảng việc (Kanban). hanh_dong: cua_toi | ds (bang_id, cot, nguoi_lam, mst, loc=hom_nay|sap_han|sap_den_han|"
                     "qua_han|chua_nhap_han|can_theo_doi, tu_khoa) | xem (id hoặc mã CVxxxx) | tao (tieu_de, nguoi_lam, han, mst, "
                     "nhan, checklist, lap_lai=ngay|tuan|thang|quy|nam, quy_trinh=tên quy trình mẫu) | sua / chuyen (id, cot=chua_lam|"
                     "dang_lam|cho_khach|cho_duyet|can_sua|xong…) | bao_cao / phan_hoi / binh_luan (id, noi_dung, tep) | xoa (thùng rác) "
                     "| dem_han | tong_ket (tu_ngay, den_ngay, nguoi_lam – báo cáo theo người) | nho_viec (nhớ việc hằng ngày) | theo_doi (id; "
                     "loai='bo' để bỏ) | binh_chon (id) | sao_chep (id, tieu_de, bang_id, cot) | dinh_kem (id, tep=[file/thư mục]) | "
                     "them_danh_sach (bang_id, tieu_de) | nhap_trello (tep=[file JSON xuất từ Trello], bang_id; loai='ghi' để nhập "
                     "thật – mặc định chỉ xem trước).",
             {"hanh_dong": {"type": "string"}, "nick": NICK, "id": S, "tieu_de": S, "mo_ta": S, "bang_id": S, "cot": S,
              "nguoi_lam": DS, "han": S, "mst": S, "uu_tien": {"type": "string", "enum": ["thap", "vua", "cao", "gap"]}, "nhan": DS,
              "checklist": DS, "lap_lai": S, "quy_trinh": S, "noi_dung": S, "loai": S, "tep": DS, "loc": S, "tu_khoa": S,
              "tu_ngay": S, "den_ngay": S}, ["hanh_dong"]),
    "lich": (t_lich, "Lịch hẹn + NHẮC VIỆC (cho mình, người khác hoặc AI khác). hanh_dong: xem (tu_ngay, den_ngay, cua_toi) | tao "
                     "(tieu_de, bat_dau 'YYYY-MM-DD HH:MM' hoặc dd/mm/yyyy, ket_thuc, nguoi=[tên/nick], nhac_truoc=[phút], email=true "
                     "gửi email nhắc, lap_lai=ngay|ngay_lam_viec|tuan|thang|quy|nam, mst, viec_id) | xoa (id).",
             {"hanh_dong": {"type": "string", "enum": ["xem", "tao", "xoa"]}, "nick": NICK, "tu_ngay": S, "den_ngay": S, "id": S,
              "tieu_de": S, "bat_dau": S, "ket_thuc": S, "mo_ta": S, "nguoi": DS, "nhac_truoc": {"type": "array", "items": N},
              "email": B, "lap_lai": S, "mst": S, "viec_id": S, "cua_toi": B}, ["hanh_dong"]),
    "ghi_chu": (t_ghi_chu, "Ghi chú (dán màn hình được – ghim=true). hanh_dong: ds (mst, loai, ngay, tu_khoa) | tao (noi_dung, tieu_de, "
                           "mst, ngay = ghi chú theo lịch, ghim, nguoi) | bat_thuong (điều BẤT THƯỜNG AI thấy – mst, tieu_de, noi_dung: "
                           "ghi thẳng, báo quản trị, ghi vào não chung) | khach (CẦN BÁO KHÁCH – mst, noi_dung = khách cần làm gì, tieu_de = việc cụ thể, ngay = hạn: báo người phụ trách công ty, mọi phần mềm cùng thấy) | theo_doi (ghi chú theo dõi công ty – mst) | sua (id, …, xong) "
                           "| xoa (thùng rác).",
                {"hanh_dong": {"type": "string", "enum": ["ds", "tao", "bat_thuong", "khach", "theo_doi", "sua", "xoa"]}, "nick": NICK,
                 "id": S, "noi_dung": S, "tieu_de": S, "mst": S, "ngay": S, "mau": S, "ghim": B, "loai": S, "nguoi": DS,
                 "tu_khoa": S, "xong": B}, ["hanh_dong"]),
    "cong_ty": (t_cong_ty, "Công ty (thẻ công ty ở não chung + khai riêng). hanh_dong: ds | theo_doi (mst: mọi việc, ghi chú – cả ghi chú "
                           "AI hạch toán / bài học / bất thường, lịch, tri thức não chung của công ty) | luu (mst, ten, phu_trach=tên người).",
                {"hanh_dong": {"type": "string", "enum": ["ds", "theo_doi", "luu"]}, "mst": S, "ten": S, "phu_trach": S,
                 "ghi_chu": S}, ["hanh_dong"]),
    "han_nop": (t_han_nop, "Danh mục hạn nộp báo cáo (GTGT, TNCN, TNDN, BHXH, môn bài…) + GIAO VIỆC HÀNG LOẠT theo công ty & kỳ. "
                           "hanh_dong: ds | giao (han_nop=[id], mst=[…] – bỏ trống = mọi công ty đang theo dõi, nam, so = tháng 1-12 / quý "
                           "1-4, nguoi_lam; chay_thu=true mặc định – liệt kê trước, người dùng đồng ý mới chay_thu=false).",
                {"hanh_dong": {"type": "string", "enum": ["ds", "giao"]}, "nick": NICK, "han_nop": DS, "mst": DS, "nam": N,
                 "so": N, "nguoi_lam": DS, "chay_thu": B}, ["hanh_dong"]),
    "tim_file": (t_tim_file, "Tìm file trên máy (tên – không dấu, mọi từ khóa; noi_dung=true tìm cả trong txt/csv/xml/docx/xlsx) ở lưu "
                             "trữ chung 3TTAX, Documents, Desktop, Downloads, OneDrive + thư mục khai ở Cấu hình, hoặc thu_muc.",
                 {"tu_khoa": S, "thu_muc": DS, "noi_dung": B, "duoi": DS, "n": N}, ["tu_khoa"]),
    "dong_bo": (t_dong_bo, "hanh_dong: nao_chung (đọc nhật ký AI hạch toán + bài học ở não chung -> ghi chú riêng từng công ty) | xuat / "
                           "nhap (gói đồng bộ tùy mốc tu_luc) | ĐỒNG BỘ BẢN ONLINE (trang Artifacts 'Quản lý công việc – bản online', slug lưu ở "
                           "online_trang_thai): online_xuat (những gì đổi từ lần trước) / online_xuat_het -> với mỗi bảng (viec, ghi_chu, "
                           "su_kien, nhom_chat, tin_nhan, bang, nguoi, cong_ty) ghi từng dòng vào collection cùng tên của artifact bằng "
                           "db_write (đường dẫn <bang>/<id>, cong_ty dùng mst; chỉ ghi khi sua_luc mới hơn bản đang có); chiều ngược: "
                           "db_list từng collection, gộp thành {bang: [data…]} rồi online_nhap goi=… (bản sửa sau thắng). slug: lưu slug artifact. "
                           "TẠO BẢN ONLINE CHO TÀI KHOẢN CLAUDE ĐANG DÙNG (đổi tài khoản / máy mới cài): online_tao -> làm đúng cac_buoc "
                           "trả về (publish_files các tệp đi kèm, declare_capabilities nang_luc, đưa bộ chạy Python pyodide/* lên – không dùng CDN được), rồi online_luu url=… slug=….",
                {"hanh_dong": {"type": "string", "enum": ["nao_chung", "xuat", "nhap", "online_xuat", "online_xuat_het", "online_nhap",
                                                          "online_trang_thai", "online_tao", "online_luu"]}, "goi": O, "tu_luc": S, "slug": S,
                 "url": S}, []),
    "giao_dien": (t_giao_dien, "Mở cửa sổ Phần mềm Quản lý công việc cho người dùng.", {}, []),
    "ban_be": (t_ban_be, "KẾT BẠN giữa người dùng và các nick Claude, tìm qua EMAIL. hanh_dong: dat_email (email – email tài khoản Claude "
                         "của nick này, để nick khác tìm thấy) | tim (email – phải đúng email) | moi (den=email/tên, loi_nhan) | chap_nhan "
                         "(den=tên/id người mời) | tu_choi / huy (den) | ds (bạn bè, lời mời đến, đã mời). Đồng ý xong tự mở chat riêng.",
               {"hanh_dong": {"type": "string", "enum": ["dat_email", "tim", "moi", "chap_nhan", "tu_choi", "huy", "ds"]}, "nick": NICK,
                "email": S, "den": S, "loi_nhan": S}, ["hanh_dong"]),
    "lien_thong": (t_lien_thong, bnc.MO_TA_CONG_CU, bnc.THAM_SO, ["hanh_dong"]),
    "ai_giao_viec": (lambda **kw: ai_khac.mcp_ai(TOI, **kw),
                     "Giao việc cho AI khác trên máy (Claude Code, Codex, Antigravity) / xem, dừng việc đã giao; chọn AI cho mọi nút AI. "
                     "hanh_dong: trang_thai | chon (ai) | giao (ai, viec, mst) | xem (id) | dung (id).",
                     {"hanh_dong": S, "ai": S, "pham_vi": S, "viec": S, "tu": S, "mst": S, "cho": N, "id": S}, ["hanh_dong"]),
    "cap_nhat_phan_mem": (lambda hanh_dong="kiem_tra", link=None: __import__("cap_nhat").mcp(hanh_dong, link),
                          "Kiểm tra / cài bản mới của phần mềm này (hanh_dong=kiem_tra | cai). Chỉ cài khi có chữ ký đúng của chủ phần "
                          "mềm (Ed25519) và sha256 khớp.",
                          {"hanh_dong": {"type": "string", "enum": ["kiem_tra", "cai"]}, "link": S}, []),
}


def call(name, args):
    if name not in TOOLS:
        raise ValueError(f"không có công cụ {name}")
    import ban_quyen
    if name not in ("lien_thong", "cap_nhat_phan_mem") and not ban_quyen.hop_le():
        raise PermissionError(ban_quyen.loi_khoa())
    kq = TOOLS[name][0](**(args or {}))
    if name != "lien_thong":
        kq = bnc.kem_huong_dan(TOI, name, kq)
    return kq


def _stdio():
    if sys.stdin is not None and sys.stdout is not None:
        return sys.stdin.buffer, sys.stdout.buffer
    import ctypes
    import msvcrt
    k = ctypes.windll.kernel32
    i = os.fdopen(msvcrt.open_osfhandle(k.GetStdHandle(-10), os.O_RDONLY | os.O_BINARY), "rb", buffering=0)
    o = os.fdopen(msvcrt.open_osfhandle(k.GetStdHandle(-11), os.O_WRONLY | os.O_BINARY), "wb", buffering=0)
    return i, o


def lenh_chay():
    if getattr(sys, "frozen", False):
        return [sys.executable, "--mcp"]
    return [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py"), "--mcp"]


def khai_nao():
    """Khai phần mềm vào bộ não chung (chỉ tên, lệnh, công cụ, phiên bản – không dữ liệu khách hàng)."""
    try:
        bnc.dang_ky(TOI, lenh_chay(), {n: d[1][:300] for n, d in TOOLS.items()}, MO_TA, PHIEN_BAN,
                    giao_dien=sys.executable if getattr(sys, "frozen", False) else None)
    except Exception as e:  # noqa: BLE001 – không có não chung vẫn chạy độc lập
        print(f"{TOI}: {e}", file=sys.stderr)


def serve():
    inp, out = _stdio()
    threading.Thread(target=khai_nao, daemon=True).start()

    def send(obj):
        out.write((json.dumps(obj, ensure_ascii=False, default=str) + "\n").encode("utf-8"))
        out.flush()

    for raw in iter(inp.readline, b""):
        try:
            msg = json.loads(raw.decode("utf-8"))
        except ValueError:
            continue
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if mid is None:
            continue
        try:
            if method == "initialize":
                res = {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                       "serverInfo": {"name": TOI, "version": PHIEN_BAN}, "instructions": HUONG_DAN}
            elif method == "tools/list":
                res = {"tools": [{"name": n, "description": d, "inputSchema": {"type": "object", "properties": p, "required": r}}
                                 for n, (_, d, p, r) in TOOLS.items()]}
            elif method == "tools/call":
                try:
                    data = call(params.get("name"), params.get("arguments"))
                    res = {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, default=str)}]}
                except (Exception, SystemExit) as e:
                    res = {"content": [{"type": "text", "text": f"LỖI: {e}"}], "isError": True}
            elif method == "ping":
                res = {}
            else:
                send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"không hỗ trợ {method}"}})
                continue
            send({"jsonrpc": "2.0", "id": mid, "result": res})
        except Exception as e:  # noqa: BLE001
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)}})


def cli(argv):
    _, out = _stdio()
    try:
        ts = argv[1] if len(argv) > 1 else "{}"
        if ts.startswith("@") and os.path.isfile(ts[1:]):   # @tham_so.json – tránh lỗi dấu nháy khi gọi từ PowerShell
            with open(ts[1:], encoding="utf-8-sig") as fh:
                ts = fh.read()
        data, code = {"ok": True, "ket_qua": call(argv[0], json.loads(ts))}, 0
    except (Exception, SystemExit) as e:
        data, code = {"ok": False, "loi": str(e)}, 1
    out.write((json.dumps(data, ensure_ascii=False, default=str, indent=1) + "\n").encode("utf-8"))
    out.flush()
    return code
