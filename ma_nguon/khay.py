# -*- coding: utf-8 -*-
"""BIỂU TƯỢNG KHAY ĐỒNG HỒ (system tray) – dùng chung cho 4 phần mềm 3TTAX, chỉ thư viện chuẩn (ctypes + Win32).
Bản CHUẨN ở C:\\KetNoiKeToan\\ma_nguon\\khay.py, chép nguyên văn sang Quản gia, Bảng lương, Phân tích rủi ro.

    k = Khay("Kết nối Kế toán", "app.ico", [("Mở phần mềm", mo), None, ("Thoát", thoat)], khi_bam=mo)
    k.bat()                         # luồng riêng có vòng nhận tin của Windows
    k.bao("Tiêu đề", "Nội dung")    # bong bóng thông báo ở khay
    k.tat()

Với tkinter: callback chạy ở luồng khay -> dùng gan_tk(root, k) để chuyển sang luồng giao diện (hàng đợi + after)."""
import ctypes
import os
import queue
import threading
from ctypes import wintypes

_u32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None
_s32 = ctypes.WinDLL("shell32", use_last_error=True) if os.name == "nt" else None
_k32 = ctypes.WinDLL("kernel32", use_last_error=True) if os.name == "nt" else None

WM_USER, WM_COMMAND, WM_DESTROY, WM_CLOSE = 0x0400, 0x0111, 0x0002, 0x0010
WM_LBUTTONUP, WM_LBUTTONDBLCLK, WM_RBUTTONUP = 0x0202, 0x0203, 0x0205
WM_TRAY = WM_USER + 20
NIM_ADD, NIM_MODIFY, NIM_DELETE, NIM_SETVERSION = 0, 1, 2, 4
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 1, 2, 4, 0x10
NIIF_INFO, NIIF_WARNING, NIIF_ERROR = 1, 2, 3
MF_STRING, MF_SEPARATOR, MF_GRAYED = 0, 0x800, 1
TPM_RIGHTBUTTON, TPM_RETURNCMD = 2, 0x100
IMAGE_ICON, LR_LOADFROMFILE, LR_DEFAULTSIZE = 1, 0x10, 0x40

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON), ("hCursor", wintypes.HANDLE),
                ("hbrBackground", wintypes.HBRUSH), ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT), ("uFlags", wintypes.UINT),
                ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON), ("szTip", ctypes.c_wchar * 128),
                ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD), ("szInfo", ctypes.c_wchar * 256),
                ("uVersion", wintypes.UINT), ("szInfoTitle", ctypes.c_wchar * 64), ("dwInfoFlags", wintypes.DWORD),
                ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", wintypes.HICON)]


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class MSG(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT), ("wParam", wintypes.WPARAM), ("lParam", wintypes.LPARAM),
                ("time", wintypes.DWORD), ("pt", POINT)]


if _u32:
    _u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _u32.DefWindowProcW.restype = LRESULT
    _u32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                                     ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
    _u32.CreateWindowExW.restype = wintypes.HWND
    _u32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    _u32.LoadImageW.restype = wintypes.HANDLE
    _u32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPVOID]
    _u32.LoadIconW.restype = wintypes.HICON
    _u32.CreatePopupMenu.restype = wintypes.HMENU
    _u32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
    _u32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.LPVOID]
    _u32.TrackPopupMenu.restype = ctypes.c_int
    _u32.DestroyMenu.argtypes = [wintypes.HMENU]
    _u32.DestroyWindow.argtypes = [wintypes.HWND]
    _u32.SetForegroundWindow.argtypes = [wintypes.HWND]
    _u32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    _u32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
    _u32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
    _u32.DispatchMessageW.restype = LRESULT
    _u32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _u32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
    _u32.RegisterWindowMessageW.restype = wintypes.UINT
    _u32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    _s32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    _s32.Shell_NotifyIconW.restype = wintypes.BOOL
    _s32.ExtractIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT]
    _s32.ExtractIconW.restype = wintypes.HICON
    _k32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    _k32.GetModuleHandleW.restype = wintypes.HMODULE


def co_the():
    """Máy có khay hệ thống (Windows) không."""
    return _u32 is not None


