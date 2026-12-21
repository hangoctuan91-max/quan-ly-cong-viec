# -*- coding: utf-8 -*-
"""Gỡ cài đặt Phần mềm Quản lý công việc (QuanLyCongViec.exe --go): gỡ MCP quan-ly-cong-viec khỏi Claude, lối tắt, mục gỡ cài
đặt Windows, khởi động cùng Windows, khai ở não chung, dừng máy chủ + ghi chú nổi đang chạy, rồi xóa thư mục cài sau khi chương
trình thoát. DỮ LIỆU (việc, chat, ghi chú, lịch, file đính kèm) GIỮ NGUYÊN ở thư mục dữ liệu – cài lại là dùng tiếp.
KHÔNG đụng các phần mềm 3TTAX khác."""
import os
import subprocess
import sys

NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
REG = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\QuanLyCongViec"
TEN = "Phần mềm Quản lý công việc"
EXE = "QuanLyCongViec.exe"


def noi_loi_tat():
    desk = os.path.join(os.path.expanduser("~"), "Desktop")
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf)
        desk = buf.value or desk
    except Exception:  # noqa: BLE001
        pass
    start = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs")
    return [os.path.join(desk, f"{TEN}.lnk"), os.path.join(start, f"{TEN}.lnk")]


ONLINE_URL = "https://claude.ai/artifact/G2rBb13B2XuC3MCsQd19Wa"


def noi_loi_tat_online():
    """Lối tắt web (.url) tới bản online, cạnh mỗi lối tắt của phần mềm."""
    return [os.path.join(os.path.dirname(l), f"{TEN} (online).url") for l in noi_loi_tat()]


def go(d, log=print, hoi=True):
    if hoi:
        try:
            import tkinter as tk
            from tkinter import messagebox
            r = tk.Tk()
            r.withdraw()
            ok = messagebox.askyesno(TEN, f"Gỡ {TEN}?\n\nDữ liệu công việc được giữ lại. Các phần mềm 3TTAX khác KHÔNG bị gỡ.",
                                     parent=r)
            r.destroy()
            if not ok:
                return False
        except Exception:  # noqa: BLE001
            pass
    try:
        import ket_noi_claude
        ket_noi_claude.go(log)
    except Exception as e:  # noqa: BLE001
        log(f"  MCP: {e}")
    for lnk in noi_loi_tat() + noi_loi_tat_online():
        try:
            if os.path.isfile(lnk):
                os.remove(lnk)
        except OSError:
            pass
    try:
        import winreg
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REG)
    except OSError:
        pass
    try:
        import he_thong
        he_thong.dat_khoi_dong(False)
    except Exception:  # noqa: BLE001
        pass
    # dừng các tiến trình của chính bản cài này (máy chủ, ghi chú nổi), trừ tiến trình gỡ đang chạy
    subprocess.run(["taskkill", "/f", "/fi", f"IMAGENAME eq {EXE}", "/fi", f"PID ne {os.getpid()}"], capture_output=True,
                   creationflags=NO_WIN)
    try:
        import bo_nao_chung as bnc
        p = os.path.join(bnc.goc(), "phan_mem", "quan-ly-cong-viec.json")
        if os.path.isfile(p):
            os.remove(p)
    except Exception as e:  # noqa: BLE001
        log(f"  Não chung: {e}")
    d = os.path.abspath(d)
    if os.path.isfile(os.path.join(d, EXE)):  # chỉ xóa đúng thư mục cài phần mềm này
        subprocess.Popen(f'cmd /c ping 127.0.0.1 -n 3 >nul & rmdir /s /q "{d}"', creationflags=NO_WIN | 0x00000008, close_fds=True)
    log(f"Đã gỡ {TEN}")
    return True


if __name__ == "__main__":
    go(os.path.dirname(sys.executable))
