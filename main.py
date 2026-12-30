"""Xiaohei Wander entry point. Run with pythonw.exe for a console-free window."""

import ctypes
import os
from pathlib import Path
import sys
import traceback

if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("Xiaohei Wander requires Windows 10 or later.")
    try:
        # A named mutex prevents accidental duplicate instances and hotkey conflicts.
        ctypes.windll.kernel32.CreateMutexW.restype = ctypes.c_void_p
        instance_mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\XiaoheiWanderDesktopCompanion")
        if ctypes.windll.kernel32.GetLastError() == 183:
            ctypes.windll.user32.MessageBoxW(None, "小黑已经在桌面上啦。从系统托盘可以找回它、打开菜单或调节外观。", "小黑漫游", 0x40)
            raise SystemExit(0)
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (OSError, AttributeError):
            ctypes.windll.user32.SetProcessDPIAware()
        from friday.pet_app import PetApp
        app=PetApp()
        if '--appearance' in sys.argv:app.root.after(350,app.show_appearance)
        app.run()
    except Exception:
        error = traceback.format_exc()
        log = (Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).parent) / "data"
        log.mkdir(exist_ok=True)
        (log / "startup.log").write_text(error, encoding="utf-8")
        ctypes.windll.user32.MessageBoxW(None, "小黑未能启动。详情已写入程序旁的 data\\startup.log。", "罗小黑桌宠", 0x10)
        sys.exit(1)
