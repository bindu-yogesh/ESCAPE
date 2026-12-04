"""Genuine Windows Smart Pulse companion: Win32 System Tray, Native Floating Widget & Desktop Notifications."""

from __future__ import annotations

import argparse
import ctypes
import json
import logging
import os
import queue
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from ctypes import wintypes
from typing import Any

logger = logging.getLogger("revive.companion")

IS_WINDOWS = sys.platform == "win32"

# Oatstone Warm Palette tokens (zero #FFFFFF / #000000)
OAT_BG = "#F6F3EE"
OAT_SURFACE = "#EBE4D8"
OAT_BORDER = "#DFD6C7"
OAT_CLAY = "#B8A387"
OAT_INK = "#26221E"
OAT_MUTED = "#7A7267"
OAT_TONE_HEX = {
    "ok": "#2E5E43",
    "warn": "#8A5311",
    "danger": "#943229",
    "learning": "#B8A387",
    "paused": "#7A7267",
}

TONE_RGB = {
    "ok": (0x2E, 0x5E, 0x43),
    "warn": (0x8A, 0x53, 0x11),
    "danger": (0x94, 0x32, 0x29),
    "learning": (0xB8, 0xA3, 0x87),
    "paused": (0x7A, 0x72, 0x67),
}

# Win32 Constants
WM_USER = 0x0400
WM_TRAYICON = WM_USER + 20
WM_DESTROY = 0x0002
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
NIN_BALLOONUSERCLICK = 0x0405

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
NIF_INFO = 0x00000010
NIIF_INFO = 0x00000001
NIIF_WARNING = 0x00000002

MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
MF_GRAYED = 0x00000001
TPM_LEFTALIGN = 0x0000
TPM_BOTTOMALIGN = 0x0020
TPM_RETURNCMD = 0x0100

CMD_OPEN = 1001
CMD_SHOW_WIDGET = 1003
CMD_HIDE_WIDGET = 1004
CMD_TOGGLE_PAUSE = 1005
CMD_EXIT = 1006

SPI_GETWORKAREA = 0x0030


