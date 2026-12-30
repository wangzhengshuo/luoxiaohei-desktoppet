"""Local activity signals. No typed keys, titles, media content or audio are logged."""
from __future__ import annotations

import asyncio
from collections import deque
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import os
import re
import threading
import time
import uuid

from .windows_state import desktop_unlocked


@dataclass(frozen=True)
class MediaState:
    playing: bool = False
    video: bool = False


def choose_activity(now, last_key, *, foreground="other", playing=False, audible=False, video=False):
    if 0 <= now - last_key < 1.6:
        return "typing"
    if (foreground == "video_app" or foreground == "video_web" and (playing or audible)
            or foreground == "browser" and video and playing):
        return "watching"
    if playing or audible:
        return "music"
    return "idle"


class KeyboardPulse:
    """The callback retains one timestamp only; it never dereferences key data."""
    def __init__(self):
        self.last_at = -100.
        self.ready = False
        self.thread_id = 0
        self.thread = None
        self.closed = threading.Event()

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.closed.clear()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
        result_type = ctypes.c_ssize_t
        callback_type = ctypes.WINFUNCTYPE(result_type, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user.SetWindowsHookExW.argtypes = [ctypes.c_int, callback_type, wintypes.HINSTANCE, wintypes.DWORD]
        user.SetWindowsHookExW.restype = wintypes.HANDLE
        user.CallNextHookEx.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user.CallNextHookEx.restype = result_type
        user.UnhookWindowsHookEx.argtypes = [wintypes.HANDLE]
        user.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
        kernel.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel.GetModuleHandleW.restype = wintypes.HMODULE
        self.thread_id = kernel.GetCurrentThreadId()
        message = wintypes.MSG()
        user.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)

        def pulse(code, message_kind, opaque_data):
            if code >= 0 and message_kind in (0x0100, 0x0104):
                self.last_at = time.monotonic()
            return user.CallNextHookEx(None, code, message_kind, opaque_data)

        self.callback = callback_type(pulse)
        hook = user.SetWindowsHookExW(13, self.callback, kernel.GetModuleHandleW(None), 0)
        self.ready = bool(hook)
        if not hook:
            return
        try:
            while not self.closed.is_set() and user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                user.TranslateMessage(ctypes.byref(message))
                user.DispatchMessageW(ctypes.byref(message))
        finally:
            user.UnhookWindowsHookEx(hook)
            self.ready = False

    def stop(self):
        self.closed.set()
        if self.thread_id:
            ctypes.windll.user32.PostThreadMessageW(self.thread_id, 0x0012, 0, 0)


VIDEO_APPS = {"douyin.exe", "tiktok.exe", "qqvideo.exe", "qyplayer.exe", "qyclient.exe",
    "iqiyi.exe", "potplayermini64.exe", "potplayermini.exe", "vlc.exe", "mpv.exe", "youku.exe"}
BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "360chrome.exe", "360se.exe", "sogouexplorer.exe"}
VIDEO_TITLE = re.compile(r"抖音|哔哩哔哩|bilibili|腾讯视频|爱奇艺|优酷|youtube|netflix|视频|电视剧|电影", re.I)


def foreground_kind():
    user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                               ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    hwnd, owner = user.GetForegroundWindow(), wintypes.DWORD()
    user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
    handle = kernel.OpenProcess(0x1000, False, owner.value)
    if not handle:
        return "other"
    try:
        path, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        if not kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
            return "other"
        name = os.path.basename(path.value).casefold()
    finally:
        kernel.CloseHandle(handle)
    if name in VIDEO_APPS:
        return "video_app"
    if name in BROWSERS:
        title = ctypes.create_unicode_buffer(256)
        user.GetWindowTextW(hwnd, title, 256)
        if VIDEO_TITLE.search(title.value):
            return "video_web"
        return "browser"
    return "other"


