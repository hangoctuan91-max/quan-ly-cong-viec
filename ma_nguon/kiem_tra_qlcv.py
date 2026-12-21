# -*- coding: utf-8 -*-
"""Kiểm thử nhanh Phần mềm 6 trước khi đóng gói (bo_cai/build.py gọi; lỗi thì dừng build). Chạy trên dữ liệu TẠM – không đụng
dữ liệu thật, não chung thật, thư mục tải về thật."""
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request

for _s in (sys.stdout, sys.stderr):  # cửa sổ lệnh Windows mặc định cp1252: in tiếng Việt khỏi lỗi
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

T = tempfile.mkdtemp(prefix="qlcv_kt_")
for k in ("BO_NAO_CHUNG", "BO_NAO_RIENG_GOC", "BO_LUU_TRU_TRO", "QLCV_BQ_THU", "QLCV_CAU_NOI", "QLCV_TAI_VE", "QLCV_DU_LIEU"):
    os.environ[k] = os.path.join(T, k)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import api  # noqa: E402
import cong_viec as C  # noqa: E402
import may_chu as M  # noqa: E402
import mcp_server  # noqa: E402

LOI = []


def kt(ten, dk):
    print(("ĐẠT " if dk else "LỖI ") + ten)
    if not dk:
        LOI.append(ten)


C._db()  # noqa: SLF001
chu = C.nguoi("chu")
nv = C.luu_nguoi("Nhân viên kiểm tra")
ban = C.luu_nguoi("Người ngoài nhóm")

# việc + công ty / MST + chia sẻ thẻ vào chat
v = C.tao_viec("Kê khai thuế quý", nguoi_lam=[nv["id"]], mst="0101234567", cong_ty="Công ty Thử")
kt("tạo thẻ việc có mã", v["ma"].startswith("CV"))
g = C.tao_nhom("Nhóm kiểm tra", [nv["id"]], chu["id"], "nhom")
t = C.gui(g["id"], chu["id"], "xem thẻ", chia_se_viec=v["ma"])
kt("chia sẻ thẻ vào chat", t["loai"] == "giao_viec" and t["viec_id"] == v["id"])

# trưởng / phó nhóm, hạn chế chat
C.sua_nhom(g["id"], chu["id"], truong=chu["id"], pho=[nv["id"]], chi_qt_them=True)
try:
    C.sua_nhom(g["id"], ban["id"], them=[ban["id"]])
    kt("người ngoài không tự vào nhóm", False)
except (PermissionError, ValueError):
    kt("người ngoài không tự vào nhóm", True)
C.sua_nhom(g["id"], chu["id"], them=[ban["id"]], cam=[ban["id"]])
try:
    C.gui(g["id"], ban["id"], "xin chào")
    kt("thành viên bị hạn chế không chat được", False)
except PermissionError:
    kt("thành viên bị hạn chế không chat được", True)
t2 = C.gui(g["id"], nv["id"], "tin của phó nhóm")
kt("trưởng nhóm xóa tin", C.xoa_tin(t2["id"], chu["id"]) is not None)
t3 = C.gui(g["id"], nv["id"], "tin thu hồi")
kt("thu hồi trong 24 giờ", bool(next(x for x in C.doc_tin(g["id"], nv["id"]) if x["id"] == t3["id"]).get("thu_hoi_duoc")))

# đồng bộ off <-> on
d = C.xuat_dong_bo("2000-01-01 00:00:00")
kt("xuất đồng bộ có việc + tin nhắn", bool(d.get("viec")) and bool(d.get("tin_nhan")))
kt("API có lệnh mới", all(x in api.HAM for x in ("xoa_tin", "tai_ve_may", "chup_man_hinh", "danh_dau_da_tai")))

# MCP
ts = mcp_server.TOOLS
kt("MCP có quan_tri, lenh, chat, viec", all(x in ts for x in ("quan_tri", "lenh", "chat", "viec", "tong_quan")))
try:
    mcp_server.call("quan_tri", {"doi_tuong": "nhom", "id": g["id"], "bo_cam": [ban["id"]]})
    kt("MCP: AI ngoài nhóm không có quyền quản trị", False)
except PermissionError:
    kt("MCP: AI ngoài nhóm không có quyền quản trị", True)
g2 = mcp_server.call("chat", {"hanh_dong": "tao_nhom", "ten": "Nhóm AI", "thanh_vien": [nv["id"]]})
kt("MCP: AI tạo nhóm rồi bổ nhiệm phó nhóm", mcp_server.call("quan_tri", {"doi_tuong": "nhom", "id": g2["id"], "pho": [nv["id"]]})["pho"] == [nv["id"]])

