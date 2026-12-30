"""Local pet behavior. This module has no model, network or desktop-control tools."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import math
import re

from .geometry import WIDTH, HEIGHT, FOOT_Y, BODY_PAD
from .pet_motion import MotionController
from .pet_life import PetLife


def voice_action(text):
    if not isinstance(text, str) or not text.strip(" ，。！？,.!?\t\n"):
        return None
    text = re.sub(r"[\s，。！？,.!?]", "", text).casefold()
    text = re.sub(r"^(?:你好|嘿|嗨|hey)?(?:nova|罗小黑|小黑)", "", text)
    text = re.sub(r"^(?:请你|请|帮我)", "", text)
    actions = {
        "": "greet", "你好": "greet", "你在吗": "greet", "你叫什么": "greet",
        "喂食": "feed", "吃饭": "feed", "吃东西": "feed", "喂你吃饭": "feed", "给你吃的": "feed",
        "摸摸": "pat", "摸摸头": "pat", "乖": "pat", "好乖": "pat", "真可爱": "pat",
        "跳一下": "dance", "跳个舞": "dance", "跳舞": "dance", "转个圈": "dance", "飞一下": "dance",
        "跟着我": "follow", "跟我走": "follow", "追鼠标": "follow", "追着鼠标": "follow",
        "别跟着我": "stay", "不要跟着我": "stay", "待着": "stay", "乖乖待着": "stay",
        "停止": "stay", "停下": "stay", "别动": "stay", "立即停止": "stay", "停止操作": "stay",
        "过来": "come", "来这里": "come", "来这儿": "come", "回家": "home",
        "睡觉": "sleep", "休息": "sleep", "休息一下": "sleep", "晚安": "sleep",
        "醒醒": "wake", "起床": "wake", "别睡了": "wake", "起来": "wake",
        "抱抱": "hug", "抱一下": "hug", "别生气": "hug", "对不起": "hug",
        "小笨蛋": "tease", "逗逗你": "tease", "换个颜色": "color", "变个颜色": "color",
        "陪我打字": "typing", "陪我听歌": "music", "陪我看视频": "watching", "自动陪伴": "auto",
        "喝水": "drink", "玩一会": "play", "理理毛": "groom", "伸个懒腰": "stretch",
        "自己玩": "roam", "自由活动": "roam", "爬墙": "climb", "专注一下": "focus",
        "回桌面玩":"desktop",
    }
    return actions.get(text)


@dataclass
class Pet:
    x: float
    y: float
    home: tuple[float, float]
    bounds: tuple[int, int, int, int]
    fullness: float = 72.
    happiness: float = 78.
    energy: float = 85.
    bond: int = 0
    following: bool = False
    sleeping: bool = False
    color: int = 0
    vx: float = 0.
    vy: float = 0.
    emotion: str = "idle"
    effect: str = ""
    effect_started: float = -100.
    effect_until: float = 0.
    emotion_until: float = 0.
    motion_until: float = 0.
    destination: tuple[float, float] | None = None
    last_feed: float = -100.
    pats: deque = field(default_factory=deque)
    hydration: float = 82.
    scale: float = 1.
    motion: MotionController = field(init=False, repr=False)
    life: PetLife = field(init=False, repr=False)
    last_affection: float | None = None
    neglect_stage: str = "content"
    next_social: float = 0.
    stories: object = field(default=None,repr=False)

    def __post_init__(self):
        self.motion = MotionController(self)
        self.life = PetLife(self)

    @property
    def width(self):
        return WIDTH * self.scale

    @property
    def foot(self):
        return FOOT_Y * self.scale

    def clamp(self, x, y):
        left, top, right, bottom = self.bounds
        padding = BODY_PAD * self.scale
        return (max(left - padding, min(max(left, right - self.width + padding), x)),
                max(top, min(max(top, bottom - self.foot), y)))

    def react(self, emotion, effect, now, duration=2.):
        self.emotion, self.effect = emotion, effect
        self.emotion_until = self.effect_until = now + duration
        self.effect_started = now

    def interact(self, action, now, pointer=None):
        neglected=self.neglect_stage in ("lonely","sulking")
        self.life.cancel(now)
        if action in ("pat","hug","feed","drink","greet","wake","play","groom","stretch","dance","color","tease"):
            self.last_affection,self.neglect_stage,self.next_social=now,"content",now+180
        if action == "color":
            self.color = (self.color + 1) % 4
            self.react("happy", "stars", now)
        elif action == "sleep":
            self.life.begin_sleep(now)
            self.motion.set_mode("window" if self.life.resume_mode=="window" else "stay",now)
            self.sleeping, self.following, self.destination = True, False, None
            self.react("sleeping", "zzz", now, 3.)
        elif action == "wake":
            self.life.wake(now)
        elif action == "feed":
            if now - self.last_feed < 1.2 or self.fullness > 94:
                self.react("skeptical" if self.fullness>94 else "pout", "", now)
                return "Full!"
            self.sleeping = False
            self.last_feed = now
            self.fullness = min(100., self.fullness + 24.)
            self.happiness = min(100., self.happiness + 12.)
            self.energy = min(100., self.energy + 5.)
            self.bond += 1
            self.react("eating", "food", now, 2.6)
        elif action == "pat":
            self.sleeping = False
            self.pats.append(now)
            while self.pats and now - self.pats[0] > 3.5:
                self.pats.popleft()
            if len(self.pats) >= 5:
                self.react("pout", "puff", now, 3.)
                side = -1 if self.x > sum(self.bounds[::2]) / 2 - WIDTH / 2 else 1
                self.destination = self.clamp(self.x + side * 110, self.y - 22)
                self.motion_until = now + 4.
                self.pats.clear()
                return "Hey! Gently..."
            self.happiness = min(100., self.happiness + 3.)
            self.bond += 1
            self.react("reassured" if neglected else "petting", "hearts", now, 1.4)
        elif action == "hug":
            self.sleeping = False
            self.pats.clear()
            self.happiness = min(100., self.happiness + 8.)
            self.destination = None
            self.react("reassured" if neglected else "shy", "hearts", now, 2.1)
        elif action == "tease":
            self.sleeping = False
            self.react("pout", "puff", now, 3.)
        elif action in ("follow", "come", "home", "stay"):
            self.sleeping = False
            self.motion.set_mode("follow" if action == "follow" else "stay", now)
            self.life.resume_mode="follow" if action=="follow" else "stay"
            self.destination = None
            self.motion_until = now
            if action == "home":
                self.destination = self.clamp(*self.home)
            elif action == "come" and pointer is not None:
                self.destination = self.clamp(pointer[0] + 45, pointer[1] - 95)
            self.react("curious", "", now, .6)
        elif action == "roam":
            self.sleeping = False
            self.motion.set_mode("roam", now)
            self.life.resume_mode="roam"
        elif action in ("drink", "groom", "stretch", "play"):
            self.sleeping = False
            if action == "drink":
                self.hydration = min(100., self.hydration + 28)
            self.react({"drink": "drinking", "groom": "grooming", "stretch": "stretching", "play": "playing"}[action], "", now, 4.)
        elif action == "dance":
            self.sleeping = False
            self.happiness = min(100., self.happiness + 5.)
            self.energy = max(0., self.energy - 2.)
            target_x=self.x+20*self.motion.facing
            self.motion.request_jump(self.clamp(target_x,self.y),now,"play")
            self.react("happy", "", now, 1.)
        elif action == "greet":
            self.react("happy", "stars", now, 1.4)
        else:
            return ""
        return {"feed": "Yum!", "pat": "Love you!", "hug": "Friends again!",
                "follow": "Following", "stay": "I'll stay here", "come": "Coming!", "home": "Home!",
                "sleep": "Good night", "wake": "Hello!", "dance": "Let's play!", "color": "Ta-da!",
                "tease": "Hmph!", "greet": "小黑"}.get(action, "小黑")

    def tick(self, dt, now, pointer=None, *, held=False, hovered=False, idle_seconds=0., paused=False,context="idle"):
        dt = max(0., min(.1, dt))
        self.fullness = max(0., self.fullness - dt / 90.)
        self.happiness = max(0., self.happiness - dt / 180.)
        self.hydration = max(0., self.hydration - dt / 120.)
        resting=self.sleeping or self.motion.movement=="napping"
        self.energy = max(0., min(100., self.energy + dt * (.13 if resting else -.003)))
        if now > self.emotion_until:
            self.emotion = "sleeping" if self.sleeping else "hungry" if self.fullness < 25 else "sleepy" if self.energy<18 else "idle"
        if now > self.effect_until:
            self.effect = ""
        self.life.step(dt,now,context,idle_seconds,paused,held,hovered)
        if self.last_affection is None:
            self.last_affection,self.next_social=now,now+180
        age=max(0.,now-self.last_affection)
        stage="sulking" if age>=720 else "lonely" if age>=420 else "waiting" if age>=180 else "content"
        if stage!=self.neglect_stage:
            self.next_social=min(self.next_social,now)
        self.neglect_stage=stage
        if (stage!="content" and now>=self.next_social and now>self.emotion_until and not self.sleeping
                and not paused and not held and not hovered and not self.motion.dragging and not self.motion.jumping):
            self.react(stage,"",now,5. if stage=="waiting" else 7.)
            self.next_social=now+self.motion.random.uniform(40,75)
        self.motion.step(dt, now, pointer, held, hovered, idle_seconds, paused)

    def snapshot(self):
        return {"fullness": round(self.fullness, 1), "happiness": round(self.happiness, 1),
                "energy": round(self.energy, 1), "bond": self.bond, "color": self.color,
                "sleeping": self.sleeping, "position": [round(self.x), round(self.y)]}