def build_tray_menu_items(status: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Build deterministic tray menu specification matching monitoring and widget state."""
    st = status or {}
    label = str(st.get("learning_label") or "Monitoring")
    headline = str(st.get("headline") or "Revive Smart Pulse")
    paused = bool(st.get("paused", False))
    widget_vis = bool(st.get("widget_visible", True))

    return [
        {"id": 0, "label": f"Smart Pulse: {label}", "enabled": False},
        {"id": 0, "label": f"Status: {headline[:46]}", "enabled": False},
        {"separator": True},
        {"id": CMD_OPEN, "label": "Open Revive", "enabled": True},
        {"id": CMD_SHOW_WIDGET if not widget_vis else CMD_HIDE_WIDGET, "label": "Show Smart Pulse" if not widget_vis else "Hide Smart Pulse", "enabled": True},
        {"id": CMD_TOGGLE_PAUSE, "label": "Resume Monitoring" if paused else "Pause Monitoring", "enabled": True},
        {"separator": True},
        {"id": CMD_EXIT, "label": "Exit Revive", "enabled": True},
    ]


def format_widget_view_model(status: dict[str, Any] | None) -> dict[str, Any]:
    """Translate /pulse/status payload into compact plain-language widget display fields."""
    if not status:
        return {
            "tone": "learning",
            "color": OAT_TONE_HEX["learning"],
            "badge": "Monitoring",
            "headline": "Connecting to Smart Pulse",
            "summary": "Waiting for background observations.",
            "has_alert": False,
            "alert": None,
            "paused": False,
            "widget_visible": True,
        }
    tone = str(status.get("status_tone") or "learning")
    alert = status.get("active_alert")
    show_alert = bool(alert and not alert.get("snoozed") and not alert.get("dismissed"))
    return {
        "tone": tone,
        "color": OAT_TONE_HEX.get(tone, OAT_CLAY),
        "badge": str(status.get("learning_label") or "Monitoring"),
        "headline": str(status.get("headline") or "Your computer is doing well"),
        "summary": str(status.get("summary") or ""),
        "has_alert": show_alert,
        "alert": alert if show_alert else None,
        "paused": bool(status.get("paused", False)),
        "widget_visible": bool(status.get("widget_visible", True)),
    }


def _http_json(url: str, method: str = "GET", payload: dict[str, Any] | None = None, timeout: float = 2.5) -> dict[str, Any] | None:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None


if IS_WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
    ]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
    user32.LoadIconW.restype = wintypes.HICON
    user32.DestroyIcon.argtypes = [wintypes.HICON]
    user32.DestroyIcon.restype = wintypes.BOOL
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.PostQuitMessage.argtypes = [ctypes.c_int]
    user32.PostQuitMessage.restype = None
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.ReleaseDC.restype = ctypes.c_int
    user32.CreatePopupMenu.argtypes = []
    user32.CreatePopupMenu.restype = wintypes.HMENU
    user32.DestroyMenu.argtypes = [wintypes.HMENU]
    user32.DestroyMenu.restype = wintypes.BOOL
    user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.WPARAM, wintypes.LPCWSTR]
    user32.AppendMenuW.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    user32.GetCursorPos.restype = wintypes.BOOL
    user32.TrackPopupMenu.argtypes = [
        wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, wintypes.HWND, ctypes.POINTER(wintypes.RECT),
    ]
    user32.TrackPopupMenu.restype = wintypes.BOOL
    user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.GetMessageW.restype = wintypes.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.TranslateMessage.restype = wintypes.BOOL
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.restype = LRESULT
    user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, wintypes.LPVOID, wintypes.UINT]
    user32.SystemParametersInfoW.restype = wintypes.BOOL
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND

    gdi32.CreateDIBSection.argtypes = [
        wintypes.HDC, wintypes.LPVOID, wintypes.UINT,
        ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
    ]
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.CreateBitmap.argtypes = [ctypes.c_int, ctypes.c_int, wintypes.UINT, wintypes.UINT, wintypes.LPVOID]
    gdi32.CreateBitmap.restype = wintypes.HBITMAP
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteObject.restype = wintypes.BOOL

    shell32.Shell_NotifyIconW.restype = wintypes.BOOL

    class WNDCLASSEXW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.UINT),
            ("style", wintypes.UINT),
            ("lpfnWndProc", WNDPROC),
            ("cbClsExtra", ctypes.c_int),
            ("cbWndExtra", ctypes.c_int),
            ("hInstance", wintypes.HINSTANCE),
            ("hIcon", wintypes.HICON),
            ("hCursor", wintypes.HANDLE),
            ("hbrBackground", wintypes.HBRUSH),
            ("lpszMenuName", wintypes.LPCWSTR),
            ("lpszClassName", wintypes.LPCWSTR),
            ("hIconSm", wintypes.HICON),
        ]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("hWnd", wintypes.HWND),
            ("uID", wintypes.UINT),
            ("uFlags", wintypes.UINT),
            ("uCallbackMessage", wintypes.UINT),
            ("hIcon", wintypes.HICON),
            ("szTip", wintypes.WCHAR * 128),
            ("dwState", wintypes.DWORD),
            ("dwStateMask", wintypes.DWORD),
            ("szInfo", wintypes.WCHAR * 256),
            ("uVersion", wintypes.UINT),
            ("szInfoTitle", wintypes.WCHAR * 64),
            ("dwInfoFlags", wintypes.DWORD),
            ("guidItem", ctypes.c_byte * 16),
            ("hBalloonIcon", wintypes.HICON),
        ]

    class ICONINFO(ctypes.Structure):
        _fields_ = [
            ("fIcon", wintypes.BOOL),
            ("xHotspot", wintypes.DWORD),
            ("yHotspot", wintypes.DWORD),
            ("hbmMask", wintypes.HBITMAP),
            ("hbmColor", wintypes.HBITMAP),
        ]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD),
            ("biWidth", wintypes.LONG),
            ("biHeight", wintypes.LONG),
            ("biPlanes", wintypes.WORD),
            ("biBitCount", wintypes.WORD),
            ("biCompression", wintypes.DWORD),
            ("biSizeImage", wintypes.DWORD),
            ("biXPelsPerMeter", wintypes.LONG),
            ("biYPelsPerMeter", wintypes.LONG),
            ("biClrUsed", wintypes.DWORD),
            ("biClrImportant", wintypes.DWORD),
        ]

    user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    user32.RegisterClassExW.restype = wintypes.ATOM
    user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, wintypes.HINSTANCE]
    user32.UnregisterClassW.restype = wintypes.BOOL
    shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    shell32.Shell_NotifyIconW.restype = wintypes.BOOL

    def create_status_hicon(tone: str) -> int:
        """Create a crisp 16x16 Win32 circular badge HICON in Oatstone status palette."""
        size = 16
        rgb = TONE_RGB.get(tone, TONE_RGB["learning"])
        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = size
        bmi.biHeight = -size
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0

        ppv_bits = ctypes.c_void_p()
        hdc = user32.GetDC(0)
        hbm_color = gdi32.CreateDIBSection(hdc, ctypes.byref(bmi), 0, ctypes.byref(ppv_bits), None, 0)
        user32.ReleaseDC(0, hdc)
        if not hbm_color or not ppv_bits.value:
            return int(user32.LoadIconW(None, ctypes.cast(32512, wintypes.LPCWSTR)))

        pixels = (ctypes.c_uint32 * (size * size)).from_address(ppv_bits.value)
        cx = cy = (size - 1) / 2.0
        r_outer = 7.0
        r_inner = 5.2
        r, g, b = rgb
        ring_argb = (0xFF << 24) | (0xF6 << 16) | (0xF3 << 8) | 0xEE
        fill_argb = (0xFF << 24) | (r << 16) | (g << 8) | b

        for y in range(size):
            for x in range(size):
                dist = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
                idx = y * size + x
                if dist <= r_inner:
                    pixels[idx] = fill_argb
                elif dist <= r_outer:
                    pixels[idx] = ring_argb
                else:
                    pixels[idx] = 0x00000000

        hbm_mask = gdi32.CreateBitmap(size, size, 1, 1, None)
        ii = ICONINFO(fIcon=True, xHotspot=0, yHotspot=0, hbmMask=hbm_mask, hbmColor=hbm_color)
        user32.CreateIconIndirect.argtypes = [ctypes.POINTER(ICONINFO)]
        user32.CreateIconIndirect.restype = wintypes.HICON
        hicon = user32.CreateIconIndirect(ctypes.byref(ii))
        gdi32.DeleteObject(hbm_color)
        gdi32.DeleteObject(hbm_mask)
        return int(hicon) if hicon else int(user32.LoadIconW(None, ctypes.cast(32512, wintypes.LPCWSTR)))

    def get_work_area() -> tuple[int, int, int, int]:
        rect = wintypes.RECT()
        if user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
            return int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)
        return 0, 0, 1280, 720

    def has_shell_tray() -> bool:
        """Return True when Explorer's taskbar tray host (Shell_TrayWnd) is reachable in this desktop session."""
        return bool(user32.FindWindowW("Shell_TrayWnd", None))

    def acquire_single_instance_mutex(name: str) -> int | None:
        handle = kernel32.CreateMutexW(None, False, name)
        err = ctypes.get_last_error()
        if not handle or err == 183:
            if handle:
                kernel32.CloseHandle(handle)
            return None
        return int(handle)
else:
    def has_shell_tray() -> bool:
        return False

    def create_status_hicon(tone: str) -> int:
        return 0

    def get_work_area() -> tuple[int, int, int, int]:
        return 0, 0, 1280, 720

    def has_shell_tray() -> bool:
        """Return True when Explorer's taskbar tray host (Shell_TrayWnd) is reachable in this desktop session."""
        return bool(user32.FindWindowW("Shell_TrayWnd", None))

    def acquire_single_instance_mutex(name: str) -> int | None:
        return 1


class Win32TrayController:
    """Native Windows notification-area tray icon + Win32 balloon desktop notifications."""

    def __init__(self, base_url: str, cmd_queue: queue.Queue[str]) -> None:
        self.base_url = base_url.rstrip("/")
        self.cmd_queue = cmd_queue
        self.hwnd: int = 0
        self.hicon: int = 0
        self.current_tone: str = "learning"
        self.latest_status: dict[str, Any] | None = None
        self.added: bool = False
        self.ready_event = threading.Event()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._wndproc_ref = None

    def start(self) -> None:
        if not IS_WINDOWS or self._thread is not None:
            self.ready_event.set()
            return
        self._thread = threading.Thread(target=self._run_loop, name="revive-win32-tray", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if IS_WINDOWS and self.hwnd:
            try:
                nid = NOTIFYICONDATAW(cbSize=ctypes.sizeof(NOTIFYICONDATAW), hWnd=self.hwnd, uID=1)
                shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
                self.added = False
                user32.PostMessageW(self.hwnd, WM_DESTROY, 0, 0)
            except Exception:
                pass
        if self.hicon and IS_WINDOWS:
            try:
                user32.DestroyIcon(self.hicon)
            except Exception:
                pass
            self.hicon = 0

    def update_status(self, status: dict[str, Any]) -> None:
        self.latest_status = status
        if not IS_WINDOWS or not self.added or not self.hwnd:
            return
        tone = str(status.get("status_tone") or "learning")
        tip = f"Revive Smart Pulse — {status.get('learning_label', 'Monitoring')}"[:127]
        if tone != self.current_tone:
            old_icon = self.hicon
            self.hicon = create_status_hicon(tone)
            self.current_tone = tone
            if old_icon:
                user32.DestroyIcon(old_icon)
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_ICON | NIF_TIP
        nid.hIcon = self.hicon
        nid.szTip = tip
        shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def show_desktop_notification(self, title: str, message: str, warning: bool = True) -> bool:
        """Emit a genuine Windows Notification Area toast balloon via Shell_NotifyIconW(NIF_INFO)."""
        if not IS_WINDOWS or not self.added or not self.hwnd:
            return False
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_INFO
        nid.szInfoTitle = title[:63]
        nid.szInfo = message[:255]
        nid.dwInfoFlags = NIIF_WARNING if warning else NIIF_INFO
        return bool(shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid)))

    def _show_context_menu(self, hwnd: int) -> None:
        menu = user32.CreatePopupMenu()
        if not menu:
            return
        try:
            for item in build_tray_menu_items(self.latest_status):
                if item.get("separator"):
                    user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
                else:
                    flags = MF_STRING if item["enabled"] else (MF_STRING | MF_GRAYED)
                    user32.AppendMenuW(menu, flags, int(item["id"]), str(item["label"]))

            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetForegroundWindow(hwnd)
            cmd = user32.TrackPopupMenu(
                menu,
                TPM_LEFTALIGN | TPM_BOTTOMALIGN | TPM_RETURNCMD,
                pt.x,
                pt.y,
                0,
                hwnd,
                None,
            )
            if cmd:
                self._dispatch_cmd(int(cmd))
        finally:
            user32.DestroyMenu(menu)

    def _dispatch_cmd(self, cmd: int) -> None:
        if cmd == CMD_OPEN:
            webbrowser.open(f"{self.base_url}/?view=care")
        elif cmd == CMD_SHOW_WIDGET:
            self.cmd_queue.put("show_widget")
        elif cmd == CMD_HIDE_WIDGET:
            self.cmd_queue.put("hide_widget")
        elif cmd == CMD_TOGGLE_PAUSE:
            self.cmd_queue.put("toggle_pause")
        elif cmd == CMD_EXIT:
            self.cmd_queue.put("exit_all")

    def _run_loop(self) -> None:
        hinst = kernel32.GetModuleHandleW(None)
        cls_name = f"ReviveSmartPulseTray_{os.getpid()}"

        def _wnd_proc(hwnd: int, msg: int, wparam: int, lparam: int) -> int:
            if msg == WM_TRAYICON:
                ev = lparam & 0xFFFF
                if ev == WM_RBUTTONUP:
                    self._show_context_menu(hwnd)
                    return 0
                if ev in (WM_LBUTTONDBLCLK, NIN_BALLOONUSERCLICK):
                    webbrowser.open(f"{self.base_url}/?view=care")
                    return 0
                if ev == WM_LBUTTONUP:
                    self.cmd_queue.put("toggle_widget")
                    return 0
            elif msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            return int(user32.DefWindowProcW(hwnd, msg, wparam, lparam))

        self._wndproc_ref = WNDPROC(_wnd_proc)
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = hinst
        wc.lpszClassName = cls_name
        user32.RegisterClassExW(ctypes.byref(wc))

        self.hwnd = int(user32.CreateWindowExW(0, cls_name, "ReviveTrayHost", 0, 0, 0, 0, 0, 0, 0, hinst, None))
        if not self.hwnd:
            self.ready_event.set()
            return

        self.hicon = create_status_hicon("learning")
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = self.hicon
        nid.szTip = "Revive Smart Pulse — Monitoring"
        self.added = bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)))
        self.ready_event.set()

        msg = wintypes.MSG()
        while not self._stop_event.is_set():
            ret = user32.GetMessageW(ctypes.byref(msg), 0, 0, 0)
            if ret <= 0:
                break
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))