class AudioPeak:
    """Only reads the speaker level meter, not an audio stream or recording."""
    def __init__(self):
        self.objects = []
        self.initialized = False
        self.meter = None

    @staticmethod
    def _guid(value):
        return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(value).bytes_le)

    @staticmethod
    def _call(obj, index, *types):
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[index])

    @staticmethod
    def _check(result):
        if result < 0:
            raise OSError("Output meter unavailable")

    def open(self):
        com = ctypes.windll.ole32
        com.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        result = com.CoInitializeEx(None, 0)
        if result != -2147417850:
            self._check(result)
            self.initialized = True
        enum, device, meter = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
        clsid = self._guid("bcde0395-e52f-467c-8e3d-c4579291692e")
        iid = self._guid("a95664d2-9614-4f35-a746-de8db63617e6")
        com.CoCreateInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD,
                                       ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        try:
            self._check(com.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(enum)))
            self.objects.append(enum)
            self._check(self._call(enum, 4, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))(
                enum, 0, 1, ctypes.byref(device)))
            self.objects.append(device)
            iid = self._guid("c02216f6-8c67-4b5b-9d00-d008e73e0064")
            self._check(self._call(device, 3, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p))(device, ctypes.byref(iid), 23, None, ctypes.byref(meter)))
            self.objects.append(meter)
            self.meter = meter
            return self
        except Exception:
            self.close()
            raise

    def read(self):
        level = ctypes.c_float()
        self._check(self._call(self.meter, 3, ctypes.POINTER(ctypes.c_float))(self.meter, ctypes.byref(level)))
        return level.value

    def close(self):
        for obj in reversed(self.objects):
            self._call(obj, 2)(obj)
        self.objects.clear()
        self.meter = None
        if self.initialized:
            ctypes.windll.ole32.CoUninitialize()
            self.initialized = False


class ActivityObserver:
    def __init__(self):
        self.keyboard = KeyboardPulse()
        self.closed = threading.Event()
        self.media_ready = self.audio_ready = False
        self.media_mode = "idle"
        self.thread = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.closed.clear()
        self.keyboard.start()
        self.thread = threading.Thread(target=lambda: asyncio.run(self._monitor()), daemon=True)
        self.thread.start()

    def current(self, now=None):
        if now is None:
            now = time.monotonic()
        if self.keyboard.ready and 0 <= now - self.keyboard.last_at < 1.6:
            return "typing"
        return self.media_mode

    async def _monitor(self):
        manager, meter = None, None
        samples = deque(maxlen=6)
        last_audible = -100.
        last_media = last_retry = -100.
        media = MediaState()
        try:
            while not self.closed.is_set():
                now = time.monotonic()
                if now - last_retry > 12:
                    last_retry = now
                    if manager is None:
                        try:
                            from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager
                            manager = await asyncio.wait_for(GlobalSystemMediaTransportControlsSessionManager.request_async(), 3)
                            self.media_ready = True
                        except Exception:
                            self.media_ready = False
                    if meter is None:
                        try:
                            meter = AudioPeak().open()
                            self.audio_ready = True
                        except Exception:
                            self.audio_ready = False
                if not desktop_unlocked():
                    self.media_mode = "idle"
                    self.keyboard.last_at = -100.
                    samples.clear()
                    last_audible = -100.
                    await asyncio.sleep(.3)
                    continue
                if now - last_media >= 1:
                    last_media = now
                    try:
                        values = [s.get_playback_info() for s in manager.get_sessions()] if manager else []
                        media = MediaState(any(int(info.playback_status) == 4 for info in values),
                            any(int(info.playback_status) == 4 and info.playback_type is not None
                                and int(info.playback_type) == 2 for info in values))
                    except Exception:
                        manager, self.media_ready, media = None, False, MediaState()
                peak = 0.
                if meter:
                    try:
                        peak = meter.read()
                    except Exception:
                        meter.close()
                        meter, self.audio_ready = None, False
                samples.append(peak > .002)
                if len(samples) >= 4 and sum(samples) >= 4:
                    last_audible = now
                audible = now - last_audible < 2.
                kind = foreground_kind()
                self.media_mode = choose_activity(now, -100., foreground=kind,
                                                  playing=media.playing, audible=audible, video=media.video)
                await asyncio.sleep(.25)
        finally:
            if meter:
                meter.close()

    def stop(self):
        self.closed.set()
        self.keyboard.stop()
        self.media_mode = "idle"