# việc tự động: đến hẹn ra lệnh cho phần mềm khác (phần mềm GIẢ khai vào não chung tạm – không gọi phần mềm thật)
import tu_dong as TD  # noqa: E402
_gia = os.path.join(T, "pm_gia.py")
with open(_gia, "w", encoding="utf-8") as _f:
    _f.write("import sys, json\n"
             "for l in sys.stdin:\n"
             "    m = json.loads(l)\n"
             "    if 'id' not in m: continue\n"
             "    if m['method'] == 'initialize': r = {'protocolVersion': '2025-06-18', 'capabilities': {}, 'serverInfo': {'name': 'gia'}}\n"
             "    else:\n"
             "        a = m['params']['arguments']; r = {'content': [{'type': 'text', 'text': json.dumps({'ok': True, 'cong_cu': m['params']['name'], 'mst': a.get('mst'), 'tong': 42})}]}\n"
             "    print(json.dumps({'jsonrpc': '2.0', 'id': m['id'], 'result': r}), flush=True)\n")
os.makedirs(os.path.join(os.environ["BO_NAO_CHUNG"], "phan_mem"), exist_ok=True)
with open(os.path.join(os.environ["BO_NAO_CHUNG"], "phan_mem", "phan-tich-rui-ro.json"), "w", encoding="utf-8") as _f:
    json.dump({"ten": "phan-tich-rui-ro", "lenh": [sys.executable, _gia], "env": {},
               "cong_cu": {"s1010_am_kho": "kiểm âm kho", "ghi_nhan_dinh": "ghi nhận định"}}, _f)
v1 = C.tao_viec("Kiểm âm kho tự động", nguoi_lam=[nv["id"]], mst="0101234567", han="2020-01-01 08:00", lap_lai="thang")
TD.dat(v1["id"], chu["id"], "phan-tich-rui-ro", "s1010_am_kho", {"nam": 2026})
v2 = C.tao_viec("Ghi nhận định tự động", nguoi_lam=[nv["id"]], han="2020-01-01")
TD.dat(v2["id"], chu["id"], "phan-tich-rui-ro", "ghi_nhan_dinh", {})
kt("tự động: công cụ kiểm tra tự chạy, ghi thật cần duyệt",
   TD.muc_an_toan("x", "s1010_am_kho")[0] == "tu_chay" and TD.muc_an_toan("x", "ghi_so_misa")[0] == "can_duyet"
   and TD.muc_an_toan("x", "s1010_am_kho", {"ghi_that": True})[0] == "can_duyet"
   and TD.muc_an_toan("x", "so_tay", {"hanh_dong": "de_xuat"})[0] == "can_duyet")
os.environ["BO_NAO_CHUNG_SAU"] = "1"
_b = TD.den_hen(cho=True)
del os.environ["BO_NAO_CHUNG_SAU"]
kt("tự động: đang bị phần mềm khác gọi thì bỏ lượt, không đánh lỗi thẻ",
   _b.get("bo_qua") and _b["chay"] == 0 and C.viec(v1["id"])["tu_dong"]["trang_thai"] == "cho")
_d = TD.den_hen(cho=True)
_v1 = C.viec(v1["id"])
kt("tự động: đến hẹn tự gọi phần mềm khác, kết quả vào thẻ, thẻ sang Xong",
   _d["chay"] == 1 and _v1["cot"] == C.XONG and _v1["tu_dong"]["trang_thai"] == "xong" and '"tong": 42' in _v1["tu_dong"]["ket_qua"]
   and '"mst": "0101234567"' in _v1["tu_dong"]["ket_qua"])
_ke = [x for x in C.ds_viec(chua_xong=True) if x["tieu_de"] == "Kiểm âm kho tự động"]
kt("tự động: thẻ lặp lại sinh kỳ sau mang theo lệnh",
   len(_ke) == 1 and (C.viec(_ke[0]["id"]).get("tu_dong") or {}).get("cong_cu") == "s1010_am_kho")
kt("tự động: lệnh ghi đến hẹn chỉ báo chờ duyệt",
   _d["cho_duyet"] == 1 and C.viec(v2["id"])["tu_dong"]["trang_thai"] == "cho_duyet" and C.viec(v2["id"])["cot"] != C.XONG)
