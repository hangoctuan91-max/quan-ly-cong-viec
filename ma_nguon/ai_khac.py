# -*- coding: utf-8 -*-
"""Kết nối phần mềm với AI khác ngoài Claude: Codex (ChatGPT – OpenAI) và Google Antigravity.
DÙNG CHUNG 4 phần mềm (Kết nối Kế toán, Quản gia, Bảng lương, Phân tích rủi ro): file giống hệt nhau, bản chuẩn ở
C:\\KetNoiKeToan\\ma_nguon\\ai_khac.py – sửa ở đó rồi chép sang 3 nơi kia.

- Đăng nhập / đăng xuất: chạy đúng lệnh của từng AI trong cửa sổ riêng (Codex: `codex login` mở trình duyệt đăng nhập
  ChatGPT; Antigravity: chạy `agy` để đăng nhập tài khoản Google). Phần mềm KHÔNG đọc, không lưu mật khẩu hay mã đăng nhập.
- MCP: đăng ký cổng MCP của phần mềm bằng lệnh chính thức `codex mcp add` / `agy mcp add` (Codex ghi ~/.codex/config.toml,
  Antigravity ghi ~/.gemini/config/mcp_config.json). Lệnh + biến môi trường lấy đúng mục đã khai cho Claude
  (~/.claude.json, Claude Desktop) để 3 AI chạy cùng một bản phần mềm, cùng bộ não; chưa có thì dùng exe đang chạy --mcp.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import threading

NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CUA_SO_MOI = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
AI = {"codex": "Codex (ChatGPT)", "antigravity": "Google Antigravity"}


# ---------------- tìm chương trình ----------------
def _co(p):
    return p if p and os.path.isfile(p) else None


def tim_codex():
    la, ra = os.environ.get("LOCALAPPDATA", ""), os.environ.get("APPDATA", "")
    return (_co(shutil.which("codex")) or _co(os.path.join(la, "Programs", "OpenAI", "Codex", "bin", "codex.exe"))
            or _co(os.path.join(ra, "npm", "codex.cmd")))


def tim_agy():
    la = os.environ.get("LOCALAPPDATA", "")
    return _co(shutil.which("agy")) or _co(os.path.join(la, "agy", "bin", "agy.exe"))


def tim_antigravity_app():
    la = os.environ.get("LOCALAPPDATA", "")
    return (_co(os.path.join(la, "Programs", "antigravity", "Antigravity.exe"))
            or _co(os.path.join(la, "Programs", "Antigravity", "Antigravity.exe")))


def _exe(ai):
    return tim_codex() if ai == "codex" else tim_agy()


def _chay(cmd, timeout=60):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                       creationflags=NO_WIN, stdin=subprocess.DEVNULL)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def _cmd(exe, *args):
    """.cmd (bản npm) phải chạy qua cmd.exe."""
    return (["cmd.exe", "/c", exe] if exe.lower().endswith((".cmd", ".bat")) else [exe]) + list(args)


# ---------------- đăng nhập ----------------
def trang_thai_dang_nhap(ai):
    """-> (đã đăng nhập: True/False, hoặc None nếu chưa cài; chữ hiển thị)."""
    exe = _exe(ai)
    if not exe:
        return None, "chưa cài trên máy"
    try:
        if ai == "codex":
            ma, ra = _chay(_cmd(exe, "login", "status"), 30)
            ok = ma == 0 and "logged in" in ra.lower() and "not logged" not in ra.lower()
            return ok, ("đã đăng nhập (" + ra.splitlines()[-1].strip() + ")") if ok else "chưa đăng nhập"
        ma, ra = _chay(_cmd(exe, "models"), 60)  # chưa đăng nhập: 'Please sign in…'
        ok = ma == 0 and "sign in" not in ra.lower()
        return ok, "đã đăng nhập tài khoản Google" if ok else "chưa đăng nhập"
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"không kiểm tra được ({e})"


def mo_dang_nhap(ai):
    """Mở cửa sổ đăng nhập của AI; người dùng tự đăng nhập trên trình duyệt / cửa sổ đó."""
    exe = _exe(ai)
    if not exe:
        raise RuntimeError(f"Chưa cài {AI[ai]} – cài trước rồi bấm lại")
    args = ["login"] if ai == "codex" else []  # agy chạy không tham số = hỏi đăng nhập Google
    subprocess.Popen(["cmd.exe", "/k", exe, *args], creationflags=CUA_SO_MOI)
    return (f"Đã mở cửa sổ đăng nhập {AI[ai]}: làm theo hướng dẫn trong cửa sổ đó (trình duyệt mở trang đăng nhập), "
            "xong bấm Kiểm tra lại.")


def dang_xuat(ai):
    exe = _exe(ai)
    if not exe:
        raise RuntimeError(f"Chưa cài {AI[ai]}")
    if ai == "codex":
        ma, ra = _chay(_cmd(exe, "logout"), 30)
        return "Đã đăng xuất Codex – bấm Đăng nhập để chọn tài khoản ChatGPT khác" if ma == 0 else f"Codex logout: {ra}"
    app = tim_antigravity_app()
    if app:
        subprocess.Popen([app])
    return ("Antigravity: đăng xuất / đổi tài khoản trong ứng dụng Antigravity (ảnh đại diện → Sign out)"
            + (" – đã mở ứng dụng." if app else "; trên CLI gõ /logout trong cửa sổ agy."))


# ---------------- MCP ----------------
def _doc(p):
    try:
        return json.load(open(p, encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def _claude_desktop_cfg():
    la, ra = os.environ.get("LOCALAPPDATA", ""), os.environ.get("APPDATA", "")
    ds = [os.path.join(ra, "Claude", "claude_desktop_config.json")]
    ds += glob.glob(os.path.join(la, "Packages", "Claude_*", "LocalCache", "Roaming", "Claude", "claude_desktop_config.json"))
    return [p for p in ds if os.path.isfile(p)]


def lenh_mcp(ten):
    """(command, args, env) của cổng MCP `ten`: mục đã khai cho Claude Code / Claude Desktop; chưa có -> exe đang chạy --mcp."""
    for p in [os.path.expanduser("~/.claude.json")] + _claude_desktop_cfg():
        m = ((_doc(p) or {}).get("mcpServers") or {}).get(ten)
        if m and m.get("command") and os.path.isfile(m["command"]):
            return m["command"], list(m.get("args") or []), dict(m.get("env") or {})
    if getattr(sys, "frozen", False):
        return sys.executable, ["--mcp"], {}
    raise RuntimeError(f"Chưa thấy lệnh chạy cổng MCP '{ten}' – kết nối Claude (Cổng MCP…) trước hoặc chạy từ bản đã cài")


def cau_hinh_antigravity():
    return os.path.join(os.path.expanduser("~"), ".gemini", "config", "mcp_config.json")


def _muc_mcp(ai, ten):
    exe = _exe(ai)
    if ai == "codex":
        ma, ra = _chay(_cmd(exe, "mcp", "get", ten, "--json"), 30)
        if ma != 0 or "{" not in ra:
            return None
        d = json.loads(ra[ra.find("{"):ra.rfind("}") + 1])
        return d.get("transport") if isinstance(d.get("transport"), dict) else d
    return ((_doc(cau_hinh_antigravity()) or {}).get("mcpServers") or {}).get(ten)


def trang_thai_mcp(ai, ten):
    """-> 'da' (đã kết nối đúng lệnh) | 'khac' (trỏ chỗ khác) | 'chua' | None (chưa cài AI)."""
    if not _exe(ai):
        return None
    try:
        muc = _muc_mcp(ai, ten)
    except (OSError, ValueError, subprocess.SubprocessError):
        muc = None
    if not muc:
        return "chua"
    try:
        cmd = lenh_mcp(ten)[0]
    except RuntimeError:
        return "da"
    return "da" if os.path.normcase(str(muc.get("command", ""))) == os.path.normcase(cmd) else "khac"


def ket_noi(ai, ten):
    exe = _exe(ai)
    if not exe:
        raise RuntimeError(f"Chưa cài {AI[ai]} – cài trước rồi bấm Kết nối MCP")
    cmd, args, env = lenh_mcp(ten)
    e = [x for k, v in env.items() for x in ("--env" if ai == "codex" else "-e", f"{k}={v}")]
    if ai == "codex":
        _chay(_cmd(exe, "mcp", "remove", ten), 30)
        ma, ra = _chay(_cmd(exe, "mcp", "add", ten, *e, "--", cmd, *args), 60)
    else:  # agy: cờ đứng trước tên; '--' vì tham số bắt đầu bằng '-'
        ma, ra = _chay(_cmd(exe, "mcp", "add", *e, ten, "--", cmd, *args), 60)
    if ma != 0:
        raise RuntimeError(f"{AI[ai]} không nhận cổng MCP: {ra[-400:]}")
    return f"Đã kết nối cổng MCP '{ten}' với {AI[ai]} – mở phiên {AI[ai]} mới để dùng."


# tên phần mềm (ten ở popen/run) -> tên cổng MCP của nó
CONG_CUA_PM = {"ketnoi-ketoan": "ketnoi-ketoan", "bang-luong": "bang-luong", "phan-tich-rui-ro": "skill-ke-toan",
               "skill-ke-toan": "skill-ke-toan", "quan-gia": "quan-gia"}
_DA_NOI = set()


def _co_cong_claude(c):
    for p in [os.path.expanduser("~/.claude.json")] + _claude_desktop_cfg():
        m = ((_doc(p) or {}).get("mcpServers") or {}).get(c)
        if m and m.get("command") and os.path.isfile(m["command"]):
            return True
    return False


def tu_noi_mcp(ai, ten):
    """Trước khi nút AI chạy Codex / Antigravity: nối cổng MCP của phần mềm đang dùng (và cổng 3 phần mềm kia nếu máy đã có) cho
    AI đó – không có cổng MCP thì AI không có công cụ để hạch toán / phân tích. Mỗi tiến trình kiểm một lần; lỗi thì bỏ qua."""
    if ai not in AI or os.environ.get("AI_KHAC_BO_KIEM"):
        return []
    rieng, xong = CONG_CUA_PM.get(ten or "", ten), []
    for c in ("ketnoi-ketoan", "bang-luong", "skill-ke-toan", "quan-gia"):
        if (ai, c) in _DA_NOI:
            continue
        _DA_NOI.add((ai, c))
        try:
            if c != rieng and not _co_cong_claude(c):
                continue
            if trang_thai_mcp(ai, c) != "da":
                ket_noi(ai, c)
                xong.append(c)
        except Exception:  # noqa: BLE001 – không nối được thì AI vẫn chạy, chỉ thiếu công cụ cổng đó
            pass
    return xong


def go(ai, ten):
    exe = _exe(ai)
    if not exe:
        return f"Chưa cài {AI[ai]} – không có gì để gỡ"
    ma, ra = _chay(_cmd(exe, "mcp", "remove", ten), 30)
    return f"Đã gỡ cổng MCP '{ten}' khỏi {AI[ai]}" if ma == 0 else f"{AI[ai]}: {ra[-300:]}"


def tong_hop(ten):
    """Cho giao diện web (Bảng lương): [{ai, ten_ai, co_cai, dang_nhap, chu, mcp}] – mcp: da | khac | chua | None."""
    out = []
    for ai, ten_ai in AI.items():
        ok, chu = trang_thai_dang_nhap(ai)
        out.append({"ai": ai, "ten_ai": ten_ai, "co_cai": ok is not None, "dang_nhap": bool(ok), "chu": chu,
                    "mcp": trang_thai_mcp(ai, ten)})
    return out


def lam(viec, ai, ten):
    """Một cửa cho giao diện web: viec = dang_nhap | dang_xuat | ket_noi | go -> chữ báo kết quả;
    viec = chon (ai = claude | codex | antigravity: AI cho mọi nút AI của cả 4 phần mềm) | dang_chon -> {ai, ten_ai}."""
    if viec == "dang_chon":
        a = dang_chon(ten)
        return {"ai": a, "ten_ai": TEN_AI.get(a, a), "lua_chon": TEN_AI}
    if viec == "chon":
        chon(ai)
        return f"Từ giờ mọi nút AI của 4 phần mềm dùng {TEN_AI.get(ai, ai)}."
    if ai not in AI:
        raise ValueError("ai: codex | antigravity")
    return {"dang_nhap": lambda: mo_dang_nhap(ai), "dang_xuat": lambda: dang_xuat(ai),
            "ket_noi": lambda: ket_noi(ai, ten), "go": lambda: go(ai, ten)}[viec]()


# ---------------- chọn AI cho mọi nút AI: đổi lệnh `claude -p` sang Codex / Antigravity ----------------
TEN_AI = {"claude": "Claude Code", **AI}
_CO_GIA_TRI = {"--output-format", "--input-format", "--permission-mode", "--resume", "--model", "--session-id", "--max-turns",
               "--append-system-prompt", "--system-prompt", "--mcp-config", "--settings", "--fallback-model", "--agents"}
_NHIEU_GIA_TRI = {"--allowedTools", "--allowed-tools", "--disallowedTools", "--disallowed-tools"}


def _bnc():
    import bo_nao_chung
    return bo_nao_chung


def ai_nut(ten, khoa=None):
    """AI của MỘT nút / tab (khoa) trong phần mềm `ten`: đã chọn riêng ở ô 'AI:' cạnh nút -> dùng; chưa -> AI chung (dang_chon)."""
    if khoa:
        try:
            b = _bnc()
            v = ((b._doc(b._tep_dong_co(), {}) or {}).get("theo_nut") or {}).get(f"{ten}:{khoa}")
            if v in TEN_AI:
                return v
        except Exception:  # noqa: BLE001
            pass
    return dang_chon(ten)


def chon_nut(ten, khoa, ai):
    """Đặt AI riêng cho một nút / tab. ai='' hoặc 'mac_dinh' -> bỏ đặt riêng, theo AI chung."""
    if ai and ai != "mac_dinh" and ai not in TEN_AI:
        raise ValueError("ai: " + " | ".join(TEN_AI))
    b = _bnc()
    p = b._tep_dong_co()
    d = b._doc(p, {}) or {}
    tn = d.setdefault("theo_nut", {})
    if ai and ai != "mac_dinh":
        tn[f"{ten}:{khoa}"] = ai
    else:
        tn.pop(f"{ten}:{khoa}", None)
    b._ghi(p, d)
    return ai_nut(ten, khoa)


def ten_ngan(ai):
    return {"claude": "Claude", "codex": "ChatGPT", "antigravity": "Antigravity"}.get(ai, ai)


def o_chon_ai(cha, ten, khoa, doi=None):
    """Ô chọn AI đặt NGAY CẠNH nút AI (Claude / ChatGPT – Codex / Google Antigravity). Chọn riêng cho nút/tab `khoa` của phần mềm
    `ten`; 'Mặc định' = theo AI chung ở mục Tài khoản AI. doi(ai): gọi khi đổi (vd đổi chữ trên nút). -> Frame, có .ai()."""
    import tkinter as tk
    from tkinter import ttk
    f = ttk.Frame(cha)
    ttk.Label(f, text="AI:").pack(side="left")
    mac = "Mặc định"  # = AI chung chọn ở mục Tài khoản AI
    ds = [mac] + list(TEN_AI.values())

    def _hien():
        try:
            b = _bnc()
            rieng = ((b._doc(b._tep_dong_co(), {}) or {}).get("theo_nut") or {}).get(f"{ten}:{khoa}")
        except Exception:  # noqa: BLE001
            rieng = None
        return TEN_AI[rieng] if rieng in TEN_AI else mac
    v = tk.StringVar(value=_hien())
    cb = ttk.Combobox(f, textvariable=v, values=ds, state="readonly", width=18)
    cb.pack(side="left", padx=(2, 0))
    ma = {x: k for k, x in TEN_AI.items()}

    def _doi(_e=None):
        try:
            a = chon_nut(ten, khoa, ma.get(v.get(), "mac_dinh"))
        except Exception:  # noqa: BLE001
            a = dang_chon(ten)
        if doi:
            doi(a)

    cb.bind("<<ComboboxSelected>>", _doi)
    f.ai = lambda: ai_nut(ten, khoa)
    f.cb = cb
    if doi:
        f.after(50, lambda: doi(f.ai()))
    return f


def dang_chon(ten=None):
    """AI các nút AI của phần mềm `ten` đang dùng: claude | codex | antigravity (đặt ở mục Tài khoản AI, chung cả máy)."""
    try:
        return _bnc().ai_dang_chon(ten)
    except Exception:  # noqa: BLE001 – não chung hỏng: vẫn chạy Claude như cũ
        return "claude"


def chon(ai, ten=None):
    return _bnc().chon_ai(ai, ten)


def tim_claude():
    la, ra = os.environ.get("LOCALAPPDATA", ""), os.environ.get("APPDATA", "")
    cho = [shutil.which("claude"), os.path.expanduser(r"~\.local\bin\claude.exe"), os.path.join(ra, "npm", "claude.cmd"),
           os.path.join(la, "Programs", "claude", "claude.exe")]
    cho += sorted(glob.glob(os.path.join(ra, "Claude", "claude-code", "*", "claude.exe")), reverse=True)
    for c in cho:
        if _co(c):
            return c
    return None


def exe_cho_lenh(tim, ten=None, ai=None):
    """Đường dẫn đặt đầu lệnh `claude -p …` ở nơi gọi: AI đang chọn là Claude thì tìm claude.exe như cũ (tim()), AI khác thì
    không cần Claude trên máy (lệnh sẽ được đổi ở popen)."""
    return tim() if (ai or dang_chon(ten)) == "claude" else "claude"


def _tach_lenh_claude(cmd):
    """Lệnh Claude -> (yêu cầu – None nếu đưa qua stdin, [thư mục --add-dir]). Bỏ các tham số riêng của Claude."""
    a = [str(x) for x in cmd]
    i = 3 if len(a) > 2 and os.path.basename(a[0]).lower() in ("cmd", "cmd.exe") and a[1].lower() == "/c" else 1
    yc, dirs = None, []
    while i < len(a):
        x = a[i]
        if x in ("-p", "--print"):
            if i + 1 < len(a) and not a[i + 1].startswith("--"):
                yc, i = a[i + 1], i + 2
            else:
                i += 1
        elif x == "--add-dir":
            dirs.append(a[i + 1]) if i + 1 < len(a) else None
            i += 2
        elif x in _CO_GIA_TRI:
            i += 2
        elif x in _NHIEU_GIA_TRI:
            i += 1
            while i < len(a) and not a[i].startswith("-"):
                i += 1
        elif x.startswith("-"):
            i += 1
        else:
            yc = x if yc is None else yc
            i += 1
    return yc, dirs


def doi_lenh(cmd, cwd=None, ai=None, ten=None):
    """Lệnh `claude -p …` -> (lệnh của AI đang chọn, ai, yêu_cầu_qua_stdin). Claude: giữ nguyên.
    Codex: codex exec --skip-git-repo-check --approve-for-me -C <thư mục> [--add-dir] <yêu cầu | - (stdin)>.
    Antigravity: agy -p <yêu cầu> --mode auto [--add-dir]. MCP của 4 phần mềm đã kết nối cho từng AI (nút Kết nối MCP)."""
    ai = ai or dang_chon(ten)
    if ai == "claude":
        return list(cmd), ai, False
    yc, dirs = _tach_lenh_claude(cmd)
    exe = _exe(ai)
    if exe:
        tu_noi_mcp(ai, ten)
    if not exe:
        raise FileNotFoundError(f"{TEN_AI.get(ai, ai)} chưa cài trên máy này – cài rồi Đăng nhập ở mục Tài khoản AI, "
                                "hoặc chọn AI khác cho các nút AI.")
    them = [y for d in dirs for y in ("--add-dir", d)]
    if ai == "codex":
        return _cmd(exe, "exec", "--skip-git-repo-check", "--approve-for-me", *(["-C", cwd] if cwd else []), *them,
                    yc if yc is not None else "-"), ai, False
    if yc is None:
        return None, ai, True  # Antigravity chưa đọc yêu cầu qua stdin: _ChoNhap gom rồi mới chạy
    return _cmd(exe, "-p", yc, "--mode", "auto", *them), ai, False


class _ChoNhap:
    """Antigravity: nơi gọi ghi yêu cầu vào stdin như với Claude; đóng stdin thì mới chạy `agy -p <yêu cầu>`."""

    def __init__(self, tao, kw):
        self._tao, self._kw, self._p, self._san, self._buf = tao, dict(kw), None, threading.Event(), []
        self.pid = self.returncode = None
        cha = self

        class _Vao:
            def write(self, b):
                cha._buf.append(b.decode("utf-8", "replace") if isinstance(b, bytes) else str(b))
                return len(b)

            def flush(self):
                pass

            def close(self):
                cha._chay()

        class _Ra:
            def __iter__(self):
                cha._san.wait()
                return iter(cha._p.stdout)

            def readline(self, *a):
                cha._san.wait()
                return cha._p.stdout.readline(*a)

            def read(self, *a):
                cha._san.wait()
                return cha._p.stdout.read(*a)

            def close(self):
                if cha._p:
                    cha._p.stdout.close()
        self.stdin, self.stdout = _Vao(), _Ra()

    def _chay(self):
        if self._p is None:
            kw = dict(self._kw, stdin=subprocess.DEVNULL)
            try:
                self._p = subprocess.Popen(self._tao("".join(self._buf)), **kw)
                self.pid = self._p.pid
            finally:
                self._san.set()

    def wait(self, timeout=None):
        self._san.wait(timeout)
        self.returncode = self._p.wait(timeout) if self._p else -1
        return self.returncode

    def poll(self):
        return self._p.poll() if self._p else None

    def kill(self):
        if self._p:
            self._p.kill()
        else:
            self._san.set()

    terminate = kill


def popen(cmd, ai=None, ten=None, **kw):
    """Thay subprocess.Popen ở mọi chỗ phần mềm chạy `claude -p`: chạy AI đang chọn (Claude / Codex / Antigravity) với cùng
    yêu cầu, cùng thư mục, cùng stdin/stdout. Đầu ra Codex/Antigravity là chữ thường (không stream-json)."""
    c, ai, qua_stdin = doi_lenh(cmd, kw.get("cwd"), ai, ten)
    if qua_stdin:
        exe = _exe(ai)
        dirs = _tach_lenh_claude(cmd)[1]
        return _ChoNhap(lambda yc: _cmd(exe, "-p", yc, "--mode", "auto", *[y for d in dirs for y in ("--add-dir", d)]), kw)
    return subprocess.Popen(c, **kw)


def run(cmd, ai=None, ten=None, **kw):
    """Thay subprocess.run ở chỗ chạy `claude -p` chờ kết quả: chạy AI đang chọn (yêu cầu qua stdin -> đối số với Antigravity)."""
    c, ai, qua_stdin = doi_lenh(cmd, kw.get("cwd"), ai, ten)
    if qua_stdin:
        yc = kw.pop("input", b"") or b""
        yc = yc.decode("utf-8", "replace") if isinstance(yc, bytes) else str(yc)
        kw["stdin"] = subprocess.DEVNULL
        c = _cmd(_exe(ai), "-p", yc, "--mode", "auto", *[y for d in _tach_lenh_claude(cmd)[1] for y in ("--add-dir", d)])
    return subprocess.run(c, **kw)


def ai_san_sang(ten, claude_dang_nhap, ai=None):
    """AI đang chọn đã sẵn sàng chạy chưa: Claude -> claude_dang_nhap() của phần mềm; Codex / Antigravity -> đã cài + đăng nhập."""
    ai = ai or dang_chon(ten)
    if ai == "claude":
        return bool(claude_dang_nhap())
    try:
        return bool(trang_thai_dang_nhap(ai)[0])
    except Exception:  # noqa: BLE001
        return False


def la_claude(ten=None):
    return dang_chon(ten) == "claude"


# ---------------- AI giao việc cho nhau qua MCP (ai giao là sếp của việc đó) ----------------
_CONG_MCP = "mcp__quan-gia mcp__ketnoi-ketoan mcp__bang-luong mcp__skill-ke-toan".split()


def _thu_muc_viec_ai():
    d = os.path.join(_bnc()._G(), "ai", "viec")
    os.makedirs(d, exist_ok=True)
    return d


def _doc_viec(vid):
    p = os.path.join(_thu_muc_viec_ai(), f"{vid}.json")
    return _doc(p) if os.path.isfile(p) else None


def _ghi_viec(v):
    p = os.path.join(_thu_muc_viec_ai(), f"{v['id']}.json")
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def _duoi_log(p, n=6000):
    try:
        with open(p, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - n))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def giao_ai(ai, viec, tu="", ten="", cwd=None, cho=0, mst=None):
    """AI `tu` (SẾP của việc này – ai giao việc là sếp, không có cấp bậc cố định) giao `viec` cho AI `ai` (NHÂN VIÊN của việc
    này). Nhân viên chạy ngầm bằng tài khoản AI đó trên máy, dùng MCP của cả 4 phần mềm như sếp. Tối đa 2 tầng giao tiếp.
    cho > 0: chờ tối đa `cho` giây rồi trả trạng thái; 0: trả id ngay, xem sau bằng xem_viec(id)."""
    import time
    import uuid
    if ai not in TEN_AI:
        raise ValueError("ai: " + " | ".join(TEN_AI))
    if not str(viec or "").strip():
        raise ValueError("viec: nội dung việc giao")
    cap = int(os.environ.get("AI_GIAO_CAP", "0") or 0)
    if cap >= 2:
        raise RuntimeError("Việc này đã được giao qua 2 tầng AI – tự làm, không giao tiếp nữa.")
    tu = tu or os.environ.get("AI_DANG_LAM", "") or "người dùng"
    d = _thu_muc_viec_ai()
    for x in os.listdir(d):  # mỗi AI một tài khoản: đang làm việc giao trước thì chưa nhận việc mới
        v0 = _doc_viec(x[:-5]) if x.endswith(".json") else None
        if v0 and v0.get("ai") == ai and v0.get("trang_thai") == "dang_chay" and _bnc()._pid_song(v0.get("pid", 0)):
            raise RuntimeError(f"{TEN_AI[ai]} đang làm việc {v0['id']} ({str(v0.get('viec'))[:80]}) – chờ xong (xem id) hoặc giao AI khác.")
    vid = time.strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
    cwd = cwd or os.path.join(d, vid)
    os.makedirs(cwd, exist_ok=True)
    yc = (f"Bạn là NHÂN VIÊN cho việc này; SẾP là {TEN_AI.get(tu, tu)} (ai giao việc là sếp của việc đó – lần khác vai có thể đổi). "
          "Làm đúng việc được giao bằng các công cụ MCP của 4 phần mềm (quan-gia, ketnoi-ketoan, bang-luong, skill-ke-toan): ghi vào "
          "MISA / HTKK chỉ CHẠY THỬ, không ghi thật; không đọc / ghi mật khẩu. Chỉ giao tiếp cho AI khác khi thật cần. Trả lời tiếng "
          "Việt; cuối cùng BÁO CÁO SẾP: đã làm gì, kết quả, file ở đâu, điều cần sếp quyết."
          + (f"\nCông ty: MST {mst}." if mst else "") + "\n\nViệc được giao:\n" + str(viec).strip())
    exe = tim_claude() if ai == "claude" else _exe(ai)
    if not exe:
        raise FileNotFoundError(f"{TEN_AI[ai]} chưa cài / chưa tìm thấy trên máy này")
    ghi_chu = []
    if ai != "claude" and not os.environ.get("AI_KHAC_BO_KIEM"):
        if trang_thai_dang_nhap(ai)[0] is not True:
            raise PermissionError(f"{TEN_AI[ai]} chưa đăng nhập trên máy này – mục Tài khoản AI: Đăng nhập {TEN_AI[ai]}, rồi giao lại.")
        if ten in ("quan-gia", "ketnoi-ketoan", "bang-luong", "skill-ke-toan") and trang_thai_mcp(ai, ten) != "da":
            try:  # nhân viên cần cổng MCP của phần mềm sếp đang dùng mới điều khiển được phần mềm
                ghi_chu.append(ket_noi(ai, ten))
            except Exception as e:  # noqa: BLE001
                ghi_chu.append(f"chưa kết nối được MCP {ten} cho {TEN_AI[ai]}: {e}")
    cmd = [exe, "-p", yc, "--permission-mode", "acceptEdits", "--allowedTools", *_CONG_MCP]
    c, _, _ = doi_lenh(cmd, cwd, ai)
    log = os.path.join(d, f"{vid}.log")
    env = dict(os.environ, AI_GIAO_CAP=str(cap + 1), AI_DANG_LAM=ai)
    khoa = _bnc().dung_claude(ten or "ai", f"việc {TEN_AI.get(tu, tu)} giao: {str(viec)[:120]}", cho_toi_da=0, ai=ai)
    khoa.__enter__()  # AI đó đang bận việc khác -> lỗi ngay (một tài khoản, mỗi lúc một việc)
    try:
        f = open(log, "wb")
        p = subprocess.Popen(c, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, creationflags=NO_WIN)
    except BaseException:
        khoa.__exit__(None, None, None)
        raise
    v = {"id": vid, "ai": ai, "ten_ai": TEN_AI[ai], "sep": tu, "phan_mem": ten, "viec": str(viec).strip()[:4000], "mst": mst or "",
         "pid": p.pid, "trang_thai": "dang_chay", "bat_dau": time.strftime("%Y-%m-%d %H:%M:%S"), "log": log, "thu_muc": cwd,
         **({"ghi_chu": ghi_chu} if ghi_chu else {})}
    _ghi_viec(v)

    def cho_xong():
        try:
            ma = p.wait()
        finally:
            f.close()
            khoa.__exit__(None, None, None)
        x = _doc_viec(vid) or v
        if x.get("trang_thai") == "dang_chay":
            x.update(trang_thai="xong" if ma == 0 else "loi", ma_thoat=ma, xong_luc=time.strftime("%Y-%m-%d %H:%M:%S"))
            _ghi_viec(x)
    threading.Thread(target=cho_xong, daemon=True).start()
    if cho:
        het = time.time() + float(cho)
        while time.time() < het and p.poll() is None:
            time.sleep(1)
        time.sleep(0.5)
    return xem_viec(vid)


def xem_viec(vid=None, n=20):
    """Một việc (id) kèm đoạn cuối kết quả; không id: n việc giao gần nhất."""
    if not vid:
        d = _thu_muc_viec_ai()
        ds = sorted((x for x in os.listdir(d) if x.endswith(".json")), reverse=True)[:int(n or 20)]
        return [{k: v.get(k) for k in ("id", "ai", "sep", "phan_mem", "trang_thai", "bat_dau", "xong_luc")} | {"viec": str(v.get("viec"))[:150]}
                for v in (_doc_viec(x[:-5]) for x in ds) if v]
    v = _doc_viec(vid)
    if not v:
        raise KeyError(f"không có việc {vid}")
    if v.get("trang_thai") == "dang_chay" and not _bnc()._pid_song(v.get("pid", 0)):
        v.update(trang_thai="xong_khong_ro_ma")  # tiến trình giao việc đã đóng trước khi ghi kết quả
        _ghi_viec(v)
    v["ket_qua"] = _duoi_log(v.get("log", ""))
    return v


def dung_viec(vid):
    v = _doc_viec(vid)
    if not v:
        raise KeyError(f"không có việc {vid}")
    if v.get("trang_thai") == "dang_chay" and _bnc()._pid_song(v.get("pid", 0)):
        subprocess.run(["taskkill", "/PID", str(v["pid"]), "/T", "/F"], capture_output=True, creationflags=NO_WIN)
    v["trang_thai"] = "da_dung"
    _ghi_viec(v)
    return v


MO_TA_MCP_AI = ("CHỌN AI và AI GIAO VIỆC CHO NHAU (Claude Code, Codex – ChatGPT, Google Antigravity; mỗi AI một tài khoản trên máy, 4 "
                "phần mềm dùng chung). hanh_dong: trang_thai (AI nào đã cài / đăng nhập / kết nối MCP, AI đang chọn cho các nút AI) | "
                "chon (ai, pham_vi=chung|phan_mem: AI mà mọi nút AI – nhập liệu, phân tích, xử lý, học, ghi nhật ký – dùng; chỉ khi "
                "người dùng yêu cầu) | giao (ai = AI nhận việc, viec = nội dung, tu = tên AI đang gọi – claude|codex|antigravity: AI "
                "giao việc là SẾP của việc đó, AI nhận là NHÂN VIÊN, không có cấp bậc cố định; mst; cho = số giây chờ kết quả, 0 = "
                "trả id ngay) | xem (id: trạng thái + kết quả; không id: các việc gần đây) | dung (id). Người dùng giao việc cho sếp, "
                "sếp chia việc cho các nhân viên rồi gộp kết quả; nhân viên chỉ chạy thử, không ghi thật vào MISA/HTKK.")
SCHEMA_MCP_AI = {"hanh_dong": {"type": "string", "enum": ["trang_thai", "chon", "giao", "xem", "dung"]},
                 "ai": {"type": "string", "enum": list(TEN_AI)}, "pham_vi": {"type": "string", "enum": ["chung", "phan_mem"]},
                 "viec": {"type": "string"}, "tu": {"type": "string"}, "mst": {"type": "string"}, "cho": {"type": "integer"},
                 "id": {"type": "string"}}


def mcp_ai(ten, hanh_dong="trang_thai", ai=None, pham_vi="chung", viec=None, tu=None, mst=None, cho=0, id=None):  # noqa: A002
    """Thân công cụ MCP ai_giao_viec – giống nhau ở 4 phần mềm (ten = cổng MCP của phần mềm gọi)."""
    if hanh_dong == "trang_thai":
        return {"dang_chon_chung": dang_chon(None), "dang_chon_phan_mem_nay": dang_chon(ten),
                "claude": {"co_cai": bool(tim_claude())}, "ai_khac": tong_hop(ten)}
    if hanh_dong == "chon":
        if not ai:
            raise ValueError("chon cần ai")
        return chon(ai, ten if pham_vi == "phan_mem" else None)
    if hanh_dong == "giao":
        return giao_ai(ai, viec, tu or "", ten, cho=int(cho or 0), mst=mst)
    if hanh_dong == "xem":
        return xem_viec(id)
    if hanh_dong == "dung":
        return dung_viec(id)
    raise ValueError("hanh_dong: trang_thai | chon | giao | xem | dung")


# ---------------- giao diện (tkinter) ----------------
def khung(cha, ten, bao=None):
    """Khung hai dòng 'Codex (ChatGPT)' và 'Google Antigravity' đặt dưới mục Tài khoản Claude.
    ten: tên cổng MCP của phần mềm (ketnoi-ketoan, quan-gia, bang-luong, skill-ke-toan). bao(chữ): cách hiện thông báo."""
    from tkinter import messagebox, ttk
    import queue
    f = ttk.Frame(cha)
    nhan = {}
    hang = queue.Queue()  # luồng nền chỉ bỏ kết quả vào đây; luồng giao diện tự lấy ra (Tk không cho gọi từ luồng khác)

    def _doc_hang():
        try:
            while True:
                fn, kq = hang.get_nowait()
                try:
                    fn(kq)
                except Exception:  # noqa: BLE001 – một nút lỗi không làm dừng khung
                    pass
        except queue.Empty:
            pass
        try:
            f.after(200, _doc_hang)
        except Exception:  # noqa: BLE001 – cửa sổ đã đóng
            pass

    def _bao(s):
        (bao or (lambda x: messagebox.showinfo("Codex / Antigravity", x)))(s)

    def nen(viec, xong=None):
        def chay():
            try:
                kq = viec()
            except Exception as ex:  # noqa: BLE001
                kq = f"Lỗi: {ex}"
            hang.put((xong or _bao, kq))
        threading.Thread(target=chay, daemon=True).start()

    def _hien(ai, kq):
        if not isinstance(kq, tuple):
            nhan[ai].config(text=f"{AI[ai]}: {kq}", foreground="#B00020")
            return
        ok, chu, m = kq
        mcp = {"da": "MCP đã kết nối", "khac": "MCP trỏ bản khác – bấm Kết nối MCP", "chua": "MCP chưa kết nối"}.get(m, "")
        nhan[ai].config(text=f"{AI[ai]}: {'✔ ' if ok else ''}{chu}" + (f" · {mcp}" if mcp else ""),
                        foreground="#1B7F3B" if ok and m == "da" else ("#B26A00" if ok is not None else "#666666"))

    def lam_moi(ai):
        nhan[ai].config(text=f"{AI[ai]}: đang kiểm tra…", foreground="#666666")

        def doc():
            ok, chu = trang_thai_dang_nhap(ai)
            return ok, chu, (trang_thai_mcp(ai, ten) if ok is not None else None)
        nen(doc, lambda kq, a=ai: _hien(a, kq))

    def sau(ai, ham):
        nen(ham, lambda s, a=ai: (_bao(s), lam_moi(a)))

    import tkinter as tk
    r0 = ttk.Frame(f)
    r0.pack(fill="x", pady=(2, 4))
    ttk.Label(r0, text="AI cho mọi nút AI (nhập liệu, phân tích, xử lý, học, nhật ký) – chung cả 4 phần mềm:",
              font=("Segoe UI", 9, "bold")).pack(side="left")
    ten_sang_ma = {v: k for k, v in TEN_AI.items()}
    v_ai = tk.StringVar(value=TEN_AI.get(dang_chon(ten), "Claude Code"))
    cb = ttk.Combobox(r0, textvariable=v_ai, values=list(TEN_AI.values()), state="readonly", width=22)
    cb.pack(side="left", padx=4)

    def _doi_ai(_e=None):
        a = ten_sang_ma.get(v_ai.get(), "claude")
        try:
            chon(a)
            _bao(f"Từ giờ mọi nút AI của 4 phần mềm dùng {TEN_AI[a]}"
                 + ("." if a == "claude" else " – cần đã cài, Đăng nhập và Kết nối MCP ở dòng bên dưới."))
        except Exception as ex:  # noqa: BLE001
            _bao(f"Lỗi: {ex}")
    cb.bind("<<ComboboxSelected>>", _doi_ai)
    ttk.Label(r0, text="AI giao việc cho nhau qua MCP ai_giao_viec (ai giao là sếp của việc đó)", foreground="#666666").pack(side="left", padx=6)
    for ai in AI:
        r = ttk.Frame(f)
        r.pack(fill="x", pady=2)
        nhan[ai] = ttk.Label(r, text=f"{AI[ai]}: …", width=60)
        nhan[ai].pack(side="left")
        ttk.Button(r, text=f"Đăng nhập {AI[ai].split(' (')[0].replace('Google ', '')}",
                   command=lambda a=ai: sau(a, lambda: mo_dang_nhap(a))).pack(side="left", padx=3)
        ttk.Button(r, text="Đăng xuất / đổi tài khoản", command=lambda a=ai: sau(a, lambda: dang_xuat(a))).pack(side="left", padx=3)
        ttk.Button(r, text="Kết nối MCP", command=lambda a=ai: sau(a, lambda: ket_noi(a, ten))).pack(side="left", padx=3)
        ttk.Button(r, text="Gỡ MCP", command=lambda a=ai: sau(a, lambda: go(a, ten))).pack(side="left", padx=3)
        ttk.Button(r, text="Kiểm tra lại", command=lambda a=ai: lam_moi(a)).pack(side="left", padx=3)
        f.after(400, lambda a=ai: lam_moi(a))
    f.after(200, _doc_hang)
    return f


if __name__ == "__main__":
    import tempfile
    tam = tempfile.mkdtemp(prefix="_ai_khac_")  # hồ sơ tạm: không đụng cấu hình Codex / Antigravity thật
    os.environ.update(CODEX_HOME=os.path.join(tam, "codex"), USERPROFILE=tam, HOME=tam)
    os.makedirs(os.environ["CODEX_HOME"], exist_ok=True)

    def lenh_mcp(ten):  # noqa: F811 – lệnh giả cho phép thử
        return sys.executable, ["--mcp"], {"BO_NAO_CHUNG": r"X:\nao thu"}
    for ai in AI:
        if not _exe(ai):
            print("bỏ qua", ai, "(chưa cài)")
            continue
        assert trang_thai_mcp(ai, "thu-ai-khac") == "chua", ai
        print(ket_noi(ai, "thu-ai-khac"))
        assert trang_thai_mcp(ai, "thu-ai-khac") == "da", (ai, _muc_mcp(ai, "thu-ai-khac"))
        print(go(ai, "thu-ai-khac"))
        assert trang_thai_mcp(ai, "thu-ai-khac") == "chua", ai
    shutil.rmtree(tam, ignore_errors=True)
    print("OK ai_khac")
