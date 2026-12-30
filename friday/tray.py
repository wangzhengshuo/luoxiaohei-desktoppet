"""A permanent recovery route; commands are queued onto the Tk thread."""
import threading
from PIL import Image
from .config import HOME


class PetTray:
    def __init__(self, emit):
        self.emit, self.icon, self.ready = emit, None, False

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            from pystray import Icon, Menu, MenuItem
            def item(label, action, default=False):
                return MenuItem(label, lambda icon, entry: self.emit("ui_command", action), default=default)
            menu = Menu(item("显示 / 找回小黑", "recover", True),
                item("追着鼠标玩", "follow"), item("全屏自由跑跳", "roam"), item("乖乖待着", "stay"),
                Menu.SEPARATOR, item("喂小鱼", "feed"), item("喝点水", "drink"), item("逗猫小球", "ball"),
                item("睡觉 / 叫醒", "sleep_toggle"), Menu.SEPARATOR,
                item("大小与透明度…", "appearance"),item("打开完整菜单", "menu"), item("取消鼠标穿透", "solid"),
                item("隐藏小黑", "hide"), item("退出", "quit"))
            with Image.open(HOME / "assets" / "xiaohei" / "xiaohei.ico") as source:
                image = source.convert("RGBA")
            self.icon = Icon("XiaoheiPet", image, "小黑桌宠 · 右键打开菜单", menu)
            def setup(icon):
                icon.visible = True
                self.ready = True
            self.icon.run(setup=setup)
        except Exception:
            self.ready = False

    def stop(self):
        if self.icon:
            self.icon.stop()
        self.ready = False
