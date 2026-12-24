"""Grabbing the screen on Windows without making the cursor flicker.

Qt's `QScreen.grabWindow` copies the screen with ``BitBlt`` and the
``CAPTUREBLT`` flag, and Windows hides and shows the cursor for each copy
with that flag. Without it, the copy is as fast, and still has the windows
that Windows composes, like poetk's overlay.
"""

import sys

from PySide6.QtGui import QImage, QScreen

if sys.platform == "win32":  # pragma: no cover - tests use Qt's offscreen platform
    import ctypes
    from ctypes import wintypes

    from PySide6.QtGui import QNativeInterface

    _SRCCOPY = 0x00CC0020

    class _MonitorInfo(ctypes.Structure):
        _fields_ = (
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
        )

    class _BitmapInfoHeader(ctypes.Structure):
        _fields_ = (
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
        )

    _user32 = ctypes.WinDLL("user32")
    _gdi32 = ctypes.WinDLL("gdi32")
    _user32.GetDC.argtypes = (wintypes.HWND,)
    _user32.GetDC.restype = wintypes.HDC
    _user32.ReleaseDC.argtypes = (wintypes.HWND, wintypes.HDC)
    _user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.POINTER(_MonitorInfo))
    _gdi32.CreateCompatibleDC.argtypes = (wintypes.HDC,)
    _gdi32.CreateCompatibleDC.restype = wintypes.HDC
    _gdi32.CreateCompatibleBitmap.argtypes = (wintypes.HDC, ctypes.c_int, ctypes.c_int)
    _gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    _gdi32.SelectObject.argtypes = (wintypes.HDC, wintypes.HGDIOBJ)
    _gdi32.SelectObject.restype = wintypes.HGDIOBJ
    _gdi32.BitBlt.argtypes = (
        wintypes.HDC,
        *(ctypes.c_int,) * 4,
        wintypes.HDC,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.DWORD,
    )
    _gdi32.GetDIBits.argtypes = (
        wintypes.HDC,
        wintypes.HBITMAP,
        wintypes.UINT,
        wintypes.UINT,
        ctypes.c_void_p,
        ctypes.POINTER(_BitmapInfoHeader),
        wintypes.UINT,
    )
    _gdi32.DeleteObject.argtypes = (wintypes.HGDIOBJ,)
    _gdi32.DeleteDC.argtypes = (wintypes.HDC,)

    def grab_without_flicker(
        screen: QScreen, area: tuple[int, int, int, int] | None
    ) -> QImage:
        """Like `poetk.tool.grab_screen`, with ``BitBlt`` but no ``CAPTUREBLT``."""
        ratio = screen.devicePixelRatio()
        size = screen.size()
        logical = area or (0, 0, size.width(), size.height())
        x, y, width, height = (round(value * ratio) for value in logical)
        left, top = _origin(screen)
        image = QImage(width, height, QImage.Format.Format_RGB32)
        screen_dc = _user32.GetDC(None)
        memory_dc = _gdi32.CreateCompatibleDC(screen_dc)
        bitmap = _gdi32.CreateCompatibleBitmap(screen_dc, width, height)
        try:
            previous = _gdi32.SelectObject(memory_dc, bitmap)
            _gdi32.BitBlt(
                memory_dc, 0, 0, width, height, screen_dc, left + x, top + y, _SRCCOPY
            )
            _gdi32.SelectObject(memory_dc, previous)
            # A negative height asks for the rows top to bottom, as QImage has them.
            header = _BitmapInfoHeader(
                ctypes.sizeof(_BitmapInfoHeader), width, -height, 1, 32
            )
            pixels = (ctypes.c_char * image.sizeInBytes()).from_buffer(image.bits())
            _gdi32.GetDIBits(memory_dc, bitmap, 0, height, pixels, header, 0)
        finally:
            _gdi32.DeleteObject(bitmap)
            _gdi32.DeleteDC(memory_dc)
            _user32.ReleaseDC(None, screen_dc)
        image.setDevicePixelRatio(ratio)
        return image

    def _origin(screen: QScreen) -> tuple[int, int]:
        """Where ``screen`` is on the desktop, in the pixels of the screens."""
        native = screen.nativeInterface()
        if not isinstance(native, QNativeInterface.QWindowsScreen):
            return 0, 0
        info = _MonitorInfo(ctypes.sizeof(_MonitorInfo))
        _user32.GetMonitorInfoW(native.handle(), info)
        return info.rcMonitor.left, info.rcMonitor.top
