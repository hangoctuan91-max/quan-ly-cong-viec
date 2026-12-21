# -*- coding: utf-8 -*-
"""Mục Cấu hình → Hệ thống & tài khoản AI của Phần mềm Quản lý công việc (giống tab Cấu hình của Kết nối Kế toán):
khởi động cùng Windows, Claude Code (đăng nhập / đăng xuất / kiểm tra), Claude Desktop, cổng MCP với Claude, AI cho mọi nút AI
(chung 4 phần mềm), Codex / Google Antigravity (đăng nhập, đăng xuất, kết nối / gỡ MCP – ai_khac.py chung), bản quyền,
kiểm tra cập nhật. Phần mềm KHÔNG đọc, không lưu mật khẩu hay mã đăng nhập: đăng nhập luôn do người dùng tự làm trong cửa sổ
/ trình duyệt của chính AI đó."""
import json
import os
import subprocess
import sys

import ai_khac

TOI = "quan-ly-cong-viec"
NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CUA_SO_MOI = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
TEN_RUN = "QuanLyCongViec"


def lenh_exe():
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable.replace("python.exe", "pythonw.exe"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")]


# ---------------- khởi động cùng Windows ----------------
def khoi_dong():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            return bool(winreg.QueryValueEx(k, TEN_RUN)[0])
    except OSError:
        return False


def dat_khoi_dong(bat):
    """Bật: chạy ngầm khi Windows khởi động (--ngam: chỉ biểu tượng dưới khay, máy chủ + nhắc việc + ghi chú nổi)."""
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as k:
        if bat:
            winreg.SetValueEx(k, TEN_RUN, 0, winreg.REG_SZ, " ".join(f'"{x}"' for x in lenh_exe()) + " --ngam")
        else:
            try:
                winreg.DeleteValue(k, TEN_RUN)
            except OSError:
                pass
    return khoi_dong()


# ---------------- Claude Code ----------------
def _claude():
    c = ai_khac.tim_claude()
    if not c:
        raise RuntimeError("Chưa cài Claude Code trên máy này")
    return c


def claude_trang_thai():
    """-> {co_cai, dang_nhap, tai_khoan} – đọc `claude auth status` (chỉ đọc)."""
    c = ai_khac.tim_claude()
    if not c:
        return {"co_cai": False, "dang_nhap": False, "tai_khoan": ""}
    try:
        r = subprocess.run([c, "auth", "status"], capture_output=True, timeout=30, creationflags=NO_WIN, stdin=subprocess.DEVNULL)
        d = json.loads(r.stdout.decode("utf-8", "replace") or "{}")
    except Exception:  # noqa: BLE001
        d = {}
    tk = d.get("email") or (d.get("account") or {}).get("email") or ("(đã đăng nhập)" if d.get("loggedIn") else "")
    return {"co_cai": True, "dang_nhap": bool(d.get("loggedIn") or tk), "tai_khoan": tk}


def claude_dang_nhap():
    subprocess.Popen([_claude(), "auth", "login"], creationflags=CUA_SO_MOI)
    return "Đã mở cửa sổ đăng nhập Claude Code: đăng nhập trên trình duyệt vừa mở, xong bấm Kiểm tra lại."


def claude_dang_xuat():
    r = subprocess.run([_claude(), "auth", "logout"], capture_output=True, timeout=60, creationflags=NO_WIN, stdin=subprocess.DEVNULL)
    return "Đã đăng xuất Claude Code – bấm Đăng nhập để chọn tài khoản khác." if r.returncode == 0 else "Đăng xuất không thành công."


def mo_claude_desktop():
    os.startfile("claude://")  # noqa: S606 – mở ứng dụng Claude Desktop của người dùng
    return "Đã mở Claude Desktop (đăng nhập / đăng xuất trong ứng dụng: ảnh đại diện góc dưới trái → Log out)."


# ---------------- cổng MCP với Claude ----------------
def mcp_trang_thai():
    import ket_noi_claude as K
    return K.da_khai()


def mcp_ket_noi():
    import ket_noi_claude as K
    import mcp_server
    lenh = mcp_server.lenh_chay()
    exe, du = lenh[0], lenh[1:]
    if du[:1] != ["--mcp"]:  # chạy từ mã nguồn: python app.py --mcp – khai đúng lệnh đó
        kq = []
        for ten, p in [("Claude Code", K.cau_hinh_code())] + [("Claude Desktop", x) for x in K.cau_hinh_desktop()]:
            if K.sua_json(p, lambda d: d.setdefault("mcpServers", {}).__setitem__(K.MCP, {"command": exe, "args": du}), lambda *_: None):
                kq.append((ten, True))
    else:
        kq = K.ket_noi(exe, log=lambda *_: None)
    return "Đã kết nối cổng MCP quan-ly-cong-viec với: " + (", ".join(t for t, ok in kq if ok) or "không nơi nào") + \
        " – mở phiên Claude mới để dùng."


def mcp_go():
    import ket_noi_claude as K
    K.go(lambda *_: None)
    return "Đã gỡ cổng MCP quan-ly-cong-viec khỏi Claude Code / Claude Desktop."


def mcp_chay_thu():
    import ket_noi_claude as K
    import mcp_server
    return K.kiem_tra(mcp_server.lenh_chay())


# ---------------- bản quyền ----------------
def ban_quyen():
    import ban_quyen as B
    t = B.trang_thai()
    t.pop("dung_thu", None) if isinstance(t.get("dung_thu"), bool) else None
    return t


def kich_hoat(email, seri):
    import ban_quyen as B
    return B.kich_hoat(email, seri)


def gui_yeu_cau(email):
    import ban_quyen as B
    return B.gui_yeu_cau(email)


# ---------------- cập nhật ----------------
def kiem_tra_ban_moi(link=None):
    import cap_nhat
    return cap_nhat.mcp("kiem_tra", link)


def cai_ban_moi(link=None):
    import cap_nhat
    return cap_nhat.mcp("cai", link)


def cap_nhat_lien_quan():
    """Phần mềm liên quan: Claude Code (phiên bản), Codex / Antigravity, các phần mềm 3TTAX đã khai ở não chung."""
    out = {}
    c = ai_khac.tim_claude()
    if c:
        try:
            r = subprocess.run([c, "--version"], capture_output=True, timeout=30, creationflags=NO_WIN, stdin=subprocess.DEVNULL)
            out["Claude Code"] = r.stdout.decode("utf-8", "replace").strip() or "đã cài"
        except Exception as e:  # noqa: BLE001
            out["Claude Code"] = f"không đọc được ({e})"
    else:
        out["Claude Code"] = "chưa cài"
    for ai in ai_khac.AI:
        out[ai_khac.AI[ai]] = "đã cài" if ai_khac._exe(ai) else "chưa cài"  # noqa: SLF001
    try:
        import bo_nao_chung as bnc
        d = os.path.join(bnc.goc(), "phan_mem")
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if f.endswith(".json"):
                try:
                    with open(os.path.join(d, f), encoding="utf-8") as fh:
                        x = json.load(fh)
                    out[bnc.TEN_PM.get(f[:-5], f[:-5]) if hasattr(bnc, "TEN_PM") else f[:-5]] = x.get("phien_ban") or "đã khai"
                except (OSError, ValueError):
                    pass
    except Exception:  # noqa: BLE001
        pass
    return {"phan_mem": out, "ghi_chu": "Cập nhật Claude Code: chạy `claude update`; phần mềm 3TTAX: Quản gia → Cập nhật."}


# ---------------- tổng hợp cho giao diện ----------------
def trang_thai(nhanh=False):
    """Mọi dòng của mục Hệ thống & tài khoản AI. nhanh=True: bỏ phần gọi chương trình ngoài (Codex / Antigravity)."""
    out = {"khoi_dong_cung_windows": khoi_dong(), "claude": claude_trang_thai(), "mcp": mcp_trang_thai(),
           "ai_dang_chon": ai_khac.dang_chon(None), "ten_ai": ai_khac.TEN_AI, "ban_quyen": ban_quyen()}
    if not nhanh:
        out["ai_khac"] = ai_khac.tong_hop(TOI)
    return out


LENH = {
    "trang_thai": trang_thai, "dat_khoi_dong": dat_khoi_dong, "claude_trang_thai": claude_trang_thai,
    "claude_dang_nhap": claude_dang_nhap, "claude_dang_xuat": claude_dang_xuat, "mo_claude_desktop": mo_claude_desktop,
    "mcp_trang_thai": mcp_trang_thai, "mcp_ket_noi": mcp_ket_noi, "mcp_go": mcp_go, "mcp_chay_thu": mcp_chay_thu,
    "ai_khac": lambda viec, ai="claude": ai_khac.lam(viec, ai, TOI), "ai_khac_trang_thai": lambda: ai_khac.tong_hop(TOI),
    "ban_quyen": ban_quyen, "kich_hoat": kich_hoat, "gui_yeu_cau": gui_yeu_cau, "kiem_tra_ban_moi": kiem_tra_ban_moi,
    "cai_ban_moi": cai_ban_moi, "cap_nhat_lien_quan": cap_nhat_lien_quan,
}
# chỉ máy chủ (người ngồi trước máy) được làm – không cho máy khác trong LAN / điện thoại
CHI_MAY_NAY = set(LENH) - {"trang_thai", "claude_trang_thai", "ban_quyen", "mcp_trang_thai", "ai_khac_trang_thai"}