_ai = C.ai_nick("Claude-KiemTra")
C.sua_viec(v2["id"], nguoi_lam=[nv["id"], _ai["id"]])
try:
    api.goi("chay_tu_dong", {"vid": v2["id"], "duyet": True, "cho": True}, {"id": _ai["id"], "vai_tro": "ai"})
    kt("tự động: nick AI không duyệt thay lệnh ghi", False)
except PermissionError:
    kt("tự động: nick AI không duyệt thay lệnh ghi", True)
try:
    mcp_server.call("tu_dong", {"hanh_dong": "chay", "id": v2["ma"], "nick": "Claude-KiemTra"})
    kt("MCP tu_dong: lệnh ghi bị chặn với AI", False)
except PermissionError:
    kt("MCP tu_dong: lệnh ghi bị chặn với AI", True)
_r = api.goi("chay_tu_dong", {"vid": v2["id"], "duyet": True, "cho": True}, {"id": nv["id"], "vai_tro": "nhan_vien"})
kt("tự động: người làm duyệt thì chạy", _r["cot"] == C.XONG and _r["tu_dong"]["duyet_boi"] == nv["id"])

# 1.0.7: AI tự làm thẻ khi đến hẹn (AI giả – không gọi AI thật), nhắc quá hạn hằng ngày, KPI & đánh giá, bản online theo tài khoản
import datetime as _dt  # noqa: E402
import ai_khac as _K  # noqa: E402
import tu_dong as _TD  # noqa: E402
_gk = {}
_K.giao_ai = lambda ai, viec, tu="", ten="", cwd=None, cho=0, mst=None: _gk.update(ai=ai, viec=viec) or {"id": "AIKT"}
_K.xem_viec = lambda vid=None, n=20: {"id": vid, "trang_thai": _gk.get("tt", "dang_chay"), "ket_qua": "BÁO CÁO KT"}
_K.tim_claude = lambda: "claude.exe"
_nl = C.luu_nguoi("KPI Lan", email="kpi@vd.vn", pin="1234")
_va = C.tao_viec("Thẻ cho AI", nguoi_lam=[_nl["id"]], nguoi_giao="chu",
                 han=(_dt.datetime.now() - _dt.timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M"))
_TD.dat(_va["id"], "chu", "ai", "claude", {"yeu_cau": "chỉ xem"})
_TD.den_hen(cho=True)
kt("AI nhận thẻ khi đến hẹn", C.viec(_va["id"])["tu_dong"]["trang_thai"] == "ai_dang_lam" and "TỰ CHỌN" in _gk.get("viec", ""))
_gk["tt"] = "xong"
_TD.den_hen(cho=True)
kt("báo cáo của AI vào thẻ", any("BÁO CÁO KT" in b["noi_dung"] for b in C.viec(_va["id"])["binh_luan"]))
_vq = C.tao_viec("Thẻ quá hạn", nguoi_lam=[_nl["id"]], nguoi_giao="chu", han=(_dt.date.today() - _dt.timedelta(days=2)).isoformat())
_nh = C.can_nhac(_dt.datetime.now().replace(hour=9))
kt("nhắc quá hạn cho người làm + người giao", any("QUÁ HẠN" in x["tieu_de"] and "chu" in x["nguoi"] for x in _nh))
kt("quá hạn hiện giấy nhớ", any("QUÁ HẠN" in x["noi_dung"] for x in C.nhac_man_hinh(_nl["id"])))
_kp = C.kpi(nguoi_id=_nl["id"])["theo_nguoi"]
kt("KPI có điểm + nhận xét gợi ý", bool(_kp) and 0 <= _kp[0]["diem"] <= 100 and "KPI Lan" in _kp[0]["nhan_xet_goi_y"])
_k0 = C.kpi()
C.luu_danh_gia(_nl["id"], _k0["tu_ngay"], _k0["den_ngay"], "Đánh giá thử", 60, "chu")
kt("lưu đánh giá", C.kpi(nguoi_id=_nl["id"])["theo_nguoi"][0]["da_danh_gia"]["nhan_xet"] == "Đánh giá thử")
try:
    api.goi("luu_danh_gia", {"nguoi_id": _nl["id"], "tu_ngay": "2026-12-01", "den_ngay": "2026-12-31", "nhan_xet": "x"}, _nl)
    kt("nhân viên không tự đánh giá được", False)
except PermissionError:
    kt("nhân viên không tự đánh giá được", True)
_nl2 = C.luu_nguoi("KPI Minh", email="kpi2@vd.vn", pin="1234")
C.tao_viec("Thẻ Minh", nguoi_lam=[_nl2["id"]], nguoi_giao="chu", han=_dt.date.today().isoformat())
_ten_kpi = lambda r: {x["nguoi_id"] for x in r["theo_nguoi"]}  # noqa: E731
kt("quản trị xem KPI cả nhóm qua API", {_nl["id"], _nl2["id"]} <= _ten_kpi(api.goi("kpi", {}, C.nguoi("chu"))))
kt("nhân viên chỉ xem KPI của mình", _ten_kpi(api.goi("kpi", {}, _nl2)) == {_nl2["id"]})
kt("AI đọc được KPI cả nhóm", {_nl["id"], _nl2["id"]} <= _ten_kpi(api.goi("kpi", {}, {"id": "ai_x", "vai_tro": "ai"})))
kt("báo cáo quản trị đủ người", api.goi("bao_cao", {}, C.nguoi("chu"))["tong"] >= 3)
_nl3 = C.luu_nguoi("Gộp Hà", email="ha@vd.vn", pin="1234")
for _i in range(5):
    C.tao_viec(f"Quá hạn {_i}", nguoi_lam=[_nl3["id"]], han=(_dt.date.today() - _dt.timedelta(days=3)).isoformat())
_g5 = [x for x in C.can_nhac(_dt.datetime.now().replace(hour=9)) if _nl3["id"] in x["nguoi"]]
kt("5 việc quá hạn -> một giấy nhớ gộp", len(_g5) == 1 and "5 việc QUÁ HẠN" in _g5[0]["tieu_de"])
_vk = C.tao_viec("Thẻ kẹt", nguoi_lam=[_nl["id"]], nguoi_giao="chu", han=(_dt.datetime.now() - _dt.timedelta(hours=2)).strftime("%Y-%m-%d %H:%M"))
_TD.dat(_vk["id"], "chu", "ai", "claude")
_tdk = C.viec(_vk["id"])["tu_dong"]
_tdk.update(trang_thai="dang_chay", bat_dau=(_dt.datetime.now() - _dt.timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"))
_TD._luu(_vk["id"], _tdk)
_K.giao_ai = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("đang làm việc"))
_TD.den_hen(cho=True)
kt("thẻ kẹt 'đang chạy' tự trả về chờ", C.viec(_vk["id"])["tu_dong"]["trang_thai"] == "cho")
os.environ["QLCV_THU_MUC_TAC_VU"] = os.path.join(T, "chua_co_tac_vu")
_tm_on = C.thu_muc_ban_online
C.thu_muc_ban_online = lambda: T
kt("chưa đặt tác vụ online -> giấy nhớ chỉ cách", C.nhac_cai_online() is not None and C.nhac_cai_online() is None)
os.makedirs(os.environ["QLCV_THU_MUC_TAC_VU"])
kt("đã đặt tác vụ online -> không nhắc", C.nhac_cai_online(_dt.datetime.now() + _dt.timedelta(days=1)) is None)
C.thu_muc_ban_online = _tm_on
kt("hướng dẫn có tác vụ định kỳ", "tac_vu_dinh_ky" in C.huong_dan_tao_online() or C.thu_muc_ban_online() is None)
kt("bản online đi kèm có hướng dẫn tạo", C.dong_bo_online("tao").get("ok") is True)
# kết bạn qua bản online: lời mời phải theo gói đồng bộ sang bản kia, đồng ý xong đồng bộ ngược lại
_p1, _p2 = C.tao_nguoi_online("KB Một")["id"], C.tao_nguoi_online("KB Hai")["id"]
_ka, _kb = sorted((_p1, _p2))
_goi_kb = {"loai": "qlcv_dong_bo", "ket_ban": [{"id": f"{_ka}|{_kb}", "a": _ka, "b": _kb, "trang_thai": "cho", "moi_boi": _p1,
                                               "loi_nhan": "", "luc": "2099-01-01 00:00:00", "sua_luc": "2099-01-01 00:00:00"}]}
C.nhap_dong_bo(_goi_kb)
kt("lời mời kết bạn từ bản kia hiện ở người được mời", [x["id"] for x in C.ds_ban_be(_p2)["loi_moi_den"]] == [_p1])
C._x("UPDATE ket_ban SET sua_luc='2000-01-01 00:00:00' WHERE id=?", (f"{_ka}|{_kb}",))
C.chap_nhan_ket_ban(_p2, _p1)
kt("đồng ý kết bạn được và xuất được sang bản kia",
   any(r["id"] == f"{_ka}|{_kb}" and r["trang_thai"] == "ban" for r in C.xuat_dong_bo()["ket_ban"]))
C.tu_choi_ket_ban(_p1, _p2)
kt("hủy kết bạn: không còn trong danh sách, vẫn đồng bộ được",
   not C.ds_ban_be(_p1)["ban"] and any(r["trang_thai"] == "huy" for r in C.xuat_dong_bo()["ket_ban"]))
_hd = C.huong_dan_tao_online()
if _hd.get("ok"):
    import base64 as _b64, hashlib as _hl
    kt("hướng dẫn online khai báo đủ năng lực", set(_hd["nang_luc"]) >= {"db", "user", "desktop", "assets"})
    _bam = {}
    for _t in _hd["tep_bo_chay_python"]:
        _du = open(_t["path"], "rb").read()
        _ten = _t["as"].split("/")[-1]
        if _ten.endswith(".b64.txt"):
            _du, _ten = _b64.b64decode(_du), _ten[:-8]
        _bam[_ten] = _hl.sha256(_du).hexdigest()
    kt("bộ chạy Python đi kèm đúng bản Pyodide chính thức", _bam == C.SHA256_PYODIDE)
try:
    C.luu_ban_online("https://la.example/x")
    kt("chặn link online lạ", False)
except ValueError:
    kt("chặn link online lạ", True)

# 1.0.13: một email = một người, gộp người trùng, xóa khỏi nhóm đồng bộ, email Claude Code, tự động đặt từ bản online
g1 = C.luu_nguoi("Gộp Giữ", email="gop@vd.vn")
try:
    C.luu_nguoi("Gộp Trùng", email="GOP@vd.vn")
    kt("chặn hai người cùng email", False)
except ValueError:
    kt("chặn hai người cùng email", True)
C._x("INSERT INTO nguoi (id, ten, loai, email, vai_tro, tao_luc) VALUES ('u_trung','Gộp Trùng','nguoi','gop@vd.vn','quan_tri','2099-01-01')")
vg = C.tao_viec("Thẻ người trùng", nguoi_lam=["u_trung"], nguoi_giao=chu["id"])
kt("gộp người trùng email", C.gop_trung_email() == 1 and C.nguoi("u_trung")["an"] and C.nguoi("u_trung")["gop_vao"] == g1["id"]
   and C.viec(vg["id"])["nguoi_lam"] == [g1["id"]] and C.nguoi(g1["id"])["vai_tro"] == "quan_tri")
kt("người online cùng email Claude = người đã có", C.tao_nguoi_online("Ai đó", "GOP@vd.vn")["id"] == g1["id"]
   and C.tao_nguoi_online("Người Mới On", "moi_on@vd.vn")["email"] == "moi_on@vd.vn")
xo = C.luu_nguoi("Sẽ bị xóa", email="xoa@vd.vn")
C.nhap_dong_bo({"loai": "qlcv_dong_bo", "phien_ban": 2, "luc": "2099-01-01 00:00:00",
                "nguoi": [{**C.nguoi(xo["id"]), "an": 1, "sua_luc": "2099-01-01 00:00:00"}]})
kt("xóa khỏi nhóm ở bản kia -> bản này cũng ẩn", C.nguoi(xo["id"])["an"] == 1)
C._x("INSERT INTO nguoi (id, ten, loai, email, tao_luc) VALUES ('u_ben_kia','Bên kia','nguoi','','2099-01-01')")
C.nhap_dong_bo({"loai": "qlcv_dong_bo", "phien_ban": 2, "luc": "2099-01-02 00:00:00",
                "nguoi": [{**C.nguoi("u_ben_kia"), "an": 1, "gop_vao": g1["id"], "sua_luc": "2099-01-02 00:00:00"}]})
kt("bản kia gộp người -> bản này gộp theo", C.nguoi("u_ben_kia")["gop_vao"] == g1["id"])
_cu_email = C.email_claude_code
C.email_claude_code = lambda: "chu_may@vd.vn"
C._x("UPDATE nguoi SET email='' WHERE id=?", (C.cau_hinh("nguoi_may_nay", "chu"),))
kt("chủ máy tự lấy email tài khoản Claude Code", C.dat_email_chu_may() == "chu_may@vd.vn"
   and C.nguoi(C.cau_hinh("nguoi_may_nay", "chu"))["email"] == "chu_may@vd.vn")
C.email_claude_code = _cu_email
TD.chup_cong_cu_may()
C.LA_ONLINE = True
try:
    _ds = TD.ds_cong_cu()
    vo = C.tao_viec("Thẻ tự động từ bản online", nguoi_giao=chu["id"], han="2000-01-01")
    _ai = _ds[0]["cong_cu"][0]["ten"] if _ds[0]["cong_cu"] else "claude"
    TD.dat(vo["id"], chu["id"], TD.AI_LAM, _ai, {})
    _r = TD.chay(vo["id"], chu["id"])
    kt("bản online đặt lệnh tự động + bấm chạy = gửi yêu cầu cho máy", _ds[0]["ten"] == TD.AI_LAM and _r.get("cho_may")
       and C.viec(vo["id"])["tu_dong"].get("yeu_cau_chay"))
finally:
    C.LA_ONLINE = False
_goi = []
_giao_cu = TD._giao_ai
TD._giao_ai = lambda v, td, boi: _goi.append(v["id"])
try:
    TD.den_hen(cho=True)
finally:
    TD._giao_ai = _giao_cu
kt("máy cài phần mềm chạy yêu cầu từ bản online", vo["id"] in _goi and not C.viec(vo["id"])["tu_dong"].get("yeu_cau_chay"))
kt("danh sách công cụ của máy đồng bộ lên bản online", "may_cong_cu" in C.xuat_dong_bo("2000-01-01 00:00:00"))

# máy chủ: chặn trang web lạ, tiện ích Chrome phải đăng nhập
sv = M.ThreadingHTTPServer(("127.0.0.1", 0), M.XuLy)
threading.Thread(target=sv.serve_forever, daemon=True).start()
U = f"http://127.0.0.1:{sv.server_port}/api/ds_nhom"


def post(h):
    rq = urllib.request.Request(U, b"{}", dict({"Content-Type": "application/json"}, **h))
    try:
        with urllib.request.urlopen(rq) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


kt("chặn trang web lạ", post({"Origin": "https://la.example"})[0] == 403)
kt("chặn đổi tên miền (DNS rebinding)", post({"Host": "la.example:8770"})[0] == 403)
_r = post({"Origin": "chrome-extension://x"})[1]
kt("tiện ích Chrome chưa đăng nhập bị từ chối", not _r["ok"] and "đăng nhập" in _r["loi"])
kt("giao diện cùng nguồn chạy được", post({"Origin": f"http://127.0.0.1:{sv.server_port}"})[1]["ok"])
# máy cùng mạng (lan.py): /lan/* không nhận trình duyệt, không có khóa thì không lấy được dữ liệu
import lan  # noqa: E402
_rq = lambda h, body: urllib.request.Request(f"http://127.0.0.1:{sv.server_port}/lan/lay", json.dumps(body).encode(), h)  # noqa: E731
with urllib.request.urlopen(_rq({"Content-Type": "application/json"}, {"ma": "xyz", "khoa": "sai"})) as _r:
    kt("LAN: không có khóa -> không lấy được dữ liệu", not json.loads(_r.read())["ok"])
try:
    urllib.request.urlopen(_rq({"Origin": "https://la.example"}, {"ma": "xyz"}))
    kt("LAN: chặn trình duyệt", False)
except urllib.error.HTTPError as e:
    kt("LAN: chặn trình duyệt", e.code == 403)
kt("LAN: bỏ qua gói của chính mình", lan.nhan_tin(json.dumps({"qlcv": "lan1", "ma": C._ma_may()}).encode(), "1.2.3.4") is None)  # noqa: SLF001
kt("LAN: nghe thấy máy khác", lan.nhan_tin(json.dumps({"qlcv": "lan1", "ma": "may_b", "ten": "B"}).encode(), "1.2.3.4") == "may_b")
_moi = lan.doi_ma_chu()
kt("LAN: chủ máy đổi khỏi mã 'chu'", _moi and C.cau_hinh("nguoi_may_nay") == _moi and C.nguoi(_moi)["vai_tro"] == "quan_tri")
kt("LAN: gói gửi máy khác không có người 'chu'", all(r["id"] != "chu" for r in lan.xuat_cho_may_khac()["nguoi"]))
sv.shutdown()

print(f"\n{'ALL OK' if not LOI else 'CÓ LỖI: ' + ', '.join(LOI)}  (dữ liệu tạm: {T})")
sys.exit(1 if LOI else 0)
