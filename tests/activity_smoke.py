"""Test native typing detection using one key sent only to this disposable window."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import sys
import time
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from friday.activity import ActivityObserver
from friday.config import DATA
from friday.windows_state import desktop_unlocked

user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
user.GetForegroundWindow.restype = wintypes.HWND
user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user.GetAncestor.restype = wintypes.HWND
user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user.SetForegroundWindow.argtypes = [wintypes.HWND]
user.BringWindowToTop.argtypes = [wintypes.HWND]
user.IsWindow.argtypes = [wintypes.HWND]
previous = user.GetForegroundWindow()
root = tk.Tk()
root.title("小黑 · 打字联动检查")
root.geometry("390x110+100+100")
root.attributes("-topmost", True)
tk.Label(root, text="正在检查本地打字联动，完成后自动关闭").pack(pady=8)
entry = tk.Entry(root)
entry.pack(padx=12, fill="x")
sensor = ActivityObserver()
sensor.start()
report, finished = {}, False


class Key(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]


class Payload(ctypes.Union):
    _fields_ = [("key", Key), ("padding", ctypes.c_byte * 32)]


class Input(ctypes.Structure):
    _fields_ = [("kind", wintypes.DWORD), ("payload", Payload)]


def finish(error=None):
    global finished
    if finished:
        return
    finished = True
    report.update(result="failed" if error else "passed", media_api=sensor.media_ready,
                  speaker_meter=sensor.audio_ready, typed_content_saved=False)
    if error:
        report["error"] = str(error)
    sensor.stop()
    (DATA / "activity-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    root.destroy()
    if previous and user.IsWindow(previous):
        user.SetForegroundWindow(previous)


def verify():
    if sensor.current() != "typing":
        finish("Native keyboard activity was not detected")
    else:
        report["typing_detected"] = True
        finish()


def send():
    try:
        assert desktop_unlocked(), "Desktop is locked"
        assert sensor.keyboard.ready, "Keyboard hook is unavailable"
        root.update_idletasks()
        hwnd = user.GetAncestor(root.winfo_id(), 2)
        foreground = user.GetForegroundWindow()
        current_thread = kernel.GetCurrentThreadId()
        other_thread = user.GetWindowThreadProcessId(foreground, None) if foreground else 0
        attached = other_thread and other_thread != current_thread and user.AttachThreadInput(current_thread, other_thread, True)
        try:
            user.BringWindowToTop(hwnd)
            user.SetForegroundWindow(hwnd)
            entry.focus_force()
        finally:
            if attached:
                user.AttachThreadInput(current_thread, other_thread, False)
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(user.GetForegroundWindow(), ctypes.byref(owner))
        assert owner.value == os.getpid() and user.GetForegroundWindow() == hwnd, "Test window did not own focus; nothing was typed"
        assert not any(user.GetAsyncKeyState(code) & 0x8000 for code in (0x10, 0x11, 0x12, 0x5B, 0x5C)), "A modifier is held; nothing was typed"
        events = (Input * 2)()
        for event, flags in zip(events, (4, 6)):
            event.kind = 1
            event.payload.key = Key(0, 0x41, flags, 0, 0)
        user.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int]
        assert user.GetForegroundWindow() == hwnd
        assert user.SendInput(2, events, ctypes.sizeof(Input)) == 2, "Windows rejected test input"
        report["keyboard_hook"] = True
        root.after(120, verify)
    except Exception as error:
        finish(error)


root.after(1200, send)
root.after(6000, lambda: finish("Activity check timed out"))
root.protocol("WM_DELETE_WINDOW", lambda: finish("Test window closed"))
root.mainloop()
if report.get("result") != "passed":
    raise SystemExit(1)
