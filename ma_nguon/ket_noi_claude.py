# -*- coding: utf-8 -*-
"""Kết nối MCP Phần mềm Quản lý công việc với Claude (Claude Code + Claude Desktop), giống cách Kết nối Kế toán đang kết nối:
ghi khai báo vào file cấu hình MCP (sao lưu trước khi sửa) và kiểm tra kết nối bằng cách chạy thử máy chủ MCP."""
import glob
import json
import os
import shutil
import subprocess
import time

MCP = "quan-ly-cong-viec"
NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def cau_hinh_desktop():
    la, ra = os.environ.get("LOCALAPPDATA", ""), os.environ.get("APPDATA", "")
    ds = [os.path.join(ra, "Claude", "claude_desktop_config.json")]
    ds += glob.glob(os.path.join(la, "Packages", "Claude_*", "LocalCache", "Roaming", "Claude", "claude_desktop_config.json"))
    ds += glob.glob(os.path.join(la, "Claude-Data", "*", "claude_desktop_config.json"))
    co = [p for p in dict.fromkeys(ds) if os.path.isfile(p)]
    if not co and (os.path.isdir(os.path.join(ra, "Claude")) or glob.glob(os.path.join(la, "Packages", "Claude_*"))):
        co = [ds[0]]
    return co


def cau_hinh_code():
    return os.path.expanduser("~/.claude.json")


def sua_json(p, ham, log=print):
    du = {}
    if os.path.isfile(p):
        try:
            du = json.load(open(p, encoding="utf-8-sig"))
        except ValueError as e:
            log(f"  Bỏ qua {p}: file JSON lỗi ({e})")
            return False
        shutil.copy2(p, f"{p}.bak-quanlycongviec-{time.strftime('%Y%m%d_%H%M%S')}")
    ham(du)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(du, f, ensure_ascii=False, indent=2)
    os.replace(p + ".tmp", p)
    return True


def _claude_cli():
    try:
        import ai_khac
        c = ai_khac.tim_claude()
        if c:
            return c
    except Exception:  # noqa: BLE001
        pass
    p = shutil.which("claude") or os.path.join(os.path.expanduser("~"), ".local", "bin", "claude.exe")
    return p if p and os.path.isfile(p) else None


def ket_noi(exe, log=print, code=True, desktop=True, env=None):
    """Khai MCP quan-ly-cong-viec (exe --mcp) cho Claude Code (phạm vi user) và Claude Desktop. env: vd {"BO_NAO_CHUNG": thư mục}."""
    kq, env = [], dict(env or {})
    if code:
        cli = _claude_cli()
        da = False
        if cli:
            subprocess.run([cli, "mcp", "remove", MCP, "-s", "user"], capture_output=True, text=True, creationflags=NO_WIN)
            r = subprocess.run([cli, "mcp", "add", MCP, "-s", "user"] + sum([["-e", f"{k}={v}"] for k, v in env.items()], []) + ["--", exe, "--mcp"], capture_output=True, text=True,
                               creationflags=NO_WIN)
            da = r.returncode == 0
            if da:
                log(f"MCP Claude Code: claude mcp add {MCP} (phạm vi user)")
        if not da and sua_json(cau_hinh_code(), lambda d: d.setdefault("mcpServers", {}).__setitem__(
                MCP, {"type": "stdio", "command": exe, "args": ["--mcp"], "env": env}), log):
            log(f"MCP Claude Code: {cau_hinh_code()}")
            da = True
        kq.append(("Claude Code", da))
    if desktop:
        ds = cau_hinh_desktop()
        if not ds:
            log("Chưa thấy Claude Desktop trên máy – bỏ qua")
        for p in ds:
            if sua_json(p, lambda d: d.setdefault("mcpServers", {}).__setitem__(MCP, {"command": exe, "args": ["--mcp"], **({"env": env} if env else {})}), log):
                log(f"MCP Claude Desktop: {p}")
                kq.append(("Claude Desktop", True))
    return kq


def go(log=print):
    cli = _claude_cli()
    if cli:
        subprocess.run([cli, "mcp", "remove", MCP, "-s", "user"], capture_output=True, text=True, creationflags=NO_WIN)
    p = cau_hinh_code()
    if os.path.isfile(p):
        try:
            if MCP in (json.load(open(p, encoding="utf-8-sig")).get("mcpServers") or {}):
                sua_json(p, lambda d: d.get("mcpServers", {}).pop(MCP, None), log)
        except ValueError:
            pass
    for p in cau_hinh_desktop():
        if os.path.isfile(p):
            sua_json(p, lambda d: d.get("mcpServers", {}).pop(MCP, None), log)
    log("Đã gỡ MCP quan-ly-cong-viec khỏi Claude")


def da_khai():
    """Claude Code / Desktop đã khai MCP quan-ly-cong-viec chưa, trỏ vào đâu."""
    out = {}
    try:
        x = (json.load(open(cau_hinh_code(), encoding="utf-8-sig")).get("mcpServers") or {}).get(MCP)
        out["Claude Code"] = x.get("command") if x else None
    except (OSError, ValueError):
        out["Claude Code"] = None
    for p in cau_hinh_desktop():
        try:
            x = (json.load(open(p, encoding="utf-8-sig")).get("mcpServers") or {}).get(MCP)
            out[f"Claude Desktop ({os.path.basename(os.path.dirname(os.path.dirname(p))) or 'Claude'})"] = x.get("command") if x else None
        except (OSError, ValueError):
            out["Claude Desktop"] = None
    return out


def kiem_tra(lenh, cho=40):
    """Chạy máy chủ MCP (lenh), initialize + tools/list. -> {ok, so_cong_cu, loi}"""
    import threading
    try:
        p = subprocess.Popen(lenh, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WIN)
    except OSError as e:
        return {"ok": False, "loi": str(e)}
    hen = threading.Timer(cho, p.kill)
    hen.start()
    try:
        def gui(d):
            p.stdin.write((json.dumps(d) + "\n").encode())
            p.stdin.flush()

        def doc(i):
            for dong in iter(p.stdout.readline, b""):
                try:
                    m = json.loads(dong)
                except ValueError:
                    continue
                if m.get("id") == i:
                    return m
            return {}
        gui({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                                                          "clientInfo": {"name": "kiem-tra", "version": "1"}}})
        a = doc(1)
        gui({"jsonrpc": "2.0", "method": "notifications/initialized"})
        gui({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        b = doc(2)
        n = len((b.get("result") or {}).get("tools") or [])
        return {"ok": bool(a.get("result")) and n > 0, "so_cong_cu": n,
                "ten": ((a.get("result") or {}).get("serverInfo") or {}).get("name")}
    except OSError as e:
        return {"ok": False, "loi": str(e)}
    finally:
        hen.cancel()
        p.kill()