class SmartPulseDesktopApp:
    """Native Tkinter floating widget + Win32 tray host running smoothly outside the browser."""

    def __init__(self, port: int = 8000) -> None:
        import tkinter as tk

        self.port = port
        self.base_url = f"http://127.0.0.1:{port}"
        self.cmd_queue: queue.Queue[str] = queue.Queue()
        self.tray = Win32TrayController(self.base_url, self.cmd_queue)
        self.latest_status: dict[str, Any] | None = None
        self._last_notified_alert_id: str | None = None
        self._minimized = False
        self._drag_x = 0
        self._drag_y = 0
        self._running = True

        self.root = tk.Tk()
        self.root.title("Revive Smart Pulse")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=OAT_BORDER)

        self.outer = tk.Frame(self.root, bg=OAT_BG, bd=1, highlightthickness=1, highlightbackground=OAT_BORDER)
        self.outer.pack(fill="both", expand=True, padx=1, pady=1)

        self.header = tk.Frame(self.outer, bg=OAT_SURFACE, cursor="fleur")
        self.header.pack(fill="x")
        self.dot_canvas = tk.Canvas(self.header, width=14, height=14, bg=OAT_SURFACE, highlightthickness=0)
        self.dot_canvas.pack(side="left", padx=(10, 6), pady=8)
        self.dot_id = self.dot_canvas.create_oval(2, 2, 12, 12, fill=OAT_TONE_HEX["learning"], outline=OAT_SURFACE)

        self.title_lbl = tk.Label(self.header, text="Revive Smart Pulse", bg=OAT_SURFACE, fg=OAT_INK, font=("Segoe UI", 9, "bold"))
        self.title_lbl.pack(side="left", pady=8)

        btn_cfg = {"bg": OAT_SURFACE, "fg": OAT_MUTED, "activebackground": OAT_BORDER, "activeforeground": OAT_INK, "bd": 0, "font": ("Segoe UI", 9), "cursor": "hand2", "padx": 5}
        self.close_btn = tk.Button(self.header, text="×", command=self.hide_widget, **btn_cfg)
        self.close_btn.pack(side="right", padx=(0, 6))
        self.hide_btn = tk.Button(self.header, text="Hide", command=self.hide_widget, **btn_cfg)
        self.hide_btn.pack(side="right")
        self.min_btn = tk.Button(self.header, text="—", command=self.toggle_minimize, **btn_cfg)
        self.min_btn.pack(side="right")

        for w in (self.header, self.title_lbl, self.dot_canvas):
            w.bind("<Button-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)

        self.body = tk.Frame(self.outer, bg=OAT_BG)
        self.body.pack(fill="both", expand=True, padx=12, pady=(8, 10))

        self.badge_lbl = tk.Label(self.body, text="Monitoring", bg=OAT_SURFACE, fg=OAT_INK, font=("Segoe UI", 8, "bold"), padx=8, pady=2)
        self.badge_lbl.pack(anchor="w")

        self.headline_lbl = tk.Label(self.body, text="Learning your computer", bg=OAT_BG, fg=OAT_INK, font=("Segoe UI", 10, "bold"), wraplength=275, justify="left", anchor="w", cursor="hand2")
        self.headline_lbl.pack(fill="x", pady=(6, 2))
        self.headline_lbl.bind("<Button-1>", lambda _e: self.open_revive("pulse"))

        self.summary_lbl = tk.Label(self.body, text="Watching performance quietly in the background.", bg=OAT_BG, fg=OAT_MUTED, font=("Segoe UI", 9), wraplength=275, justify="left", anchor="w")
        self.summary_lbl.pack(fill="x", pady=(0, 8))

        self.alert_frame = tk.Frame(self.body, bg=OAT_SURFACE, highlightbackground=OAT_CLAY, highlightthickness=1, padx=8, pady=8)
        self.alert_next_lbl = tk.Label(self.alert_frame, text="", bg=OAT_SURFACE, fg=OAT_INK, font=("Segoe UI", 8), wraplength=255, justify="left", anchor="w")
        self.alert_next_lbl.pack(fill="x", pady=(0, 6))
        self.alert_btns = tk.Frame(self.alert_frame, bg=OAT_SURFACE)
        self.alert_btns.pack(fill="x")
        self.review_btn = tk.Button(self.alert_btns, text="Review now", bg=OAT_INK, fg=OAT_BG, bd=0, font=("Segoe UI", 8, "bold"), padx=10, pady=4, cursor="hand2", command=lambda: self.open_revive("care"))
        self.review_btn.pack(side="left", padx=(0, 6))
        self.later_btn = tk.Button(self.alert_btns, text="Remind me later", bg=OAT_BG, fg=OAT_INK, bd=1, relief="solid", font=("Segoe UI", 8), padx=8, pady=3, cursor="hand2", command=self.snooze_alert)
        self.later_btn.pack(side="left")

        self.footer = tk.Frame(self.body, bg=OAT_BG)
        self.footer.pack(fill="x", pady=(4, 0))
        self.open_btn = tk.Button(self.footer, text="Open Revive", bg=OAT_SURFACE, fg=OAT_INK, activebackground=OAT_BORDER, bd=0, font=("Segoe UI", 9, "bold"), padx=10, pady=4, cursor="hand2", command=lambda: self.open_revive("care"))
        self.open_btn.pack(side="left")

        self._dock_bottom_right()

    def _dock_bottom_right(self) -> None:
        self.root.update_idletasks()
        w = 310
        h = self.root.winfo_reqheight()
        l, t, r, b = get_work_area()
        x = max(l + 12, r - w - 16)
        y = max(t + 12, b - h - 16)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _start_drag(self, event: Any) -> None:
        self._drag_x = int(event.x)
        self._drag_y = int(event.y)

    def _on_drag(self, event: Any) -> None:
        nx = self.root.winfo_x() + (int(event.x) - self._drag_x)
        ny = self.root.winfo_y() + (int(event.y) - self._drag_y)
        self.root.geometry(f"+{nx}+{ny}")

    def toggle_minimize(self) -> None:
        self._minimized = not self._minimized
        if self._minimized:
            self.body.pack_forget()
            self.min_btn.configure(text="+")
        else:
            self.body.pack(fill="both", expand=True, padx=12, pady=(8, 10))
            self.min_btn.configure(text="—")
        self.root.update_idletasks()
        self.root.geometry(f"310x{self.root.winfo_reqheight()}")

    def open_revive(self, view: str = "care") -> None:
        webbrowser.open(f"{self.base_url}/?view={view}")

    def show_widget(self) -> None:
        threading.Thread(target=_http_json, args=(f"{self.base_url}/pulse/widget", "POST", {"visible": True}), daemon=True).start()
        self.root.deiconify()
        self.root.attributes("-topmost", True)

    def hide_widget(self) -> None:
        threading.Thread(target=_http_json, args=(f"{self.base_url}/pulse/widget", "POST", {"visible": False}), daemon=True).start()
        self.root.withdraw()

    def snooze_alert(self) -> None:
        threading.Thread(target=_http_json, args=(f"{self.base_url}/pulse/snooze", "POST", {"minutes": 30}), daemon=True).start()
        self.alert_frame.pack_forget()
        self._dock_bottom_right()

    def shutdown_all(self) -> None:
        self._running = False
        self.tray.stop()
        threading.Thread(target=_http_json, args=(f"{self.base_url}/system/shutdown", "POST", {}), daemon=True).start()
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass

    def _poll_worker(self) -> None:
        while self._running:
            st = _http_json(f"{self.base_url}/pulse/status?from_tray=1", "GET", timeout=2.0)
            if st is not None:
                self.latest_status = st
                self.tray.update_status(st)
                self.cmd_queue.put("__STATUS__")
            time.sleep(2.5)

    def _apply_status(self) -> None:
        vm = format_widget_view_model(self.latest_status)
        self.dot_canvas.itemconfig(self.dot_id, fill=vm["color"])
        self.badge_lbl.configure(text=vm["badge"])
        self.headline_lbl.configure(text=vm["headline"])
        self.summary_lbl.configure(text=vm["summary"])

        if vm["widget_visible"]:
            if self.root.state() == "withdrawn":
                self.root.deiconify()
        else:
            if self.root.state() != "withdrawn":
                self.root.withdraw()

        alert = vm["alert"]
        if vm["has_alert"] and alert:
            self.alert_next_lbl.configure(text=f"Recommended: {alert.get('recommended_step', 'Review in PC Care')}")
            if not self.alert_frame.winfo_ismapped() and not self._minimized:
                self.alert_frame.pack(fill="x", pady=(0, 8), before=self.footer)
                self._dock_bottom_right()
            aid = str(alert.get("id") or "")
            if aid and aid != self._last_notified_alert_id:
                self._last_notified_alert_id = aid
                self.root.deiconify()
                self.tray.show_desktop_notification(
                    "REVIVE SMART PULSE",
                    f"{alert.get('headline', '')} — {alert.get('message', '')}",
                    warning=(vm["tone"] in ("warn", "danger")),
                )
        else:
            if self.alert_frame.winfo_ismapped():
                self.alert_frame.pack_forget()
                self._dock_bottom_right()

    def _pump_queue(self) -> None:
        if not self._running:
            return
        while True:
            try:
                cmd = self.cmd_queue.get_nowait()
            except queue.Empty:
                break
            if cmd == "__STATUS__":
                self._apply_status()
            elif cmd == "show_widget":
                self.show_widget()
            elif cmd == "hide_widget":
                self.hide_widget()
            elif cmd == "toggle_widget":
                if self.root.state() == "withdrawn":
                    self.show_widget()
                else:
                    self.hide_widget()
            elif cmd == "toggle_pause":
                cur_paused = bool((self.latest_status or {}).get("paused", False))
                threading.Thread(
                    target=_http_json,
                    args=(f"{self.base_url}/pulse/monitoring", "POST", {"paused": not cur_paused}),
                    daemon=True,
                ).start()
            elif cmd == "exit_all":
                self.shutdown_all()
                return
        self.root.after(250, self._pump_queue)

    def run(self) -> None:
        self.tray.start()
        self.tray.ready_event.wait(timeout=2.0)
        threading.Thread(target=self._poll_worker, name="revive-widget-poll", daemon=True).start()
        self.root.after(250, self._pump_queue)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_widget)
        try:
            self.root.mainloop()
        finally:
            self.tray.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Revive Smart Pulse Windows Tray & Floating Widget")
    parser.add_argument("--port", type=int, default=int(os.environ.get("REVIVE_PORT", "8000")))
    args = parser.parse_args(argv)

    mutex = acquire_single_instance_mutex(f"Local\\ReviveSmartPulseCompanion_{args.port}")
    if mutex is None:
        logger.info("Smart Pulse desktop companion is already running on port %d.", args.port)
        return 0

    try:
        app = SmartPulseDesktopApp(port=args.port)
        app.run()
        return 0
    finally:
        if IS_WINDOWS and mutex:
            kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    raise SystemExit(main())
