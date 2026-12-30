"""Native per-pixel transparency without taking focus from the user's application."""
import ctypes
from ctypes import wintypes
import struct


class Blend(ctypes.Structure):
    _fields_ = [("operation", ctypes.c_ubyte), ("flags", ctypes.c_ubyte),
                ("alpha", ctypes.c_ubyte), ("format", ctypes.c_ubyte)]


class LayeredWindow:
    def __init__(self, root, width, height):
        self.root, self.width, self.height = root, width, height
        self.position = None
        self.user32, self.gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
        user, gdi = self.user32, self.gdi32
        user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        user.GetAncestor.restype = wintypes.HWND
        user.GetDC.argtypes = [wintypes.HWND]
        user.GetDC.restype = wintypes.HDC
        user.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        gdi.CreateCompatibleDC.argtypes = [wintypes.HDC]
        gdi.CreateCompatibleDC.restype = wintypes.HDC
        gdi.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT,
            ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
        gdi.CreateDIBSection.restype = wintypes.HBITMAP
        gdi.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
        gdi.SelectObject.restype = wintypes.HGDIOBJ
        gdi.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        gdi.DeleteDC.argtypes = [wintypes.HDC]
        user.UpdateLayeredWindow.argtypes = [wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT),
            ctypes.POINTER(wintypes.SIZE), wintypes.HDC, ctypes.POINTER(wintypes.POINT),
            wintypes.COLORREF, ctypes.POINTER(Blend), wintypes.DWORD]
        self.hwnd = user.GetAncestor(root.winfo_id(), 2)
        user.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        user.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
        user.SetWindowLongW(self.hwnd, -20, user.GetWindowLongW(self.hwnd, -20) | 0x80000 | 0x80 | 0x08000000)
        self.screen = user.GetDC(None)
        self.memory = gdi.CreateCompatibleDC(self.screen)
        self.bits = ctypes.c_void_p()
        header = struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, width * height * 4, 0, 0, 0, 0)
        self.bitmap = gdi.CreateDIBSection(self.screen, header, 0, ctypes.byref(self.bits), None, 0)
        if not self.bitmap:
            raise OSError("无法创建桌宠的透明窗口。")
        self.previous = gdi.SelectObject(self.memory, self.bitmap)

    def present(self, raw):
        if len(raw) != self.width * self.height * 4:
            raise ValueError("透明帧尺寸不正确。")
        ctypes.memmove(self.bits, raw, len(raw))
        point = wintypes.POINT(*(self.position or (self.root.winfo_x(), self.root.winfo_y())))
        size, origin, blend = wintypes.SIZE(self.width, self.height), wintypes.POINT(0, 0), Blend(0, 0, 255, 1)
        if not self.user32.UpdateLayeredWindow(self.hwnd, self.screen, ctypes.byref(point), ctypes.byref(size),
                self.memory, ctypes.byref(origin), 0, ctypes.byref(blend), 2):
            raise OSError("无法更新桌宠窗口。")

    def close(self):
        self.gdi32.SelectObject(self.memory, self.previous)
        self.gdi32.DeleteObject(self.bitmap)
        self.gdi32.DeleteDC(self.memory)
        self.user32.ReleaseDC(None, self.screen)

    def click_through(self, enabled):
        style = self.user32.GetWindowLongW(self.hwnd, -20)
        self.user32.SetWindowLongW(self.hwnd, -20, style | 0x20 if enabled else style & ~0x20)
