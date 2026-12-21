"""Gọi thẳng API Windows (ctypes) thay cho PowerShell ẩn trong bộ cài.

Bộ cài cũ chạy `powershell -EncodedCommand ...` không cửa sổ để tạo lối tắt và
liệt kê tiến trình – đúng kiểu mã độc hay dùng nên Kaspersky (PDM:Trojan.Win32.Generic)
chặn và xóa bộ cài. Mô-đun này làm cùng việc mà không mở tiến trình nào.
"""
import ctypes
import os
import uuid
from ctypes import wintypes

_ole32 = ctypes.OleDLL("ole32")
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)


def _guid(s):
    return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)


_CLSID_ShellLink = _guid("00021401-0000-0000-C000-000000000046")
_IID_IShellLinkW = _guid("000214F9-0000-0000-C000-000000000046")
_IID_IPersistFile = _guid("0000010b-0000-0000-C000-000000000046")


def _goi(p, chi_so, *kieu_va_gt):
    """Gọi phương thức thứ chi_so trong vtable của giao diện COM p."""
    vt = ctypes.cast(ctypes.cast(p, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    kieu = [k for k, _ in kieu_va_gt]
    gt = [v for _, v in kieu_va_gt]
    ham = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *kieu)(vt[chi_so])
    return ham(p, *gt)


def tao_loi_tat(lnk, dich, thu_muc="", mo_ta="", tham_so=""):
    """Tạo file .lnk bằng IShellLinkW + IPersistFile (không PowerShell)."""
    os.makedirs(os.path.dirname(lnk), exist_ok=True)
    try:
        _ole32.CoInitialize(None)
        da_init = True
    except OSError:          # RPC_E_CHANGED_MODE: luồng đã khởi tạo COM kiểu khác – dùng luôn
        da_init = False
    sl = ctypes.c_void_p()
    pf = ctypes.c_void_p()
    try:
        _ole32.CoCreateInstance(_CLSID_ShellLink, None, 1, _IID_IShellLinkW, ctypes.byref(sl))
        W = wintypes.LPCWSTR
        _goi(sl, 20, (W, dich))                      # SetPath
        if tham_so:
            _goi(sl, 11, (W, tham_so))               # SetArguments
        if thu_muc:
            _goi(sl, 9, (W, thu_muc))                # SetWorkingDirectory
        if mo_ta:
            _goi(sl, 7, (W, mo_ta))                  # SetDescription
        _goi(sl, 17, (W, dich), (ctypes.c_int, 0))   # SetIconLocation
        _goi(sl, 0, (ctypes.c_void_p, ctypes.cast(_IID_IPersistFile, ctypes.c_void_p)),
             (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(pf)))   # QueryInterface
        _goi(pf, 6, (W, lnk), (wintypes.BOOL, True))  # IPersistFile::Save
    finally:
        for p in (pf, sl):
            if p:
                _goi(p, 2)                           # Release
        if da_init:
            _ole32.CoUninitialize()
    if not os.path.isfile(lnk):
        raise RuntimeError("không tạo được lối tắt")


class _PE(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


_k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
_k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
_k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE)]
_k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE)]
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
_k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                             ctypes.POINTER(wintypes.DWORD)]


def tien_trinh_theo_ten(ten_exe):
    """[(pid, đường dẫn đầy đủ)] của các tiến trình có tên ten_exe (không PowerShell)."""
    snap = _k32.CreateToolhelp32Snapshot(0x2, 0)   # TH32CS_SNAPPROCESS
    if not snap or snap == ctypes.c_void_p(-1).value:
        return []
    kq = []
    try:
        e = _PE()
        e.dwSize = ctypes.sizeof(_PE)
        ok = _k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == ten_exe.lower():
                h = _k32.OpenProcess(0x1000, False, e.th32ProcessID)   # PROCESS_QUERY_LIMITED_INFORMATION
                duong = ""
                if h:
                    buf = ctypes.create_unicode_buffer(32768)
                    n = wintypes.DWORD(len(buf))
                    if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                        duong = buf.value
                    _k32.CloseHandle(h)
                kq.append((e.th32ProcessID, duong))
            ok = _k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        _k32.CloseHandle(snap)
    return kq


def dung_tien_trinh(pid):
    """Dừng một tiến trình theo PID (thay cho taskkill /F)."""
    h = _k32.OpenProcess(0x0001, False, int(pid))   # PROCESS_TERMINATE
    if h:
        try:
            _k32.TerminateProcess(h, 1)
        finally:
            _k32.CloseHandle(h)
