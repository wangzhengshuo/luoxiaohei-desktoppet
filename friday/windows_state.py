"""Read-only Windows desktop state, shared by the pet and local activity sensor."""
import ctypes
from ctypes import wintypes


class MonitorInfo(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("monitor", wintypes.RECT),
                ("work", wintypes.RECT), ("flags", wintypes.DWORD)]


def work_areas():
    user, areas = ctypes.windll.user32, []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
                                      ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
    user.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MonitorInfo)]
    def visit(handle, dc, rectangle, data):
        info = MonitorInfo()
        info.size = ctypes.sizeof(info)
        if user.GetMonitorInfoW(handle, ctypes.byref(info)):
            areas.append((info.work.left, info.work.top, info.work.right, info.work.bottom))
        return True
    user.EnumDisplayMonitors(None, None, callback_type(visit), 0)
    return areas or [(0, 0, user.GetSystemMetrics(0), user.GetSystemMetrics(1))]


def nearest_area(point, areas=None):
    areas = areas or work_areas()
    x, y = point
    def distance(area):
        left, top, right, bottom = area
        return max(left-x, 0, x-right)**2 + max(top-y, 0, y-bottom)**2
    return min(areas, key=distance)


def world_bounds(areas=None):
    areas = areas or work_areas()
    return min(a[0] for a in areas), min(a[1] for a in areas), max(a[2] for a in areas), max(a[3] for a in areas)


def idle_seconds():
    class LastInput(ctypes.Structure):
        _fields_ = [("size", wintypes.UINT), ("tick", wintypes.DWORD)]
    info = LastInput(ctypes.sizeof(LastInput), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0.
    return ((ctypes.windll.kernel32.GetTickCount() - info.tick) & 0xFFFFFFFF) / 1000


def window_rect(hwnd):
    user = ctypes.windll.user32
    user.IsWindow.argtypes = [wintypes.HWND]
    user.IsWindowVisible.argtypes = [wintypes.HWND]
    user.IsIconic.argtypes = [wintypes.HWND]
    user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    if not hwnd or not user.IsWindow(hwnd) or not user.IsWindowVisible(hwnd) or user.IsIconic(hwnd):
        return None
    rectangle = wintypes.RECT()
    if not user.GetWindowRect(hwnd, ctypes.byref(rectangle)):
        return None
    return rectangle.left, rectangle.top, rectangle.right, rectangle.bottom


def ledge_windows(exclude_process):
    user, result = ctypes.windll.user32, []
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, data):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value != exclude_process:
            rect = window_rect(hwnd)
            if rect and rect[2] - rect[0] > 320 and rect[3] - rect[1] > 180 and rect[1] > 80:
                result.append((int(hwnd), rect))
        return len(result) < 20
    user.EnumWindows(callback_type(visit), 0)
    return result


def desktop_unlocked():
    user = ctypes.windll.user32
    user.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user.OpenInputDesktop.restype = wintypes.HANDLE
    user.CloseDesktop.argtypes = [wintypes.HANDLE]
    user.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
        wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    desktop = user.OpenInputDesktop(0, False, 1)
    if not desktop:
        return False
    try:
        name, needed = ctypes.create_unicode_buffer(128), wintypes.DWORD()
        return bool(user.GetUserObjectInformationW(desktop, 2, name, ctypes.sizeof(name),
            ctypes.byref(needed))) and name.value.casefold() == "default"
    finally:
        user.CloseDesktop(desktop)


def caret_rect(exclude_process=0):
    """Read only the caret rectangle of the foreground GUI thread; never read its text."""
    class GuiInfo(ctypes.Structure):
        _fields_=[('size',wintypes.DWORD),('flags',wintypes.DWORD),
            ('active',wintypes.HWND),('focus',wintypes.HWND),('capture',wintypes.HWND),
            ('menu',wintypes.HWND),('moving',wintypes.HWND),('caret',wintypes.HWND),('rect',wintypes.RECT)]
    user=ctypes.windll.user32
    user.GetForegroundWindow.restype=wintypes.HWND
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    user.GetGUIThreadInfo.argtypes=[wintypes.DWORD,ctypes.POINTER(GuiInfo)]
    user.ClientToScreen.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.POINT)]
    owner=wintypes.DWORD();thread=user.GetWindowThreadProcessId(user.GetForegroundWindow(),ctypes.byref(owner))
    if not thread or owner.value==exclude_process:return None
    info=GuiInfo();info.size=ctypes.sizeof(info)
    if not user.GetGUIThreadInfo(thread,ctypes.byref(info)) or not info.caret:return None
    first,last=wintypes.POINT(info.rect.left,info.rect.top),wintypes.POINT(info.rect.right,info.rect.bottom)
    if not user.ClientToScreen(info.caret,ctypes.byref(first)) or not user.ClientToScreen(info.caret,ctypes.byref(last)):return None
    if last.y<=first.y:return None
    return first.x,first.y,max(first.x+2,last.x),last.y
