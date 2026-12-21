# -*- coding: utf-8 -*-
"""Tự cập nhật Phần mềm Quản lý công việc (cùng cách với Quản gia / Phân tích rủi ro).

Chủ phần mềm: build bộ cài -> py -3 C:\\QuanGia\\cong_cu\\dang_cap_nhat.py quan-ly-cong-viec CaiDat_QuanLyCongViec_X.Y.Z.exe
--nguon <nguồn chung> --khoa <khóa riêng> -> <nguồn>\\quan-ly-cong-viec\\cap_nhat.json (phiên bản, sha256, kích thước, tên bộ cài,
CHỮ KÝ Ed25519) + bộ cài nằm cạnh.
Phần mềm: lấy nguồn chung trong não chung (Quản gia đặt – tab Cập nhật) hoặc link truyền vào (thư mục / file / https / Google
Drive) -> kiểm chữ ký bằng KHÓA CÔNG KHAI của chủ phần mềm -> tải bộ cài -> kiểm kích thước + sha256 -> cài im lặng vào đúng thư mục
đang cài. Không có chữ ký đúng thì KHÔNG cài. Không lưu link cập nhật trên máy (nguồn lấy ở não chung)."""
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

SAN_PHAM = "QLCV1-CAPNHAT"
# Khóa công khai bản quyền của chủ phần mềm – giống cap_nhat.KHOA_CONG_KHAI của Quản gia
KHOA_CONG_KHAI = "d69c9ecd0fac95dda8875d2e9a6c9a12fd22ffe4927beb11e9ad0a27fe3efe82"
TEN_FILE = "cap_nhat.json"
TEN_PM = "quan-ly-cong-viec"


def _pb():
    import mcp_server
    return mcp_server.PHIEN_BAN


def link_tai(url):
    """Link chia sẻ Google Drive (…/file/d/<ID>/view, open?id=<ID>) -> link tải thẳng."""
    m = re.search(r"/d/([\w-]{20,})|[?&]id=([\w-]{20,})", url or "")
    if not m or "google." not in url:
        return url
    return f"https://drive.usercontent.google.com/download?id={m.group(1) or m.group(2)}&export=download&confirm=t"


def so_pb(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or "0")))


def noi_dung_ky(m):
    return f"{SAN_PHAM}|{m['phien_ban']}|{m['sha256'].lower()}|{int(m['kich_thuoc'])}".encode()


def kiem_chu_ky(m, khoa_cong_khai=None):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(khoa_cong_khai or KHOA_CONG_KHAI)).verify(
            base64.b64decode(m["chu_ky"]), noi_dung_ky(m))
        return True
    except Exception:  # noqa: BLE001 – thiếu trường / sai chữ ký đều là không hợp lệ
        return False


def _cuc_bo(url):
    if not url or re.match(r"https?://", url, re.I):
        return None
    p = url.strip().strip('"')
    return os.path.join(p, TEN_FILE) if os.path.isdir(p) else p


