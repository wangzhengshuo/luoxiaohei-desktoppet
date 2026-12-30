"""Quiet focus and break timers; no notifications, audio or external services."""
from dataclasses import dataclass


@dataclass
class FocusTimer:
    phase: str = "off"
    deadline: float = 0.
    remaining: float = 0.
    paused: bool = False
    cycles: int = 0

    def start(self, now, minutes=25):
        self.phase, self.deadline, self.paused = "focus", now + minutes * 60, False

    def pause(self, now):
        if self.phase == "off":
            return
        if self.paused:
            self.deadline = now + self.remaining
        else:
            self.remaining = max(0., self.deadline - now)
        self.paused = not self.paused

    def stop(self):
        self.phase, self.paused = "off", False

    def tick(self, now):
        if self.phase == "off" or self.paused or now < self.deadline:
            return ""
        if self.phase == "focus":
            self.phase, self.deadline = "break", now + 5 * 60
            self.cycles += 1
            return "专注完成，伸个懒腰休息五分钟"
        self.phase, self.deadline = "focus", now + 25 * 60
        return "休息好啦，一起继续吧"

    def label(self, now):
        if self.phase == "off":
            return ""
        seconds = max(0, round(self.remaining if self.paused else self.deadline - now))
        return ("暂停 " if self.paused else "专注 " if self.phase == "focus" else "休息 ") + f"{seconds//60:02}:{seconds%60:02}"
