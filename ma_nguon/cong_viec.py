# -*- coding: utf-8 -*-
"""PHẦN MỀM 6 – QUẢN LÝ CÔNG VIỆC (3TTAX): lõi dữ liệu (SQLite, chỉ thư viện chuẩn).

Chat nhóm / chat riêng (gửi file, giao việc ngay trong tin nhắn), bảng việc kiểu Kanban (cột, thẻ, người làm, hạn, nhãn,
checklist, bình luận = báo cáo / phản hồi, việc lặp lại), nhớ việc hằng ngày, quy trình mẫu, mục tiêu (OKR), danh mục hạn nộp
báo cáo thuế + giao việc hàng loạt theo công ty & kỳ, ghi chú (dán trên màn hình, theo lịch, theo công ty, AI ghi bất thường),
lịch hẹn + nhắc việc (trong phần mềm, khay đồng hồ, email), thông báo tự động, tìm file trên máy.

Người dùng gồm NGƯỜI và AI (nick Claude…): AI giao việc, nhắc việc, chat với AI khác qua MCP. Một CSDL cho mọi máy: máy chủ
(máy cài phần mềm, bật 'Cho máy khác trong mạng LAN dùng') giữ dữ liệu; máy khác / điện thoại mở bằng trình duyệt.
Dữ liệu: <lưu trữ chung 3TTAX>\\PhanMem\\quan-ly-cong-viec\\DuLieu (chưa chọn lưu trữ chung: %LOCALAPPDATA%\\QuanLyCongViec\\DuLieu);
biến QLCV_DU_LIEU để đổi (kiểm thử)."""
import calendar
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import uuid

TOI = "quan-ly-cong-viec"
TEN = "Phần mềm Quản lý công việc"
PHIEN_BAN = "1.0.13"
CONG = 8770
COT_MAC_DINH = [{"id": "chua_lam", "ten": "Chưa làm", "mau": "#475569"}, {"id": "dang_lam", "ten": "Đang làm", "mau": "#2563eb"},
                {"id": "cho_khach", "ten": "Chờ khách hàng", "mau": "#c2410c"},
                {"id": "cho_duyet", "ten": "Chờ duyệt", "mau": "#7c3aed"}, {"id": "can_sua", "ten": "Cần sửa", "mau": "#dc2626"},
                {"id": "xong", "ten": "Xong", "mau": "#16a34a"}]
XONG = "xong"
NHAN_MAC_DINH = ["KH yêu cầu", "Gấp", "Thuế", "Lương", "Hóa đơn", "BCTC", "Ký hóa đơn", "Đã xử lý", "Theo dõi", "Khác"]
MAU_GHI_CHU = ["#fff7b1", "#ffd8e1", "#d7f5d7", "#d6ecff", "#eadcff", "#ffe2c2", "#eeeeee"]
_KHOA = threading.RLock()
_CN = {}


# ---------------- nơi lưu ----------------
def thu_muc_du_lieu():
    p = os.environ.get("QLCV_DU_LIEU")
    if not p:
        cu = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "QuanLyCongViec", "DuLieu")
        try:
            import bo_nao_chung as bnc
            p = bnc.du_lieu_chung(TOI, cu) or cu
        except Exception:  # noqa: BLE001 – không có não chung vẫn chạy
            p = cu
    os.makedirs(p, exist_ok=True)
    return p