def _tai(url, dich=None, goc=None):
    if goc and not re.match(r"https?://", url, re.I) and not os.path.isabs(url):
        url = os.path.join(goc, url)   # tên bộ cài tương đối với thư mục chứa cap_nhat.json
    p = _cuc_bo(url)
    if p:
        if dich is None:
            with open(p, "rb") as fh:
                return fh.read(1 << 20)
        shutil.copyfile(p, dich)
        return dich
    req = urllib.request.Request(link_tai(url), headers={"User-Agent": "QuanLyCongViec"})
    with urllib.request.urlopen(req, timeout=60) as r:
        if dich is None:
            return r.read(1 << 20)
        with open(dich, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
    return dich


def nguon():
    """Nguồn cập nhật chung trong não chung (thư mục của phần mềm này); '' nếu chưa đặt."""
    try:
        import bo_nao_chung
        return bo_nao_chung.nguon_cap_nhat(TEN_PM)
    except Exception:  # noqa: BLE001
        return ""


def kiem_tra(url=None):
    """-> {"co_ban_moi", "hien_tai", "phien_ban", "ghi_chu", "manifest"} hoặc {"loi", "hien_tai"}."""
    url = url or nguon()
    if not url:
        return {"loi": "Chưa có nguồn cập nhật – đặt nguồn cập nhật chung ở Quản gia (tab Cập nhật – lỗi) hoặc truyền link",
                "hien_tai": _pb()}
    try:
        m = json.loads(_tai(url).decode("utf-8-sig"))
    except Exception as e:  # noqa: BLE001
        return {"loi": f"Không đọc được thông tin bản cập nhật: {e}", "hien_tai": _pb()}
    if not kiem_chu_ky(m):
        return {"loi": "Thông tin bản cập nhật KHÔNG có chữ ký hợp lệ của chủ phần mềm – không cài", "hien_tai": _pb()}
    p = _cuc_bo(url)
    m["_goc"] = os.path.dirname(p) if p else ""
    return {"co_ban_moi": so_pb(m["phien_ban"]) > so_pb(_pb()), "hien_tai": _pb(),
            "phien_ban": m["phien_ban"], "ghi_chu": m.get("ghi_chu", ""), "manifest": m}


def tai_ve(m):
    """Tải bộ cài, kiểm kích thước + sha256 (nằm trong nội dung đã ký). -> đường dẫn exe trong thư mục tạm."""
    if not kiem_chu_ky(m):
        raise ValueError("Chữ ký bản cập nhật không hợp lệ")
    p = os.path.join(tempfile.gettempdir(), f"CaiDat_QuanLyCongViec_{m['phien_ban']}.exe")
    _tai(m["url"], p, m.get("_goc"))
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    if os.path.getsize(p) != int(m["kich_thuoc"]) or h.hexdigest() != m["sha256"].lower():
        os.remove(p)
        raise ValueError("File tải về không đúng bản đã ký (sai kích thước / sha256) – đã xóa, không cài")
    return p


def _thu_muc_cai():
    if not getattr(sys, "frozen", False):
        raise RuntimeError("Đang chạy từ mã nguồn – không tự cài (chỉ bản đã cài mới tự cập nhật)")
    return os.path.dirname(sys.executable)


def cai_ngay(setup):
    """Chạy bộ cài im lặng vào thư mục đang cài (bộ cài đổi tên file đang chạy thành .old nên cài được khi đang mở)."""
    subprocess.Popen([setup, "--im-lang", "--thu-muc", _thu_muc_cai(), "--khong-loi-tat"],
                     creationflags=0x00000008 | 0x00000200 | 0x08000000, close_fds=True)


def mcp(hanh_dong="kiem_tra", link=None):
    """Công cụ MCP cap_nhat_phan_mem: kiem_tra | cai (tải, kiểm chữ ký + sha256, cài im lặng)."""
    r = kiem_tra(link)
    if r.get("loi") or hanh_dong != "cai":
        return {k: v for k, v in r.items() if k != "manifest"}
    if not r["co_ban_moi"]:
        return {"ket_luan": f"Đang dùng bản mới nhất ({r['hien_tai']}) – không cài", "hien_tai": r["hien_tai"]}
    p = tai_ve(r["manifest"])
    cai_ngay(p)
    return {"ket_luan": f"Đã tải, kiểm chữ ký và chạy bộ cài bản {r['phien_ban']} (đang dùng {r['hien_tai']}). Bộ cài chạy ngầm "
                        "khoảng 1 phút; sau đó mở lại phần mềm và khởi động lại Claude (cổng MCP) để dùng bản mới.",
            "phien_ban": r["phien_ban"], "ghi_chu": r["ghi_chu"], "bo_cai": p}


def self_test():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    k = Ed25519PrivateKey.generate()
    pub = k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    m = {"phien_ban": "9.9.9", "sha256": "AB" * 32, "kich_thuoc": 123, "url": "x"}
    m["chu_ky"] = base64.b64encode(k.sign(noi_dung_ky(m))).decode()
    assert kiem_chu_ky(m, pub) and not kiem_chu_ky(dict(m, kich_thuoc=124), pub)
    assert not kiem_chu_ky(m)  # khóa thử không phải khóa của chủ phần mềm
    assert so_pb("1.0.10") > so_pb("1.0.9")
    return True


if __name__ == "__main__":
    print("OK cap_nhat" if self_test() else "LỖI")