class Khay:
    """menu: list (nhãn, hàm) | None (gạch ngang) | (nhãn, None) (mờ, chỉ hiển thị). khi_bam: bấm/nhấp đúp biểu tượng."""
    _dem = 0

    def __init__(self, tip, ico=None, menu=None, khi_bam=None):
        self.tip, self.ico, self.menu, self.khi_bam = str(tip)[:127], ico, list(menu or []), khi_bam
        self.hwnd = None
        self._hicon = None
        self._san = threading.Event()
        self._luong = None
        self._proc = WNDPROC(self._wndproc)  # giữ tham chiếu: không để Python thu hồi
        Khay._dem += 1
        self._lop = f"Khay3TTAX_{os.getpid()}_{Khay._dem}"
        self._wm_taskbar = 0

    # ---------- bật / tắt ----------
    def bat(self, cho=5):
        if not co_the():
            return False
        self._luong = threading.Thread(target=self._chay, name="khay", daemon=True)
        self._luong.start()
        self._san.wait(cho)
        return bool(self.hwnd)

    def tat(self):
        if self.hwnd:
            _u32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)
            if self._luong and self._luong is not threading.current_thread():
                self._luong.join(3)

    def doi_tip(self, tip):
        self.tip = str(tip)[:127]
        if self.hwnd:
            nid = self._nid(NIF_TIP)
            _s32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def bao(self, tieu_de, noi_dung, muc="thong_tin"):
        """Bong bóng thông báo ở khay (Windows 10/11 hiện thành thông báo ở góc màn hình)."""
        if not self.hwnd:
            return False
        nid = self._nid(NIF_INFO)
        nid.szInfoTitle = str(tieu_de)[:63]
        nid.szInfo = str(noi_dung)[:255]
        nid.dwInfoFlags = NIIF_ERROR if muc == "loi" else NIIF_WARNING if muc in ("canh_bao", "quan_trong") else NIIF_INFO
        return bool(_s32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid)))

    # ---------- bên trong ----------
    def _nap_icon(self):
        h = None
        if self.ico and os.path.isfile(self.ico):
            if self.ico.lower().endswith(".ico"):
                h = _u32.LoadImageW(None, self.ico, IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE)
            else:  # .exe: biểu tượng đầu tiên của file
                h = _s32.ExtractIconW(_k32.GetModuleHandleW(None), self.ico, 0)
                h = h if h and h > 1 else None
        return h or _u32.LoadIconW(None, ctypes.c_void_p(32512))  # IDI_APPLICATION

    def _nid(self, co):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd, nid.uID, nid.uFlags = self.hwnd, 1, co
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = self._hicon
        nid.szTip = self.tip
        return nid

    def _them(self):
        nid = self._nid(NIF_MESSAGE | NIF_ICON | NIF_TIP)
        ok = _s32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
        nid.uVersion = 4
        _s32.Shell_NotifyIconW(NIM_SETVERSION, ctypes.byref(nid))
        return ok

    def _chay(self):
        hinst = _k32.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.lpfnWndProc, wc.hInstance, wc.lpszClassName = self._proc, hinst, self._lop
        _u32.RegisterClassW(ctypes.byref(wc))
        self.hwnd = _u32.CreateWindowExW(0, self._lop, self._lop, 0, 0, 0, 0, 0, None, None, hinst, None)
        self._hicon = self._nap_icon()
        self._wm_taskbar = _u32.RegisterWindowMessageW("TaskbarCreated")  # Explorer khởi động lại -> thêm lại biểu tượng
        self._them()
        self._san.set()
        msg = MSG()
        while _u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            _u32.TranslateMessage(ctypes.byref(msg))
            _u32.DispatchMessageW(ctypes.byref(msg))
        self.hwnd = None

    def _goi(self, ham):
        if ham:
            try:
                ham()
            except Exception:  # noqa: BLE001 – lỗi trong lệnh menu không được làm chết khay
                pass

    def _hien_menu(self):
        hm = _u32.CreatePopupMenu()
        lenh = {}
        for i, m in enumerate(self.menu, 1):
            if m is None:
                _u32.AppendMenuW(hm, MF_SEPARATOR, 0, None)
            else:
                _u32.AppendMenuW(hm, MF_STRING | (MF_GRAYED if m[1] is None else 0), i, str(m[0]))
                lenh[i] = m[1]
        pt = POINT()
        _u32.GetCursorPos(ctypes.byref(pt))
        _u32.SetForegroundWindow(self.hwnd)
        chon = _u32.TrackPopupMenu(hm, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, self.hwnd, None)
        _u32.PostMessageW(self.hwnd, 0, 0, 0)
        _u32.DestroyMenu(hm)
        self._goi(lenh.get(chon))

    def _wndproc(self, hwnd, msg, wp, lp):
        if msg == WM_TRAY:
            su_kien = lp & 0xFFFF
            if su_kien in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                self._goi(self.khi_bam)
            elif su_kien in (WM_RBUTTONUP, 0x007B):  # 0x7B = WM_CONTEXTMENU (NOTIFYICON_VERSION_4)
                self._hien_menu()
            return 0
        if self._wm_taskbar and msg == self._wm_taskbar:
            self._them()
            return 0
        if msg == WM_CLOSE:
            nid = self._nid(0)
            _s32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
            _u32.DestroyWindow(hwnd)
            return 0
        if msg == WM_DESTROY:
            _u32.PostQuitMessage(0)
            return 0
        return _u32.DefWindowProcW(hwnd, msg, wp, lp)