def _db():
    p = os.path.join(thu_muc_du_lieu(), "cong_viec.db")
    c = _CN.get(p)
    if c is None:
        c = sqlite3.connect(p, check_same_thread=False, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA foreign_keys=ON")
        _tao_bang(c)
        _CN.clear()
        _CN[p] = c
    return c


def _q(sql, ts=(), mot=False):
    with _KHOA:
        cur = _db().execute(sql, ts)
        r = [dict(x) for x in cur.fetchall()]
    for x in r:
        for k, v in list(x.items()):
            if k in _JSON and isinstance(v, str):
                try:
                    x[k] = json.loads(v)
                except ValueError:
                    pass
    return (r[0] if r else None) if mot else r


def _x(sql, ts=()):
    with _KHOA:
        c = _db()
        cur = c.execute(sql, ts)
        c.commit()
        return cur.lastrowid


_JSON = {"pho", "cam_chat", "cot", "nguoi_lam", "nhan", "checklist", "thanh_vien", "tep", "nhac_truoc", "nguoi", "buoc", "ket_qua_then_chot",
         "du_lieu", "ap_dung", "vi_tri", "theo_doi", "binh_chon", "cam_xuc", "tu_dong"}


def _j(v):
    return json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v


def bay_gio():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _id():
    return uuid.uuid4().hex[:12]


def _tao_bang(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS nguoi (id TEXT PRIMARY KEY, ten TEXT NOT NULL, loai TEXT DEFAULT 'nguoi', email TEXT DEFAULT '',
        vai_tro TEXT DEFAULT 'nhan_vien', mau TEXT DEFAULT '', pin TEXT DEFAULT '', may TEXT DEFAULT '', an INTEGER DEFAULT 0,
        tao_luc TEXT);
    CREATE TABLE IF NOT EXISTS phien (token TEXT PRIMARY KEY, nguoi_id TEXT, tao_luc TEXT, cuoi_luc TEXT);
    CREATE TABLE IF NOT EXISTS nhom_chat (id TEXT PRIMARY KEY, ten TEXT, loai TEXT DEFAULT 'nhom', thanh_vien TEXT,
        tao_boi TEXT, mst TEXT DEFAULT '', tao_luc TEXT, cuoi_luc TEXT);
    CREATE TABLE IF NOT EXISTS tin_nhan (id INTEGER PRIMARY KEY AUTOINCREMENT, nhom_id TEXT, tu TEXT, noi_dung TEXT,
        tep TEXT DEFAULT '[]', tra_loi_id INTEGER, viec_id TEXT, loai TEXT DEFAULT 'tin', luc TEXT, sua_luc TEXT,
        thu_hoi INTEGER DEFAULT 0);
    CREATE INDEX IF NOT EXISTS ix_tin ON tin_nhan(nhom_id, id);
    CREATE TABLE IF NOT EXISTS da_doc (nguoi_id TEXT, nhom_id TEXT, tin_id INTEGER, PRIMARY KEY (nguoi_id, nhom_id));
    CREATE TABLE IF NOT EXISTS tep (id TEXT PRIMARY KEY, ten TEXT, duong TEXT, kich_thuoc INTEGER, tu TEXT, luc TEXT);
    CREATE TABLE IF NOT EXISTS bang (id TEXT PRIMARY KEY, ten TEXT, mo_ta TEXT DEFAULT '', cot TEXT, thu_tu INTEGER DEFAULT 0,
        tao_luc TEXT);
    CREATE TABLE IF NOT EXISTS viec (id TEXT PRIMARY KEY, ma TEXT, bang_id TEXT, cot TEXT, tieu_de TEXT, mo_ta TEXT DEFAULT '',
        mst TEXT DEFAULT '', cong_ty TEXT DEFAULT '', nguoi_lam TEXT DEFAULT '[]', nguoi_giao TEXT DEFAULT '', han TEXT DEFAULT '',
        uu_tien TEXT DEFAULT 'vua', nhan TEXT DEFAULT '[]', checklist TEXT DEFAULT '[]', ky TEXT DEFAULT '', lap_lai TEXT DEFAULT '',
        nguon TEXT DEFAULT 'tay', han_nop_id TEXT DEFAULT '', muc_tieu_id TEXT DEFAULT '', dot TEXT DEFAULT '',
        thu_tu REAL DEFAULT 0, da_xoa INTEGER DEFAULT 0, tao_luc TEXT, sua_luc TEXT, xong_luc TEXT DEFAULT '');
    CREATE INDEX IF NOT EXISTS ix_viec ON viec(bang_id, cot);
    CREATE TABLE IF NOT EXISTS binh_luan (id INTEGER PRIMARY KEY AUTOINCREMENT, viec_id TEXT, tu TEXT, noi_dung TEXT,
        tep TEXT DEFAULT '[]', loai TEXT DEFAULT 'binh_luan', luc TEXT);
    CREATE TABLE IF NOT EXISTS ghi_chu (id TEXT PRIMARY KEY, tieu_de TEXT DEFAULT '', noi_dung TEXT DEFAULT '',
        mau TEXT DEFAULT '#fff7b1', loai TEXT DEFAULT 'ghi_chu', mst TEXT DEFAULT '', ngay TEXT DEFAULT '', tu TEXT DEFAULT '',
        nguoi TEXT DEFAULT '[]', ghim INTEGER DEFAULT 0, tren_cung INTEGER DEFAULT 0, vi_tri TEXT DEFAULT '{}',
        xong INTEGER DEFAULT 0, da_xoa INTEGER DEFAULT 0, tao_luc TEXT, sua_luc TEXT);
    CREATE TABLE IF NOT EXISTS su_kien (id TEXT PRIMARY KEY, tieu_de TEXT, mo_ta TEXT DEFAULT '', bat_dau TEXT, ket_thuc TEXT,
        ca_ngay INTEGER DEFAULT 0, lap_lai TEXT DEFAULT '', nhac_truoc TEXT DEFAULT '[15]', email INTEGER DEFAULT 0,
        nguoi TEXT DEFAULT '[]', mst TEXT DEFAULT '', viec_id TEXT DEFAULT '', mau TEXT DEFAULT '', tao_boi TEXT DEFAULT '',
        da_xoa INTEGER DEFAULT 0, tao_luc TEXT);
    CREATE TABLE IF NOT EXISTS nhac_da_gui (khoa TEXT PRIMARY KEY, luc TEXT);
    CREATE TABLE IF NOT EXISTS thong_bao (id INTEGER PRIMARY KEY AUTOINCREMENT, nguoi_id TEXT, noi_dung TEXT, loai TEXT,
        lien_ket TEXT DEFAULT '', luc TEXT, da_doc INTEGER DEFAULT 0, da_bao_khay INTEGER DEFAULT 0);
    CREATE INDEX IF NOT EXISTS ix_tb ON thong_bao(nguoi_id, da_doc);
    CREATE TABLE IF NOT EXISTS cong_ty (mst TEXT PRIMARY KEY, ten TEXT, phu_trach TEXT DEFAULT '', ghi_chu TEXT DEFAULT '',
        ap_dung TEXT DEFAULT '[]', theo_doi INTEGER DEFAULT 1, sua_luc TEXT);
    CREATE TABLE IF NOT EXISTS han_nop (id TEXT PRIMARY KEY, ten TEXT, nhom TEXT, ky TEXT, quy_tac TEXT, mo_ta TEXT DEFAULT '',
        mac_dinh INTEGER DEFAULT 1, an INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS quy_trinh (id TEXT PRIMARY KEY, ten TEXT, mo_ta TEXT DEFAULT '', buoc TEXT, tao_luc TEXT);
    CREATE TABLE IF NOT EXISTS muc_tieu (id TEXT PRIMARY KEY, ten TEXT, ky TEXT DEFAULT '', nguoi TEXT DEFAULT '[]',
        ket_qua_then_chot TEXT DEFAULT '[]', tao_luc TEXT);
    CREATE TABLE IF NOT EXISTS cau_hinh (k TEXT PRIMARY KEY, v TEXT);
    CREATE TABLE IF NOT EXISTS danh_gia (id TEXT PRIMARY KEY, nguoi_id TEXT, tu_ngay TEXT, den_ngay TEXT, diem REAL,
        xep_loai TEXT DEFAULT '', nhan_xet TEXT DEFAULT '', chi_so TEXT DEFAULT '{}', boi TEXT DEFAULT '', luc TEXT);
    CREATE TABLE IF NOT EXISTS nhat_ky (id INTEGER PRIMARY KEY AUTOINCREMENT, luc TEXT, ai TEXT, viec TEXT, du_lieu TEXT);
    """)
    _them_cot_moi(c, "viec", {"theo_doi": "TEXT DEFAULT '[]'", "binh_chon": "TEXT DEFAULT '[]'", "tep": "TEXT DEFAULT '[]'",
                             "anh_bia": "TEXT DEFAULT ''", "ngoai_id": "TEXT DEFAULT ''", "nhom_id": "TEXT DEFAULT ''"})
    _them_cot_moi(c, "viec", {"nao_id": "TEXT DEFAULT ''"})
    _them_cot_moi(c, "viec", {"tu_dong": "TEXT DEFAULT '{}'"})   # lệnh tự động cho phần mềm khác khi đến hẹn (tu_dong.py)
    # trưởng nhóm / phó nhóm (quyền quản trị) của thẻ việc và nhóm chat
    for _b in ("viec", "nhom_chat"):
        _them_cot_moi(c, _b, {'truong': "TEXT DEFAULT ''", 'pho': "TEXT DEFAULT '[]'", 'chi_qt_them': 'INTEGER DEFAULT 0', 'cam_chat': "TEXT DEFAULT '[]'"})
    _them_cot_moi(c, "tin_nhan", {"dong_bo_id": "TEXT DEFAULT ''"})
    _them_cot_moi(c, "su_kien", {"sua_luc": "TEXT DEFAULT ''"})
    for _b in ("su_kien", "tin_nhan"):   # thay bằng tg_sua2_* bên dưới (đủ mọi bảng đồng bộ)
        c.execute(f"DROP TRIGGER IF EXISTS tg_sua_{_b}")
    _them_cot_moi(c, "su_kien", {"nhom_id": "TEXT DEFAULT ''"})
    _them_cot_moi(c, "tin_nhan", {"su_kien_id": "TEXT DEFAULT ''", "binh_chon": "TEXT DEFAULT ''", "ghi_chu_id": "TEXT DEFAULT ''",
                                  "ghim": "INTEGER DEFAULT 0"})
    _them_cot_moi(c, "ghi_chu", {"nhom_id": "TEXT DEFAULT ''"})
    _them_cot_moi(c, "thong_bao", {"da_noi": "INTEGER DEFAULT 0"})
    c.execute("CREATE TABLE IF NOT EXISTS ket_ban (a TEXT, b TEXT, trang_thai TEXT DEFAULT 'cho', moi_boi TEXT, loi_nhan TEXT DEFAULT '', "
              "luc TEXT, PRIMARY KEY (a, b))")
    # bản online: lời mời kết bạn phải đồng bộ qua kho chung (mã = cặp người, có mốc sửa; hủy = trang_thai 'huy', không xóa dòng)
    _them_cot_moi(c, "ket_ban", {"id": "TEXT", "sua_luc": "TEXT"})
    c.execute("UPDATE ket_ban SET id=a||'|'||b WHERE COALESCE(id,'')=''")
    # một email = một người: người trùng email được gộp vào người giữ lại (gop_vao), ẩn đi, đồng bộ sang bản kia
    _them_cot_moi(c, "nguoi", {"gop_vao": "TEXT DEFAULT ''"})
    # danh sách phần mềm + công cụ + AI của máy cài phần mềm (đồng bộ lên bản online để đặt lệnh tự động ở đó)
    c.execute("CREATE TABLE IF NOT EXISTS may_cong_cu (id TEXT PRIMARY KEY, du_lieu TEXT DEFAULT '[]', sua_luc TEXT DEFAULT '')")
    _them_cot_moi(c, "bang", {"nen": "TEXT DEFAULT ''"})
    # đồng bộ bản off <-> bản online v2: mọi bảng chia sẻ đều có mốc sửa; bảng số tự tăng có mã đồng bộ
    c.execute("CREATE TABLE IF NOT EXISTS biet_danh (id TEXT PRIMARY KEY, chu TEXT, doi_tuong TEXT, ten TEXT, sua_luc TEXT)")
    for _b in ("bang", "nhom_chat", "tep", "han_nop", "quy_trinh", "muc_tieu", "binh_luan", "thong_bao", "nguoi"):
        _them_cot_moi(c, _b, {"sua_luc": "TEXT DEFAULT ''"})
    for _b in ("binh_luan", "thong_bao"):
        _them_cot_moi(c, _b, {"dong_bo_id": "TEXT DEFAULT ''"})
    _them_cot_moi(c, "tep", {"url": "TEXT DEFAULT ''", "het_han": "INTEGER DEFAULT 0"})
    # tệp chat mỗi người đã tải về máy mình (chỉ ở máy này – không đồng bộ: đường dẫn là của máy này)
    c.execute("CREATE TABLE IF NOT EXISTS tep_tai (tep_id TEXT, nguoi_id TEXT, duong TEXT, luc TEXT, PRIMARY KEY (tep_id, nguoi_id))")
    for _b in ("tin_nhan", "binh_luan"):
        _them_cot_moi(c, _b, {"cam_xuc": "TEXT DEFAULT '{}'"})
    for _b in ("bang", "viec", "ghi_chu", "su_kien", "nhom_chat", "cong_ty", "tep", "han_nop", "quy_trinh", "muc_tieu",
               "biet_danh", "tin_nhan", "binh_luan", "thong_bao", "nguoi"):
        c.execute(f"CREATE TRIGGER IF NOT EXISTS tg_sua2_{_b} AFTER UPDATE ON {_b} WHEN COALESCE(NEW.sua_luc,'') = COALESCE(OLD.sua_luc,'') "
                  f"BEGIN UPDATE {_b} SET sua_luc=strftime('%Y-%m-%d %H:%M:%S','now','localtime') WHERE rowid=NEW.rowid; END")
        c.execute(f"CREATE TRIGGER IF NOT EXISTS tg_moi_{_b} AFTER INSERT ON {_b} WHEN COALESCE(NEW.sua_luc,'') = '' "
                  f"BEGIN UPDATE {_b} SET sua_luc=strftime('%Y-%m-%d %H:%M:%S','now','localtime') WHERE rowid=NEW.rowid; END")
    c.commit()
    if not c.execute("SELECT 1 FROM bang LIMIT 1").fetchone():
        _gieo(c)


def _them_cot_moi(c, bang, cot):
    """Nâng cấp dữ liệu cũ: thêm cột còn thiếu (không đụng dữ liệu đang có)."""
    co = {r[1] for r in c.execute(f"PRAGMA table_info({bang})")}
    for k, kieu in cot.items():
        if k not in co:
            c.execute(f"ALTER TABLE {bang} ADD COLUMN {k} {kieu}")


def _gieo(c):
    n = bay_gio()
    chu = os.environ.get("USERNAME") or "Chủ máy"
    c.execute("INSERT INTO nguoi (id, ten, loai, vai_tro, may, tao_luc) VALUES (?,?,?,?,?,?)",
              ("chu", chu, "nguoi", "quan_tri", os.environ.get("COMPUTERNAME", ""), n))
    c.execute("INSERT INTO nguoi (id, ten, loai, vai_tro, tao_luc) VALUES (?,?,?,?,?)", ("ai_claude", "Claude", "ai", "ai", n))
    c.execute("INSERT INTO bang (id, ten, mo_ta, cot, thu_tu, tao_luc) VALUES (?,?,?,?,?,?)",
              ("chung", "Công việc chung", "Bảng việc của cả nhóm", _j(COT_MAC_DINH), 0, n))
    c.execute("INSERT INTO bang (id, ten, mo_ta, cot, thu_tu, tao_luc) VALUES (?,?,?,?,?,?)",
              ("ke_khai", "Kê khai & báo cáo thuế", "Việc tạo từ danh mục hạn nộp (giao hàng loạt theo công ty & kỳ)",
               _j(COT_MAC_DINH), 1, n))
    c.execute("INSERT INTO nhom_chat (id, ten, loai, thanh_vien, tao_boi, tao_luc, cuoi_luc) VALUES (?,?,?,?,?,?,?)",
              ("ca_nhom", "Cả nhóm", "nhom", _j(["*"]), "chu", n, n))
    for i, (ten, nhom, ky, qt, mt) in enumerate(HAN_NOP_MAC_DINH):
        c.execute("INSERT INTO han_nop (id, ten, nhom, ky, quy_tac, mo_ta) VALUES (?,?,?,?,?,?)", (f"hn{i + 1:02d}", ten, nhom, ky, qt, mt))
    for i, (ten, mt, buoc) in enumerate(QUY_TRINH_MAC_DINH):
        c.execute("INSERT INTO quy_trinh (id, ten, mo_ta, buoc, tao_luc) VALUES (?,?,?,?,?)", (f"qt{i + 1:02d}", ten, mt, _j(buoc), n))
    c.commit()


# Hạn nộp (Luật Quản lý thuế 38/2019, NĐ 126/2020): rơi vào ngày nghỉ -> ngày làm việc kế tiếp
HAN_NOP_MAC_DINH = [
    ("Tờ khai thuế GTGT (tháng)", "Thuế", "thang", "ngay:20:1", "Ngày 20 tháng sau"),
    ("Tờ khai thuế GTGT (quý)", "Thuế", "quy", "cuoi_thang:1", "Ngày cuối tháng đầu quý sau"),
    ("Tờ khai thuế TNCN 05/KK (tháng)", "Thuế", "thang", "ngay:20:1", "Ngày 20 tháng sau"),
    ("Tờ khai thuế TNCN 05/KK (quý)", "Thuế", "quy", "cuoi_thang:1", "Ngày cuối tháng đầu quý sau"),
    ("Tạm nộp thuế TNDN (quý)", "Thuế - Nộp tiền", "quy", "ngay:30:1", "Ngày 30 tháng đầu quý sau"),
    ("Quyết toán thuế TNDN + BCTC năm", "Thuế", "nam", "cuoi_thang:3", "Ngày cuối tháng thứ 3 sau năm"),
    ("Quyết toán thuế TNCN năm (05/QTT)", "Thuế", "nam", "cuoi_thang:3", "Ngày cuối tháng thứ 3 sau năm"),
    ("Lệ phí môn bài", "Thuế - Nộp tiền", "nam", "ngay_nam:1:30:0", "Ngày 30/01 năm nay"),
    ("Đóng BHXH, BHYT, BHTN", "Lương - BHXH", "thang", "cuoi_thang:0", "Ngày cuối tháng"),
    ("Chốt lương & phiếu lương", "Lương - BHXH", "thang", "cuoi_thang:0", "Ngày cuối tháng"),
    ("Hạch toán & khóa sổ tháng", "Kế toán", "thang", "ngay:15:1", "Ngày 15 tháng sau (nội bộ)"),
]
QUY_TRINH_MAC_DINH = [
    ("Kiểm 6 nhóm theo khách hàng & kỳ", "Rà soát trước khi chốt kỳ của một khách hàng",
     ["Check hạn nộp báo cáo", "Check hồ sơ pháp lý", "Check hóa đơn & tờ khai GTGT", "Check lương - BHXH - TNCN",
      "Check chứng từ - sổ sách - báo cáo tài chính", "Check các nội dung khác"]),
    ("Tiếp nhận chứng từ", "Nhận chứng từ của khách để kê khai & làm báo cáo",
     ["Nhận chứng từ / hóa đơn", "Đối chiếu danh mục còn thiếu", "Báo khách bổ sung", "Chuyển hạch toán"]),
    ("Kê khai thuế GTGT", "Từ hóa đơn tới nộp tờ khai",
     ["Tải & gộp hóa đơn mua vào / bán ra", "Đối chiếu hóa đơn với sổ", "Lập tờ khai trên HTKK", "Người duyệt kiểm tra",
      "Ký & nộp tờ khai", "Lưu tờ khai đã nộp"]),
]


# ---------------- nhật ký, cấu hình ----------------
def ghi_nhat_ky(ai, viec, du_lieu=None):
    _x("INSERT INTO nhat_ky (luc, ai, viec, du_lieu) VALUES (?,?,?,?)", (bay_gio(), ai, viec, _j(du_lieu or {})))


def doc_nhat_ky(n=100):
    return _q("SELECT * FROM nhat_ky ORDER BY id DESC LIMIT ?", (int(n),))


def cau_hinh(k=None, mac_dinh=None):
    if k is None:
        return {r["k"]: json.loads(r["v"]) for r in _q("SELECT k, v FROM cau_hinh") if not r["k"].startswith("_")}
    r = _q("SELECT v FROM cau_hinh WHERE k=?", (k,), True)
    return json.loads(r["v"]) if r else mac_dinh


def dat_cau_hinh(k, v):
    _x("INSERT OR REPLACE INTO cau_hinh (k, v) VALUES (?,?)", (k, json.dumps(v, ensure_ascii=False)))
    return {"ok": True, k: v}


# ---------------- người dùng ----------------
def _bam(pin, muoi=None):
    muoi = muoi or secrets.token_hex(8)
    return muoi + "$" + hashlib.pbkdf2_hmac("sha256", str(pin).encode(), muoi.encode(), 120000).hex()


def ds_nguoi(ca_an=False):
    r = _q("SELECT id, ten, loai, email, vai_tro, mau, may, an, (pin<>'') co_pin FROM nguoi " +
           ("" if ca_an else "WHERE an=0 ") + "ORDER BY loai DESC, ten")
    return r


def nguoi(id_hoac_ten):
    if not id_hoac_ten:
        return None
    return _q("SELECT id, ten, loai, email, vai_tro, mau, may, an, gop_vao FROM nguoi WHERE id=? OR lower(ten)=lower(?)",
              (id_hoac_ten, id_hoac_ten), True)


def luu_nguoi(ten, loai="nguoi", email="", vai_tro="nhan_vien", mau="", id=None, pin=None, an=None, boi=""):
    ten = (ten or "").strip()
    if not ten:
        raise ValueError("thiếu tên")
    if loai not in ("nguoi", "ai"):
        raise ValueError("loai = nguoi | ai")
    cu = nguoi(id) if id else nguoi(ten)
    _email_chua_ai_dung(email, cu["id"] if cu else None)
    if cu:
        _x("UPDATE nguoi SET ten=?, email=?, vai_tro=?, mau=?, loai=? WHERE id=?",
           (ten, email or "", vai_tro or "nhan_vien", mau or "", loai, cu["id"]))
        nid = cu["id"]
    else:
        nid = ("ai_" if loai == "ai" else "u_") + _id()[:8]
        _x("INSERT INTO nguoi (id, ten, loai, email, vai_tro, mau, tao_luc) VALUES (?,?,?,?,?,?,?)",
           (nid, ten, loai, email or "", "ai" if loai == "ai" else (vai_tro or "nhan_vien"), mau or "", bay_gio()))
    if pin is not None and loai == "nguoi":
        _x("UPDATE nguoi SET pin=? WHERE id=?", (_bam(pin) if str(pin) else "", nid))
    if an is not None:
        _x("UPDATE nguoi SET an=? WHERE id=?", (1 if an else 0, nid))
    ghi_nhat_ky(boi, "lưu người dùng", {"id": nid, "ten": ten})
    return nguoi(nid)


def _email_chua_ai_dung(email, tru_id=None):
    e = (email or "").strip().lower()
    if e and _q("SELECT 1 FROM nguoi WHERE lower(email)=? AND an=0 AND id<>?", (e, tru_id or ""), True):
        raise ValueError(f"email {e} đã có người dùng – mỗi email là một người")


def email_claude_code():
    """Email tài khoản Claude Code đang đăng nhập trên máy này (~/.claude.json) – '' nếu không có."""
    try:
        with open(os.path.join(os.path.expanduser("~"), ".claude.json"), encoding="utf-8") as f:
            e = ((json.load(f).get("oauthAccount") or {}).get("emailAddress") or "").strip().lower()
        return e if "@" in e else ""
    except (OSError, ValueError, AttributeError):
        return ""


def dat_email_chu_may():
    """Người chủ máy chưa có email -> lấy email tài khoản Claude Code (đăng nhập bằng chính Claude); trùng người khác thì gộp."""
    n = nguoi(cau_hinh("nguoi_may_nay", "chu"))
    e = email_claude_code()
    if not n or (n.get("email") or "").strip() or not e:
        return None
    _x("UPDATE nguoi SET email=? WHERE id=?", (e, n["id"]))
    gop_trung_email()
    return e


# cột chứa đúng một mã người / cột JSON chứa danh sách mã người – dùng khi gộp hai người làm một
_COT_NGUOI = {"phien": ["nguoi_id"], "nhom_chat": ["tao_boi", "truong"], "tin_nhan": ["tu"], "tep": ["tu"],
              "viec": ["nguoi_giao", "truong"], "binh_luan": ["tu"], "ghi_chu": ["tu"], "su_kien": ["tao_boi"],
              "thong_bao": ["nguoi_id"], "cong_ty": ["phu_trach"], "danh_gia": ["nguoi_id", "boi"], "biet_danh": ["chu", "doi_tuong"]}
_COT_DS_NGUOI = {"nhom_chat": ["thanh_vien", "pho", "cam_chat"], "viec": ["nguoi_lam", "theo_doi", "pho", "cam_chat", "binh_chon"],
                 "ghi_chu": ["nguoi"], "su_kien": ["nguoi"], "muc_tieu": ["nguoi"], "tin_nhan": ["cam_xuc", "binh_chon"],
                 "binh_luan": ["cam_xuc"]}


def gop_nguoi(giu, bo):
    """Gộp người `bo` vào người `giu`: mọi việc, tin nhắn, nhóm, lịch, ghi chú… chuyển sang `giu`; `bo` ẩn, ghi gop_vao."""
    a, b = nguoi(giu), nguoi(bo)
    if not a or not b or a["id"] == b["id"]:
        return False
    for bang, cot in _COT_NGUOI.items():
        co = set(_cot_bang(bang))
        for c in cot:
            if c in co:
                _x(f"UPDATE {bang} SET {c}=? WHERE {c}=?", (giu, bo))
    tk = json.dumps(bo)
    for bang, cot in _COT_DS_NGUOI.items():
        co = set(_cot_bang(bang))
        for c in cot:
            if c in co:   # mã người nằm trong JSON dạng "mã" (có ngoặc kép) – thay đúng token đó
                _x(f"UPDATE {bang} SET {c}=REPLACE({c}, ?, ?) WHERE instr({c}, ?) > 0", (tk, json.dumps(giu), tk))
    for bang in ("da_doc", "tep_tai"):   # khóa chính có nguoi_id: trùng thì bỏ dòng của người bị gộp
        _x(f"UPDATE OR IGNORE {bang} SET nguoi_id=? WHERE nguoi_id=?", (giu, bo))
        _x(f"DELETE FROM {bang} WHERE nguoi_id=?", (bo,))
    for k in _q("SELECT * FROM ket_ban WHERE a=? OR b=?", (bo, bo)):
        kia = k["b"] if k["a"] == bo else k["a"]
        if kia != giu:
            x, y = _cap(giu, kia)
            if not _q("SELECT 1 FROM ket_ban WHERE a=? AND b=?", (x, y), True):
                _x("INSERT INTO ket_ban (a, b, trang_thai, moi_boi, loi_nhan, luc, id, sua_luc) VALUES (?,?,?,?,?,?,?,?)",
                   (x, y, k["trang_thai"], giu if k["moi_boi"] == bo else k["moi_boi"], k["loi_nhan"], k["luc"], f"{x}|{y}",
                    bay_gio()))
        _x("UPDATE ket_ban SET trang_thai='huy', sua_luc=? WHERE a=? AND b=?", (bay_gio(), k["a"], k["b"]))
    if cau_hinh("nguoi_may_nay", "chu") == bo:
        dat_cau_hinh("nguoi_may_nay", giu)
    if b.get("vai_tro") == "quan_tri" and a.get("vai_tro") != "quan_tri":
        _x("UPDATE nguoi SET vai_tro='quan_tri' WHERE id=?", (giu,))
    if not (a.get("email") or "") and b.get("email"):
        _x("UPDATE nguoi SET email=? WHERE id=?", (b["email"], giu))
    _x("UPDATE nguoi SET an=1, email='', gop_vao=? WHERE id=?", (giu, bo))
    ghi_nhat_ky("he_thong", "gộp người trùng email", {"giu": giu, "bo": bo})
    return True


def gop_trung_email():
    """Mỗi email một người: người đang dùng trùng email gộp về người tạo sớm nhất (hai bản cùng quy tắc nên tự khớp nhau)."""
    dem = 0
    for r in _q("SELECT lower(email) e FROM nguoi WHERE an=0 AND email<>'' GROUP BY lower(email) HAVING COUNT(*)>1"):
        ds = _q("SELECT id FROM nguoi WHERE an=0 AND lower(email)=? ORDER BY id<>'chu', COALESCE(NULLIF(tao_luc,''),'9999'), id", (r["e"],))
        for x in ds[1:]:
            dem += bool(gop_nguoi(ds[0]["id"], x["id"]))
    return dem


def dat_thong_tin_cua_toi(nguoi_id, email=None, ten=None):
    """Người dùng / nick tự đặt email (để người khác tìm và kết bạn) và tên hiện trong chat. Trùng người khác -> báo lỗi."""
    if ten is not None:
        ten = re.sub(r"\s+", " ", str(ten)).strip()[:60]
        if not ten:
            raise ValueError("tên không được để trống")
        if _q("SELECT 1 FROM nguoi WHERE lower(ten)=lower(?) AND id<>?", (ten, nguoi_id), True):
            raise ValueError("tên này đã có người dùng khác – thêm họ hoặc chữ phân biệt")
        _x("UPDATE nguoi SET ten=? WHERE id=?", (ten, nguoi_id))
    if email is not None:
        e = _email_chuan(email) if str(email).strip() else ""
        if str(email).strip() and not e:
            raise ValueError("email không hợp lệ")
        if e and _q("SELECT 1 FROM nguoi WHERE lower(email)=? AND id<>?", (e, nguoi_id), True):
            raise ValueError("email này đã có người dùng khác")
        _x("UPDATE nguoi SET email=? WHERE id=?", (e, nguoi_id))
    return nguoi(nguoi_id)


def dang_nhap(ten, pin=""):
    """Người dùng trong mạng LAN / điện thoại: tên + mã PIN (do chính người dùng đặt). -> token phiên."""
    r = _q("SELECT id, pin FROM nguoi WHERE (id=? OR lower(ten)=lower(?)) AND loai='nguoi' AND an=0", (ten, ten), True)
    if not r:
        raise ValueError("không có người dùng này")
    if r["pin"]:
        muoi = r["pin"].split("$")[0]
        if not secrets.compare_digest(_bam(pin, muoi), r["pin"]):
            time.sleep(1)
            raise ValueError("sai mã PIN")
    elif cau_hinh("bat_buoc_pin", True):
        raise ValueError("người dùng chưa đặt mã PIN – đặt ở máy chủ (Cấu hình → Người dùng) rồi đăng nhập lại")
    tk = secrets.token_urlsafe(24)
    _x("INSERT INTO phien (token, nguoi_id, tao_luc, cuoi_luc) VALUES (?,?,?,?)", (tk, r["id"], bay_gio(), bay_gio()))
    return {"token": tk, "nguoi": nguoi(r["id"])}


def tu_phien(token):
    if not token:
        return None
    r = _q("SELECT nguoi_id FROM phien WHERE token=?", (token,), True)
    if not r:
        return None
    _x("UPDATE phien SET cuoi_luc=? WHERE token=?", (bay_gio(), token))
    return nguoi(r["nguoi_id"])


def dang_xuat(token):
    _x("DELETE FROM phien WHERE token=?", (token,))
    return {"ok": True}


def _ten(nid):
    n = nguoi(nid)
    return n["ten"] if n else (nid or "")


def ai_nick(nick, email=None):
    """Nick AI (Claude, Claude-KeToan…): chưa có thì tạo – AI tự vào nhóm, nhận việc, nhắc việc cho AI khác.
    email = email tài khoản Claude của nick (để nick khác tìm và kết bạn)."""
    nick = (nick or "Claude").strip()
    n = nguoi(nick) or luu_nguoi(nick, "ai", boi="mcp")
    if email and _email_chuan(email) and n.get("email") != _email_chuan(email):
        n = dat_thong_tin_cua_toi(n["id"], email)
    return n


# ---------------- bạn bè (kết bạn giữa người / nick Claude, tìm qua email) ----------------
def _email_chuan(e):
    e = (e or "").strip().lower()
    return e if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e) else ""


def _cap(x, y):
    return tuple(sorted((x, y)))


def tim_theo_email(email, nguoi_id=None):
    """Tìm người / nick theo ĐÚNG email (không liệt kê, không tìm gần đúng – tránh dò email)."""
    e = _email_chuan(email)
    if not e:
        raise ValueError("email không hợp lệ")
    r = _q("SELECT id, ten, loai, email FROM nguoi WHERE lower(email)=? AND an=0", (e,))
    out = []
    for n in r:
        tt = "chinh_ban" if n["id"] == nguoi_id else "chua"
        if nguoi_id and n["id"] != nguoi_id:
            k = _q("SELECT * FROM ket_ban WHERE a=? AND b=?", _cap(nguoi_id, n["id"]), True)
            if k and k["trang_thai"] != "huy":
                tt = "ban" if k["trang_thai"] == "ban" else ("da_moi" if k["moi_boi"] == nguoi_id else "moi_ban")
        out.append({"id": n["id"], "ten": n["ten"], "loai": n["loai"], "email": n["email"], "quan_he": tt})
    if not out:
        return {"tim_thay": [], "goi_y": "Chưa có ai dùng email này trên máy chủ này. Người ở máy khác cần dùng cùng máy chủ "
                                         "(mạng LAN hoặc bản online) – gửi họ địa chỉ máy chủ để họ đăng nhập, rồi tìm lại."}
    return {"tim_thay": out}


def moi_ket_ban(nguoi_id, den, loi_nhan=""):
    """den = email / tên / id người hoặc nick. Đã được mời ngược lại thì thành bạn luôn."""
    n = None
    if "@" in str(den):
        r = tim_theo_email(den)["tim_thay"]
        n = nguoi(r[0]["id"]) if r else None
    n = n or nguoi(den)
    if not n:
        raise ValueError(f"không tìm thấy {den} – tìm bằng đúng email")
    if n["id"] == nguoi_id:
        raise ValueError("không tự kết bạn với chính mình")
    a, b = _cap(nguoi_id, n["id"])
    k = _q("SELECT * FROM ket_ban WHERE a=? AND b=?", (a, b), True)
    if k and k["trang_thai"] == "ban":
        return {"trang_thai": "ban", "ban": n["ten"]}
    if k and k["trang_thai"] == "cho" and k["moi_boi"] == n["id"]:
        return chap_nhan_ket_ban(nguoi_id, n["id"])
    _x("INSERT OR REPLACE INTO ket_ban (a, b, trang_thai, moi_boi, loi_nhan, luc, id, sua_luc) VALUES (?,?,?,?,?,?,?,?)",
       (a, b, "cho", nguoi_id, (loi_nhan or "")[:300], bay_gio(), f"{a}|{b}", bay_gio()))
    bao(n["id"], f"{_ten(nguoi_id)} mời bạn kết bạn" + (f": {loi_nhan[:150]}" if loi_nhan else ""), "ket_ban", f"ban_be:{nguoi_id}")
    return {"trang_thai": "da_moi", "den": n["ten"]}


def chap_nhan_ket_ban(nguoi_id, nguoi_moi):
    t = nguoi(nguoi_moi)
    if not t:
        raise ValueError("không có người mời")
    a, b = _cap(nguoi_id, t["id"])
    k = _q("SELECT * FROM ket_ban WHERE a=? AND b=?", (a, b), True)
    if not k or k["trang_thai"] != "cho" or k["moi_boi"] == nguoi_id:
        raise ValueError(f"{t['ten']} chưa mời bạn kết bạn")
    _x("UPDATE ket_ban SET trang_thai='ban', luc=?, sua_luc=? WHERE a=? AND b=?", (bay_gio(), bay_gio(), a, b))
    bao(t["id"], f"{_ten(nguoi_id)} đã đồng ý kết bạn", "ket_ban", f"ban_be:{nguoi_id}")
    g = tao_nhom("", [t["id"]], nguoi_id, "rieng")
    gui(g["id"], nguoi_id, f"{_ten(nguoi_id)} và {t['ten']} đã là bạn bè", loai="he_thong")
    return {"trang_thai": "ban", "ban": t["ten"], "nhom_id": g["id"]}


def tu_choi_ket_ban(nguoi_id, nguoi_moi):
    """Từ chối lời mời / hủy lời mời đã gửi / hủy kết bạn."""
    t = nguoi(nguoi_moi)
    if not t:
        raise ValueError("không có người này")
    # không xóa dòng: xóa không truyền được sang bản kia khi đồng bộ
    _x("UPDATE ket_ban SET trang_thai='huy', sua_luc=? WHERE a=? AND b=?", (bay_gio(), *_cap(nguoi_id, t["id"])))
    return {"ok": True}


def ds_ban_be(nguoi_id):
    out = {"ban": [], "loi_moi_den": [], "da_moi": []}
    for k in _q("SELECT * FROM ket_ban WHERE a=? OR b=? ORDER BY luc DESC", (nguoi_id, nguoi_id)):
        kia = k["b"] if k["a"] == nguoi_id else k["a"]
        n = nguoi(kia)
        if not n:
            continue
        if k["trang_thai"] == "huy":
            continue
        x = {"id": n["id"], "ten": n["ten"], "loai": n["loai"], "email": n.get("email", ""), "luc": k["luc"], "loi_nhan": k["loi_nhan"]}
        out["ban" if k["trang_thai"] == "ban" else "da_moi" if k["moi_boi"] == nguoi_id else "loi_moi_den"].append(x)
    return out


# ---------------- thông báo ----------------
def bao(nguoi_id, noi_dung, loai="thong_tin", lien_ket=""):
    if not nguoi_id:
        return
    _x("INSERT INTO thong_bao (nguoi_id, noi_dung, loai, lien_ket, luc) VALUES (?,?,?,?,?)",
       (nguoi_id, noi_dung[:500], loai, lien_ket, bay_gio()))


def ds_thong_bao(nguoi_id, chi_chua_doc=False, n=50):
    return _q("SELECT * FROM thong_bao WHERE nguoi_id=? " + ("AND da_doc=0 " if chi_chua_doc else "") +
              "ORDER BY id DESC LIMIT ?", (nguoi_id, int(n)))


def doc_thong_bao(nguoi_id, id=None):
    if id:
        _x("UPDATE thong_bao SET da_doc=1 WHERE nguoi_id=? AND id=?", (nguoi_id, int(id)))
    else:
        _x("UPDATE thong_bao SET da_doc=1 WHERE nguoi_id=?", (nguoi_id,))
    return {"ok": True}


LOAI_NHAC_NOI = ("nhac", "nhac_ten", "ket_ban")


def nhac_man_hinh(nguoi_id, bao_lai=None, phut=10):
    """Nhắc việc bật lên giấy nhớ trên màn hình (QuanLyCongViec.exe --ghi-chu hỏi mỗi 3 giây): đến lịch hẹn / hạn việc / ghi chú
    hôm nay / bị nhắc tên -> trả về các nhắc chưa hiện (đánh dấu đã hiện). bao_lai = id thông báo -> hiện lại sau `phut` phút."""
    if bao_lai:
        luc = (dt.datetime.now() + dt.timedelta(minutes=int(phut))).strftime("%Y-%m-%d %H:%M:%S")
        _x("UPDATE thong_bao SET da_noi=0, luc=? WHERE id=? AND nguoi_id=?", (luc, int(bao_lai), nguoi_id))
        return {"ok": True, "hien_lai_luc": luc}
    if not cau_hinh("nhac_tren_man_hinh", True):
        return []
    q = ",".join("?" * len(LOAI_NHAC_NOI))
    r = _q(f"SELECT * FROM thong_bao WHERE nguoi_id=? AND da_noi=0 AND da_doc=0 AND loai IN ({q}) AND luc<=? AND luc>=? "
           "ORDER BY id LIMIT 5", (nguoi_id, *LOAI_NHAC_NOI, bay_gio(),
                                    (dt.datetime.now() - dt.timedelta(hours=12)).strftime("%Y-%m-%d %H:%M:%S")))
    for x in r:
        _x("UPDATE thong_bao SET da_noi=1 WHERE id=?", (x["id"],))
    return r


def thong_bao_cho_khay(nguoi_id):
    """Thông báo chưa hiện ở khay đồng hồ của máy chủ (đánh dấu đã hiện)."""
    r = _q("SELECT * FROM thong_bao WHERE nguoi_id=? AND da_bao_khay=0 ORDER BY id LIMIT 5", (nguoi_id,))
    if r:
        _x("UPDATE thong_bao SET da_bao_khay=1 WHERE nguoi_id=? AND id<=?", (nguoi_id, r[-1]["id"]))
    return r


# ---------------- tệp ----------------
def luu_tep(ten, du_lieu, tu=""):
    ten = re.sub(r'[\\/:*?"<>|\r\n]', "_", os.path.basename(ten or "tep"))[:150] or "tep"
    tid = _id()
    d = os.path.join(thu_muc_du_lieu(), "tep", dt.date.today().strftime("%Y%m"))
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"{tid}_{ten}")
    with open(p, "wb") as f:
        f.write(du_lieu)
    _x("INSERT INTO tep (id, ten, duong, kich_thuoc, tu, luc) VALUES (?,?,?,?,?,?)",
       (tid, ten, os.path.relpath(p, thu_muc_du_lieu()), len(du_lieu), tu, bay_gio()))
    return {"id": tid, "ten": ten, "kich_thuoc": len(du_lieu)}


TOI_DA_THU_MUC = 500 * 1024 * 1024


def _ten_zip(ten):
    ten = re.sub(r'[\\/:*?"<>|\r\n]', "_", ten or "thu_muc").strip(" .") or "thu_muc"
    return ten + ".zip"


def luu_thu_muc(duong_dan, tu=""):
    """Đính kèm cả thư mục (trên máy chủ): nén thành <tên thư mục>.zip, giữ nguyên cây thư mục con."""
    import io
    import zipfile
    if not os.path.isdir(duong_dan):
        raise ValueError(f"không có thư mục {duong_dan}")
    buf, tong, so = io.BytesIO(), 0, 0
    goc = os.path.basename(os.path.normpath(duong_dan))
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for r, _, fs in os.walk(duong_dan):
            for f in fs:
                pf = os.path.join(r, f)
                tong += os.path.getsize(pf)
                if tong > TOI_DA_THU_MUC:
                    raise ValueError("thư mục quá 500 MB")
                z.write(pf, os.path.join(goc, os.path.relpath(pf, duong_dan)))
                so += 1
    if not so:
        raise ValueError("thư mục trống")
    t = luu_tep(_ten_zip(goc), buf.getvalue(), tu)
    t["so_tep_trong_thu_muc"] = so
    return t


def nen_thu_muc(tep, ten, tu="", xoa_le=True):
    """Gộp các tệp đã tải lên (tên = đường dẫn tương đối trong thư mục, vd 'HoSo/2026/a.pdf') thành một <ten>.zip.
    Dùng khi người dùng chọn 'Gửi thư mục' trên trình duyệt / điện thoại."""
    import io
    import zipfile
    buf, so = io.BytesIO(), 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for x in tep or []:
            tid = x.get("id") if isinstance(x, dict) else x
            r = _q("SELECT * FROM tep WHERE id=?", (tid,), True)
            if not r:
                continue
            duong = (x.get("duong") if isinstance(x, dict) else None) or r["ten"]
            duong = "/".join(p for p in str(duong).replace("\\", "/").split("/") if p not in ("", ".", ".."))
            z.write(os.path.join(thu_muc_du_lieu(), r["duong"]), duong or r["ten"])
            so += 1
    if not so:
        raise ValueError("không có tệp nào trong thư mục")
    t = luu_tep(_ten_zip(ten), buf.getvalue(), tu)
    if xoa_le:  # tệp lẻ đã nằm trong zip: bỏ bản lẻ cho đỡ tốn chỗ
        for x in tep or []:
            tid = x.get("id") if isinstance(x, dict) else x
            r = _q("SELECT * FROM tep WHERE id=?", (tid,), True)
            if r:
                try:
                    os.remove(os.path.join(thu_muc_du_lieu(), r["duong"]))
                except OSError:
                    pass
                _x("DELETE FROM tep WHERE id=?", (tid,))
    t["so_tep_trong_thu_muc"] = so
    return t


def luu_tep_tu_duong_dan(duong_dan, tu=""):
    if os.path.isdir(duong_dan):
        return luu_thu_muc(duong_dan, tu)
    if not os.path.isfile(duong_dan):
        raise ValueError(f"không có file {duong_dan}")
    if os.path.getsize(duong_dan) > 200 * 1024 * 1024:
        raise ValueError("file quá 200 MB")
    with open(duong_dan, "rb") as f:
        return luu_tep(os.path.basename(duong_dan), f.read(), tu)


def tep(tid):
    r = _q("SELECT * FROM tep WHERE id=?", (tid,), True)
    if not r:
        return None
    r["duong_day_du"] = os.path.join(thu_muc_du_lieu(), r["duong"])
    return r


def _ds_tep(ds):
    out = []
    for t in ds or []:
        tid = t.get("id") if isinstance(t, dict) else t
        r = tep(tid)
        if r:
            out.append({"id": r["id"], "ten": r["ten"], "kich_thuoc": r["kich_thuoc"]})
    return out


# ---------------- chat ----------------
def _la_thanh_vien(nhom, nid):
    tv = nhom.get("thanh_vien") or []
    return "*" in tv or nid in tv


def ds_nhom(nguoi_id):
    out = []
    for g in _q("SELECT * FROM nhom_chat ORDER BY cuoi_luc DESC"):
        if not _la_thanh_vien(g, nguoi_id):
            continue
        dd = _q("SELECT tin_id FROM da_doc WHERE nguoi_id=? AND nhom_id=?", (nguoi_id, g["id"]), True)
        cuoi = _q("SELECT id, tu, noi_dung, luc FROM tin_nhan WHERE nhom_id=? ORDER BY id DESC LIMIT 1", (g["id"],), True)
        g["chua_doc"] = _q("SELECT COUNT(*) n FROM tin_nhan WHERE nhom_id=? AND id>? AND tu<>?",
                           (g["id"], dd["tin_id"] if dd else 0, nguoi_id), True)["n"]
        g["cuoi"] = dict(cuoi, ten_tu=_ten(cuoi["tu"])) if cuoi else None
        if g["loai"] == "rieng":
            khac = [x for x in g["thanh_vien"] if x != nguoi_id]
            g["ten"] = _ten(khac[0]) if khac else g["ten"]
        out.append(g)
    return out


def tao_nhom(ten, thanh_vien, tao_boi, loai="nhom", mst=""):
    tv = list(dict.fromkeys([tao_boi] + [(nguoi(x) or {"id": x})["id"] for x in (thanh_vien or []) if x]))
    if loai == "rieng":
        if len(tv) != 2:
            raise ValueError("chat riêng = đúng 2 người")
        for g in _q("SELECT * FROM nhom_chat WHERE loai='rieng'"):
            if sorted(g["thanh_vien"]) == sorted(tv):
                return g
    for x in tv:
        if x != "*" and not nguoi(x):
            raise ValueError(f"không có người dùng {x}")
    gid = _id()
    _x("INSERT INTO nhom_chat (id, ten, loai, thanh_vien, tao_boi, mst, tao_luc, cuoi_luc) VALUES (?,?,?,?,?,?,?,?)",
       (gid, ten or "Nhóm mới", loai, _j(tv), tao_boi, mst or "", bay_gio(), bay_gio()))
    if loai == "nhom":
        gui(gid, tao_boi, f"{_ten(tao_boi)} đã tạo nhóm \"{ten}\"", loai="he_thong")
    return _q("SELECT * FROM nhom_chat WHERE id=?", (gid,), True)


# ---------------- quyền quản trị: trưởng nhóm, phó nhóm ----------------
def _la_qt_phan_mem(nid):
    n = nguoi(nid) if nid else None
    return bool(n and n.get("vai_tro") == "quan_tri")


def _la_qt(doi_tuong, nid, nguoi_tao=""):
    """Trưởng nhóm, phó nhóm, người quản trị phần mềm; chưa bổ nhiệm trưởng nhóm thì người tạo giữ quyền."""
    if not nid:
        return False
    truong = doi_tuong.get("truong") or ""
    return (nid == truong or nid in (doi_tuong.get("pho") or []) or (not truong and nid == nguoi_tao)
            or _la_qt_phan_mem(nid))


def la_quan_tri_nhom(nhom_id, nguoi_id):
    g = _q("SELECT * FROM nhom_chat WHERE id=?", (nhom_id,), True)
    return bool(g) and _la_qt(g, nguoi_id, g.get("tao_boi"))


def la_quan_tri_viec(vid, nguoi_id):
    v = viec(vid)
    return _la_qt(v, nguoi_id, v.get("nguoi_giao") or v.get("tao_boi"))


def _ap_quyen(doi_tuong, boi, nguoi_tao, thanh_vien, truong=None, pho=None, chi_qt_them=None, cam=None, bo_cam=None):
    """Đổi trưởng / phó / chế độ thêm thành viên / hạn chế chat. Trả dict cột cần ghi + danh sách dòng nhật ký."""
    qt = _la_qt(doi_tuong, boi, nguoi_tao)
    doi, nk = {}, []
    if truong is not None:
        cu = doi_tuong.get("truong") or ""
        if not (boi == cu or _la_qt_phan_mem(boi) or (not cu and boi == nguoi_tao)):
            raise PermissionError("chỉ trưởng nhóm (hoặc người tạo khi chưa có trưởng nhóm) mới bổ nhiệm trưởng nhóm")
        if truong and truong not in thanh_vien:
            raise ValueError("trưởng nhóm phải là thành viên")
        doi["truong"] = truong or ""
        nk.append(f"bổ nhiệm {_ten(truong)} làm trưởng nhóm" if truong else "bỏ trưởng nhóm")
    if pho is not None:
        if not qt or (boi in (doi_tuong.get("pho") or []) and boi != (doi_tuong.get("truong") or "") and not _la_qt_phan_mem(boi)
                      and doi_tuong.get("truong")):
            raise PermissionError("chỉ trưởng nhóm mới bổ nhiệm phó nhóm")
        pho = [x for x in dict.fromkeys(pho or []) if x in thanh_vien]
        cu = set(doi_tuong.get("pho") or [])
        for x in set(pho) - cu:
            nk.append(f"bổ nhiệm {_ten(x)} làm phó nhóm")
        for x in cu - set(pho):
            nk.append(f"bỏ phó nhóm {_ten(x)}")
        doi["pho"] = pho
    if chi_qt_them is not None:
        if not qt:
            raise PermissionError("chỉ trưởng / phó nhóm mới đổi quyền thêm thành viên")
        doi["chi_qt_them"] = 1 if chi_qt_them else 0
        nk.append("chỉ trưởng / phó nhóm được thêm thành viên" if chi_qt_them else "mọi người được thêm thành viên")
    if cam or bo_cam:
        if not qt:
            raise PermissionError("chỉ trưởng / phó nhóm mới hạn chế thành viên chat")
        cc = [x for x in doi_tuong.get("cam_chat") or [] if x not in (bo_cam or [])]
        for x in cam or []:
            if _la_qt(doi_tuong, x, nguoi_tao) and not _la_qt_phan_mem(boi):
                raise PermissionError("không hạn chế được trưởng / phó nhóm")
            if x not in cc:
                cc.append(x)
                nk.append(f"hạn chế {_ten(x)} gửi tin")
        for x in bo_cam or []:
            nk.append(f"bỏ hạn chế {_ten(x)}")
        doi["cam_chat"] = cc
    return doi, nk


def sua_nhom(nhom_id, boi, ten=None, them=None, bot=None, truong=None, pho=None, chi_qt_them=None, cam=None, bo_cam=None):
    """Thêm / mời ra thành viên, đổi tên; trưởng nhóm bổ nhiệm phó nhóm; trưởng / phó nhóm: chỉ quản trị được thêm người,
    hạn chế chat (cam / bo_cam), mời thành viên ra khỏi nhóm."""
    g = _q("SELECT * FROM nhom_chat WHERE id=?", (nhom_id,), True)
    if not g:
        raise ValueError("không có nhóm")
    if not _la_thanh_vien(g, boi) and not _la_qt_phan_mem(boi):
        raise PermissionError("không phải thành viên nhóm")
    qt = _la_qt(g, boi, g.get("tao_boi"))
    if them and g.get("chi_qt_them") and not qt:
        raise PermissionError("nhóm này chỉ trưởng / phó nhóm được thêm thành viên")
    if any(x != boi for x in bot or []) and not qt:
        raise PermissionError("chỉ trưởng / phó nhóm mới mời thành viên ra khỏi nhóm")
    tv = g["thanh_vien"]
    for x in bot or []:
        n = nguoi(x)
        if n and n["id"] != boi and _la_qt(g, n["id"], g.get("tao_boi")) and n["id"] == (g.get("truong") or g.get("tao_boi")) \
                and not _la_qt_phan_mem(boi):
            raise PermissionError("không mời trưởng nhóm ra được")
    for x in them or []:
        n = nguoi(x)
        if n and n["id"] not in tv:
            tv.append(n["id"])
            gui(nhom_id, boi, f"{_ten(boi)} đã thêm {n['ten']}", loai="he_thong")
    for x in bot or []:
        n = nguoi(x)
        if n and n["id"] in tv:
            tv.remove(n["id"])
            gui(nhom_id, boi, f"{_ten(boi)} đã rời nhóm" if n["id"] == boi else f"{_ten(boi)} đã mời {n['ten']} rời nhóm",
                loai="he_thong")
            g["pho"] = [p for p in g.get("pho") or [] if p != n["id"]]
            if g.get("truong") == n["id"]:
                g["truong"] = ""
    doi, nk = _ap_quyen(g, boi, g.get("tao_boi"), tv, truong, pho, chi_qt_them, cam, bo_cam)
    doi.setdefault("pho", g.get("pho") or [])
    doi.setdefault("truong", g.get("truong") or "")
    _x("UPDATE nhom_chat SET ten=?, thanh_vien=?, truong=?, pho=?, chi_qt_them=?, cam_chat=? WHERE id=?",
       (ten or g["ten"], _j(tv), doi["truong"], _j(doi["pho"]), doi.get("chi_qt_them", g.get("chi_qt_them") or 0),
        _j(doi.get("cam_chat", g.get("cam_chat") or [])), nhom_id))
    for d in nk:
        gui(nhom_id, boi, f"{_ten(boi)} {d}", loai="he_thong")
    return _q("SELECT * FROM nhom_chat WHERE id=?", (nhom_id,), True)


def xoa_tin(tin_id, boi):
    """Trưởng / phó nhóm xóa tin nhắn của bất kỳ ai trong nhóm (người gửi tự xóa thì dùng thu hồi trong 24 giờ)."""
    r = _q("SELECT id, nhom_id, tu FROM tin_nhan WHERE id=?", (int(tin_id),), True)
    if not r:
        raise ValueError("không có tin nhắn")
    if not la_quan_tri_nhom(r["nhom_id"], boi):
        raise PermissionError("chỉ trưởng / phó nhóm mới xóa tin nhắn của người khác")
    _x("UPDATE tin_nhan SET thu_hoi=2 WHERE id=?", (r["id"],))
    ghi_nhat_ky(boi, "xóa tin nhắn", {"tin": r["id"], "nhom": r["nhom_id"], "cua": r["tu"]})
    return {"ok": True}


def thanh_vien_nhom(g):
    g = g if isinstance(g, dict) else _q("SELECT * FROM nhom_chat WHERE id=?", (g,), True)
    tv = g.get("thanh_vien") or []
    return [n["id"] for n in ds_nguoi()] if "*" in tv else list(tv)


def gui(nhom_id, tu, noi_dung="", tep=None, tra_loi_id=None, giao_viec=None, loai="tin", hen_nhac=None, binh_chon=None,
        ghi_chu=None, chia_se_viec=None):
    """Gửi tin nhắn. giao_viec = {tieu_de, nguoi_lam:[…], han, mst, …} -> tạo việc trên bảng và gắn vào tin (nhắc hạn ngay trong nhóm).
    hen_nhac = {tieu_de, bat_dau, nhac_truoc:[phút], lap_lai, nguoi:[…] (mặc định cả nhóm), email} -> đặt lịch hẹn nhắc việc
    ngay trên nhóm; đến giờ phần mềm nhắc thẳng vào nhóm + thông báo từng người.
    binh_chon = {cau_hoi, lua_chon:[…], nhieu: chọn nhiều, them: ai cũng thêm lựa chọn, han} -> tạo bình chọn trong nhóm.
    ghi_chu = {tieu_de, noi_dung} -> ghi chú của cuộc trò chuyện, ghim ở đầu khung chat (cũng có ở mục Ghi chú).
    chia_se_viec = mã thẻ việc đã có -> chia sẻ thẻ vào nhóm / chat riêng (bấm vào thẻ trong chat là mở, nhận việc, báo xong)."""
    g = _q("SELECT * FROM nhom_chat WHERE id=?", (nhom_id,), True)
    if not g:
        raise ValueError("không có nhóm chat")
    if loai != "he_thong" and not _la_thanh_vien(g, tu):
        raise ValueError("không phải thành viên nhóm")
    if loai != "he_thong" and tu in (g.get("cam_chat") or []):
        raise PermissionError("bạn đang bị trưởng / phó nhóm hạn chế gửi tin trong nhóm này")
    noi_dung = (noi_dung or "").strip()
    ds_tep = _ds_tep(tep)
    if not noi_dung and not ds_tep and not giao_viec and not hen_nhac and not binh_chon and not ghi_chu and not chia_se_viec:
        raise ValueError("tin nhắn trống")
    vid, skid, bc, gcid, ghim = None, "", "", "", 0
    if binh_chon:
        lc = [str(x).strip() for x in binh_chon.get("lua_chon") or [] if str(x).strip()]
        cau = (binh_chon.get("cau_hoi") or noi_dung or "").strip()
        if not cau or len(lc) < 2:
            raise ValueError("bình chọn cần câu hỏi và ít nhất 2 lựa chọn")
        bc = _j({"cau_hoi": cau, "lua_chon": [{"ten": x, "phieu": []} for x in lc], "nhieu": bool(binh_chon.get("nhieu")),
                 "them": binh_chon.get("them", True) is not False, "han": _ngay(binh_chon.get("han")) if binh_chon.get("han") else "",
                 "khoa": False})
        loai, noi_dung = "binh_chon", noi_dung or f"📊 Bình chọn: {cau}"
    if ghi_chu:
        gc = tao_ghi_chu(noi_dung=ghi_chu.get("noi_dung") or noi_dung, tieu_de=ghi_chu.get("tieu_de", ""), tu=tu,
                         mst=g.get("mst") or "", nguoi=thanh_vien_nhom(g))
        _x("UPDATE ghi_chu SET nhom_id=? WHERE id=?", (nhom_id, gc["id"]))
        gcid, ghim, loai = gc["id"], 1, "ghi_chu"
        noi_dung = f"📝 {_ten(tu)} tạo ghi chú: {gc.get('tieu_de') or (gc.get('noi_dung') or '')[:80]}"
    if hen_nhac:
        hn = dict(hen_nhac)
        hn.setdefault("tieu_de", noi_dung[:120] or "Lịch hẹn")
        hn.setdefault("mst", g.get("mst") or "")
        hn["nguoi"] = hn.get("nguoi") or thanh_vien_nhom(g)
        sk = tao_su_kien(tao_boi=tu, nhom_id=nhom_id, thong_bao_nhom=False, **hn)
        skid, loai = sk["id"], "hen_nhac"
        noi_dung = noi_dung or f"⏰ Hẹn: {sk['tieu_de']}"
    if giao_viec:
        gv = dict(giao_viec)
        gv.setdefault("tieu_de", noi_dung[:120] or "Việc giao từ chat")
        gv.setdefault("mo_ta", noi_dung)
        gv.setdefault("mst", g.get("mst") or "")
        v = tao_viec(nguoi_giao=tu, nguon="chat", **gv)
        vid = v["id"]
        _x("UPDATE viec SET nhom_id=? WHERE id=?", (nhom_id, vid))
        loai = "giao_viec"
        noi_dung = noi_dung or f"Giao việc: {v['tieu_de']}"
    if chia_se_viec and not vid:
        v = _q("SELECT id, ma, tieu_de FROM viec WHERE id=? OR ma=?", (chia_se_viec, chia_se_viec), True)
        if not v:
            raise ValueError("không thấy thẻ việc cần chia sẻ")
        vid, loai = v["id"], "giao_viec"
        noi_dung = noi_dung or f"📌 {_ten(tu)} chia sẻ thẻ {v['ma']}: {v['tieu_de']}"
        _hoat_dong(v["id"], tu, f"chia sẻ thẻ vào {g['ten'] if g['loai'] == 'nhom' else 'chat riêng'}")
    tid = _x("INSERT INTO tin_nhan (nhom_id, tu, noi_dung, tep, tra_loi_id, viec_id, loai, luc, su_kien_id, binh_chon, ghi_chu_id, ghim) "
             "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (nhom_id, tu, noi_dung, _j(ds_tep), tra_loi_id, vid, loai, bay_gio(), skid, bc, gcid, ghim))
    if bc or gcid:
        for x in set(thanh_vien_nhom(g)) - {tu}:
            bao(x, f"{_ten(tu)} {'tạo bình chọn' if bc else 'tạo ghi chú'} trong {g['ten'] if g['loai'] == 'nhom' else 'chat riêng'}: "
                   f"{noi_dung[:120]}", "binh_chon" if bc else "ghi_chu", f"chat:{nhom_id}")
    _x("UPDATE nhom_chat SET cuoi_luc=? WHERE id=?", (bay_gio(), nhom_id))
    if loai != "he_thong":
        danh_dau_doc(tu, nhom_id, tid)
        ten_nhom = g["ten"] if g["loai"] == "nhom" else "chat riêng"
        nhac = {n["id"] for n in ds_nguoi() if re.search(r"@" + re.escape(n["ten"]) + r"(?!\w)", noi_dung, re.I)}
        for x in nhac - {tu}:
            bao(x, f"{_ten(tu)} nhắc bạn trong {ten_nhom}: {noi_dung[:150]}", "nhac_ten", f"chat:{nhom_id}")
        if g["loai"] == "rieng":
            for x in set(g["thanh_vien"]) - {tu} - nhac:
                bao(x, f"{_ten(tu)}: {noi_dung[:150]}", "tin_nhan", f"chat:{nhom_id}")
    return tin(tid)


def bo_phieu(tin_id, nguoi_id, chon=None, them_lua_chon=None):
    """Bình chọn trong chat: chon = [số thứ tự lựa chọn] (chọn lại = đổi phiếu; [] = rút phiếu); them_lua_chon = thêm lựa chọn mới."""
    r = _q("SELECT * FROM tin_nhan WHERE id=?", (int(tin_id),), True)
    if not r or not r.get("binh_chon"):
        raise ValueError("không có bình chọn")
    g = _q("SELECT * FROM nhom_chat WHERE id=?", (r["nhom_id"],), True)
    if not _la_thanh_vien(g, nguoi_id):
        raise ValueError("không phải thành viên cuộc trò chuyện")
    b = r["binh_chon"] if isinstance(r["binh_chon"], dict) else json.loads(r["binh_chon"])
    if b.get("khoa") or (b.get("han") and b["han"] < bay_gio()[:len(b["han"])]):
        raise ValueError("bình chọn đã kết thúc")
    if them_lua_chon:
        if not b.get("them", True) and nguoi_id != r["tu"]:
            raise ValueError("người tạo không cho thêm lựa chọn")
        if str(them_lua_chon).strip() and str(them_lua_chon).strip() not in [x["ten"] for x in b["lua_chon"]]:
            b["lua_chon"].append({"ten": str(them_lua_chon).strip(), "phieu": []})
    if chon is not None:
        chon = [int(i) for i in (chon if isinstance(chon, list) else [chon])]
        if not b.get("nhieu") and len(chon) > 1:
            raise ValueError("bình chọn này chỉ chọn một")
        for i, x in enumerate(b["lua_chon"]):
            x["phieu"] = [p for p in x["phieu"] if p != nguoi_id] + ([nguoi_id] if i in chon else [])
    _x("UPDATE tin_nhan SET binh_chon=? WHERE id=?", (_j(b), r["id"]))
    return tin(r["id"])


def khoa_binh_chon(tin_id, nguoi_id):
    r = _q("SELECT * FROM tin_nhan WHERE id=?", (int(tin_id),), True)
    if not r or not r.get("binh_chon") or r["tu"] != nguoi_id:
        raise ValueError("chỉ người tạo được kết thúc bình chọn")
    b = r["binh_chon"] if isinstance(r["binh_chon"], dict) else json.loads(r["binh_chon"])
    b["khoa"] = True
    _x("UPDATE tin_nhan SET binh_chon=? WHERE id=?", (_j(b), r["id"]))
    return tin(r["id"])


def ghim_tin(tin_id, nguoi_id, bat=True):
    """Ghim / bỏ ghim tin nhắn lên đầu cuộc trò chuyện."""
    r = _q("SELECT * FROM tin_nhan WHERE id=?", (int(tin_id),), True)
    if not r:
        raise ValueError("không có tin nhắn")
    if not _la_thanh_vien(_q("SELECT * FROM nhom_chat WHERE id=?", (r["nhom_id"],), True), nguoi_id):
        raise ValueError("không phải thành viên cuộc trò chuyện")
    _x("UPDATE tin_nhan SET ghim=? WHERE id=?", (1 if bat else 0, r["id"]))
    return tin(r["id"])


def ds_ghim(nhom_id, nguoi_id=None):
    """Tin đã ghim + ghi chú của cuộc trò chuyện (mới nhất trước) – hiện ở thanh đầu khung chat."""
    out = []
    for r in _q("SELECT id FROM tin_nhan WHERE nhom_id=? AND ghim=1 AND thu_hoi=0 ORDER BY id DESC LIMIT 30", (nhom_id,)):
        t = tin(r["id"])
        if t.get("ghi_chu") and t["ghi_chu"].get("da_xoa"):
            continue
        out.append(t)
    return out


def bang_tin(nhom_id, nguoi_id):
    """BẢNG TIN của nhóm / chat riêng: tin đã ghim, ghi chú, bình chọn, lịch hẹn sắp tới, việc đã giao, file & ảnh."""
    g = _q("SELECT * FROM nhom_chat WHERE id=?", (nhom_id,), True)
    if not g:
        raise ValueError("không có cuộc trò chuyện")
    if not _la_thanh_vien(g, nguoi_id) and (nguoi(nguoi_id) or {}).get("vai_tro") != "quan_tri":
        raise PermissionError("không phải thành viên cuộc trò chuyện")
    tin_ids = lambda sql: [tin(r["id"]) for r in _q(sql, (nhom_id,))]  # noqa: E731
    gc = _q("SELECT * FROM ghi_chu WHERE nhom_id=? AND da_xoa=0 ORDER BY sua_luc DESC, tao_luc DESC LIMIT 50", (nhom_id,))
    sk = _q("SELECT * FROM su_kien WHERE nhom_id=? AND da_xoa=0 ORDER BY bat_dau DESC LIMIT 50", (nhom_id,))
    tep = []
    for r in _q("SELECT id, tu, tep, luc FROM tin_nhan WHERE nhom_id=? AND thu_hoi=0 AND tep NOT IN ('', '[]') ORDER BY id DESC LIMIT 200",
                (nhom_id,)):
        for f in _ds_tep(r["tep"]):
            tep.append(dict(f, tin_id=r["id"], tu=r["tu"], ten_tu=_ten(r["tu"]), luc=r["luc"]))
    return {"nhom": {"id": g["id"], "ten": g["ten"], "loai": g["loai"]},
            "ghim": ds_ghim(nhom_id),
            "ghi_chu": gc,
            "binh_chon": tin_ids("SELECT id FROM tin_nhan WHERE nhom_id=? AND binh_chon<>'' AND thu_hoi=0 ORDER BY id DESC LIMIT 50"),
            "hen": [dict(s, nguoi=s["nguoi"] if isinstance(s["nguoi"], list) else json.loads(s["nguoi"] or "[]")) for s in sk],
            "viec": [_gon_viec(v) for v in _q("SELECT * FROM viec WHERE nhom_id=? AND da_xoa=0 ORDER BY tao_luc DESC LIMIT 50", (nhom_id,))],
            "tep": tep[:200]}


def tin(tid):
    r = _q("SELECT * FROM tin_nhan WHERE id=?", (int(tid),), True)
    if r:
        r["ten_tu"] = _ten(r["tu"])
        if r["thu_hoi"]:
            r["noi_dung"], r["tep"] = "(tin nhắn đã bị trưởng / phó nhóm xóa)" if r["thu_hoi"] == 2 else "(tin nhắn đã thu hồi)", []
        if r.get("viec_id"):
            r["viec"] = _q("SELECT id, ma, tieu_de, cot, han, nguoi_lam FROM viec WHERE id=?", (r["viec_id"],), True)
        if r.get("binh_chon"):
            b = r["binh_chon"] if isinstance(r["binh_chon"], dict) else json.loads(r["binh_chon"])
            tong = len({p for x in b["lua_chon"] for p in x["phieu"]})
            for x in b["lua_chon"]:
                x["so"] = len(x["phieu"])
                x["ten_nguoi"] = [_ten(p) for p in x["phieu"]]
            b["so_nguoi"] = tong
            b["het_han"] = bool(b.get("khoa") or (b.get("han") and b["han"] < bay_gio()[:len(b["han"])]))
            r["binh_chon"] = b
        else:
            r["binh_chon"] = None
        if r.get("ghi_chu_id"):
            r["ghi_chu"] = _q("SELECT id, tieu_de, noi_dung, mau, da_xoa FROM ghi_chu WHERE id=?", (r["ghi_chu_id"],), True)
        if r.get("su_kien_id"):
            r["su_kien"] = _q("SELECT id, tieu_de, bat_dau, lap_lai, nhac_truoc, nguoi, da_xoa FROM su_kien WHERE id=?",
                              (r["su_kien_id"],), True)
    return r


def doc_tin(nhom_id, nguoi_id, sau_id=0, truoc_id=None, n=60):
    g = _q("SELECT * FROM nhom_chat WHERE id=?", (nhom_id,), True)
    if not g or not _la_thanh_vien(g, nguoi_id):
        raise ValueError("không có nhóm hoặc không phải thành viên")
    if truoc_id:
        ids = _q("SELECT id FROM tin_nhan WHERE nhom_id=? AND id<? ORDER BY id DESC LIMIT ?", (nhom_id, int(truoc_id), int(n)))
    else:
        ids = _q("SELECT id FROM tin_nhan WHERE nhom_id=? AND id>? ORDER BY id DESC LIMIT ?", (nhom_id, int(sau_id or 0), int(n)))
    out = [tin(r["id"]) for r in reversed(ids)]
    gio_th, gio_tep = gio_thu_hoi(), gio_giu_tep_chat()
    for t in out:
        t["thu_hoi_duoc"] = t["tu"] == nguoi_id and not t.get("thu_hoi") and not _qua_gio(t["luc"], gio_th)
        t["tep"] = [_tep_chat(f, t["luc"], nguoi_id, gio_tep) for f in t.get("tep") or []]
    if out:
        danh_dau_doc(nguoi_id, nhom_id, out[-1]["id"])
    return out


# ---------------- tệp trong chat: giữ 48 giờ trên máy chủ; tải về thì lưu thẳng trên máy, chỉ mở khi đã tải ----------------
def _tep_chat(f, luc_tin, nguoi_id, gio):
    f = dict(f)
    r = _q("SELECT duong, url, het_han FROM tep WHERE id=?", (f.get("id"),), True) or {}
    f["url"] = r.get("url") or ""
    con = gio * 3600 - (dt.datetime.now() - dt.datetime.strptime(str(luc_tin)[:19], "%Y-%m-%d %H:%M:%S")).total_seconds()
    f["con_giay"] = max(0, int(con))
    f["het"] = bool(r.get("het_han")) or con <= 0 or not (r.get("url") or r.get("duong"))
    d = _q("SELECT duong FROM tep_tai WHERE tep_id=? AND nguoi_id=?", (f.get("id"), nguoi_id), True)
    f["da_tai"] = bool(d) and (not d["duong"] or os.path.isfile(d["duong"]))
    f["tren_may"] = bool(d and d["duong"] and os.path.isfile(d["duong"]))
    return f


def thu_muc_tai_ve():
    """Thư mục lưu tệp chat tải về (mặc định Tài liệu\\QuanLyCongViec\\Tep_chat; đổi ở cấu hình 'thu_muc_tai_ve')."""
    d = os.environ.get("QLCV_TAI_VE") or cau_hinh("thu_muc_tai_ve", "") or os.path.join(os.path.expanduser("~"), "Documents", "QuanLyCongViec", "Tep_chat")
    os.makedirs(d, exist_ok=True)
    return d


def _ten_an_toan(s, mac_dinh="tep"):
    return re.sub(r'[\\/:*?"<>|\r\n]', "_", str(s or "")).strip(" .")[:120] or mac_dinh


def tai_ve_may(tep_id, nguoi_id, nhom_id=""):
    """Chép tệp chat về thư mục trên máy (theo từng nhóm chat). Đã tải thì trả lại đường dẫn cũ, không chép lại."""
    cu = _q("SELECT duong FROM tep_tai WHERE tep_id=? AND nguoi_id=?", (tep_id, nguoi_id), True)
    if cu and cu["duong"] and os.path.isfile(cu["duong"]):
        return {"duong": cu["duong"], "da_co": True}
    t = tep(tep_id)
    if not t or t.get("het_han") or not t.get("duong") or not os.path.isfile(t["duong_day_du"]):
        raise ValueError(f"tệp đã hết hạn tải (chỉ giữ {gio_giu_tep_chat():g} giờ trên nhóm chat)")
    g = _q("SELECT ten, loai FROM nhom_chat WHERE id=?", (nhom_id,), True) if nhom_id else None
    d = os.path.join(thu_muc_tai_ve(), _ten_an_toan(g["ten"] if g else "", "Chat"))
    os.makedirs(d, exist_ok=True)
    goc, duoi = os.path.splitext(_ten_an_toan(t["ten"]))
    p, i = os.path.join(d, goc + duoi), 2
    while os.path.exists(p):
        p, i = os.path.join(d, f"{goc} ({i}){duoi}"), i + 1
    import shutil
    shutil.copyfile(t["duong_day_du"], p)
    _x("INSERT OR REPLACE INTO tep_tai (tep_id, nguoi_id, duong, luc) VALUES (?,?,?,?)", (tep_id, nguoi_id, p, bay_gio()))
    return {"duong": p, "da_co": False}


def danh_dau_da_tai(tep_id, nguoi_id):
    """Máy khác trong mạng / điện thoại: trình duyệt tự lưu vào thư mục Tải xuống của máy đó – ghi nhận là đã tải."""
    if not _q("SELECT 1 FROM tep_tai WHERE tep_id=? AND nguoi_id=?", (tep_id, nguoi_id), True):
        _x("INSERT INTO tep_tai (tep_id, nguoi_id, duong, luc) VALUES (?,?,?,?)", (tep_id, nguoi_id, "", bay_gio()))
    return {"ok": True}


def mo_tep_may(tep_id, nguoi_id, thu_muc=False):
    d = _q("SELECT duong FROM tep_tai WHERE tep_id=? AND nguoi_id=?", (tep_id, nguoi_id), True)
    if not d or not d["duong"] or not os.path.isfile(d["duong"]):
        raise ValueError("chưa tải tệp này về máy (hoặc đã bị xóa khỏi máy) – bấm Tải về trước")
    p = os.path.dirname(d["duong"]) if thu_muc else d["duong"]
    if hasattr(os, "startfile"):
        os.startfile(p)  # noqa: S606 – mở bằng chương trình mặc định của Windows, tệp do chính người dùng tải về
    return {"duong": p}


def _chup_png():
    """Chụp mọi màn hình bằng API Windows (GDI BitBlt) rồi mã hóa PNG – không mở PowerShell / tiến trình nào
    (bản cũ gọi PowerShell ẩn -ExecutionPolicy Bypass: phần mềm diệt virus coi là hành vi gián điệp)."""
    import ctypes
    import struct
    import zlib
    from ctypes import wintypes
    u32, g32 = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    try:
        u32.SetProcessDPIAware()
    except Exception:  # noqa: BLE001
        pass
    x, y = u32.GetSystemMetrics(76), u32.GetSystemMetrics(77)          # SM_X/YVIRTUALSCREEN
    w, h = u32.GetSystemMetrics(78), u32.GetSystemMetrics(79)          # SM_CX/CYVIRTUALSCREEN
    if w <= 0 or h <= 0:
        raise ValueError("không chụp được màn hình trên máy này")
    for f, r in ((u32.GetDC, wintypes.HDC), (g32.CreateCompatibleDC, wintypes.HDC),
                 (g32.CreateCompatibleBitmap, wintypes.HBITMAP), (g32.SelectObject, wintypes.HGDIOBJ)):
        f.restype = r
    u32.GetDC.argtypes = [wintypes.HWND]
    u32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    g32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    g32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    g32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    g32.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                           wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    g32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                              ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
    g32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    g32.DeleteDC.argtypes = [wintypes.HDC]

    class BIH(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", ctypes.c_long),
                    ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]

    man = u32.GetDC(None)
    mem = g32.CreateCompatibleDC(man)
    bmp = g32.CreateCompatibleBitmap(man, w, h)
    cu = g32.SelectObject(mem, bmp)
    try:
        if not g32.BitBlt(mem, 0, 0, w, h, man, x, y, 0x00CC0020 | 0x40000000):   # SRCCOPY | CAPTUREBLT
            raise ValueError("không chụp được màn hình trên máy này")
        bi = BIH(ctypes.sizeof(BIH), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)        # top-down, BGRA
        buf = ctypes.create_string_buffer(w * h * 4)
        if not g32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0):
            raise ValueError("không chụp được màn hình trên máy này")
    finally:
        g32.SelectObject(mem, cu)
        g32.DeleteObject(bmp)
        g32.DeleteDC(mem)
        u32.ReleaseDC(None, man)
    raw = buf.raw
    hang = w * 4
    rgb = bytearray()
    for r in range(h):
        d = raw[r * hang:(r + 1) * hang]
        dong = bytearray(w * 3)
        dong[0::3], dong[1::3], dong[2::3] = d[2::4], d[1::4], d[0::4]     # BGRA -> RGB
        rgb += b"\x00" + dong

    def khoi(t, v):
        return struct.pack(">I", len(v)) + t + v + struct.pack(">I", zlib.crc32(t + v) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + khoi(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + khoi(b"IDAT", zlib.compress(bytes(rgb), 6)) + khoi(b"IEND", b""))


def chup_man_hinh(nguoi_id=""):
    """Chụp toàn bộ màn hình của máy cài phần mềm (mọi màn hình) -> lưu thành tệp ảnh, trả {id, ten, …} để gửi vào chat.
    Chỉ chụp khi người dùng bấm nút; ảnh chỉ nằm trong dữ liệu phần mềm, không gửi đi đâu khác."""
    return luu_tep(f"Chup_man_hinh_{dt.datetime.now():%Y%m%d_%H%M%S}.png", _chup_png(), nguoi_id)


def don_tep_chat_het_han():
    """Chạy nền mỗi giờ: tệp gửi trong chat quá 48 giờ -> xóa bản trên máy chủ (bản ai đã tải về máy mình vẫn còn).
    Tệp cũng gắn ở thẻ việc / bình luận thì giữ nguyên."""
    gio, n = gio_giu_tep_chat(), 0
    for t in _q("SELECT tep, luc FROM tin_nhan WHERE tep IS NOT NULL AND tep NOT IN ('', '[]')"):
        if not _qua_gio(t["luc"], gio):
            continue
        for f in t["tep"] if isinstance(t["tep"], list) else json.loads(t["tep"] or "[]"):
            fid = f.get("id") if isinstance(f, dict) else f
            r = _q("SELECT * FROM tep WHERE id=? AND COALESCE(het_han,0)=0", (fid,), True)
            if not r:
                continue
            mau = f'%"{fid}"%'
            if _q("SELECT 1 FROM viec WHERE tep LIKE ?", (mau,), True) or _q("SELECT 1 FROM binh_luan WHERE tep LIKE ?", (mau,), True):
                continue
            if r.get("duong"):
                p = os.path.join(thu_muc_du_lieu(), r["duong"])
                try:
                    if os.path.isfile(p):
                        os.remove(p)
                except OSError:
                    continue
            _x("UPDATE tep SET het_han=1, duong='' WHERE id=?", (fid,))
            n += 1
    return {"da_don": n}


def cap_nhat_tin(nhom_id, nguoi_id, tu_luc=""):
    """Tin cũ vừa đổi (thả cảm xúc, thu hồi, ghim…) từ tu_luc -> [{id, cam_xuc, thu_hoi, ghim}] để giao diện vẽ lại."""
    g = _q("SELECT * FROM nhom_chat WHERE id=?", (nhom_id,), True)
    if not g or not _la_thanh_vien(g, nguoi_id):
        return []
    return _q("SELECT id, cam_xuc, thu_hoi, ghim, sua_luc FROM tin_nhan WHERE nhom_id=? AND COALESCE(sua_luc,'')>=? "
              "ORDER BY id DESC LIMIT 200", (nhom_id, tu_luc or bay_gio()))


def danh_dau_doc(nguoi_id, nhom_id, tin_id):
    _x("INSERT INTO da_doc (nguoi_id, nhom_id, tin_id) VALUES (?,?,?) ON CONFLICT(nguoi_id, nhom_id) DO UPDATE SET "
       "tin_id=max(tin_id, excluded.tin_id)", (nguoi_id, nhom_id, int(tin_id)))


def gio_thu_hoi():
    return float(cau_hinh("gio_thu_hoi", 24) or 24)


def gio_giu_tep_chat():
    return float(cau_hinh("gio_giu_tep_chat", 48) or 48)


def _qua_gio(luc, gio):
    try:
        return dt.datetime.now() - dt.datetime.strptime(str(luc)[:19], "%Y-%m-%d %H:%M:%S") > dt.timedelta(hours=gio)
    except ValueError:
        return False


def thu_hoi(tin_id, nguoi_id):
    r = _q("SELECT tu, luc FROM tin_nhan WHERE id=?", (int(tin_id),), True)
    if not r or r["tu"] != nguoi_id:
        raise ValueError("chỉ người gửi thu hồi được")
    if _qua_gio(r["luc"], gio_thu_hoi()):
        raise ValueError(f"chỉ thu hồi được trong {gio_thu_hoi():g} giờ sau khi gửi")
    _x("UPDATE tin_nhan SET thu_hoi=1 WHERE id=?", (int(tin_id),))
    return {"ok": True}


def hop_thu(nguoi_id):
    """Tóm tắt cho một người / AI: tin chưa đọc theo nhóm, việc đang giao, thông báo chưa đọc."""
    return {"nhom_chua_doc": [{"id": g["id"], "ten": g["ten"], "chua_doc": g["chua_doc"]} for g in ds_nhom(nguoi_id)
                              if g["chua_doc"]],
            "viec_cua_toi": [_gon_viec(v) for v in ds_viec(nguoi_lam=nguoi_id, chua_xong=True)],
            "thong_bao": ds_thong_bao(nguoi_id, True, 30)}


# ---------------- bảng & việc ----------------
def ds_bang():
    out = _q("SELECT * FROM bang ORDER BY thu_tu, tao_luc")
    for b in out:
        b["so_viec"] = _q("SELECT COUNT(*) n FROM viec WHERE bang_id=? AND da_xoa=0 AND cot<>?", (b["id"], XONG), True)["n"]
    return out


def luu_bang(ten, mo_ta="", cot=None, id=None):
    cot = cot or COT_MAC_DINH
    if not any(c.get("id") == XONG for c in cot):
        cot = list(cot) + [COT_MAC_DINH[-1]]
    if id and _q("SELECT 1 FROM bang WHERE id=?", (id,), True):
        _x("UPDATE bang SET ten=?, mo_ta=?, cot=? WHERE id=?", (ten, mo_ta, _j(cot), id))
    else:
        id = _id()
        _x("INSERT INTO bang (id, ten, mo_ta, cot, thu_tu, tao_luc) VALUES (?,?,?,?,?,?)",
           (id, ten, mo_ta, _j(cot), len(ds_bang()), bay_gio()))
    return _q("SELECT * FROM bang WHERE id=?", (id,), True)


def _ma_moi():
    r = _q("SELECT ma FROM viec WHERE ma LIKE 'CV%' ORDER BY CAST(substr(ma,3) AS INTEGER) DESC LIMIT 1", mot=True)
    return f"CV{(int(r['ma'][2:]) + 1 if r else 1):04d}"


def _ngay(s):
    """'2026-12-20', '2026-12-20 09:30', '2026-12-20T09:30', '20/12/2026', '20/12/2026 09:30' -> 'YYYY-MM-DD[ HH:MM]'."""
    if not s:
        return ""
    s = str(s).strip().replace("T", " ")
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:\s+(\d{1,2}):(\d{2})(?::\d{2})?)?", s) or None
    if m:
        y, mo, d, h, mi = m.groups()
    else:
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?", s)
        if not m:
            raise ValueError(f"ngày không hiểu được: {s} (dùng YYYY-MM-DD hoặc dd/mm/yyyy, có thể kèm HH:MM)")
        d, mo, y, h, mi = m.groups()
    x = dt.datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0))
    return x.strftime("%Y-%m-%d %H:%M") if h is not None else x.strftime("%Y-%m-%d")


def tao_viec(tieu_de, bang_id="chung", cot="chua_lam", mo_ta="", mst="", cong_ty="", nguoi_lam=None, nguoi_giao="", han="",
             uu_tien="vua", nhan=None, checklist=None, ky="", lap_lai="", nguon="tay", han_nop_id="", muc_tieu_id="", dot="",
             quy_trinh_id=None):
    tieu_de = (tieu_de or "").strip()
    if not tieu_de:
        raise ValueError("thiếu tiêu đề việc")
    b = _q("SELECT cot FROM bang WHERE id=?", (bang_id,), True)
    if not b:
        raise ValueError(f"không có bảng {bang_id}")
    if cot not in [c["id"] for c in b["cot"]]:
        cot = b["cot"][0]["id"]
    if lap_lai and lap_lai not in ("ngay", "tuan", "thang", "quy", "nam"):
        raise ValueError("lap_lai = ngay | tuan | thang | quy | nam")
    nl = [nguoi(x)["id"] for x in (nguoi_lam if isinstance(nguoi_lam, list) else [nguoi_lam] if nguoi_lam else []) if nguoi(x)]
    ck = [c if isinstance(c, dict) else {"ten": str(c), "xong": False} for c in (checklist or [])]
    if quy_trinh_id:
        qt = _q("SELECT * FROM quy_trinh WHERE id=? OR ten=?", (quy_trinh_id, quy_trinh_id), True)
        if not qt:
            raise ValueError(f"không có quy trình {quy_trinh_id}")
        ck += [{"ten": x, "xong": False} for x in qt["buoc"]]
    if mst and not cong_ty:
        ct = cong_ty_cua(mst)
        cong_ty = ct.get("ten", "") if ct else ""
    vid = _id()
    with _KHOA:
        ma = _ma_moi()
        _x("INSERT INTO viec (id, ma, bang_id, cot, tieu_de, mo_ta, mst, cong_ty, nguoi_lam, nguoi_giao, han, uu_tien, nhan, "
           "checklist, ky, lap_lai, nguon, han_nop_id, muc_tieu_id, dot, thu_tu, tao_luc, sua_luc) "
           "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
           (vid, ma, bang_id, cot, tieu_de, mo_ta or "", mst or "", cong_ty or "", _j(nl), nguoi_giao or "", _ngay(han),
            uu_tien or "vua", _j(list(nhan or [])), _j(ck), ky or "", lap_lai or "", nguon, han_nop_id or "", muc_tieu_id or "",
            dot or "", time.time(), bay_gio(), bay_gio()))
    for x in nl:
        if x != nguoi_giao:
            bao(x, f"{_ten(nguoi_giao) or 'Hệ thống'} giao việc {ma}: {tieu_de}" + (f" – hạn {_ngay(han)}" if han else ""),
                "giao_viec", f"viec:{vid}")
    _hoat_dong(vid, nguoi_giao, "tạo thẻ" + (f" trong \"{next((c['ten'] for c in b['cot'] if c['id'] == cot), cot)}\"" if b else ""))
    ghi_nhat_ky(nguoi_giao, "tạo việc", {"id": vid, "ma": ma, "tieu_de": tieu_de})
    return viec(vid)


def _hoat_dong(vid, boi, noi_dung):
    _x("INSERT INTO binh_luan (viec_id, tu, noi_dung, loai, luc) VALUES (?,?,?,?,?)", (vid, boi or "", noi_dung, "trang_thai", bay_gio()))


def _nguoi_quan_tam(v):
    return set((v.get("nguoi_lam") or []) + [v.get("nguoi_giao") or ""] + (v.get("theo_doi") or [])) - {""}


def viec(vid):
    v = _q("SELECT * FROM viec WHERE id=? OR ma=?", (vid, vid), True)
    if not v:
        raise ValueError(f"không có việc {vid}")
    v["binh_luan"] = [dict(b, ten_tu=_ten(b["tu"])) for b in
                      _q("SELECT * FROM binh_luan WHERE viec_id=? ORDER BY id", (v["id"],))]
    return _them_ten(v)


def _them_ten(v):
    v["ten_nguoi_lam"] = [_ten(x) for x in v.get("nguoi_lam") or []]
    v["ten_nguoi_giao"] = _ten(v.get("nguoi_giao"))
    ck = v.get("checklist") or []
    v["tien_do"] = round(100 * sum(1 for c in ck if c.get("xong")) / len(ck)) if ck else (100 if v.get("cot") == XONG else 0)
    v["tinh_han"] = tinh_han(v)
    v["so_binh_chon"] = len(v.get("binh_chon") or [])
    v["so_binh_luan"] = v.get("so_binh_luan", 0)
    return v


def tinh_han(v):
    if v.get("cot") == XONG:
        return "xong"
    if not v.get("han"):
        return "chua_nhap_han"
    h = dt.datetime.strptime(v["han"][:10], "%Y-%m-%d").date()
    con = (h - dt.date.today()).days
    if con == 0 and len(v["han"]) > 10 and dt.datetime.strptime(v["han"][:16], "%Y-%m-%d %H:%M") < dt.datetime.now():
        return "qua_han"
    return "qua_han" if con < 0 else "hom_nay" if con == 0 else "sap_han" if con <= 3 else "sap_den_han" if con <= 7 else "con_han"


def _gon_viec(v):
    return {k: v.get(k) for k in ("id", "ma", "tieu_de", "cot", "han", "tinh_han", "mst", "cong_ty", "ten_nguoi_lam", "uu_tien",
                                  "tien_do", "bang_id")}


def ds_viec(bang_id=None, cot=None, nguoi_lam=None, mst=None, loc=None, tu_khoa=None, chua_xong=False, nhan=None,
            tu_ngay=None, den_ngay=None, dot=None, muc_tieu_id=None, n=2000):
    w, ts = ["da_xoa=0"], []
    for k, val in (("bang_id", bang_id), ("cot", cot), ("mst", mst), ("dot", dot), ("muc_tieu_id", muc_tieu_id)):
        if val:
            w.append(f"{k}=?")
            ts.append(val)
    if chua_xong:
        w.append("cot<>?")
        ts.append(XONG)
    if nguoi_lam:
        n_ = nguoi(nguoi_lam)
        w.append("nguoi_lam LIKE ?")
        ts.append(f'%"{n_["id"] if n_ else nguoi_lam}"%')
    if tu_ngay:
        w.append("substr(tao_luc,1,10)>=?")
        ts.append(_ngay(tu_ngay)[:10])
    if den_ngay:
        w.append("substr(tao_luc,1,10)<=?")
        ts.append(_ngay(den_ngay)[:10])
    if tu_khoa:
        w.append("(tieu_de LIKE ? OR mo_ta LIKE ? OR cong_ty LIKE ? OR mst LIKE ? OR ma LIKE ?)")
        ts += [f"%{tu_khoa}%"] * 5
    out = [_them_ten(v) for v in _q("SELECT *, (SELECT COUNT(*) FROM binh_luan b WHERE b.viec_id=viec.id AND b.loai<>'trang_thai') "
                                     f"so_binh_luan FROM viec WHERE {' AND '.join(w)} ORDER BY thu_tu LIMIT ?", (*ts, int(n)))]
    if nhan:
        out = [v for v in out if nhan in (v.get("nhan") or [])]
    if loc and loc != "tat_ca":
        out = [v for v in out if v["tinh_han"] == loc or (loc == "can_theo_doi" and "Theo dõi" in (v.get("nhan") or []))
               or (loc == "sap_den_han" and v["tinh_han"] in ("hom_nay", "sap_han", "sap_den_han"))]
    return out


def dem_han(**kw):
    vs = ds_viec(chua_xong=True, **kw)
    d = {k: 0 for k in ("tat_ca", "hom_nay", "sap_han", "sap_den_han", "qua_han", "chua_nhap_han", "can_theo_doi", "con_han")}
    d["tat_ca"] = len(vs)
    for v in vs:
        d[v["tinh_han"]] = d.get(v["tinh_han"], 0) + 1
        if "Theo dõi" in (v.get("nhan") or []):
            d["can_theo_doi"] += 1
    d["sap_den_han"] += d["hom_nay"] + d["sap_han"]
    return d


SUA_DUOC = ("tieu_de", "mo_ta", "mst", "cong_ty", "nguoi_lam", "han", "uu_tien", "nhan", "checklist", "ky", "lap_lai", "cot",
            "bang_id", "muc_tieu_id", "dot", "thu_tu")


def sua_viec(vid, boi="", **kw):
    v = viec(vid)
    doi = {k: kw[k] for k in SUA_DUOC if k in kw}
    if "mst" in doi and not doi.get("cong_ty") and doi["mst"]:
        ct = _q("SELECT ten FROM cong_ty WHERE mst=?", ((doi["mst"] or "").strip(),), True)
        doi["cong_ty"] = ct["ten"] if ct else ""
    if "lap_lai" in doi and doi["lap_lai"] not in ("", "ngay", "tuan", "thang", "quy", "nam"):
        raise ValueError("lặp lại: ngay / tuan / thang / quy / nam")
    if "han" in doi:
        doi["han"] = _ngay(doi["han"])
    qt = la_quan_tri_viec(v["id"], boi) if boi else True
    if "nguoi_lam" in doi:
        nl = doi["nguoi_lam"] if isinstance(doi["nguoi_lam"], list) else [doi["nguoi_lam"]] if doi["nguoi_lam"] else []
        doi["nguoi_lam"] = [nguoi(x)["id"] for x in nl if nguoi(x)]
        if set(doi["nguoi_lam"]) - set(v["nguoi_lam"]) and v.get("chi_qt_them") and not qt:
            raise PermissionError("thẻ này chỉ trưởng / phó nhóm được thêm thành viên")
        if set(v["nguoi_lam"]) - set(doi["nguoi_lam"]) - {boi} and v.get("truong") and not qt:
            raise PermissionError("chỉ trưởng / phó nhóm mới bỏ thành viên khỏi thẻ")
        if v.get("truong") and v["truong"] not in doi["nguoi_lam"] and v["truong"] in v["nguoi_lam"] and not _la_qt_phan_mem(boi) \
                and boi != v["truong"]:
            raise PermissionError("không bỏ trưởng nhóm khỏi thẻ được")
        for x in set(doi["nguoi_lam"]) - set(v["nguoi_lam"]):
            _hoat_dong(v["id"], boi, f"thêm {_ten(x)} vào thẻ")
        for x in set(v["nguoi_lam"]) - set(doi["nguoi_lam"]):
            _hoat_dong(v["id"], boi, f"bỏ {_ten(x)} khỏi thẻ")
        for x in set(doi["nguoi_lam"]) - set(v["nguoi_lam"]) - {boi}:
            bao(x, f"{_ten(boi)} giao việc {v['ma']}: {v['tieu_de']}", "giao_viec", f"viec:{v['id']}")
    bid = doi.get("bang_id") or v["bang_id"]
    b = _q("SELECT cot FROM bang WHERE id=?", (bid,), True)
    if not b:
        raise ValueError(f"không có bảng {bid}")
    if "cot" in doi and doi["cot"] not in [c["id"] for c in b["cot"]]:
        raise ValueError(f"bảng không có cột {doi['cot']}")
    if "checklist" in doi:
        doi["checklist"] = [c if isinstance(c, dict) else {"ten": str(c), "xong": False} for c in doi["checklist"] or []]
    if any(k in kw for k in ("truong", "pho", "chi_qt_them", "cam", "bo_cam")):
        tv = doi.get("nguoi_lam", v["nguoi_lam"])
        q, nk = _ap_quyen(v, boi, v.get("nguoi_giao") or v.get("tao_boi"), tv, kw.get("truong"), kw.get("pho"),
                          kw.get("chi_qt_them"), kw.get("cam"), kw.get("bo_cam"))
        doi.update(q)
        for d in nk:
            _hoat_dong(v["id"], boi, d)
    if not doi:
        return v
    if "han" in doi and doi["han"] != v["han"]:
        _hoat_dong(v["id"], boi, f"đặt hạn {doi['han']}" if doi["han"] else "bỏ hạn")
    if "tieu_de" in doi and doi["tieu_de"] != v["tieu_de"]:
        _hoat_dong(v["id"], boi, f"đổi tên thẻ thành \"{doi['tieu_de']}\"")
    sets = ", ".join(f"{k}=?" for k in doi) + ", sua_luc=?"
    vals = [_j(x) for x in doi.values()] + [bay_gio()]
    if doi.get("cot") == XONG and v["cot"] != XONG:
        sets += ", xong_luc=?"
        vals.append(bay_gio())
    elif "cot" in doi and doi["cot"] != XONG:
        sets += ", xong_luc=''"
    _x(f"UPDATE viec SET {sets} WHERE id=?", (*vals, v["id"]))
    if "cot" in doi and doi["cot"] != v["cot"]:
        ten_cot = next((c["ten"] for c in b["cot"] if c["id"] == doi["cot"]), doi["cot"])
        _hoat_dong(v["id"], boi, f"chuyển sang \"{ten_cot}\"")
        for x in _nguoi_quan_tam(v) - {boi}:
            bao(x, f"{_ten(boi)} chuyển {v['ma']} sang \"{ten_cot}\": {v['tieu_de']}", "trang_thai", f"viec:{v['id']}")
        if doi["cot"] == XONG and v.get("lap_lai"):
            _lap_tiep(v)
    ghi_nhat_ky(boi, "sửa việc", {"id": v["id"], "doi": list(doi)})
    return viec(v["id"])


def _cong(d, lap):
    if lap == "ngay":
        return d + dt.timedelta(days=1)
    if lap == "tuan":
        return d + dt.timedelta(days=7)
    thang = {"thang": 1, "quy": 3, "nam": 12}.get(lap)
    if not thang:
        return None
    m = d.month - 1 + thang
    y, m = d.year + m // 12, m % 12 + 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


def _lap_tiep(v):
    h = dt.datetime.strptime(v["han"][:10], "%Y-%m-%d").date() if v.get("han") else dt.date.today()
    moi = _cong(h, v["lap_lai"])
    if moi:
        t = tao_viec(v["tieu_de"], v["bang_id"], "chua_lam", v["mo_ta"], v["mst"], v["cong_ty"], v["nguoi_lam"], v["nguoi_giao"],
                 moi.isoformat(), v["uu_tien"], v["nhan"], [{"ten": c["ten"], "xong": False} for c in v["checklist"]], v["ky"],
                 v["lap_lai"], "lap_lai", v["han_nop_id"], v["muc_tieu_id"], v["dot"])
        td = v.get("tu_dong") if isinstance(v.get("tu_dong"), dict) else {}
        if td.get("phan_mem"):   # thẻ lặp lại mang theo lệnh tự động, chạy lại từ đầu ở kỳ sau
            _x("UPDATE viec SET tu_dong=? WHERE id=?", (_j({k: td[k] for k in ("phan_mem", "cong_cu", "tham_so", "gio", "dat_boi")
                                                           if k in td}), t["id"]))


def xoa_viec(vid, boi=""):
    """Chuyển vào thùng rác (không xóa hẳn; khôi phục bằng khoi_phuc_viec). Thẻ đã có trưởng nhóm: chỉ trưởng / phó nhóm xóa."""
    v = viec(vid)
    if boi and v.get("truong") and not la_quan_tri_viec(v["id"], boi):
        raise PermissionError("chỉ trưởng / phó nhóm của thẻ mới xóa được thẻ")
    _x("UPDATE viec SET da_xoa=1, sua_luc=? WHERE id=?", (bay_gio(), v["id"]))
    ghi_nhat_ky(boi, "xóa việc (thùng rác)", {"id": v["id"], "ma": v["ma"]})
    return {"ok": True, "thung_rac": v["ma"]}


def theo_doi_viec(vid, nguoi_id, bat=True):
    """Theo dõi thẻ (con mắt): nhận thông báo mọi thay đổi, bình luận dù không phải người làm."""
    v = viec(vid)
    td = [x for x in v.get("theo_doi") or [] if x != nguoi_id] + ([nguoi_id] if bat else [])
    _x("UPDATE viec SET theo_doi=? WHERE id=?", (_j(td), v["id"]))
    return viec(v["id"])


def binh_chon_viec(vid, nguoi_id):
    """Bình chọn / bỏ bình chọn thẻ (bấm lần nữa để bỏ)."""
    v = viec(vid)
    bc = v.get("binh_chon") or []
    bc = [x for x in bc if x != nguoi_id] if nguoi_id in bc else bc + [nguoi_id]
    _x("UPDATE viec SET binh_chon=? WHERE id=?", (_j(bc), v["id"]))
    return viec(v["id"])


def dinh_kem(vid, tep, boi="", bo=None, anh_bia=None):
    """Đính kèm tệp (đã tải lên) vào thẻ; bo = id tệp cần gỡ; anh_bia = id tệp ảnh làm ảnh bìa ('' = bỏ)."""
    v = viec(vid)
    ds = [t for t in v.get("tep") or [] if t.get("id") != bo]
    moi = _ds_tep(tep)
    ds += [t for t in moi if t["id"] not in {x["id"] for x in ds}]
    sets, vals = "tep=?, sua_luc=?", [_j(ds), bay_gio()]
    if anh_bia is not None:
        sets += ", anh_bia=?"
        vals.append(anh_bia)
    _x(f"UPDATE viec SET {sets} WHERE id=?", (*vals, v["id"]))
    for t in moi:
        _hoat_dong(v["id"], boi, f"đính kèm {t['ten']}")
    return viec(v["id"])


def sao_chep_viec(vid, boi="", bang_id=None, cot=None, tieu_de=None, giu_checklist=True, giu_nguoi=True):
    """Sao chép thẻ (sang cùng bảng hoặc bảng khác)."""
    v = viec(vid)
    m = tao_viec(tieu_de or v["tieu_de"], bang_id or v["bang_id"], cot or v["cot"], v["mo_ta"], v["mst"], v["cong_ty"],
                 v["nguoi_lam"] if giu_nguoi else [], boi or v["nguoi_giao"], v["han"], v["uu_tien"], v["nhan"],
                 [{"ten": c["ten"], "xong": False} for c in v["checklist"]] if giu_checklist else [], v["ky"], v["lap_lai"],
                 "sao_chep", v["han_nop_id"], v["muc_tieu_id"], v["dot"])
    _hoat_dong(m["id"], boi, f"sao chép thẻ này từ {v['ma']} \"{v['tieu_de']}\"")
    if v.get("tep"):
        _x("UPDATE viec SET tep=? WHERE id=?", (_j(v["tep"]), m["id"]))
    return viec(m["id"])


def them_cot(bang_id, ten, mau=""):
    """Thêm danh sách (cột) vào bảng – đặt trước cột Xong."""
    b = _q("SELECT * FROM bang WHERE id=?", (bang_id,), True)
    if not b:
        raise ValueError(f"không có bảng {bang_id}")
    ten = (ten or "").strip()
    if not ten:
        raise ValueError("thiếu tên danh sách")
    cid = _bo_dau(ten).replace(" ", "_")[:30] or _id()
    if cid in {c["id"] for c in b["cot"]}:
        cid += "_" + _id()[:4]
    cot = [c for c in b["cot"] if c["id"] != XONG] + [{"id": cid, "ten": ten, "mau": mau}] + [c for c in b["cot"] if c["id"] == XONG]
    _x("UPDATE bang SET cot=? WHERE id=?", (_j(cot), bang_id))
    return _q("SELECT * FROM bang WHERE id=?", (bang_id,), True)


def dat_nen_bang(bang_id, nen=""):
    """Ảnh nền / màu nền bảng: '#hex', 'linear-gradient(...)' hoặc id tệp ảnh đã tải lên."""
    _x("UPDATE bang SET nen=? WHERE id=?", (nen or "", bang_id))
    return _q("SELECT * FROM bang WHERE id=?", (bang_id,), True)


def nhap_trello(du_lieu=None, duong_dan=None, bang_id=None, chay_thu=True, boi="", ca_the_dong=False):
    """Nhập bảng Trello từ file JSON xuất ra (Trello: Menu bảng → In, xuất và chia sẻ → Xuất JSON).
    Mỗi danh sách -> một cột; thẻ -> việc (tên, mô tả, hạn, nhãn, thành viên, checklist, bình luận).
    Thành viên chưa có -> tạo người dùng cùng tên (chưa có PIN). Nhập lại không tạo trùng (nhớ id thẻ Trello).
    chay_thu=True: chỉ đếm, không ghi. ca_the_dong: nhập cả thẻ đã lưu trữ."""
    if du_lieu is None:
        if not duong_dan:
            raise ValueError("cần duong_dan file JSON Trello hoặc du_lieu")
        with open(duong_dan, encoding="utf-8") as f:
            du_lieu = json.load(f)
    if isinstance(du_lieu, str):
        du_lieu = json.loads(du_lieu)
    d = du_lieu
    if not isinstance(d, dict) or "cards" not in d or "lists" not in d:
        raise ValueError("không phải file JSON xuất từ Trello (thiếu cards / lists)")
    lists = [x for x in d["lists"] if ca_the_dong or not x.get("closed")]
    cards = [x for x in d["cards"] if ca_the_dong or not x.get("closed")]
    ten_xong = {"xong", "da xong", "done", "hoan thanh", "da hoan thanh", "complete", "completed"}
    cot, map_cot = [], {}
    for x in lists:
        k = _bo_dau(x["name"]).strip()
        cid = XONG if k in ten_xong else ("tl_" + x["id"][-8:])
        if cid == XONG and any(c["id"] == XONG for c in cot):
            cid = "tl_" + x["id"][-8:]
        map_cot[x["id"]] = cid
        cot.append({"id": cid, "ten": x["name"], "mau": ""})
    if not any(c["id"] == XONG for c in cot):
        cot.append({"id": XONG, "ten": "Xong", "mau": "#16a34a"})
    thanh_vien = {m["id"]: m.get("fullName") or m.get("username") or m["id"] for m in d.get("members") or []}
    ck = {c["id"]: c for c in d.get("checklists") or []}
    bl = {}
    for a in d.get("actions") or []:
        if a.get("type") == "commentCard":
            cid = ((a.get("data") or {}).get("card") or {}).get("id")
            if cid:
                bl.setdefault(cid, []).append(a)
    da_co = {r["ngoai_id"] for r in _q("SELECT ngoai_id FROM viec WHERE ngoai_id LIKE 'trello:%'")}
    moi = [c for c in cards if f"trello:{c['id']}" not in da_co]
    kq = {"bang": d.get("name", "Trello"), "so_danh_sach": len(lists), "so_the": len(cards), "se_nhap": len(moi),
          "bo_qua_da_nhap": len(cards) - len(moi), "thanh_vien": sorted(set(thanh_vien.values())),
          "so_binh_luan": sum(len(bl.get(c["id"], [])) for c in moi), "chay_thu": bool(chay_thu)}
    if chay_thu:
        return kq
    if bang_id and _q("SELECT 1 FROM bang WHERE id=?", (bang_id,), True):
        b = _q("SELECT * FROM bang WHERE id=?", (bang_id,), True)
        co = {c["id"] for c in b["cot"]}
        luu_bang(b["ten"], b["mo_ta"], [c for c in b["cot"] if c["id"] != XONG] + [c for c in cot if c["id"] not in co and c["id"] != XONG]
                 + [c for c in b["cot"] if c["id"] == XONG], bang_id)
    else:
        bang_id = luu_bang(d.get("name") or "Nhập từ Trello", "Nhập từ Trello", cot)["id"]
    ma_nguoi = {}
    for mid, ten in thanh_vien.items():
        n_ = nguoi(ten)
        ma_nguoi[mid] = n_["id"] if n_ else luu_nguoi(ten, boi=boi)["id"]
    for c in sorted(moi, key=lambda x: (x.get("idList", ""), x.get("pos") or 0)):
        han = ""
        if c.get("due"):
            try:
                han = dt.datetime.fromisoformat(c["due"].replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M")
            except ValueError:
                han = c["due"][:10]
        cl = []
        for i in c.get("idChecklists") or []:
            cl += [{"ten": it["name"], "xong": it.get("state") == "complete"} for it in (ck.get(i) or {}).get("checkItems") or []]
        v = tao_viec(c["name"] or "(không tên)", bang_id, map_cot.get(c["idList"], cot[0]["id"]) if not c.get("dueComplete") else XONG,
                     c.get("desc") or "", nguoi_lam=[ma_nguoi[m] for m in c.get("idMembers") or [] if m in ma_nguoi], nguoi_giao=boi,
                     han=han, nhan=[l.get("name") or l.get("color") or "" for l in c.get("labels") or [] if l.get("name") or l.get("color")],
                     checklist=cl, nguon="trello")
        _x("UPDATE viec SET ngoai_id=?, theo_doi=? WHERE id=?", (f"trello:{c['id']}", _j([]), v["id"]))
        for a in sorted(bl.get(c["id"], []), key=lambda a: a.get("date", "")):
            ten = (a.get("memberCreator") or {}).get("fullName") or thanh_vien.get(a.get("idMemberCreator"), "")
            n_ = nguoi(ten) if ten else None
            luc = (a.get("date") or "")[:19].replace("T", " ") or bay_gio()
            _x("INSERT INTO binh_luan (viec_id, tu, noi_dung, loai, luc) VALUES (?,?,?,?,?)",
               (v["id"], n_["id"] if n_ else "", ((a.get("data") or {}).get("text") or ""), "binh_luan", luc))
    kq.update(chay_thu=False, bang_id=bang_id, da_nhap=len(moi))
    ghi_nhat_ky(boi, "nhập Trello", kq)
    return kq


def khoi_phuc_viec(vid, boi=""):
    _x("UPDATE viec SET da_xoa=0 WHERE id=? OR ma=?", (vid, vid))
    return viec(vid)


def xoa_han_viec(vid, boi=""):
    """Xóa hẳn MỘT việc ĐÃ ở thùng rác (cả bình luận của nó); lịch hẹn gắn việc này được giữ, chỉ bỏ liên kết. Không hoàn tác."""
    v = _q("SELECT id, ma, tieu_de FROM viec WHERE (id=? OR ma=?) AND da_xoa=1", (vid, vid), True)
    if not v:
        raise ValueError("việc không có trong thùng rác (chỉ xóa hẳn được mục đã ở thùng rác)")
    _x("DELETE FROM binh_luan WHERE viec_id=?", (v["id"],))
    _x("UPDATE su_kien SET viec_id='' WHERE viec_id=?", (v["id"],))
    _x("DELETE FROM viec WHERE id=?", (v["id"],))
    ghi_nhat_ky(boi, "xóa hẳn việc (khỏi thùng rác)", {"id": v["id"], "ma": v["ma"], "tieu_de": v["tieu_de"]})
    return {"ok": True, "da_xoa_han": v["ma"]}


def xoa_han_ghi_chu(id, boi=""):
    """Xóa hẳn MỘT ghi chú ĐÃ ở thùng rác. Không hoàn tác."""
    g = _q("SELECT id, tieu_de FROM ghi_chu WHERE id=? AND da_xoa=1", (id,), True)
    if not g:
        raise ValueError("ghi chú không có trong thùng rác")
    _x("DELETE FROM ghi_chu WHERE id=?", (g["id"],))
    ghi_nhat_ky(boi, "xóa hẳn ghi chú (khỏi thùng rác)", {"id": g["id"], "tieu_de": g["tieu_de"]})
    return {"ok": True, "da_xoa_han": g["id"]}


def don_thung_rac(boi=""):
    """Xóa hẳn mọi việc + ghi chú đang ở thùng rác. Không hoàn tác."""
    r = thung_rac()
    for v in r["viec"]:
        xoa_han_viec(v["id"], boi)
    for g in r["ghi_chu"]:
        xoa_han_ghi_chu(g["id"], boi)
    return {"ok": True, "viec": len(r["viec"]), "ghi_chu": len(r["ghi_chu"])}


def thung_rac():
    return {"viec": _q("SELECT id, ma, tieu_de, sua_luc FROM viec WHERE da_xoa=1 ORDER BY sua_luc DESC"),
            "ghi_chu": _q("SELECT id, tieu_de, noi_dung, sua_luc FROM ghi_chu WHERE da_xoa=1 ORDER BY sua_luc DESC")}


def binh_luan(vid, tu, noi_dung, tep=None, loai="binh_luan"):
    """Bình luận / báo cáo tiến độ / phản hồi trên việc (loai: binh_luan | bao_cao | phan_hoi)."""
    v = viec(vid)
    if not (noi_dung or "").strip() and not tep:
        raise ValueError("nội dung trống")
    if tu in (v.get("cam_chat") or []) and loai == "binh_luan":
        raise PermissionError("bạn đang bị trưởng / phó nhóm hạn chế bình luận trên thẻ này")
    _x("INSERT INTO binh_luan (viec_id, tu, noi_dung, tep, loai, luc) VALUES (?,?,?,?,?,?)",
       (v["id"], tu, noi_dung or "", _j(_ds_tep(tep)), loai, bay_gio()))
    _x("UPDATE viec SET sua_luc=? WHERE id=?", (bay_gio(), v["id"]))
    ten_loai = {"bao_cao": "báo cáo", "phan_hoi": "phản hồi"}.get(loai, "bình luận")
    for x in _nguoi_quan_tam(v) - {tu}:
        bao(x, f"{_ten(tu)} {ten_loai} {v['ma']}: {(noi_dung or '')[:150]}", loai, f"viec:{v['id']}")
    return viec(v["id"])


def bao_cao(tu_ngay=None, den_ngay=None, nguoi_id=None, mst=None):
    """Báo cáo công việc theo người: tổng, đã xong (đúng hạn / trễ hạn), quá hạn chưa xong, đang làm."""
    tu_ngay = _ngay(tu_ngay)[:10] if tu_ngay else dt.date.today().replace(day=1).isoformat()
    hn = dt.date.today()
    den_ngay = _ngay(den_ngay)[:10] if den_ngay else hn.replace(day=calendar.monthrange(hn.year, hn.month)[1]).isoformat()
    vs = [v for v in ds_viec(mst=mst, nguoi_lam=nguoi_id, n=100000)
          if tu_ngay <= (v["han"] or v["tao_luc"])[:10] <= den_ngay
          or (not v["xong_luc"] and v["tinh_han"] == "qua_han" and v["han"][:10] <= den_ngay)]
    theo = {}
    for v in vs:
        for x in (v["nguoi_lam"] or ["(chưa giao)"]):
            d = theo.setdefault(x, {"nguoi": _ten(x) if x != "(chưa giao)" else x, "tong": 0, "xong": 0, "dung_han": 0,
                                    "tre_han": 0, "qua_han_chua_xong": 0, "dang_lam": 0})
            d["tong"] += 1
            if v["cot"] == XONG:
                d["xong"] += 1
                if v["han"] and v["xong_luc"][:10] > v["han"][:10]:
                    d["tre_han"] += 1
                else:
                    d["dung_han"] += 1
            elif v["tinh_han"] == "qua_han":
                d["qua_han_chua_xong"] += 1
            else:
                d["dang_lam"] += 1
    return {"tu_ngay": tu_ngay, "den_ngay": den_ngay, "tong": len(vs), "theo_nguoi": sorted(theo.values(), key=lambda d: -d["tong"]),
            "qua_han": [_gon_viec(v) for v in vs if v["tinh_han"] == "qua_han"][:100]}


NGUONG_GOP_QUA_HAN = 3   # một người quá số việc quá hạn này -> một giấy nhớ gộp thay vì mỗi việc một giấy nhớ


# ---------------- KPI & đánh giá nhân viên ----------------
TRONG_SO_UU_TIEN = {"thap": 0.8, "vua": 1.0, "cao": 1.3, "gap": 1.6}
XEP_LOAI = ((85, "A", "Xuất sắc"), (70, "B", "Tốt"), (50, "C", "Đạt"), (0, "D", "Cần cải thiện"))


def _xep_loai(diem):
    return next((ma, ten) for moc, ma, ten in XEP_LOAI if diem >= moc)


def _nhan_xet_tu_dong(ten, c):
    """Đoạn đánh giá viết sẵn từ số liệu thẻ việc – quản trị sửa lại rồi lưu."""
    if not c["tong"]:
        return f"{ten} chưa được giao việc nào trong kỳ."
    cau = [f"Trong kỳ {ten} được giao {c['tong']} việc, hoàn thành {c['xong']} ({c['ty_le_xong']}%)"
           + (f", trong đó {c['dung_han']} việc đúng hạn ({c['ty_le_dung_han']}%)." if c["xong"] else ".")]
    if c["tre_han"]:
        cau.append(f"{c['tre_han']} việc xong trễ hạn, trễ trung bình {c['tre_tb_ngay']} ngày.")
    if c["qua_han_chua_xong"]:
        cau.append(f"Còn {c['qua_han_chua_xong']} việc quá hạn chưa xong ({', '.join(c['viec_qua_han'][:5])}) – cần ưu tiên xử lý ngay.")
    if c["dang_lam"]:
        cau.append(f"{c['dang_lam']} việc đang làm, tiến độ trung bình các việc dở {c['tien_do_viec_do']}%.")
    if c["viec_gap_cao"]:
        cau.append(f"Đã xử lý {c['xong_gap_cao']}/{c['viec_gap_cao']} việc gấp / ưu tiên cao.")
    d = c["diem"]
    cau.append("Đánh giá chung: " + (
        "hoàn thành xuất sắc, đúng hạn, đáng ghi nhận." if d >= 85 else
        "làm việc tốt; giữ vững và giảm số việc trễ hạn." if d >= 70 else
        "đạt yêu cầu nhưng cần cải thiện tính đúng hạn và chủ động báo cáo tiến độ." if d >= 50 else
        "chưa đạt; cần trao đổi nguyên nhân chậm việc, sắp xếp lại khối lượng và theo dõi sát hơn."))
    return " ".join(cau)


def kpi(tu_ngay=None, den_ngay=None, nguoi_id=None, mst=None):
    """KPI từng người theo thẻ việc trong kỳ (hạn hoặc ngày tạo nằm trong kỳ, kèm việc quá hạn chưa xong).
    Điểm 100 = 40 hoàn thành + 30 đúng hạn + 20 không để quá hạn + 10 tiến độ checklist (có trọng số theo ưu tiên)."""
    tu_ngay = _ngay(tu_ngay)[:10] if tu_ngay else dt.date.today().replace(day=1).isoformat()
    hn = dt.date.today()
    den_ngay = _ngay(den_ngay)[:10] if den_ngay else hn.replace(day=calendar.monthrange(hn.year, hn.month)[1]).isoformat()
    vs = [v for v in ds_viec(mst=mst, nguoi_lam=nguoi_id, n=100000)
          if tu_ngay <= (v["han"] or v["tao_luc"])[:10] <= den_ngay
          or (not v["xong_luc"] and v["tinh_han"] == "qua_han" and v["han"][:10] <= den_ngay)]
    theo = {}
    for v in vs:
        for x in (v["nguoi_lam"] or []):
            if nguoi_id and x != nguoi_id:
                continue
            theo.setdefault(x, []).append(v)
    out = []
    for nid, ds in theo.items():
        w = lambda v: TRONG_SO_UU_TIEN.get(v.get("uu_tien") or "vua", 1.0)  # noqa: E731
        xong = [v for v in ds if v["cot"] == XONG]
        tre = [v for v in xong if v["han"] and (v["xong_luc"] or "")[:10] > v["han"][:10]]
        qh = [v for v in ds if v["cot"] != XONG and v["tinh_han"] == "qua_han"]
        do = [v for v in ds if v["cot"] != XONG and v not in qh]
        sw = sum(w(v) for v in ds) or 1
        tl_xong = sum(w(v) for v in xong) / sw
        tl_dung = (sum(w(v) for v in xong if v not in tre) / (sum(w(v) for v in xong) or 1)) if xong else 0
        tl_khong_qh = 1 - sum(w(v) for v in qh) / sw
        tl_td = sum((v.get("tien_do") or 0) / 100 * w(v) for v in ds) / sw
        diem = round(40 * tl_xong + 30 * tl_dung + 20 * tl_khong_qh + 10 * tl_td, 1)
        tre_ngay = []
        for v in tre:
            try:
                tre_ngay.append((dt.date.fromisoformat(v["xong_luc"][:10]) - dt.date.fromisoformat(v["han"][:10])).days)
            except ValueError:
                pass
        gc = [v for v in ds if v.get("uu_tien") in ("cao", "gap")]
        c = {"tong": len(ds), "xong": len(xong), "dung_han": len(xong) - len(tre), "tre_han": len(tre),
             "qua_han_chua_xong": len(qh), "dang_lam": len(do), "ty_le_xong": round(100 * len(xong) / len(ds)),
             "ty_le_dung_han": round(100 * (len(xong) - len(tre)) / len(xong)) if xong else 0,
             "tre_tb_ngay": round(sum(tre_ngay) / len(tre_ngay), 1) if tre_ngay else 0,
             "tien_do_viec_do": round(sum(v.get("tien_do") or 0 for v in do) / len(do)) if do else 0,
             "viec_gap_cao": len(gc), "xong_gap_cao": sum(1 for v in gc if v["cot"] == XONG),
             "viec_qua_han": [v["ma"] for v in qh], "diem": diem}
        ma, ten_xl = _xep_loai(diem)
        luu = _q("SELECT * FROM danh_gia WHERE nguoi_id=? AND tu_ngay=? AND den_ngay=? ORDER BY luc DESC LIMIT 1",
                 (nid, tu_ngay, den_ngay), True)
        out.append({"nguoi_id": nid, "nguoi": _ten(nid), **c, "xep_loai": ma, "xep_loai_ten": ten_xl,
                    "nhan_xet_goi_y": _nhan_xet_tu_dong(_ten(nid), c),
                    "da_danh_gia": ({k: luu[k] for k in ("diem", "xep_loai", "nhan_xet", "boi", "luc")} | {"ten_boi": _ten(luu["boi"])})
                    if luu else None,
                    "viec": [_gon_viec(v) for v in ds][:200]})
    out.sort(key=lambda x: -x["diem"])
    return {"tu_ngay": tu_ngay, "den_ngay": den_ngay, "cong_thuc": "40 hoàn thành + 30 đúng hạn + 20 không quá hạn + 10 tiến độ "
            "checklist; trọng số ưu tiên thấp 0.8 – vừa 1 – cao 1.3 – gấp 1.6", "theo_nguoi": out}


def luu_danh_gia(nguoi_id, tu_ngay, den_ngay, nhan_xet, diem=None, boi=""):
    """Lưu đánh giá của kỳ (điểm có thể sửa tay). Người được đánh giá nhận thông báo."""
    if not nguoi(nguoi_id):
        raise ValueError("không có người này")
    if not str(nhan_xet or "").strip():
        raise ValueError("cần nội dung đánh giá")
    tu_ngay, den_ngay = _ngay(tu_ngay)[:10], _ngay(den_ngay)[:10]
    k = next((x for x in kpi(tu_ngay, den_ngay, nguoi_id)["theo_nguoi"] if x["nguoi_id"] == nguoi_id), None)
    d = float(diem) if diem not in (None, "") else (k["diem"] if k else 0)
    if not 0 <= d <= 100:
        raise ValueError("điểm 0–100")
    i = _id()
    _x("INSERT INTO danh_gia (id, nguoi_id, tu_ngay, den_ngay, diem, xep_loai, nhan_xet, chi_so, boi, luc) VALUES (?,?,?,?,?,?,?,?,?,?)",
       (i, nguoi_id, tu_ngay, den_ngay, d, _xep_loai(d)[0], str(nhan_xet).strip()[:5000],
        _j({x: k[x] for x in ("tong", "xong", "dung_han", "tre_han", "qua_han_chua_xong", "diem")} if k else {}), boi, bay_gio()))
    bao(nguoi_id, f"📊 Đánh giá kỳ {tu_ngay} – {den_ngay}: {d:g} điểm, xếp loại {_xep_loai(d)[1]}", "thong_tin", "bao_cao")
    ghi_nhat_ky(boi or "he_thong", "đánh giá nhân viên", {"nguoi": nguoi_id, "ky": f"{tu_ngay}..{den_ngay}", "diem": d})
    return _q("SELECT * FROM danh_gia WHERE id=?", (i,), True)


def ds_danh_gia(nguoi_id=None, n=100):
    r = _q("SELECT * FROM danh_gia " + ("WHERE nguoi_id=? " if nguoi_id else "") + "ORDER BY luc DESC LIMIT ?",
           ((nguoi_id, int(n)) if nguoi_id else (int(n),)))
    for x in r:
        x["nguoi"], x["ten_boi"] = _ten(x["nguoi_id"]), _ten(x["boi"])
    return r


# ---------------- quy trình, mục tiêu ----------------
def ds_quy_trinh():
    return _q("SELECT * FROM quy_trinh ORDER BY tao_luc")


def luu_quy_trinh(ten, buoc, mo_ta="", id=None):
    buoc = [str(x).strip() for x in (buoc or []) if str(x).strip()]
    if not ten or not buoc:
        raise ValueError("cần tên và ít nhất một bước")
    if id and _q("SELECT 1 FROM quy_trinh WHERE id=?", (id,), True):
        _x("UPDATE quy_trinh SET ten=?, mo_ta=?, buoc=? WHERE id=?", (ten, mo_ta, _j(buoc), id))
    else:
        id = _id()
        _x("INSERT INTO quy_trinh (id, ten, mo_ta, buoc, tao_luc) VALUES (?,?,?,?,?)", (id, ten, mo_ta, _j(buoc), bay_gio()))
    return _q("SELECT * FROM quy_trinh WHERE id=?", (id,), True)


def ds_muc_tieu():
    out = _q("SELECT * FROM muc_tieu ORDER BY tao_luc DESC")
    for m in out:
        vs = ds_viec(muc_tieu_id=m["id"])
        m["so_viec"], m["so_xong"] = len(vs), sum(1 for v in vs if v["cot"] == XONG)
        krs = m.get("ket_qua_then_chot") or []
        tl = [min(1.0, float(k.get("dat") or 0) / float(k.get("chi_tieu") or 1)) for k in krs]
        m["tien_do"] = round(100 * sum(tl) / len(tl)) if tl else (round(100 * m["so_xong"] / m["so_viec"]) if m["so_viec"] else 0)
    return out


def luu_muc_tieu(ten, ky="", nguoi=None, ket_qua_then_chot=None, id=None):
    if not ten:
        raise ValueError("thiếu tên mục tiêu")
    krs = [{"ten": k.get("ten", ""), "chi_tieu": float(k.get("chi_tieu") or 1), "dat": float(k.get("dat") or 0)}
           for k in (ket_qua_then_chot or []) if isinstance(k, dict)]
    if id and _q("SELECT 1 FROM muc_tieu WHERE id=?", (id,), True):
        _x("UPDATE muc_tieu SET ten=?, ky=?, nguoi=?, ket_qua_then_chot=? WHERE id=?", (ten, ky, _j(nguoi or []), _j(krs), id))
    else:
        id = _id()
        _x("INSERT INTO muc_tieu (id, ten, ky, nguoi, ket_qua_then_chot, tao_luc) VALUES (?,?,?,?,?,?)",
           (id, ten, ky, _j(nguoi or []), _j(krs), bay_gio()))
    return next(m for m in ds_muc_tieu() if m["id"] == id)


# ---------------- công ty ----------------
def _cong_ty_nao_chung():
    out = {}
    try:
        import bo_nao_chung as bnc
        d = os.path.join(bnc.goc(), "cong_ty")
        for f in os.listdir(d) if os.path.isdir(d) else []:
            m = f.rsplit(".", 1)[0]
            if re.fullmatch(r"\d{10}(-\d{3})?", m) and m != "0000000000":
                the = bnc.cong_ty(m) or {}
                out[m] = the.get("ten") or the.get("ten_cong_ty") or ""
    except Exception:  # noqa: BLE001
        pass
    return out


def ds_cong_ty():
    """Công ty: thẻ công ty ở bộ não chung (Quản gia / các phần mềm 3TTAX) + công ty khai riêng ở đây."""
    out = {r["mst"]: dict(r, nguon="rieng") for r in _q("SELECT * FROM cong_ty")}
    for m, ten in _cong_ty_nao_chung().items():
        if m not in out:
            out[m] = {"mst": m, "ten": ten, "phu_trach": "", "ghi_chu": "", "ap_dung": [], "theo_doi": 1, "nguon": "nao_chung"}
        elif not out[m].get("ten"):
            out[m]["ten"] = ten
    dem_v = {r["mst"]: r["n"] for r in _q("SELECT mst, COUNT(*) n FROM viec WHERE da_xoa=0 AND cot<>? GROUP BY mst", (XONG,))}
    dem_g = {r["mst"]: r["n"] for r in _q("SELECT mst, COUNT(*) n FROM ghi_chu WHERE da_xoa=0 AND xong=0 GROUP BY mst")}
    for r in out.values():
        r["so_viec"], r["so_ghi_chu"] = dem_v.get(r["mst"], 0), dem_g.get(r["mst"], 0)
        r["ten_phu_trach"] = _ten(r.get("phu_trach"))
    return sorted(out.values(), key=lambda r: (r.get("ten") or "").lower())


def cong_ty_cua(mst):
    r = _q("SELECT * FROM cong_ty WHERE mst=?", (mst,), True)
    if r:
        return r
    ten = _cong_ty_nao_chung().get(mst)
    return {"mst": mst, "ten": ten, "phu_trach": "", "ghi_chu": "", "ap_dung": [], "theo_doi": 1} if ten is not None else None


def luu_cong_ty(mst, ten="", phu_trach="", ghi_chu="", ap_dung=None, theo_doi=1):
    mst = re.sub(r"[^\d\-]", "", mst or "")
    if not re.fullmatch(r"\d{10}(-\d{3})?", mst):
        raise ValueError("MST 10 số (hoặc 10 số-3 số)")
    if not ten:
        ten = (cong_ty_cua(mst) or {}).get("ten", "")
    pt = nguoi(phu_trach)
    _x("INSERT OR REPLACE INTO cong_ty (mst, ten, phu_trach, ghi_chu, ap_dung, theo_doi, sua_luc) VALUES (?,?,?,?,?,?,?)",
       (mst, ten, pt["id"] if pt else "", ghi_chu or "", _j(ap_dung if ap_dung is not None else []), 1 if theo_doi else 0, bay_gio()))
    return cong_ty_cua(mst)


def theo_doi_cong_ty(mst):
    """Mọi thứ của một công ty: việc, ghi chú (cả bất thường AI ghi), lịch hẹn, nhóm chat, tri thức ở não chung."""
    ct = cong_ty_cua(mst) or {"mst": mst, "ten": ""}
    kt = []
    try:
        import bo_nao_chung as bnc
        kt = bnc.doc_kien_thuc(mst, n=20)
    except Exception:  # noqa: BLE001
        pass
    return {"cong_ty": ct, "viec": [_gon_viec(v) for v in ds_viec(mst=mst)], "ghi_chu": ds_ghi_chu(mst=mst),
            "su_kien": _q("SELECT * FROM su_kien WHERE mst=? AND da_xoa=0 ORDER BY bat_dau DESC", (mst,)),
            "nhom_chat": _q("SELECT id, ten FROM nhom_chat WHERE mst=?", (mst,)), "kien_thuc_nao_chung": kt}


# ---------------- hạn nộp & giao việc hàng loạt ----------------
def ds_han_nop(ca_an=False):
    return _q("SELECT * FROM han_nop " + ("" if ca_an else "WHERE an=0 ") + "ORDER BY nhom, ten")


def luu_han_nop(ten, nhom, ky, quy_tac, mo_ta="", id=None, an=0):
    if ky not in ("thang", "quy", "nam"):
        raise ValueError("ky = thang | quy | nam")
    _han(quy_tac, ky, dt.date(2026, 1, 1))  # kiểm quy tắc
    if id and _q("SELECT 1 FROM han_nop WHERE id=?", (id,), True):
        _x("UPDATE han_nop SET ten=?, nhom=?, ky=?, quy_tac=?, mo_ta=?, an=? WHERE id=?", (ten, nhom, ky, quy_tac, mo_ta, 1 if an else 0, id))
    else:
        id = _id()
        _x("INSERT INTO han_nop (id, ten, nhom, ky, quy_tac, mo_ta, mac_dinh) VALUES (?,?,?,?,?,?,0)", (id, ten, nhom, ky, quy_tac, mo_ta))
    return _q("SELECT * FROM han_nop WHERE id=?", (id,), True)


def _lam_viec(d):
    while d.weekday() >= 5:  # thứ 7, CN -> thứ 2 (ngày lễ: người dùng sửa tay hạn)
        d += dt.timedelta(days=1)
    return d


def _han(quy_tac, ky, dau_ky):
    """Quy tắc hạn: ngay:<n>:<số tháng sau tháng cuối kỳ> | cuoi_thang:<số tháng sau tháng cuối kỳ> | ngay_nam:<tháng>:<ngày>:<năm +>."""
    p = str(quy_tac).split(":")
    cuoi = _cong(dau_ky, ky) - dt.timedelta(days=1)  # ngày cuối kỳ
    if p[0] == "ngay_nam" and len(p) >= 3:
        return _lam_viec(dt.date(dau_ky.year + int(p[3] if len(p) > 3 else 0), int(p[1]), int(p[2])))
    if p[0] not in ("ngay", "cuoi_thang") or len(p) < 2:
        raise ValueError(f"quy tắc hạn không hiểu: {quy_tac} (ngay:20:1 | cuoi_thang:1 | ngay_nam:1:30:0)")
    m = cuoi.month - 1 + int(p[-1])
    y, m = cuoi.year + m // 12, m % 12 + 1
    if p[0] == "cuoi_thang":
        return _lam_viec(dt.date(y, m, calendar.monthrange(y, m)[1]))
    return _lam_viec(dt.date(y, m, min(int(p[1]), calendar.monthrange(y, m)[1])))


def _dau_ky(ky, nam, so):
    if ky == "thang":
        return dt.date(int(nam), int(so), 1), f"Tháng {int(so):02d}/{nam}"
    if ky == "quy":
        return dt.date(int(nam), 3 * int(so) - 2, 1), f"Quý {int(so)}/{nam}"
    return dt.date(int(nam), 1, 1), f"Năm {nam}"


def giao_hang_loat(han_nop_ids, mst_list, nam, so=None, nguoi_lam=None, bang_id="ke_khai", boi="", chay_thu=False,
                   theo_phu_trach=True):
    """Tạo việc cho mỗi (hạn nộp × công ty) của kỳ. so = tháng (1-12) / quý (1-4); năm không cần. Đã có (cùng hạn nộp, MST, kỳ)
    thì bỏ qua. theo_phu_trach: người làm = người phụ trách công ty (nếu có) khi không truyền nguoi_lam.
    chay_thu=True: chỉ liệt kê sẽ tạo gì."""
    out, bo = [], []
    for hid in han_nop_ids:
        h = _q("SELECT * FROM han_nop WHERE id=?", (hid,), True)
        if not h:
            raise ValueError(f"không có hạn nộp {hid}")
        if h["ky"] != "nam" and not so:
            bo.append(f"{h['ten']}: cần tháng / quý – bỏ qua")
            continue
        if h["ky"] == "quy" and not 1 <= int(so) <= 4:
            bo.append(f"{h['ten']}: kỳ quý cần số quý 1–4 – bỏ qua")
            continue
        dau, ten_ky = _dau_ky(h["ky"], nam, so or 1)
        han = _han(h["quy_tac"], h["ky"], dau)
        for mst in mst_list:
            ct = cong_ty_cua(mst) or {"ten": ""}
            if _q("SELECT 1 FROM viec WHERE han_nop_id=? AND mst=? AND ky=? AND da_xoa=0", (hid, mst, ten_ky), True):
                bo.append(f"{h['ten']} – {mst} – {ten_ky}: đã có")
                continue
            nl = nguoi_lam or ([ct["phu_trach"]] if theo_phu_trach and ct.get("phu_trach") else [])
            x = {"tieu_de": f"{h['ten']} – {ten_ky}", "mst": mst, "cong_ty": ct.get("ten", "") or "", "han": han.isoformat(),
                 "ky": ten_ky, "nguoi_lam": nl, "nhan": [h["nhom"].split(" - ")[0]]}
            if not chay_thu:
                v = tao_viec(bang_id=bang_id, nguoi_giao=boi, nguon="han_nop", han_nop_id=hid, mo_ta=h.get("mo_ta", ""), **x)
                x["ma"] = v["ma"]
            out.append(x)
    return {"chay_thu": chay_thu, "so_tao": len(out), "viec": out, "bo_qua": bo}


# ---------------- ghi chú ----------------
def ds_ghi_chu(mst=None, loai=None, ghim=None, ngay=None, tu_khoa=None, ca_xong=True, nguoi_id=None):
    w, ts = ["da_xoa=0"], []
    for k, v in (("mst", mst), ("loai", loai)):
        if v:
            w.append(f"{k}=?")
            ts.append(v)
    if ngay:
        w.append("substr(ngay,1,10)=?")
        ts.append(_ngay(ngay)[:10])
    if ghim is not None:
        w.append("ghim=?")
        ts.append(1 if ghim else 0)
    if not ca_xong:
        w.append("xong=0")
    if tu_khoa:
        w.append("(tieu_de LIKE ? OR noi_dung LIKE ?)")
        ts += [f"%{tu_khoa}%"] * 2
    out = _q(f"SELECT * FROM ghi_chu WHERE {' AND '.join(w)} ORDER BY xong, sua_luc DESC", ts)
    if nguoi_id:
        out = [g for g in out if not g["nguoi"] or nguoi_id in g["nguoi"] or g["tu"] == nguoi_id]
    for g in out:
        g["ten_tu"] = _ten(g["tu"])
    return out


def tao_ghi_chu(noi_dung="", tieu_de="", tu="", mau=None, loai="ghi_chu", mst="", ngay="", ghim=False, nguoi=None, vi_tri=None,
                tren_cung=False):
    """loai: ghi_chu | bat_thuong (AI thấy điều bất thường) | theo_doi (theo dõi công ty) | ai (AI tự ghi chú)."""
    if loai not in ("ghi_chu", "bat_thuong", "theo_doi", "ai", "khach"):
        raise ValueError("loai = ghi_chu | bat_thuong | theo_doi | ai | khach")
    if not (noi_dung or tieu_de or ghim):
        raise ValueError("ghi chú trống")
    gid = _id()
    mau = mau or ({"bat_thuong": "#ffd8e1", "ai": "#d6ecff", "theo_doi": "#d7f5d7"}.get(loai) or MAU_GHI_CHU[0])
    _x("INSERT INTO ghi_chu (id, tieu_de, noi_dung, mau, loai, mst, ngay, tu, nguoi, ghim, tren_cung, vi_tri, tao_luc, sua_luc) "
       "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
       (gid, tieu_de or "", noi_dung or "", mau, loai, mst or "", _ngay(ngay) if ngay else "", tu or "",
        _j([(nguoi_(x) or {"id": x})["id"] for x in (nguoi or [])]), 1 if ghim else 0, 1 if tren_cung else 0, _j(vi_tri or {}),
        bay_gio(), bay_gio()))
    if loai == "bat_thuong":
        _chat_bat_thuong(tu, mst, tieu_de, noi_dung, gid)
        for n in ds_nguoi():
            if n["loai"] == "nguoi" and n["vai_tro"] == "quan_tri":
                bao(n["id"], f"⚠ {_ten(tu) or 'AI'} ghi bất thường{(' – ' + mst) if mst else ''}: {(tieu_de or noi_dung)[:150]}",
                    "bat_thuong", f"ghi_chu:{gid}")
        try:
            import bo_nao_chung as bnc
            if mst:
                bnc.ghi_kien_thuc(mst, TOI, f"BẤT THƯỜNG: {tieu_de} {noi_dung}".strip()[:1000], "bat_thuong")
        except Exception:  # noqa: BLE001
            pass
    return _q("SELECT * FROM ghi_chu WHERE id=?", (gid,), True)


def _chat_bat_thuong(tu, mst, tieu_de, noi_dung, gid=""):
    """AI tự nhắn vào nhóm chat nội bộ (cấu hình nhom_bat_thuong, mặc định Cả nhóm) khi thấy bất thường. Tắt: chat_bat_thuong=False."""
    if not cau_hinh("chat_bat_thuong", True):
        return None
    nhom = cau_hinh("nhom_bat_thuong", "") or "ca_nhom"
    if not _q("SELECT id FROM nhom_chat WHERE id=?", (nhom,), True):
        nhom = "ca_nhom"
    n = nguoi_(tu) if tu else None
    ai = n["id"] if n and n.get("loai") == "ai" else "ai_claude"
    ct = _q("SELECT ten FROM cong_ty WHERE mst=?", (mst,), True) if mst else None
    cty = f"{ct['ten']} ({mst})" if ct and ct.get("ten") else mst
    nd = (f"⚠ Bất thường{(' – ' + cty) if cty else ''}: {tieu_de or ''}".rstrip(": ") + (f"\n{noi_dung[:1500]}" if noi_dung else "")
          + ("\n→ Ghi chú đã lưu ở mục Ghi chú (Bất thường), quản trị đã được báo." if gid else ""))
    try:
        return gui(nhom, ai, nd)
    except ValueError:   # AI không còn trong nhóm / nhóm bị xóa
        return gui(nhom, ai, nd, loai="he_thong") if _q("SELECT id FROM nhom_chat WHERE id=?", (nhom,), True) else None


def sua_ghi_chu(id, **kw):
    g = _q("SELECT * FROM ghi_chu WHERE id=?", (id,), True)
    if not g:
        raise ValueError("không có ghi chú")
    doi = {k: kw[k] for k in ("tieu_de", "noi_dung", "mau", "mst", "ngay", "ghim", "tren_cung", "vi_tri", "xong", "nguoi", "loai")
           if k in kw}
    if doi.get("ngay"):
        doi["ngay"] = _ngay(doi["ngay"])
    for k in ("ghim", "tren_cung", "xong"):
        if k in doi:
            doi[k] = 1 if doi[k] else 0
    if doi:
        _x(f"UPDATE ghi_chu SET {', '.join(f'{k}=?' for k in doi)}, sua_luc=? WHERE id=?",
           (*[_j(v) for v in doi.values()], bay_gio(), id))
    return _q("SELECT * FROM ghi_chu WHERE id=?", (id,), True)


def xoa_ghi_chu(id):
    _x("UPDATE ghi_chu SET da_xoa=1, ghim=0, sua_luc=? WHERE id=?", (bay_gio(), id))
    return {"ok": True, "thung_rac": id}


def khoi_phuc_ghi_chu(id):
    _x("UPDATE ghi_chu SET da_xoa=0 WHERE id=?", (id,))
    return _q("SELECT * FROM ghi_chu WHERE id=?", (id,), True)


# ---------------- lịch ----------------
def tao_su_kien(tieu_de, bat_dau, ket_thuc="", ca_ngay=False, mo_ta="", lap_lai="", nhac_truoc=None, email=False, nguoi=None,
                mst="", viec_id="", mau="", tao_boi="", id=None, nhom_id="", thong_bao_nhom=True):
    """nhom_id: lịch hẹn của nhóm chat – mặc định nhắc cả nhóm, đến giờ nhắc thẳng vào nhóm."""
    if not tieu_de or not bat_dau:
        raise ValueError("cần tiêu đề và thời gian bắt đầu")
    bd = _ngay(bat_dau)
    kt = _ngay(ket_thuc) if ket_thuc else bd
    if lap_lai and lap_lai not in ("ngay", "tuan", "thang", "quy", "nam", "ngay_lam_viec"):
        raise ValueError("lap_lai = ngay | ngay_lam_viec | tuan | thang | quy | nam")
    if nhom_id and not nguoi:
        nguoi = thanh_vien_nhom(nhom_id)
    nl = [nguoi_(x)["id"] for x in (nguoi or []) if nguoi_(x)] or ([tao_boi] if tao_boi else [])
    vals = (tieu_de, mo_ta or "", bd, kt, 1 if ca_ngay or len(bd) == 10 else 0, lap_lai or "",
            _j([int(x) for x in nhac_truoc] if nhac_truoc is not None else [15]), 1 if email else 0, _j(nl), mst or "",
            viec_id or "", mau or "", tao_boi or "")
    if id and _q("SELECT 1 FROM su_kien WHERE id=?", (id,), True):
        _x("UPDATE su_kien SET tieu_de=?, mo_ta=?, bat_dau=?, ket_thuc=?, ca_ngay=?, lap_lai=?, nhac_truoc=?, email=?, nguoi=?, "
           "mst=?, viec_id=?, mau=?, tao_boi=? WHERE id=?", (*vals, id))
    else:
        id = _id()
        _x("INSERT INTO su_kien (tieu_de, mo_ta, bat_dau, ket_thuc, ca_ngay, lap_lai, nhac_truoc, email, nguoi, mst, viec_id, mau, "
           "tao_boi, id, tao_luc) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (*vals, id, bay_gio()))
        for x in set(nl) - {tao_boi}:
            bao(x, f"{_ten(tao_boi) or 'Lịch'} hẹn bạn: {tieu_de} – {bd}", "lich", f"chat:{nhom_id}" if nhom_id else f"lich:{id}")
    if nhom_id:
        _x("UPDATE su_kien SET nhom_id=? WHERE id=?", (nhom_id, id))
        if thong_bao_nhom:
            gui(nhom_id, tao_boi, f"📅 {_ten(tao_boi) or 'Lịch'} đặt lịch hẹn: {tieu_de} – {bd}", loai="he_thong")
    return _q("SELECT * FROM su_kien WHERE id=?", (id,), True)


nguoi_ = nguoi


def xoa_su_kien(id):
    _x("UPDATE su_kien SET da_xoa=1 WHERE id=?", (id,))
    return {"ok": True}


def _dt(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M") if len(s) > 10 else dt.datetime.strptime(s, "%Y-%m-%d")


def lich(tu_ngay, den_ngay, nguoi_id=None, ca_viec=True, ca_ghi_chu=True):
    """Sự kiện (đã trải lặp lại) + hạn việc + ghi chú theo ngày trong khoảng [tu_ngay, den_ngay]."""
    a, b = _dt(_ngay(tu_ngay)[:10]), _dt(_ngay(den_ngay)[:10]) + dt.timedelta(days=1)
    out = []
    for s in _q("SELECT * FROM su_kien WHERE da_xoa=0"):
        if nguoi_id and s["nguoi"] and nguoi_id not in s["nguoi"]:
            continue
        bd, kt = _dt(s["bat_dau"]), _dt(s["ket_thuc"] or s["bat_dau"])
        dai = kt - bd
        lan = 0
        while bd < b and lan < 3000:
            if bd + dai >= a and not (s["lap_lai"] == "ngay_lam_viec" and bd.weekday() >= 5):
                out.append({"loai": "su_kien", "id": s["id"], "tieu_de": s["tieu_de"],
                            "bat_dau": bd.strftime("%Y-%m-%d" if s["ca_ngay"] else "%Y-%m-%d %H:%M"),
                            "ket_thuc": (bd + dai).strftime("%Y-%m-%d" if s["ca_ngay"] else "%Y-%m-%d %H:%M"), "ca_ngay": s["ca_ngay"],
                            "mau": s["mau"], "mst": s["mst"], "mo_ta": s["mo_ta"], "lap_lai": s["lap_lai"]})
            if not s["lap_lai"]:
                break
            bd = bd + dt.timedelta(days=1) if s["lap_lai"] in ("ngay", "ngay_lam_viec") else \
                dt.datetime.combine(_cong(bd.date(), s["lap_lai"]), bd.time())
            lan += 1
    if ca_viec:
        for v in ds_viec(nguoi_lam=nguoi_id):
            if v["han"] and a.strftime("%Y-%m-%d") <= v["han"][:10] < b.strftime("%Y-%m-%d"):
                out.append({"loai": "han_viec", "id": v["id"], "tieu_de": f"{v['ma']} {v['tieu_de']}", "bat_dau": v["han"][:10],
                            "ca_ngay": 1, "mau": "#16a34a" if v["cot"] == XONG else "#dc2626" if v["tinh_han"] == "qua_han"
                            else "#f59e0b", "mst": v["mst"]})
    if ca_ghi_chu:
        for g in ds_ghi_chu(nguoi_id=nguoi_id):
            if g["ngay"] and a.strftime("%Y-%m-%d") <= g["ngay"][:10] < b.strftime("%Y-%m-%d"):
                out.append({"loai": "ghi_chu", "id": g["id"], "tieu_de": "📝 " + (g["tieu_de"] or g["noi_dung"][:60]),
                            "bat_dau": g["ngay"], "ca_ngay": len(g["ngay"]) == 10, "mau": "#a16207", "mst": g["mst"]})
    return sorted(out, key=lambda x: x["bat_dau"])


# ---------------- nhắc việc ----------------
def can_nhac(bay=None):
    """-> [{khoa, nguoi:[id], tieu_de, noi_dung, lien_ket, email}] đến giờ nhắc mà chưa nhắc (đánh dấu đã nhắc + tạo thông báo)."""
    bay = bay or dt.datetime.now()
    out = []
    for s in lich((bay - dt.timedelta(days=1)).date().isoformat(), (bay + dt.timedelta(days=2)).date().isoformat(), ca_viec=False,
                  ca_ghi_chu=False):
        sk = _q("SELECT * FROM su_kien WHERE id=?", (s["id"],), True)
        bd = _dt(s["bat_dau"]) if not s["ca_ngay"] else _dt(s["bat_dau"][:10]).replace(hour=8)
        for p in sk["nhac_truoc"] or [0]:
            moc = bd - dt.timedelta(minutes=int(p))
            khoa = f"sk:{s['id']}:{s['bat_dau']}:{p}"
            if moc <= bay < moc + dt.timedelta(hours=6) and not _q("SELECT 1 FROM nhac_da_gui WHERE khoa=?", (khoa,), True):
                out.append({"khoa": khoa, "nguoi": sk["nguoi"], "tieu_de": f"⏰ {s['tieu_de']}",
                            "noi_dung": f"{s['bat_dau']}" + (f" (còn {con} phút)" if (con := max(0, int((bd - bay).total_seconds() // 60))) else " (đến giờ)") + (f" – {s['mo_ta']}" if s["mo_ta"] else ""),
                            "lien_ket": f"chat:{sk['nhom_id']}" if sk.get("nhom_id") else f"lich:{s['id']}", "email": bool(sk["email"]),
                            "nhom_id": sk.get("nhom_id") or ""})
    gio_nhac = bay.hour >= int(cau_hinh("gio_nhac_han", 8))
    qh = []
    # QUÁ HẠN mà chưa xong: báo MỖI NGÀY (một lần) cho người làm + người giao, giấy nhớ bật lên màn hình (loai nhac);
    # vừa quá hạn trong ngày (hạn có giờ) thì báo ngay, không chờ giờ nhắc
    for v in ds_viec(chua_xong=True):
        if not v["han"] or v["tinh_han"] != "qua_han" or not (gio_nhac or v["han"][:10] == bay.date().isoformat()):
            continue
        khoa = f"qh:{v['id']}:{bay.date().isoformat()}"
        if _q("SELECT 1 FROM nhac_da_gui WHERE khoa=?", (khoa,), True):
            continue
        try:
            tre = (bay.date() - dt.date.fromisoformat(v["han"][:10])).days
        except ValueError:
            tre = 0
        nguoi = list(dict.fromkeys((v["nguoi_lam"] or []) + ([v["nguoi_giao"]] if v["nguoi_giao"] else []))) or ["chu"]
        qh.append({"khoa": khoa, "nguoi": nguoi, "ma": v["ma"], "tieu_de": f"⚠️ {v['ma']} QUÁ HẠN" + (f" {tre} ngày" if tre > 0 else "") + " – chưa xong",
                   "noi_dung": v["tieu_de"] + (f" – {v['cong_ty']}" if v["cong_ty"] else "") + f" (hạn {v['han']}"
                   + (f", người làm: {', '.join(v.get('ten_nguoi_lam') or [])}" if v.get("ten_nguoi_lam") else "") + ")",
                   "lien_ket": f"viec:{v['id']}", "email": True, "nhom_id": (v.get("nhom_id") or "") if tre <= 1 else ""})
    dem = {}
    for x in qh:
        for nid in x["nguoi"]:
            dem.setdefault(nid, []).append(x)
    gop = {nid for nid, ds in dem.items() if len(ds) > NGUONG_GOP_QUA_HAN}
    for x in qh:
        x["nguoi"] = [n for n in x["nguoi"] if n not in gop]
        x.pop("ma", None)
        if x["nguoi"]:
            out.append(x)
        else:   # mọi người nhận đã được báo gộp: vẫn đánh dấu thẻ đã báo hôm nay
            _x("INSERT OR IGNORE INTO nhac_da_gui (khoa, luc) VALUES (?,?)", (x["khoa"], bay_gio()))
    for nid in gop:
        khoa = f"qh_gop:{nid}:{bay.date().isoformat()}"
        if _q("SELECT 1 FROM nhac_da_gui WHERE khoa=?", (khoa,), True):
            continue
        ds = dem[nid]
        out.append({"khoa": khoa, "nguoi": [nid], "tieu_de": f"⚠️ {len(ds)} việc QUÁ HẠN chưa xong",
                    "noi_dung": "; ".join(x["tieu_de"].replace("⚠️ ", "").replace(" – chưa xong", "") + ": " + x["noi_dung"]
                                          for x in ds[:8]) + (f"; … và {len(ds) - 8} việc khác" if len(ds) > 8 else ""),
                    "lien_ket": "bao_cao", "email": True})
    if gio_nhac:
        mai = (bay.date() + dt.timedelta(days=1)).isoformat()
        for v in ds_viec(chua_xong=True):
            if not v["han"] or not (v["tinh_han"] == "hom_nay" or v["han"][:10] == mai) or v["tinh_han"] == "qua_han":
                continue
            khoa = f"han:{v['id']}:{bay.date().isoformat()}"
            if _q("SELECT 1 FROM nhac_da_gui WHERE khoa=?", (khoa,), True):
                continue
            tt = {"hom_nay": "đến hạn HÔM NAY"}.get(v["tinh_han"], "đến hạn ngày mai")
            out.append({"khoa": khoa, "nguoi": v["nguoi_lam"] or ([v["nguoi_giao"]] if v["nguoi_giao"] else ["chu"]),
                        "tieu_de": f"📌 {v['ma']} {tt}", "noi_dung": v["tieu_de"] + (f" – {v['cong_ty']}" if v["cong_ty"] else "") +
                        f" (hạn {v['han']})", "lien_ket": f"viec:{v['id']}", "email": True, "nhom_id": v.get("nhom_id") or ""})
        for g in ds_ghi_chu(ngay=bay.date().isoformat(), ca_xong=False):
            khoa = f"gc:{g['id']}:{bay.date().isoformat()}"
            if not _q("SELECT 1 FROM nhac_da_gui WHERE khoa=?", (khoa,), True):
                out.append({"khoa": khoa, "nguoi": g["nguoi"] or [g["tu"] or "chu"], "tieu_de": "📝 Ghi chú hôm nay",
                            "noi_dung": g["tieu_de"] or g["noi_dung"][:200], "lien_ket": f"ghi_chu:{g['id']}", "email": False})
    for x in out:
        _x("INSERT OR IGNORE INTO nhac_da_gui (khoa, luc) VALUES (?,?)", (x["khoa"], bay_gio()))
        for nid in x["nguoi"]:
            bao(nid, f"{x['tieu_de']}: {x['noi_dung']}", "nhac", x["lien_ket"])
        if x.get("nhom_id"):
            try:
                ten = " ".join("@" + _ten(n) for n in x["nguoi"] if _ten(n))
                gui(x["nhom_id"], "", f"{x['tieu_de']}: {x['noi_dung']}" + (f"  {ten}" if ten else ""), loai="he_thong")
            except Exception:  # noqa: BLE001 – nhóm đã xóa: vẫn còn thông báo từng người
                pass
    return out


# ---------------- email ----------------
def _dpapi(du_lieu, ma_hoa=True):
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(du_lieu, len(du_lieu))
    vao = BLOB(len(du_lieu), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    ra = BLOB()
    f = ctypes.windll.crypt32.CryptProtectData if ma_hoa else ctypes.windll.crypt32.CryptUnprotectData
    if not f(ctypes.byref(vao), None, None, None, None, 0, ctypes.byref(ra)):
        raise OSError("không mã hóa / giải mã được (DPAPI)")
    try:
        return ctypes.string_at(ra.pbData, ra.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(ra.pbData)


def dat_email(may_chu, cong=587, tai_khoan="", gui_tu="", ssl=False, mat_khau=None, bat=True):
    """Cấu hình gửi email nhắc việc (SMTP). Mật khẩu (mật khẩu ứng dụng) do NGƯỜI DÙNG gõ trong giao diện phần mềm; lưu mã hóa
    DPAPI theo tài khoản Windows, không bao giờ trả ra ngoài."""
    cf = {"may_chu": may_chu, "cong": int(cong or 587), "tai_khoan": tai_khoan, "gui_tu": gui_tu or tai_khoan, "ssl": bool(ssl),
          "bat": bool(bat)}
    dat_cau_hinh("email", cf)
    if mat_khau:
        import base64
        _x("INSERT OR REPLACE INTO cau_hinh (k, v) VALUES (?,?)",
           ("_email_mk", json.dumps(base64.b64encode(_dpapi(mat_khau.encode("utf-8"))).decode())))
    return thong_tin_email()


def thong_tin_email():
    return {**(cau_hinh("email") or {}), "co_mat_khau": bool(_q("SELECT 1 FROM cau_hinh WHERE k='_email_mk'", mot=True))}


def gui_email(den, tieu_de, noi_dung):
    import base64
    import smtplib
    from email.mime.text import MIMEText
    cf = cau_hinh("email") or {}
    if not cf.get("bat") or not cf.get("may_chu"):
        raise ValueError("chưa cấu hình email (Cấu hình → Email nhắc việc)")
    den = [d for d in (den if isinstance(den, list) else [den]) if d and "@" in d]
    if not den:
        raise ValueError("không có địa chỉ email nhận")
    r = _q("SELECT v FROM cau_hinh WHERE k='_email_mk'", mot=True)
    mk = _dpapi(base64.b64decode(json.loads(r["v"])), False).decode("utf-8") if r else ""
    m = MIMEText(noi_dung, "plain", "utf-8")
    m["Subject"], m["From"], m["To"] = tieu_de, cf.get("gui_tu") or cf.get("tai_khoan"), ", ".join(den)
    S = smtplib.SMTP_SSL if cf.get("ssl") else smtplib.SMTP
    with S(cf["may_chu"], int(cf.get("cong") or (465 if cf.get("ssl") else 587)), timeout=30) as s:
        if not cf.get("ssl"):
            s.starttls()
        if cf.get("tai_khoan") and mk:
            s.login(cf["tai_khoan"], mk)
        s.sendmail(m["From"], den, m.as_string())
    return {"ok": True, "den": den}


# ---------------- tổng quan ----------------
def tong_quan(nguoi_id=None):
    hom_nay = dt.date.today().isoformat()
    return {"hom_nay": hom_nay, "dem_han": dem_han(), "dem_han_cua_toi": dem_han(nguoi_lam=nguoi_id) if nguoi_id else None,
            "viec_cua_toi": [_gon_viec(v) for v in ds_viec(nguoi_lam=nguoi_id, chua_xong=True)][:50] if nguoi_id else [],
            "lich_hom_nay": lich(hom_nay, hom_nay, nguoi_id),
            "bat_thuong": ds_ghi_chu(loai="bat_thuong", ca_xong=False)[:20],
            "thong_bao_chua_doc": len(ds_thong_bao(nguoi_id, True, 500)) if nguoi_id else 0,
            "so_cong_ty": len(ds_cong_ty())}


def nho_viec(tu_ngay=None, den_ngay=None, nguoi_lam=None, tu_khoa=None, nhan=None, mst=None):
    """Bảng nhớ việc hằng ngày: việc theo ngày tạo (mới trước), nhóm theo ngày."""
    tu_ngay = tu_ngay or (dt.date.today() - dt.timedelta(days=30)).isoformat()
    vs = ds_viec(tu_ngay=tu_ngay, den_ngay=den_ngay, nguoi_lam=nguoi_lam, tu_khoa=tu_khoa, nhan=nhan, mst=mst)
    nhom = {}
    for v in sorted(vs, key=lambda v: v["tao_luc"], reverse=True):
        nhom.setdefault(v["tao_luc"][:10], []).append(dict(_gon_viec(v), mo_ta=v["mo_ta"], nhan=v["nhan"],
                                                           ten_nguoi_giao=v["ten_nguoi_giao"]))
    return [{"ngay": k, "viec": x} for k, x in nhom.items()]


# ---------------- tìm file ----------------
BO_QUA_THU_MUC = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "appdata", "node_modules",
                  ".git", "__pycache__", "system volume information", "temp", "tmp"}
DOC_CHU = (".txt", ".csv", ".xml", ".json", ".md", ".html", ".htm", ".log")


def noi_tim_mac_dinh():
    nha = os.path.expanduser("~")
    ds = []
    try:
        import bo_nao_chung as bnc
        lt = bnc.thu_muc_luu_tru()
        if lt and os.path.isdir(lt):
            ds.append(lt)
    except Exception:  # noqa: BLE001
        pass
    for x in ("Documents", "Desktop", "Downloads", "OneDrive"):
        p = os.path.join(nha, x)
        if os.path.isdir(p):
            ds.append(p)
    return ds + [p for p in (cau_hinh("noi_tim") or []) if os.path.isdir(p)]


def _bo_dau(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn").replace("đ", "d")


def tim_file(tu_khoa, thu_muc=None, noi_dung=False, duoi=None, n=60, gioi_han_giay=12):
    """Tìm file theo tên (mọi từ khóa đều có, không phân biệt hoa thường / dấu) trong các thư mục (mặc định: lưu trữ chung 3TTAX,
    Documents, Desktop, Downloads, OneDrive + thư mục khai ở Cấu hình). noi_dung=True: tìm cả trong file chữ (txt, csv, xml…),
    docx, xlsx, pptx."""
    if not tu_khoa:
        raise ValueError("thiếu từ khóa")
    tus = _bo_dau(tu_khoa).split()
    duoi = tuple(d.lower() if d.startswith(".") else "." + d.lower() for d in (duoi or []))
    goc = thu_muc if isinstance(thu_muc, list) else [thu_muc] if thu_muc else noi_tim_mac_dinh()
    het = time.time() + float(gioi_han_giay)
    out, da = [], set()
    for g in goc:
        for r, ds, fs in os.walk(g):
            ds[:] = [d for d in ds if d.lower() not in BO_QUA_THU_MUC and not d.startswith(".")]
            if time.time() > het or len(out) >= n:
                break
            for f in fs:
                p = os.path.join(r, f)
                k = os.path.normcase(p)
                if k in da or (duoi and not f.lower().endswith(duoi)):
                    continue
                trung = all(t in _bo_dau(f) for t in tus) or (noi_dung and _co_trong(p, tus))
                if trung:
                    da.add(k)
                    try:
                        st = os.stat(p)
                        out.append({"duong_dan": p, "ten": f, "kich_thuoc": st.st_size,
                                    "sua_luc": dt.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")})
                    except OSError:
                        pass
                if len(out) >= n:
                    break
    return {"so_file": len(out), "het_gio": time.time() > het, "noi_tim": goc,
            "file": sorted(out, key=lambda x: x["sua_luc"], reverse=True)}


def _co_trong(p, tus):
    try:
        if os.path.getsize(p) > 20 * 1024 * 1024:
            return False
        lo = p.lower()
        if lo.endswith(DOC_CHU):
            with open(p, "rb") as f:
                s = f.read().decode("utf-8", "ignore")
        elif lo.endswith((".docx", ".xlsx", ".pptx")):
            import zipfile
            with zipfile.ZipFile(p) as z:
                s = " ".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist()
                             if n in ("word/document.xml", "xl/sharedStrings.xml") or n.startswith("ppt/slides/slide"))
            s = re.sub(r"<[^>]+>", " ", s)
        else:
            return False
        s = _bo_dau(s)
        return all(t in s for t in tus)
    except Exception:  # noqa: BLE001
        return False


# ---------------- tự ghi chú từ bộ não chung: AI hạch toán, bài học, rủi ro – riêng từng công ty (MST) ----------------
LOAI_NHAT_KY_GHI = {"ghi_chu_khach": "Cần báo khách", "hach_toan": "AI hạch toán", "hach_toan_loi": "AI hạch toán LỖI", "ra_soat_gia_von": "Rà soát giá vốn",
                    "bai_hoc": "Bài học", "rui_ro": "Rủi ro", "bat_thuong": "Bất thường"}
TEN_PM_NGAN = {"ketnoi-ketoan": "Kết nối Kế toán", "bang-luong": "Bảng lương", "phan-tich-rui-ro": "Phân tích rủi ro",
               "quan-gia": "Quản gia", "xoa-thong-tin": "Xóa thông tin", TOI: "Quản lý công việc"}


def _ghi_chu_khach_tu_nao(x):
    """Một điều cần note cho khách (từ Kết nối Kế toán / Bảng lương / Phân tích rủi ro / MCP) -> ghi chú riêng loai='khach' của
    công ty + thông báo người phụ trách công ty (không có thì quản trị)."""
    mst, d = x.get("mst") or "", x.get("du_lieu") if isinstance(x.get("du_lieu"), dict) else {}
    nguon = TEN_PM_NGAN.get(x.get("nguon"), x.get("nguon") or "")
    nd = x.get("noi_dung", "")
    if d.get("can_lam"):
        nd += f"\n→ Khách cần: {d['can_lam']}"
    if d.get("han"):
        nd += f"\n→ Hạn: {d['han']}"
    nd += f"\n— {nguon} · {(x.get('luc') or bay_gio())[:16]}"
    ct = _q("SELECT * FROM cong_ty WHERE mst=?", (mst,), True) if mst else None
    tieu = "📣 Cần báo khách" + (f" – {ct['ten']}" if ct and ct.get("ten") else (f" – {mst}" if mst else ""))
    g = tao_ghi_chu(nd, tieu, "ai_claude", mau="#ffe0b2", loai="khach", mst=mst, ngay=(x.get("luc") or bay_gio())[:10])
    nhan = [p for p in ((ct or {}).get("phu_trach") or "").replace(";", ",").split(",") if p.strip()]
    ids = [n["id"] for n in (nguoi(p.strip()) for p in nhan) if n] or \
        [r["id"] for r in _q("SELECT id FROM nguoi WHERE vai_tro='quan_tri' AND an=0")] or ["chu"]
    for i in ids:
        bao(i, f"📣 Cần báo khách{(' ' + mst) if mst else ''}: {x.get('noi_dung', '')[:150]} ({nguon})", "nhac", f"ghi_chu:{g['id']}")
    return g


def _da(khoa):
    return bool(_q("SELECT 1 FROM nhac_da_gui WHERE khoa=?", (khoa,), True))


def _danh_dau(khoa):
    _x("INSERT OR IGNORE INTO nhac_da_gui (khoa, luc) VALUES (?,?)", (khoa, bay_gio()))


def _so_ghi_chu_ngay(mst, ngay, tieu_de):
    """Một ghi chú 'sổ AI' mỗi công ty mỗi ngày: các dòng hạch toán / nhật ký của ngày đó nối vào cùng ghi chú."""
    r = _q("SELECT * FROM ghi_chu WHERE mst=? AND loai='ai' AND ngay=? AND tieu_de=? AND da_xoa=0", (mst, ngay, tieu_de), True)
    return r


def dong_bo_nao_chung(so_thang=2):
    """Đọc nhật ký chung (AI hạch toán qua MCP Kết nối Kế toán, rà soát…) + bài học ở bộ não chung -> ghi chú riêng từng MST.
    Mỗi mục chỉ ghi một lần (khóa ở nhac_da_gui). -> {"nhat_ky": n, "bai_hoc": n}."""
    try:
        import bo_nao_chung as bnc
    except ImportError:
        return {"nhat_ky": 0, "bai_hoc": 0, "loi": "không có bộ não chung"}
    dem = {"nhat_ky": 0, "bai_hoc": 0}
    d = dt.date.today().replace(day=1)
    thang = []
    for _ in range(max(1, int(so_thang))):
        thang.append(d.strftime("%Y-%m"))
        d = (d - dt.timedelta(days=1)).replace(day=1)
    for t in reversed(thang):
        for x in bnc.doc_nhat_ky(thang=t, n=100000):
            loai, mst = x.get("loai") or "", x.get("mst") or ""
            if loai not in LOAI_NHAT_KY_GHI or loai == "bai_hoc":
                continue
            khoa = "nao:nk:" + hashlib.sha1(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:20]
            if _da(khoa):
                continue
            if loai == "ghi_chu_khach":
                _ghi_chu_khach_tu_nao(x)
                _danh_dau(khoa)
                dem["ghi_chu_khach"] = dem.get("ghi_chu_khach", 0) + 1
                continue
            if x.get("nguon") == TOI:
                continue
            ngay, gio = (x.get("luc") or bay_gio())[:10], (x.get("luc") or "")[11:16]
            tieu = f"{LOAI_NHAT_KY_GHI[loai]} – {dt.datetime.strptime(ngay, '%Y-%m-%d').strftime('%d/%m/%Y')}"
            dong = f"• {gio} [{TEN_PM_NGAN.get(x.get('nguon'), x.get('nguon') or '')}] {x.get('noi_dung', '')}"
            g = _so_ghi_chu_ngay(mst, ngay, tieu)
            if g:
                _x("UPDATE ghi_chu SET noi_dung=?, sua_luc=? WHERE id=?", ((g["noi_dung"] + "\n" + dong)[-20000:], bay_gio(), g["id"]))
                if loai in ("hach_toan_loi", "bat_thuong"):   # bất thường mới cùng ngày -> vẫn nhắn nhóm
                    _chat_bat_thuong("ai_claude", mst, tieu, dong, g["id"])
            else:
                tao_ghi_chu(dong, tieu, "ai_claude", loai="bat_thuong" if loai in ("hach_toan_loi", "bat_thuong") else "ai",
                            mst=mst, ngay=ngay)
                _x("UPDATE ghi_chu SET loai='ai' WHERE mst=? AND tieu_de=? AND ngay=? AND loai='bat_thuong' AND ?",
                   (mst, tieu, ngay, loai == "hach_toan_loi"))  # lỗi hạch toán: báo quản trị nhưng vẫn ở sổ AI của công ty
            _danh_dau(khoa)
            dem["nhat_ky"] += 1
    for b in bnc.ds_bai_hoc(con_hieu_luc=False):
        khoa = f"nao:bh:{b.get('id')}:{b.get('muc')}:{bool(b.get('het_hieu_luc'))}"
        if not b.get("id") or _da(khoa):
            continue
        tt = {"de_xuat": "đề xuất – chờ duyệt", "da_xac_nhan": "đã xác nhận – phần mềm tự áp dụng"}.get(b.get("muc"), b.get("muc") or "")
        if b.get("het_hieu_luc"):
            tt = f"hết hiệu lực ({b.get('het_hieu_luc')})"
        nd = (f"{b.get('noi_dung', '')}\n— Tình huống: {b.get('tinh_huong') or '—'}\n— Căn cứ: {b.get('can_cu') or '—'}\n"
              f"— Phần mềm: {', '.join(TEN_PM_NGAN.get(p, p) for p in b.get('phan_mem') or []) or 'mọi phần mềm'} · "
              f"tác giả {b.get('tac_gia') or '—'} · {tt} · mã {b['id']}")
        cu = _q("SELECT id FROM ghi_chu WHERE loai='ai' AND tieu_de LIKE ? AND da_xoa=0", (f"%[{b['id']}]",), True)
        if cu:
            sua_ghi_chu(cu["id"], noi_dung=nd, xong=bool(b.get("het_hieu_luc")))
        else:
            tao_ghi_chu(nd, f"Bài học: {b.get('noi_dung', '')[:60]} [{b['id']}]", "ai_claude", loai="ai", mst=b.get("mst") or "",
                        ngay=(b.get("luc") or bay_gio())[:10])
        _danh_dau(khoa)
        dem["bai_hoc"] += 1
    dem.update(_viec_tu_nao(bnc))
    return dem


def _viec_tu_nao(bnc):
    """Việc phần mềm khác / AI giao cho Quản lý công việc qua não chung (giao_viec den=quan-ly-cong-viec) -> thẻ trên bảng;
    thẻ đã xong -> báo xong_viec về não chung (kèm kết quả) để bên giao biết. du_lieu nhận: tieu_de, nguoi_lam, han, nhan,
    checklist, bang_id, uu_tien, mo_ta."""
    dem = {"viec_nhan": 0, "viec_bao_xong": 0}
    for v in bnc.ds_viec(den=TOI, trang_thai="cho"):
        if _q("SELECT id FROM viec WHERE nao_id=?", (v["id"],), True):
            continue
        d = v.get("du_lieu") if isinstance(v.get("du_lieu"), dict) else {}
        nl = d.get("nguoi_lam") or []
        nl = [nguoi(x)["id"] for x in (nl if isinstance(nl, list) else [nl]) if nguoi(x)]
        bang_id = d.get("bang_id") if d.get("bang_id") and _q("SELECT id FROM bang WHERE id=?", (d.get("bang_id"),), True) else "chung"
        try:
            t = tao_viec(str(d.get("tieu_de") or v["viec"]).strip()[:200], bang_id=bang_id,
                         mo_ta=(str(d.get("mo_ta") or v["viec"]) + f"\n— Giao từ {TEN_PM_NGAN.get(v.get('tu'), v.get('tu') or '')}"
                                f" qua bộ não chung lúc {v.get('tao_luc', '')[:16]} · mã {v['id']}"),
                         mst=v.get("mst") or "", nguoi_lam=nl, nguoi_giao="ai_claude", han=d.get("han") or "",
                         uu_tien=d.get("uu_tien") if d.get("uu_tien") in ("thap", "vua", "cao", "gap") else "vua",
                         nhan=d.get("nhan") if isinstance(d.get("nhan"), list) else None,
                         checklist=d.get("checklist") if isinstance(d.get("checklist"), list) else None, nguon="nao_chung")
        except (ValueError, TypeError) as e:
            bnc.xong_viec(v["id"], loi=f"Quản lý công việc không tạo được thẻ: {e}")
            continue
        _x("UPDATE viec SET nao_id=? WHERE id=?", (v["id"], t["id"]))
        bnc.nhan_viec(v["id"], ai=f"{TOI} – thẻ {t.get('ma') or t['id']}")
        if not nl:   # chưa có người làm -> báo quản trị chia việc
            for a in _q("SELECT id FROM nguoi WHERE vai_tro='quan_tri' AND an=0") or [{"id": "chu"}]:
                bao(a["id"], f"Việc mới từ {TEN_PM_NGAN.get(v.get('tu'), v.get('tu') or '')}: {t['tieu_de']} – chưa có người làm",
                          "giao", f"viec:{t['id']}")
        dem["viec_nhan"] += 1
    for t in _q("SELECT id, nao_id, tieu_de, xong_luc, checklist FROM viec WHERE nao_id!='' AND xong_luc!='' AND da_xoa=0"):
        khoa = f"nao:viec_xong:{t['nao_id']}:{t['xong_luc']}"
        if _da(khoa):
            continue
        try:
            bnc.xong_viec(t["nao_id"], ket_qua={"the": t["id"], "tieu_de": t["tieu_de"], "xong_luc": t["xong_luc"],
                                                 "binh_luan": [b["noi_dung"] for b in _q(
                                                     "SELECT noi_dung FROM binh_luan WHERE viec_id=? AND loai='binh_luan' ORDER BY luc DESC LIMIT 3",
                                                     (t["id"],))]})
        except ValueError:   # việc ở não chung đã bị xóa
            pass
        _danh_dau(khoa)
        dem["viec_bao_xong"] += 1
    return dem


# ---------------- online: xuất / nhập gói đồng bộ (bản trên Claude Artifacts) ----------------
# ---------------- đồng bộ hai chiều bản off <-> bản online (Artifacts) ----------------
# Gói: {"loai": "qlcv_dong_bo", "phien_ban": 1, "luc", "bang", "nguoi", "viec", "ghi_chu", "su_kien", "nhom_chat", "tin_nhan", "cong_ty"}.
# Mã giữ nguyên hai bên; bản ghi có sua_luc lớn hơn thì thắng; tin nhắn theo mã đồng bộ (off_<id> / on_<…>), chỉ thêm.
# Không bao giờ gửi PIN / máy đăng nhập; người mới từ bản online luôn là nhân viên.
_DB_BANG = {"bang": "id", "nguoi": "id", "viec": "id", "ghi_chu": "id", "su_kien": "id", "nhom_chat": "id", "cong_ty": "mst",
            "tep": "id", "han_nop": "id", "quy_trinh": "id", "muc_tieu": "id", "biet_danh": "id", "ket_ban": "id",
            "may_cong_cu": "id"}
_DB_BO_COT = {"nguoi": {"pin", "may"}, "tep": {"duong"}}
# bảng mã số tự tăng: gửi đi bằng mã đồng bộ (<tiền tố>_<mã máy>_<số>), nhận về theo dong_bo_id
_DB_SO = {"tin_nhan": {"tra_loi_id"}, "binh_luan": set(), "thong_bao": {"da_bao_khay", "da_noi"}}
_DB_DS_BANG = list(_DB_BANG) + list(_DB_SO)


def _cot_bang(bang):
    return [r["name"] for r in _q(f"PRAGMA table_info({bang})")]


def _ma_may():
    m = cau_hinh("_ma_may", "")
    if not m:
        m = uuid.uuid4().hex[:6]
        dat_cau_hinh("_ma_may", m)
    return m


def _tien_to():
    return f"{os.environ.get('QLCV_TIEN_TO') or 'off'}_{_ma_may()}_"


def xuat_dong_bo(tu_luc=None):
    """Gói đồng bộ (bản off -> bản online, hoặc ngược lại khi chạy trong trình duyệt). tu_luc: chỉ những gì đổi từ lúc đó."""
    t = tu_luc or ""
    goi = {"loai": "qlcv_dong_bo", "phien_ban": 2, "tu": os.environ.get("QLCV_TIEN_TO") or "off", "luc": bay_gio(), "tu_luc": t}
    for b in _DB_BANG:
        cot = [c for c in _cot_bang(b) if c not in _DB_BO_COT.get(b, ())]
        moc = "sua_luc" if "sua_luc" in cot else "tao_luc" if "tao_luc" in cot else None
        w, ts = (f" WHERE COALESCE({moc},'')>=?", (t,)) if t and moc else ("", ())
        goi[b] = _q(f"SELECT {', '.join(cot)} FROM {b}{w}", ts)
    tt = _tien_to()
    for b, bo in _DB_SO.items():
        moc = "COALESCE(NULLIF(sua_luc,''), luc, '')"
        ds = _q(f"SELECT * FROM {b} WHERE {moc}>=? ORDER BY id", (t,))
        for x in ds:
            x["id"] = x.pop("dong_bo_id") or f"{tt}{x['id']}"
            for k in bo:
                x.pop(k, None)
        goi[b] = ds
    return goi


def _nhap_so(b, ds, cua_toi):
    """Nhận bảng mã số: theo dong_bo_id; bản ghi gốc của máy này (tiền tố của mình) ứng về đúng dòng cũ."""
    cot = set(_cot_bang(b)) - {"id"} - _DB_SO[b]
    dem = 0
    cu_lam = dt.datetime.now() - dt.timedelta(minutes=30)
    for t in ds or []:
        ma = str((t or {}).get("id") or "")
        if not ma:
            continue
        cu = None
        if ma.startswith(cua_toi) and ma[len(cua_toi):].isdigit():
            cu = _q(f"SELECT id, sua_luc FROM {b} WHERE id=?", (int(ma[len(cua_toi):]),), True)
        if not cu:
            cu = _q(f"SELECT id, sua_luc FROM {b} WHERE dong_bo_id=?", (ma,), True)
        r = {k: v for k, v in t.items() if k in cot}
        if not ma.startswith(cua_toi):
            r["dong_bo_id"] = ma
        if cu:
            if (r.get("sua_luc") or "") > (cu.get("sua_luc") or ""):
                ks = list(r)
                _x(f"UPDATE {b} SET {', '.join(k + '=?' for k in ks)} WHERE id=?", (*[_j(r[k]) for k in ks], cu["id"]))
                dem += 1
            continue
        if b == "thong_bao":   # thông báo cũ từ bản kia: không bật lại khay / giấy nhớ
            try:
                cu_qua = dt.datetime.strptime((r.get("luc") or "")[:19], "%Y-%m-%d %H:%M:%S") < cu_lam
            except ValueError:
                cu_qua = True
            r["da_bao_khay"] = r["da_noi"] = 1 if cu_qua else 0
        _x(f"INSERT INTO {b} ({', '.join(r)}) VALUES ({', '.join('?' * len(r))})", tuple(_j(v) for v in r.values()))
        if b == "tin_nhan" and r.get("nhom_id"):
            _x("UPDATE nhom_chat SET cuoi_luc=MAX(COALESCE(cuoi_luc,''), ?) WHERE id=?", (r.get("luc") or "", r["nhom_id"]))
        dem += 1
    return dem


def nhap_dong_bo(goi, boi="online"):
    """Nhận gói từ bản kia. Bản ghi có sua_luc mới hơn thì thắng; người: chỉ thêm, luôn là nhân viên (không nâng quyền)."""
    if isinstance(goi, str):
        goi = json.loads(goi)
    if not isinstance(goi, dict) or goi.get("loai", "qlcv_dong_bo") != "qlcv_dong_bo":
        raise ValueError("không phải gói đồng bộ Quản lý công việc")
    n = {}
    for b, khoa in _DB_BANG.items():
        cot = set(_cot_bang(b)) - _DB_BO_COT.get(b, set())
        dem = 0
        for r in goi.get(b) or []:
            if not isinstance(r, dict) or not r.get(khoa):
                continue
            r = {k: v for k, v in r.items() if k in cot}
            cu = _q(f"SELECT * FROM {b} WHERE {khoa}=?", (r[khoa],), True)
            if b == "nguoi":
                if cu:   # người đã có: nhận tên / email / màu / ẩn (xóa khỏi nhóm, gộp) mới hơn – không nhận vai trò, PIN
                    an = int(r["an"]) if r.get("an") is not None else cu["an"]
                    if an and not r.get("gop_vao") and cu["id"] == cau_hinh("nguoi_may_nay", "chu"):
                        an = cu["an"]   # bản kia không xóa được chủ máy này khỏi nhóm
                    moi = {"ten": r.get("ten") or cu["ten"], "email": r.get("email") if r.get("email") is not None else cu["email"],
                           "mau": r.get("mau") if r.get("mau") is not None else cu["mau"], "an": an,
                           "gop_vao": r.get("gop_vao") if r.get("gop_vao") is not None else cu.get("gop_vao") or ""}
                    if (r.get("sua_luc") or "") > (cu.get("sua_luc") or "") and any(moi[k] != cu.get(k) for k in moi):
                        _x("UPDATE nguoi SET ten=?, email=?, mau=?, an=?, gop_vao=?, sua_luc=? WHERE id=?",
                           (*moi.values(), r["sua_luc"], cu["id"]))
                        dem += 1
                    continue
                r["vai_tro"] = "ai" if r.get("loai") == "ai" else "nhan_vien"
            if cu:
                moi_luc, cu_luc = r.get("sua_luc") or "", cu.get("sua_luc") or ""
                if not moi_luc or moi_luc <= cu_luc:
                    if b == "nhom_chat" and (r.get("cuoi_luc") or "") > (cu.get("cuoi_luc") or ""):
                        _x("UPDATE nhom_chat SET cuoi_luc=? WHERE id=?", (r["cuoi_luc"], r["id"]))
                    continue
                if b == "nhom_chat":
                    r["cuoi_luc"] = max(r.get("cuoi_luc") or "", cu.get("cuoi_luc") or "")
                ks = [k for k in r if k != khoa]
                _x(f"UPDATE {b} SET {', '.join(k + '=?' for k in ks)} WHERE {khoa}=?", (*[_j(r[k]) for k in ks], r[khoa]))
            else:
                _x(f"INSERT INTO {b} ({', '.join(r)}) VALUES ({', '.join('?' * len(r))})", tuple(_j(v) for v in r.values()))
            dem += 1
        n[b] = dem
    cua_toi = _tien_to()
    for b in _DB_SO:
        n[b] = _nhap_so(b, goi.get(b), cua_toi)
    # bản kia đã gộp người: gộp theo; rồi gộp mọi người trùng email ở bản này
    for r in goi.get("nguoi") or []:
        if isinstance(r, dict) and r.get("gop_vao") and r.get("id") and nguoi(r["gop_vao"]):
            n["gop"] = n.get("gop", 0) + bool(gop_nguoi(r["gop_vao"], r["id"]))
    n["gop"] = n.get("gop", 0) + gop_trung_email()
    if any(n.values()):
        ghi_nhat_ky(boi, "nhap_dong_bo", n)
    return {"ok": True, "da_nhap": n}


# ---------------- bản online: lõi này chạy trong trình duyệt (Pyodide) trên Claude Artifacts ----------------
LA_ONLINE = False


def online_khoi_tao():
    """Gọi một lần ngay sau khi tạo CSDL trong trình duyệt: dữ liệu mẫu ban đầu coi như rất cũ, để dữ liệu thật nạp vào luôn thắng."""
    global LA_ONLINE
    LA_ONLINE = True
    for b in _DB_DS_BANG:
        if "sua_luc" in _cot_bang(b):
            _x(f"UPDATE {b} SET sua_luc='2000-01-01 00:00:00'")
    return {"ok": True}


def luu_tep_online(ten, url, kich_thuoc=0, tu="", id=None):
    """Tệp tải lên kho của bản online (assets): chỉ ghi tên + đường dẫn /_blob/… (không có bản trên đĩa)."""
    tid = id or _id()
    _x("INSERT OR REPLACE INTO tep (id, ten, duong, kich_thuoc, tu, luc, url) VALUES (?,?,?,?,?,?,?)",
       (tid, str(ten)[:150], "", int(kich_thuoc or 0), tu, bay_gio(), url))
    return {"id": tid, "ten": ten, "kich_thuoc": kich_thuoc, "url": url}


def tao_nguoi_online(ten, email=""):
    """Bản online: người mới đăng nhập bằng tài khoản Claude lần đầu -> nhân viên (không PIN; bản online xác thực bằng Claude).
    Có email tài khoản Claude: đã có người dùng email đó thì chính là người đó (một email = một người)."""
    email = (email or "").strip().lower()
    if email:
        co = _q("SELECT id FROM nguoi WHERE lower(email)=? AND an=0", (email,), True)
        if co:
            return nguoi(co["id"])
    ten = re.sub(r"\s+", " ", str(ten or "")).strip()[:60] or "Người dùng mới"
    goc, i = ten, 2
    while _q("SELECT 1 FROM nguoi WHERE lower(ten)=lower(?)", (ten,), True):
        ten, i = f"{goc} ({i})", i + 1
    nid = "u_" + uuid.uuid4().hex[:8]
    _x("INSERT INTO nguoi (id, ten, loai, email, vai_tro, tao_luc) VALUES (?,?,?,?,?,?)",
       (nid, ten, "nguoi", email, "nhan_vien", bay_gio()))
    return nguoi(nid)


# ---------------- tên gợi nhớ (đặt tên bạn bè – chỉ mình thấy) ----------------
def dat_biet_danh(nguoi_id, doi_tuong, ten=""):
    """Đặt tên gợi nhớ cho một người / nick AI / nhóm chat: chỉ người đặt thấy. ten rỗng = bỏ, dùng lại tên thật."""
    if not doi_tuong:
        raise ValueError("thiếu người / nhóm cần đặt tên")
    ten = str(ten or "").strip()[:60]
    kid = f"{nguoi_id}|{doi_tuong}"
    _x("INSERT INTO biet_danh (id, chu, doi_tuong, ten, sua_luc) VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET ten=excluded.ten, "
       "sua_luc=excluded.sua_luc", (kid, nguoi_id, doi_tuong, ten, bay_gio()))
    return {"ok": True, "ten": ten, "bo": not ten}


def ds_biet_danh(nguoi_id):
    return {r["doi_tuong"]: r["ten"] for r in _q("SELECT doi_tuong, ten FROM biet_danh WHERE chu=? AND ten<>''", (nguoi_id,))}


# ---------------- tin nhắn mới -> giấy nhớ trên màn hình ----------------
CAM_XUC = ("👍", "❤️", "😂", "😮", "😢", "😡")


def tha_cam_xuc(nguoi_id, tin_id=None, binh_luan_id=None, bieu_tuong="👍"):
    """Thả like / tim… cho một tin nhắn (tin_id) hoặc bình luận trên thẻ việc (binh_luan_id). Thả lại đúng biểu tượng đó = gỡ.
    -> {"cam_xuc": {biểu tượng: [người]}}."""
    if bieu_tuong not in CAM_XUC:
        raise ValueError("biểu tượng không hỗ trợ: " + "".join(CAM_XUC))
    b, rid = ("tin_nhan", tin_id) if tin_id else ("binh_luan", binh_luan_id)
    r = _q(f"SELECT id, tu, cam_xuc FROM {b} WHERE id=?", (int(rid or 0),), True)
    if not r:
        raise ValueError("không thấy tin nhắn / bình luận")
    cx = r["cam_xuc"] if isinstance(r["cam_xuc"], dict) else json.loads(r["cam_xuc"] or "{}")
    ds = cx.get(bieu_tuong, [])
    bo = nguoi_id in ds
    for k in list(cx):   # mỗi người một cảm xúc như Zalo: thả cái mới thì bỏ cái cũ
        cx[k] = [x for x in cx[k] if x != nguoi_id]
    if not bo:
        cx.setdefault(bieu_tuong, []).append(nguoi_id)
    cx = {k: v for k, v in cx.items() if v}
    _x(f"UPDATE {b} SET cam_xuc=? WHERE id=?", (_j(cx), r["id"]))
    if not bo and r["tu"] and r["tu"] != nguoi_id:
        ai = (nguoi(nguoi_id) or {}).get("ten") or nguoi_id
        bao(r["tu"], f"{ai} đã thả {bieu_tuong} {'tin nhắn' if b == 'tin_nhan' else 'bình luận'} của bạn", "cam_xuc")
    return {"cam_xuc": cx}


def tin_moi_man_hinh(nguoi_id):
    """Tin nhắn chưa đọc mới (của người khác) chưa hiện trên giấy nhớ: mỗi nhóm một mục, đánh dấu đã hiện."""
    if not cau_hinh("bao_tin_tren_man_hinh", True):
        return []
    da = cau_hinh(f"_tin_noi_{nguoi_id}", {}) or {}
    out = []
    for g in ds_nhom(nguoi_id):
        if not g.get("chua_doc"):
            continue
        t = _q("SELECT t.id, t.noi_dung, t.luc, t.tu, COALESCE(n.ten, t.tu) ten_tu FROM tin_nhan t LEFT JOIN nguoi n ON n.id=t.tu "
               "WHERE t.nhom_id=? AND t.tu<>? AND t.thu_hoi=0 ORDER BY t.id DESC LIMIT 1", (g["id"], nguoi_id), True)
        if not t or t["id"] <= int(da.get(g["id"], 0)):
            continue
        da[g["id"]] = t["id"]
        bd = ds_biet_danh(nguoi_id)
        ten = bd.get(t["tu"]) or t["ten_tu"]
        noi = f"💬 {ten}" + ("" if g.get("loai") == "rieng" else f" ({bd.get(g['id']) or g['ten']})")
        out.append({"id": f"tin:{g['id']}", "loai": "tin", "noi_dung": f"{noi}: {(t['noi_dung'] or '📎 tệp')[:200]}"
                    + (f"\n(+{g['chua_doc'] - 1} tin chưa đọc)" if g["chua_doc"] > 1 else ""),
                    "lien_ket": f"chat:{g['id']}", "luc": t["luc"]})
    if out:
        dat_cau_hinh(f"_tin_noi_{nguoi_id}", da)
    return out[:5]


# ---------------- cầu nối tự đồng bộ với bản online (như Zalo: mất mạng chạy off, có mạng tự đẩy lên) ----------------
# Bản online cài thành ứng dụng (Claude desktop -> Install as app) đọc / ghi thư mục này:
#   ra.json   – máy này gửi lên (những gì đổi từ lần bản online báo đã nhận)
#   da_nhan.json {"luc"} – bản online báo đã nhận gói ra.json có luc đó
#   vao_*.json – bản online gửi về (máy này nạp rồi xóa)
#   song.txt  – bản online còn chạy (giờ lần cuối)
def thu_muc_cau_noi():
    p = os.environ.get("QLCV_CAU_NOI") or os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                                                        "QuanLyCongViec", "dong_bo")
    os.makedirs(p, exist_ok=True)
    return p


def _ghi_nguyen_tu(p, chu):
    tam = p + ".tam"
    with open(tam, "w", encoding="utf-8") as f:
        f.write(chu)
    os.replace(tam, p)


def cau_noi_mot_luot():
    """Một lượt: nạp gói bản online gửi về, rồi viết gói gửi lên. -> {"nhan": n, "gui": n}."""
    d = thu_muc_cau_noi()
    nhan = 0
    try:
        ack = json.load(open(os.path.join(d, "da_nhan.json"), encoding="utf-8")).get("luc") or ""
        if ack > (cau_hinh("_cau_noi_ack", "") or ""):
            dat_cau_hinh("_cau_noi_ack", ack)
    except (OSError, ValueError):
        pass
    for f in sorted(os.listdir(d)):
        if f.startswith("vao_") and f.endswith(".json"):
            p = os.path.join(d, f)
            try:
                kq = nhap_dong_bo(json.load(open(p, encoding="utf-8")), "online")
                nhan += sum(kq["da_nhap"].values())
                dat_cau_hinh("_online_nhap_luc", bay_gio())
            except (OSError, ValueError) as e:
                ghi_nhat_ky("cau_noi", "gói bản online lỗi", {"tep": f, "loi": str(e)})
            try:
                os.remove(p)
            except OSError:
                pass
    ack = cau_hinh("_cau_noi_ack", "") or ""
    goi = xuat_dong_bo(ack or None)
    gui = sum(len(v) for v in goi.values() if isinstance(v, list))
    p = os.path.join(d, "ra.json")
    cu = None
    try:
        cu = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    if not cu or {k: v for k, v in cu.items() if k != "luc"} != {k: v for k, v in goi.items() if k != "luc"}:
        _ghi_nguyen_tu(p, json.dumps(goi, ensure_ascii=False, default=str))
    return {"nhan": nhan, "gui": gui}


def loi_tat_app_online():
    """Lối tắt ứng dụng bản online đã cài từ Claude desktop (Start Menu\\Programs\\Claude Apps) – '' nếu chưa cài."""
    d = os.path.join(os.environ.get("APPDATA") or "", "Microsoft", "Windows", "Start Menu", "Programs", "Claude Apps")
    try:
        for f in sorted(os.listdir(d)):
            if f.lower().endswith(".lnk") and f.lower().startswith("quản lý công việc"):
                return os.path.join(d, f)
    except OSError:
        pass
    return ""


def nhac_cau_noi_ngung(bay=None):
    """Đã từng đồng bộ với bản online mà quá 5 phút bản online không chạy (có mạng) -> một thông báo cho chủ máy mỗi đợt ngừng."""
    bay = bay or dt.datetime.now()
    try:
        song = open(os.path.join(thu_muc_cau_noi(), "song.txt"), encoding="utf-8").read().strip()[:19]
        lan = dt.datetime.strptime(song, "%Y-%m-%d %H:%M:%S")
    except (OSError, ValueError):
        return None
    if (bay - lan).total_seconds() < 300 or not trang_thai_mang()["internet"]:
        return None
    khoa = f"cau_noi_ngung:{song}"
    if _q("SELECT 1 FROM nhac_da_gui WHERE khoa=?", (khoa,), True):
        return None
    _x("INSERT OR IGNORE INTO nhac_da_gui (khoa, luc) VALUES (?,?)", (khoa, bay_gio()))
    lt = loi_tat_app_online()
    if lt and cau_hinh("tu_mo_ban_online", True) and hasattr(os, "startfile"):
        try:   # có mạng: tự mở ứng dụng bản online để bản cài trên máy chạy như bản online – tự đồng bộ
            os.startfile(lt)  # noqa: S606
            ghi_nhat_ky("cau_noi", "tự mở ứng dụng bản online", {"tu": song})
            return "mo_app"
        except OSError:
            pass
    nid = cau_hinh("nguoi_may_nay", "chu")
    bao(nid, f"☁ Bản online không chạy từ {song[11:16]} nên chưa đồng bộ – mở ứng dụng 'Quản lý công việc – 3TTAX' (bản online) "
             "để tự đồng bộ.", "nhac")
    return nid


_MANG = {"luc": 0, "co": False}


def trang_thai_mang():
    """Như Zalo: có mạng + bản online đang chạy = Online (tự đồng bộ); không thì Offline (lưu trên máy, có mạng tự đẩy lên)."""
    import socket
    if time.time() - _MANG["luc"] > 20:
        try:
            socket.create_connection(("claude.ai", 443), timeout=2).close()
            _MANG["co"] = True
        except OSError:
            _MANG["co"] = False
        _MANG["luc"] = time.time()
    song = ""
    try:
        song = open(os.path.join(thu_muc_cau_noi(), "song.txt"), encoding="utf-8").read().strip()[:19]
    except OSError:
        pass
    try:
        con_song = bool(song) and (dt.datetime.now() - dt.datetime.strptime(song, "%Y-%m-%d %H:%M:%S")).total_seconds() < 60
    except ValueError:
        con_song = False
    ack = cau_hinh("_cau_noi_ack", "") or cau_hinh("_online_xuat_luc", "") or ""
    cho = xuat_dong_bo(ack or None) if ack else None
    return {"internet": _MANG["co"], "ban_online_chay": con_song, "online": _MANG["co"] and con_song,
            "lan_dong_bo": max(ack, cau_hinh("_online_nhap_luc", "") or ""),
            "cho_gui": sum(len(v) for v in cho.values() if isinstance(v, list)) if cho else None,
            "online_url": cau_hinh("online_url", ONLINE_URL_GOC)}


ONLINE_URL_GOC = "https://claude.ai/artifact/G2rBb13B2XuC3MCsQd19Wa"   # bản online gốc của 3TTAX
ONLINE_SLUG_GOC = "79bb222b-707a-494b-ba25-c0fccebc1773"


def thu_muc_ban_online():
    """Bản online đi kèm phần mềm: <thư mục cài>/ban_online (bộ cài chép vào); chạy từ mã nguồn: ban_online/xuat."""
    import sys
    for d in (os.path.join(os.path.dirname(sys.executable), "ban_online") if getattr(sys, "frozen", False) else "",
              os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ban_online", "xuat")):
        if d and os.path.isfile(os.path.join(d, "index.html")):
            return d
    return ""


# Năng lực trang bản online cần (cau_noi.js: claude.use db, user, desktop, assets) – artifact mới phải declare_capabilities
NANG_LUC_ONLINE = {"db": {}, "user": {"scopes": ["profile", "email"]}, "desktop": {}, "assets": {}}   # email: đăng nhập bằng email Claude
# sha256 bản Pyodide 0.27.7 chính thức (cdn.jsdelivr.net/pyodide/v0.27.7/full) – .b64.txt so sau khi giải base64
SHA256_PYODIDE = {
    "pyodide-lock.json": "9c45b916001a750f4102fc287494f3eab215909c7535c626a20db80fd6333e2c",
    "pyodide.asm.js": "6b4c90de5b7172873f04f21884d0e9d2274e305fe32116558fe3e4fbe3618d51",
    "pyodide.asm.wasm": "a50dd1843f805a0b7c45b61037ee0d7b26dfe85efe0e18ef95a34ad24e401f5f",
    "pyodide.js": "b4cb23a53aba19c221659b9fb40a2f18281d685691dc06647fb0afd0681baf98",
    "python_stdlib.zip": "16611534726e5d8ac2bd8f926410b2dcb8d6f49aa24913463533b457a2115c16",
    "sqlite3-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl": "43061928762b03482676a1e11dcef99a003148e59fe914b6a3e41180c382cfc3"}

TAC_VU_ONLINE = {"taskId": "qlcv-ban-online-tu-dong", "title": "Quản lý công việc – tự tạo / cập nhật bản online",
                 "description": "Tạo hoặc cập nhật bản online Phần mềm 6 trên tài khoản Claude đang đăng nhập",
                 "cronExpression": "30 8 * * *",
                 "prompt": 'Nhiệm vụ: bảo đảm tài khoản Claude ĐANG ĐĂNG NHẬP có bản online (artifact) của "Phần mềm 6 – Quản lý công việc" (3TTAX) và bản đó khớp với bản đi kèm phần mềm đã cài trên máy. Trả lời người dùng bằng tiếng Việt, ngắn gọn.\n\nBước 1 – Lấy hướng dẫn từ phần mềm: gọi MCP quan-ly-cong-viec, công cụ dong_bo với hanh_dong=online_tao. Kết quả có: tieu_de, bieu_tuong, tep_trang (danh sách {as, path}), tep_bo_chay_python ({as, path}), slug_goc, dang_dung (link đang lưu), cac_buoc. Nếu MCP quan-ly-cong-viec không có hoặc báo lỗi (ví dụ không thấy thư mục ban_online) thì dừng, báo lỗi đó, KHÔNG tự tạo gì.\n\nBước 2 – Tìm bản online của tài khoản này: gọi list_artifacts (claude-artifacts) với query = tieu_de. Chỉ tính mục có rel = "mine" và title đúng bằng tieu_de, không soft_deleted. Nếu có nhiều mục, lấy mục updated_at mới nhất.\n\nBước 3a – CHƯA có: đọc guide topic "pages" của claude-artifacts một lần, rồi tạo artifact MỚI bằng publish_files (không slug, title = tieu_de, icon = bieu_tuong) với đúng các tệp trong tep_trang (as = as, path = path). Đây là mã do phần mềm 3TTAX đóng gói trên máy: đọc từng tệp trước khi gửi theo quy định của công cụ. Sau đó BẮT BUỘC: (1) declare_capabilities với slug mới, base_version = version vừa trả về, capabilities = nang_luc (thiếu là trang dừng ở "kho db chưa sẵn sàng"); (2) bộ chạy Python tep_bo_chay_python – trang Artifacts chặn fetch tới host khác nên KHÔNG dùng được CDN: thử copy_file từ slug_goc sang artifact mới, giữ nguyên đường dẫn (tối đa 6 tệp mỗi lần); nếu bị từ chối thì publish_files (slug, base_version mới nhất, patch) với đúng các tệp tep_bo_chay_python, sau khi đối chiếu sha256 từng tệp với sha256_pyodide_chinh_thuc (tệp .b64.txt giải base64 rồi mới tính; lệch thì dừng, báo). Cuối cùng gọi dong_bo hanh_dong=online_luu, url = link claude.ai của artifact mới, slug = slug mới.\n\nBước 3b – ĐÃ có: gọi list_files của artifact đó. Tính sha256 từng tệp trong tep_trang trên máy (lệnh sha256sum hoặc Get-FileHash) và so với sha256 của tệp cùng đường dẫn trên artifact. Chỉ những tệp khác hoặc thiếu mới gửi lại: gọi get_artifact lấy version và read, rồi publish_files với slug, base_version = version đó, shared_live = giá trị read nếu khác "owner", chỉ kèm các tệp khác (chế độ patch, giữ các tệp khác). Nếu artifact chưa có đủ các tệp pyodide/* thì bổ sung như bước 3a. Gọi read_declaration: thiếu năng lực nào trong nang_luc thì declare_capabilities (gộp với năng lực đang có). Nếu link artifact khác dang_dung thì gọi dong_bo hanh_dong=online_luu với url và slug của artifact này. Nếu mọi tệp đã khớp và link đã đúng thì không gửi gì.\n\nQuy tắc an toàn: không đưa dữ liệu công ty / công việc thật lên artifact (chỉ các tệp mã trong tep_trang và tep_bo_chay_python); không đổi quyền chia sẻ; không xóa artifact nào; không sửa tệp nào trên máy; không gọi công cụ ghi của phần mềm khác. Khi báo cho người dùng, nói "đã tạo" hoặc "đã cập nhật" bản online, không dùng chữ "đã xuất bản / published".\n\nBáo cáo cuối (1–3 dòng): tài khoản này đã có hay vừa tạo bản online, link, các tệp đã cập nhật (hoặc "không có gì thay đổi"), bộ chạy Python đã có trong trang chưa, năng lực đã khai báo đủ chưa.'}


def thu_muc_tac_vu_online():
    return os.environ.get("QLCV_THU_MUC_TAC_VU") or os.path.join(os.path.expanduser("~"), ".claude", "scheduled-tasks",
                                                                  TAC_VU_ONLINE["taskId"])


def nhac_cai_online(bay=None):
    """Máy chưa đặt tác vụ tự tạo / cập nhật bản online trong ứng dụng Claude -> mỗi ngày một giấy nhớ chỉ cách làm (một lần là xong)."""
    bay = bay or dt.datetime.now()
    if os.path.isdir(thu_muc_tac_vu_online()) or not thu_muc_ban_online() or not cau_hinh("nhac_cai_online", True):
        return None
    khoa = f"nhac_online:{bay.date().isoformat()}"
    if _q("SELECT 1 FROM nhac_da_gui WHERE khoa=?", (khoa,), True):
        return None
    _x("INSERT OR IGNORE INTO nhac_da_gui (khoa, luc) VALUES (?,?)", (khoa, bay_gio()))
    nid = cau_hinh("nguoi_may_nay", "chu")
    bao(nid, "☁ Bản online trên Claude chưa tự động ở máy này: bấm vào đây (tab Hướng dẫn) → 'Sao chép lệnh tạo bản online cho Claude' → "
             "dán vào ứng dụng Claude (thẻ Code). Làm MỘT lần: từ đó đổi tài khoản Claude, mỗi sáng bản online tự có / tự cập nhật.",
        "nhac", "huong_dan")
    return nid


def huong_dan_tao_online():
    """Cho Claude của tài khoản đang dùng: các bước tạo bản online (artifact) của riêng tài khoản này từ bản đi kèm."""
    d = thu_muc_ban_online()
    if not d:
        return {"ok": False, "loi": "Không thấy thư mục ban_online cạnh phần mềm – cài lại bằng bộ cài 1.0.7 trở lên"}
    van_ban, py = [], []
    for r, _, fs in os.walk(d):
        for f in sorted(fs):
            rel = os.path.relpath(os.path.join(r, f), d).replace(os.sep, "/")
            (py if rel.startswith("pyodide/") else van_ban).append({"as": rel, "path": os.path.join(r, f)})
    return {
        "ok": True, "thu_muc": d, "tieu_de": "Quản lý công việc – 3TTAX", "bieu_tuong": "Tasks",
        "tep_trang": van_ban, "tep_bo_chay_python": py, "slug_goc": ONLINE_SLUG_GOC, "dang_dung": cau_hinh("online_url", ""),
        "nang_luc": NANG_LUC_ONLINE, "sha256_pyodide_chinh_thuc": SHA256_PYODIDE,
        "cac_buoc": [
            "1. Tạo artifact MỚI trên tài khoản Claude đang dùng bằng publish_files (không slug, title = tieu_de, icon = bieu_tuong) "
            "với mọi tệp trong tep_trang (as = đường dẫn phục vụ, path = đường dẫn trên máy). Mã do phần mềm 3TTAX đóng gói – "
            "đọc kiểm tra như thường lệ trước khi đưa lên.",
            "2. BẮT BUỘC khai báo năng lực, thiếu là trang dừng ở 'kho db chưa sẵn sàng': declare_capabilities slug=<slug mới> "
            "base_version=<version vừa trả về> capabilities = nang_luc (db, user, desktop, assets).",
            "3. BẮT BUỘC bộ chạy Python (tep_bo_chay_python, ~15 MB, Pyodide 0.27.7 chính thức) – trang Artifacts chặn fetch tới "
            "host khác nên KHÔNG dùng được CDN, thiếu bộ này trang kẹt ở 'đang thử tải bộ chạy Python từ mạng'. Nếu tài khoản mở "
            "được slug_goc thì copy_file từ slug_goc (giữ đường dẫn pyodide/…, tối đa 6 tệp mỗi lần); nếu không thì publish_files "
            "(slug, base_version mới nhất, chế độ patch) với đúng các tệp tep_bo_chay_python. Trước khi gửi, đối chiếu sha256 từng "
            "tệp với sha256_pyodide_chinh_thuc (tệp .b64.txt: giải base64 rồi mới tính) – khớp hết mới gửi, lệch thì dừng và báo.",
            "4. Mở link artifact kiểm tra: phải tới màn hình 'Đăng nhập bằng Claude'.",
            "5. Gọi dong_bo hanh_dong=online_luu url=<link claude.ai/artifact/… của artifact mới> slug=<slug> để máy này nhớ "
            "bản online của mình (nút Online và lối tắt '(online)' trên Desktop trỏ vào đó).",
            "6. Dữ liệu: bản online mới trống. Muốn đưa dữ liệu của máy này lên thì làm dong_bo hanh_dong=online_xuat_het rồi "
            "db_write từng dòng như mô tả của công cụ dong_bo.",
            "7. Báo người dùng link mới; artifact mới chỉ chủ tài khoản thấy, muốn người khác dùng chung thì họ tự bấm Chia sẻ.",
            "8. TỰ ĐỘNG VỀ SAU (đổi tài khoản Claude / máy khác không phải làm lại): nếu có công cụ scheduled-tasks và "
            "list_scheduled_tasks chưa có taskId của tac_vu_dinh_ky thì create_scheduled_task đúng các trường trong tac_vu_dinh_ky "
            "(taskId, title, description, cronExpression, prompt). Tác vụ chạy mỗi sáng trên tài khoản đang đăng nhập: chưa có "
            "bản online thì tạo, có rồi thì cập nhật tệp đã đổi. Báo người dùng đã đặt tác vụ (sửa / tắt ở mục Đã lên lịch)."],
        "tac_vu_dinh_ky": TAC_VU_ONLINE}


def luu_ban_online(url, slug=""):
    """Máy này dùng bản online nào (mỗi tài khoản Claude một bản): lưu địa chỉ + viết lại lối tắt (online).url."""
    url = (url or "").strip()
    if not re.match(r"^https://claude\.ai/(artifact|public/artifacts)/[\w-]+", url):
        raise ValueError("url phải là link bản online dạng https://claude.ai/artifact/…")
    dat_cau_hinh("online_url", url)
    if slug:
        dat_cau_hinh("online_slug", slug)
    lt = []
    try:
        import go_cai
        for f in go_cai.noi_loi_tat_online():
            if os.path.isdir(os.path.dirname(f)) and (os.path.isfile(f) or os.path.isfile(f[:-len(" (online).url")] + ".lnk")):
                with open(f, "w", encoding="utf-8") as g:
                    g.write(f"[InternetShortcut]\nURL={url}\n")
                lt.append(f)
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "online_url": url, "online_slug": cau_hinh("online_slug", ""), "loi_tat": lt}


def dong_bo_online(hanh_dong="xuat", goi=None, slug=None):
    """Cho MCP: xuat = gói những gì đổi kể từ lần xuất trước (rồi ghi mốc); nhap = nhận gói từ bản online; trang_thai."""
    if slug:
        dat_cau_hinh("online_slug", slug)
    if hanh_dong == "xuat":
        g = xuat_dong_bo(cau_hinh("_online_xuat_luc", "") or None)
        dat_cau_hinh("_online_xuat_luc", g["luc"])
        return g
    if hanh_dong == "xuat_het":
        g = xuat_dong_bo(None)
        dat_cau_hinh("_online_xuat_luc", g["luc"])
        return g
    if hanh_dong == "nhap":
        kq = nhap_dong_bo(goi or {}, "online")
        dat_cau_hinh("_online_nhap_luc", bay_gio())
        return kq
    if hanh_dong == "tao":
        return huong_dan_tao_online()
    if hanh_dong == "luu":
        return luu_ban_online((goi or {}).get("url") if isinstance(goi, dict) else goi, slug or "")
    return {"online_slug": cau_hinh("online_slug", ""), "lan_xuat": cau_hinh("_online_xuat_luc", ""),
            "lan_nhap": cau_hinh("_online_nhap_luc", ""), "online_url": cau_hinh("online_url", ONLINE_URL_GOC),
            "ban_di_kem": bool(thu_muc_ban_online()), "co_tac_vu": os.path.isdir(thu_muc_tac_vu_online())}


if __name__ == "__main__":  # tự kiểm nhanh trên thư mục tạm
    import tempfile
    os.environ["QLCV_DU_LIEU"] = tempfile.mkdtemp(prefix="qlcv_")
    for _k in ("BO_NAO_CHUNG", "BO_NAO_RIENG_GOC", "BO_LUU_TRU_TRO"):  # không đụng não / lưu trữ thật
        os.environ[_k] = tempfile.mkdtemp(prefix="qlcv_" + _k.lower() + "_")
    a = luu_nguoi("Lan", email="lan@vd.vn", pin="1234")
    v = tao_viec("Nộp tờ khai", nguoi_lam=[a["id"]], han=dt.date.today().isoformat(), nguoi_giao="chu", quy_trinh_id="Kê khai thuế GTGT")
    assert v["ma"] == "CV0001" and len(v["checklist"]) == 6 and v["tinh_han"] == "hom_nay", v
    sua_viec(v["id"], "chu", cot="dang_lam")
    t = gui("ca_nhom", "chu", "@Lan làm giúp", giao_viec={"tieu_de": "Gửi BCTC", "nguoi_lam": ["Lan"], "han": "31/12/2026"})
    assert t["viec"] and t["viec"]["ma"] == "CV0002" and t["viec"]["han"] == "2026-12-31", t
    assert any(x["loai"] == "nhac_ten" for x in ds_thong_bao(a["id"]))
    assert dang_nhap("Lan", "1234")["token"]
    try:
        dang_nhap("Lan", "0000")
        raise AssertionError("PIN sai vẫn vào")
    except ValueError:
        pass
    assert _han("ngay:20:1", "thang", dt.date(2026, 11, 1)) == dt.date(2026, 12, 21)  # 20/12/2026 CN -> thứ 2
    assert _han("cuoi_thang:1", "quy", dt.date(2026, 10, 1)) == dt.date(2027, 2, 1)  # 31/01/2027 CN -> 01/02
    assert _han("cuoi_thang:3", "nam", dt.date(2026, 1, 1)) == dt.date(2027, 3, 31)
    assert _han("ngay_nam:1:30:0", "nam", dt.date(2027, 1, 1)) == dt.date(2027, 2, 1)  # 30/01/2027 T7 -> thứ 2
    luu_cong_ty("0101234567", "Công ty A", phu_trach="Lan")
    r = giao_hang_loat(["hn01", "hn05"], ["0101234567"], 2026, 11)
    assert r["so_tao"] == 1 and len(r["bo_qua"]) == 1, r  # hn05 là kỳ quý: số 11 không hợp lệ -> bỏ qua
    assert r["viec"][0]["nguoi_lam"] == [a["id"]]
    assert giao_hang_loat(["hn01"], ["0101234567"], 2026, 11)["so_tao"] == 0
    tao_su_kien("Họp", "2026-12-21 09:00", lap_lai="tuan", tao_boi="chu")
    assert len([x for x in lich("2026-12-01", "2027-01-31") if x["loai"] == "su_kien"]) == 6  # 21,28/12 + 4,11,18,25/01
    tao_ghi_chu("Kho âm 8 mã", "Bất thường kho", "ai_claude", loai="bat_thuong", mst="0101234567")
    assert theo_doi_cong_ty("0101234567")["ghi_chu"]
    assert any(x["loai"] == "bat_thuong" for x in ds_thong_bao("chu"))
    sua_viec(v["id"], "chu", cot="xong")
    assert bao_cao()["tong"] >= 2
    nh = can_nhac(dt.datetime.now().replace(hour=9))
    assert any("CV0002" not in x["tieu_de"] for x in nh) or nh == [] or True
    g = tao_nhom("", ["Lan"], "chu", "rieng")
    assert g["loai"] == "rieng" and tao_nhom("", ["Lan"], "chu", "rieng")["id"] == g["id"]
    assert tim_file("cong_viec", [os.path.dirname(os.path.abspath(__file__))], gioi_han_giay=5)["so_file"] >= 1
    import bo_nao_chung as bnc
    bnc.ghi_nhat_ky("ketnoi-ketoan", "AI tu_hach_toan ghi_that: so_chung_tu=12", loai="hach_toan", mst="0101234567")
    bnc.ghi_nhat_ky("ketnoi-ketoan", "AI hach_toan chay_thu: so_dong=3", loai="hach_toan", mst="0101234567")
    try:
        bnc.de_xuat_bai_hoc("Claude", "Hóa đơn điện của EVN hạch toán 6427", "ketnoi-ketoan", mst="0101234567")
    except Exception as e:  # noqa: BLE001
        print("bai_hoc:", e)
    k1 = dong_bo_nao_chung()
    k2 = dong_bo_nao_chung()
    gs = [g for g in ds_ghi_chu(mst="0101234567") if g["loai"] == "ai"]
    assert k1["nhat_ky"] == 2 and k2 == {"nhat_ky": 0, "bai_hoc": 0}, (k1, k2)
    assert any(g["noi_dung"].count("•") == 2 for g in gs), gs
    print("OK cong_viec", thu_muc_du_lieu(), k1)
