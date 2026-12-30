"""A little draggable bouncy ball, confined to the user's current work area."""
import math
import tkinter as tk
from PIL import Image, ImageDraw
from .layered_window import LayeredWindow


class BallToy:
    def __init__(self, parent, x, y, bounds):
        self.root = tk.Toplevel(parent)
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.geometry("44x44+0+0")
        self.root.update_idletasks()
        self.window = LayeredWindow(self.root, 44, 44)
        self.x, self.y, self.bounds = x, y, bounds
        self.vx, self.vy = 90., -130.
        self.held = self.closed = False
        self.last_nudge = -100.
        self.frame = Image.new("RGBA", (44, 44))
        draw = ImageDraw.Draw(self.frame)
        draw.ellipse((5, 5, 38, 38), fill=(242, 168, 144, 255), outline=(169, 109, 111, 255), width=2)
        draw.arc((10, 10, 32, 32), 160, 330, fill=(255, 227, 202, 240), width=3)
        draw.ellipse((11, 9, 17, 14), fill=(255, 244, 224, 255))
        self.raw = self.frame.convert("RGBa").tobytes("raw", "BGRa")
        self.root.bind("<ButtonPress-1>", self._press)
        self.root.bind("<B1-Motion>", self._drag)
        self.root.bind("<ButtonRelease-1>", self._release)
        self.root.bind("<Button-3>", lambda event: self.close())
        self.root.deiconify()

    def _press(self, event):
        self.held = True
        self.origin = event.x_root, event.y_root, self.x, self.y
        self.vx = self.vy = 0.

    def _drag(self, event):
        old = self.x, self.y
        self.x = max(self.bounds[0], min(self.bounds[2] - 44, self.origin[2] + event.x_root - self.origin[0]))
        self.y = max(self.bounds[1], min(self.bounds[3] - 44, self.origin[3] + event.y_root - self.origin[1]))
        self.vx = max(-360, min(360, (self.x - old[0]) * 18))
        self.vy = max(-260, min(260, (self.y - old[1]) * 18))

    def _release(self, event):
        self.held = False

    def tick(self, dt):
        if self.closed:
            return
        if not self.held:
            self.vy = min(650, self.vy + 900 * dt)
            self.x += self.vx * dt
            self.y += self.vy * dt
            if self.x < self.bounds[0] or self.x > self.bounds[2] - 44:
                self.x = max(self.bounds[0], min(self.bounds[2] - 44, self.x))
                self.vx *= -.7
            if self.y >= self.bounds[3] - 44:
                self.y = self.bounds[3] - 44
                self.vy = -abs(self.vy) * .54 if abs(self.vy) > 40 else 0.
                self.vx *= math.exp(-dt * 1.5)
        self.window.position = (round(self.x), round(self.y))
        self.window.present(self.raw)

    def nudge(self, direction, now):
        if self.held or now - self.last_nudge < 1.2:
            return
        self.last_nudge = now
        self.vx, self.vy = direction * 200, -210.

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.window.close()
        self.root.destroy()