def gan_tk(root, chu_ky=250):
    """Hàng đợi chuyển lệnh từ luồng khay sang luồng tkinter. -> hàm boc(f) để gói callback của menu."""
    q = queue.Queue()

    def bom():
        try:
            while True:
                q.get_nowait()()
        except queue.Empty:
            pass
        except Exception:  # noqa: BLE001
            pass
        try:
            root.after(chu_ky, bom)
        except Exception:  # noqa: BLE001 – cửa sổ đã đóng
            pass
    root.after(chu_ky, bom)
    return lambda f: (lambda: q.put(f))


def an_xuong_khay(root, ten, ico, thoat, mo_them=None, khi_dong="an"):
    """Gắn khay cho cửa sổ tkinter `root`: nút X -> ẩn xuống khay (khi_dong='an'), menu: Mở / [mo_them…] / Thoát hẳn.
    thoat: hàm thoát hẳn (lưu dữ liệu rồi destroy). mo_them: [(nhãn, hàm) | None]. -> đối tượng Khay (None nếu không có khay)."""
    if not co_the():
        return None
    boc = gan_tk(root)

    def hien():
        try:
            root.deiconify()
            root.state("normal")
            root.lift()
            root.focus_force()
        except Exception:  # noqa: BLE001
            pass
    menu = [(f"Mở {ten}", boc(hien))]
    for m in mo_them or []:
        menu.append(None if m is None else (m[0], boc(m[1]) if m[1] else None))
    menu += [None, ("Thoát hẳn", boc(thoat))]
    k = Khay(ten, ico, menu, khi_bam=boc(hien))
    if not k.bat():
        return None
    k.boc = boc
    if khi_dong == "an":
        da_bao = []

        def dong():
            root.withdraw()
            if not da_bao:
                da_bao.append(1)
                k.bao(ten, "Phần mềm vẫn chạy ngầm dưới khay đồng hồ. Bấm biểu tượng để mở lại, chuột phải → Thoát hẳn để tắt.")
        root.protocol("WM_DELETE_WINDOW", dong)
    root.bind("<Destroy>", lambda e: k.tat() if e.widget is root else None, add="+")
    return k


def theo_doi_thong_bao(root, khay, ten, chu_ky=30000):
    """Mỗi chu_ky ms: thông báo chung mới (bo_nao_chung.thong_bao_moi) -> bong bóng ở khay. Lỗi/quan trọng mới hiện;
    thông tin thường chỉ đổi dòng gợi ý của biểu tượng."""
    def kiem():
        try:
            import bo_nao_chung as b
            moi = [x for x in b.thong_bao_moi(ten) if x.get("nguon") != ten or x.get("muc") == "loi"]
            quan = [x for x in moi if x.get("muc") in ("loi", "quan_trong", "canh_bao")]
            if quan:
                x = quan[-1]
                khay.bao(f"{b.TEN_PM.get(x.get('nguon'), x.get('nguon'))}" + (f" (+{len(quan) - 1})" if len(quan) > 1 else ""),
                         x["noi_dung"], x.get("muc"))
        except Exception:  # noqa: BLE001 – thông báo là phụ
            pass
        try:
            root.after(chu_ky, kiem)
        except Exception:  # noqa: BLE001
            pass
    root.after(5000, kiem)


if __name__ == "__main__":  # thử nhanh: biểu tượng hiện 4 giây rồi tắt
    import time
    kh = Khay("Thử khay 3TTAX", None, [("Mục 1", lambda: print("mục 1")), None, ("Thoát", lambda: None)])
    print("bat", kh.bat())
    print("bao", kh.bao("Thử", "Bong bóng thông báo"))
    time.sleep(4)
    kh.tat()
    print("tat", kh.hwnd is None)
    print("OK khay")
