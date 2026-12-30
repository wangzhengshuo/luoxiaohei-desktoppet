"""Silent, local desktop companion with persistent menus and continuous motion."""
from __future__ import annotations

from collections import deque
import ctypes
from ctypes import wintypes
import json
import math
import os
import queue
import time
import tkinter as tk
import webbrowser

from .config import DATA, HOME, Settings, FROZEN
from .geometry import WIDTH, HEIGHT
from .activity import ActivityObserver
from .windows_state import desktop_unlocked, work_areas, world_bounds, nearest_area, idle_seconds, window_rect,caret_rect
from .pet import Pet, voice_action
from .pet_art import PetHUD
from .parachute import CANOPY_PAD
from .hover_access import HoverAccess
from .pet_stories import PetStories
from .pet_reactions import PetGestures
from .passive_props import PassiveProps
from .voice import Listener
from .leisure import FocusTimer
from .tray import PetTray
from .habitat import WindowHabitat, foreground_surface, client_rect,window_surfaces,surface_for_window,ledge_options,pet_bounds,intersects


def work_area():
    return work_areas()[0]


class PetApp:
    def __init__(self, start_audio=True, *, persist=True, data_dir=None, observe=True, tray=True, window_observe=True):
        self.data_dir, self.persist = data_dir or DATA, persist
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("小黑桌宠")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg="#0C111B")
        self.timer_active = ctypes.windll.winmm.timeBeginPeriod(1) == 0
        self.closed = self.hidden = self.held = self.dragged = self.double_click = False
        self.clickthrough, self.pinned = False, True
        self.auto_passthrough=False;self._applied_passthrough=False;self.interaction_until=0.
        self.hover_access=HoverAccess();self.pet_hit=False
        self._hand_cursor=False
        self.visible_windows=[];self.caret=None
        self.events = queue.Queue()
        self.listener, self.toy, self.tray = None, None, None
        self.context_menu, self.menu_open = None, False
        self.profile_window = None
        self.appearance_panel = None
        self.observer = ActivityObserver() if observe else None
        self.activity_override, self.activity = None, "idle"
        self.pending_activity, self.pending_activity_at = "idle", 0.
        self.voice_enabled, self.voice_status = False, "off"
        self.desktop_locked, self.hovered = False, False
        self.hover, self.gaze, self.pointer = 0., (0., 0.), (0, 0)
        self.last_tick = time.perf_counter()
        self.last_draw = self.last_save = self.last_runtime = 0.
        self.last_presence, self.os_idle = time.monotonic(), 0.
        self.frame_times = deque(maxlen=300)
        self.hint, self.hint_until = "", 0.
        self.focus = FocusTimer()
        self.break_reminder, self.next_break = False, time.monotonic() + 45 * 60
        self.opacity, self.night_mode = 1., False
        self.perch_window = None
        self.habitat=WindowHabitat()
        self.window_observe=window_observe
        self.last_window_poll=0.
        self.areas = work_areas()
        area = self.areas[0]
        home = (area[2] - WIDTH - 40, area[3] - HEIGHT - 20)
        self.pet = Pet(*home, home, world_bounds(self.areas))
        self.pet.last_affection=time.monotonic()
        preferences = self._restore() if persist else {}
        self.voice_wanted = bool(start_audio and preferences.get("voice", False))
        self.auto_companion = preferences.get("auto_companion", True) is not False
        self.opacity = self._number(preferences.get("opacity"), 1., .01, 1.)
        self.pinned = preferences.get("pinned", True) is not False
        self.night_mode = preferences.get("night_mode") is True
        self.break_reminder = preferences.get("break_reminder") is True
        self.auto_windows=preferences.get("auto_windows",True) is not False
        self.pet.scale = self._number(preferences.get("scale"), 1., .01, 1.)
        self.pet.x, self.pet.y = self.pet.clamp(self.pet.x, self.pet.y)
        mode = preferences.get("behavior", "roam") if preferences.get("interaction_version",0)>=4 else "roam"
        if preferences.get('interaction_version',0)<5 and mode=='stay':mode='roam'
        self.pet.motion.set_mode(mode if mode in ("follow", "roam", "stay") else "roam",time.monotonic())
        self.pet.life.resume_mode=self.pet.motion.mode
        self.pet.motion.areas=self.areas
        self.root.geometry(f"{round(WIDTH*self.pet.scale)}x{round((HEIGHT+CANOPY_PAD)*self.pet.scale)}+0+0")
        self.root.attributes("-topmost", self.pinned)
        self.root.update_idletasks()
        self.hud = PetHUD(self.root, scale=self.pet.scale)
        self.stories=PetStories(self.pet,self.habitat,self.data_dir/'story-memory.json' if persist else None)
        self.gestures=PetGestures(self.pet,self.stories)
        if self.pet.sleeping and not self.stories.can_sleep():
            self.pet.sleeping=False
            self.stories.request_rest(time.monotonic(),sleep=True)
        self.props=PassiveProps(self.root)
        self.hud.position = (round(self.pet.x), round(self.pet.y-CANOPY_PAD*self.pet.scale))
        self.root.bind("<ButtonPress-1>", self._press)
        self.root.bind("<B1-Motion>", self._drag)
        self.root.bind("<ButtonRelease-1>", self._release)
        self.root.bind("<Double-Button-1>", self._double)
        self.root.bind("<Button-3>", self._menu)
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        self.hotkey = bool(ctypes.windll.user32.RegisterHotKey(None, 0xF103, 0x4003, 0x48)) if persist else False
        self.root.deiconify()
        self.root.after(16, self._tick)
        if self.observer and self.auto_companion:
            self.root.after(120, self.observer.start)
        if self.voice_wanted:
            self.root.after(650, self.enable_voice)
        if tray and persist:
            self.tray = PetTray(self.emit)
            self.root.after(200, self.tray.start)

    @staticmethod
    def _number(value, fallback, low, high):
        return max(low, min(high, value)) if type(value) in (int, float) and math.isfinite(value) else fallback

    def _restore(self):
        try:
            saved = json.loads((self.data_dir / "pet.json").read_text(encoding="utf-8"))
            for key in ("fullness", "happiness", "energy", "hydration"):
                setattr(self.pet, key, self._number(saved.get(key), getattr(self.pet, key), 0., 100.))
            for key, cap in (("bond", 1000000), ("color", 3)):
                value = saved.get(key)
                if type(value) is int:
                    setattr(self.pet, key, max(0, min(cap, value)))
            point = saved.get("position")
            if isinstance(point, list) and len(point) == 2 and all(type(v) in (int, float) and math.isfinite(v) for v in point):
                self.pet.x, self.pet.y = self.pet.clamp(*point)
                self.pet.home = (self.pet.x, self.pet.y)
            self.pet.sleeping = saved.get("sleeping") is True
            return saved
        except (OSError, ValueError, TypeError):
            return {}

    def _save(self):
        if not self.persist:
            return
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            values = self.pet.snapshot() | {"voice": self.voice_wanted, "auto_companion": self.auto_companion,
                "behavior": "roam" if self.pet.motion.mode=="window" else self.pet.life.resume_mode if self.pet.sleeping else self.pet.motion.mode, "scale": self.pet.scale, "opacity": self.opacity,
                "pinned": self.pinned, "night_mode": self.night_mode, "break_reminder": self.break_reminder,
                "hydration": round(self.pet.hydration, 1), "interaction_version": 5,"auto_windows":self.auto_windows}
            temporary = self.data_dir / "pet.tmp"
            temporary.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
            temporary.replace(self.data_dir / "pet.json")
            self.stories.save()
        except OSError:
            pass

    def _runtime(self):
        if not self.persist:
            return
        try:
            report = {"pid": os.getpid(), "running": not self.closed, "mode": "pet", "character": "luo-xiaohei",
                "model_enabled": False, "computer_control": False, "screen_capture": False, "sound": False,
                "portable":FROZEN,"version":"0.2.0",
                "voice_enabled": self.voice_enabled, "voice_ready": bool(self.listener and self.listener.ready and not self.closed),
                "voice_status": self.voice_status, "emotion": self.pet.emotion, "activity": self.activity,
                "movement": self.pet.motion.movement, "following": self.pet.following, "sleeping": self.pet.sleeping,
                "social_state":self.pet.neglect_stage,"window_visiting":bool(self.habitat.current),
                "window_phase":self.habitat.phase,"window_transfers":self.habitat.transfers,"window_naps":self.habitat.naps,
                "window_climbs":self.habitat.climbs,"avoidance_moves":self.habitat.avoidance_moves,
                "automatic_passthrough":self.auto_passthrough,"caret_detected":bool(self.caret),
                "hover_ready":self.hover_access.ready,"seeking_window":self.pet.motion.seeking_window,
                "parachute_open":round(self.pet.motion.parachute_open,2),"parachute_count":self.pet.motion.parachute_count,
                "automatic_windows":self.auto_windows,"motion_style":"original_art_tweened","hop_count":self.pet.motion.hops,
                "automatic_stories":self.stories.enabled,"story":self.stories.kind,
                "story_completed":self.stories.completed,"home_known":bool(self.stories.home_point),
                "home_location":"bottom_right","fish_visible":bool(self.stories.fish),
                "sleep_on_mat_only":True,"at_home":self.stories.at_home(),
                "rest_pending":bool(self.stories.rest_intent),"gesture_counts":self.gestures.triggered,
                "home_visible":self.stories.home_visible,"remembered_windows":len(self.stories.memory.windows),
                "gifts_delivered":self.stories.memory.gifts,"insect_visible":bool(self.stories.insect),"props_passthrough":True,
                "appearance_locked":True,"gait_frames":48,"animated_tail":True,"curious_stops":self.pet.motion.curious_stops,
                "automatic_life":self.pet.life.enabled,"selfcare":self.pet.life.action,
                "expression":self.pet.life.expression(time.monotonic(),self.activity),"selfcare_completed":self.pet.life.completed,
                "behavior": self.pet.motion.mode, "automatic_companion": self.auto_companion,
                "keyboard_sensor": bool(self.observer and self.observer.keyboard.ready),
                "media_sensor": bool(self.observer and self.observer.media_ready),
                "speaker_meter": bool(self.observer and self.observer.audio_ready),
                "tray_ready": bool(self.tray and self.tray.ready), "clickthrough": self.clickthrough,
                "hidden": self.hidden, "menu_open": self.menu_open, "scale": self.pet.scale,"opacity":self.opacity,
                "fps": round(1 / (sum(self.frame_times)/len(self.frame_times)), 1) if self.frame_times else 0,
                "updated": round(time.time(), 1)}
            self.data_dir.mkdir(parents=True, exist_ok=True)
            temporary = self.data_dir / "runtime.tmp"
            temporary.write_text(json.dumps(report), encoding="utf-8")
            temporary.replace(self.data_dir / "runtime.json")
        except OSError:
            pass

    def enable_voice(self):
        if self.closed or self.voice_enabled:
            return
        self.voice_enabled, self.voice_wanted, self.voice_status = True, True, "starting"
        self.listener = Listener(self.emit, Settings.load().microphone)
        self.listener.start()

    def toggle_voice(self):
        if self.voice_enabled:
            self.voice_enabled = self.voice_wanted = False
            self.voice_status = "off"
            if self.listener:
                self.listener.stop()
                self.listener = None
        else:
            self.enable_voice()
        self._save()

    def emit(self, kind, value):
        if not self.closed:
            self.events.put((kind, value))

    def _events(self):
        for _ in range(40):
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "ui_command":
                self.command(value)
            elif kind == "voice_ready":
                self.voice_status = "ready"
            elif kind == "voice_error":
                self.voice_status = "unavailable"
            elif kind in ("speech_input", "interrupt", "wake_signal") and not self.desktop_locked:
                text = value.get("text", "") if isinstance(value, dict) else value
                action = voice_action("小黑" if kind == "wake_signal" else text)
                if action:
                    self.act(action)

    def command(self, action):
        commands = {"recover": self.recover, "hide": self.hide, "solid": lambda: self.set_clickthrough(False),
            "menu": self._menu, "quit": self.quit, "ball": self.toggle_ball,
            "sleep_toggle": lambda: self.act("wake" if self.pet.sleeping else "sleep")}
        if action=='appearance':self.show_appearance();return
        commands[action]() if action in commands else self.act(action)

    def act(self, action):
        if self.closed:
            return
        now = time.monotonic()
        self.last_presence = now
        self.stories.on_action(action,now)
        if action in ("follow","roam","stay","come","home","climb","play","desktop","parachute") and self.habitat.current:
            self.habitat.leave(self.pet.motion,now,20)
        if action in ("typing", "music", "watching", "reading", "auto"):
            self.set_activity(None if action == "auto" else action)
            return
        if action == "focus":
            self.focus.start(now)
            return
        if action=='parachute':
            self.pet.life.cancel(now);self.pet.sleeping=False
            self.pet.motion.drop(now)
            return
        if action == "climb":
            self.climb()
            return
        if action == "perch":
            self.perch()
            return
        if action=="desktop":
            self.habitat.leave(self.pet.motion,now,30.)
            self.pet.motion.set_mode("roam",now)
            return
        self.pet.interact(action, now, self.pointer)
        # Touch is an expression and a small motion, without a sound or caption.
        self.hint_until = 0.

    def _tick(self):
        if self.closed:
            return
        tick, now = time.perf_counter(), time.monotonic()
        dt = min(.08, tick - self.last_tick)
        self.last_tick = tick
        point = wintypes.POINT()
        if ctypes.windll.user32.GetCursorPos(ctypes.byref(point)):
            self.pointer = (point.x, point.y)
        self._events()
        if self.closed:
            return
        if self.hotkey:
            message = wintypes.MSG()
            while ctypes.windll.user32.PeekMessageW(ctypes.byref(message), None, 0x0312, 0x0312, 1):
                if message.wParam == 0xF103:
                    self.recover()
        local_x = (self.pointer[0]-self.pet.x)/self.pet.scale
        local_y = (self.pointer[1]-self.pet.y)/self.pet.scale
        self.pet_hit=self.hud.hit_test(local_x,local_y)
        raw = self.activity_override or (self.observer.current(now) if self.auto_companion and self.observer else "idle")
        if self.focus.phase == "focus" and raw == "idle":
            raw = "reading"
        if raw != self.pending_activity:
            self.pending_activity, self.pending_activity_at = raw, now
        wait = .08 if raw == "typing" else .7
        if self.activity_override is not None or now-self.pending_activity_at >= wait:
            self.activity = raw
        if self.pet.sleeping:
            self.activity = "idle"
        buttons=any(ctypes.windll.user32.GetAsyncKeyState(key)&0x8000 for key in (1,2,4,5,6))
        typing_recent=(now-self.observer.keyboard.last_at<.35) if self.observer and self.observer.keyboard.ready else self.activity=='typing' and self.activity_override is None
        self.hover_access.update(now,self.pointer,(self.pet.x,self.pet.y),self.pet_hit,
            buttons=buttons,typing=typing_recent,captured=self.held or self.menu_open,
            disabled=self.clickthrough or self.hidden or self.desktop_locked or self.appearance_panel is not None,
            airborne=self.pet.motion.airborne or bool(self.pet.motion.jumping),
            moving=self.pet.motion.movement in ('walking','running','climb','turning'))
        intent=self.hover_access.should_pause(now)
        if self.hover_access.ready!=self._hand_cursor:
            self._hand_cursor=self.hover_access.ready
            self.root.configure(cursor='hand2' if self._hand_cursor else '')
        self.hovered=(intent or self.pet_hit and not self.auto_passthrough) and not self.clickthrough and not self.hidden
        if self.activity in ("typing","music","watching","reading"):
            self.pet.motion.companion_until=now+.3
        if (self.window_observe and self.habitat.current and not self.held and not self.menu_open
                and not self.hidden and not self.desktop_locked):
            supporting=surface_for_window(self.habitat.current)
            if supporting.kind!='app' and self.auto_windows:
                self.visible_windows=window_surfaces(os.getpid())
                self.habitat.release(self.pet.motion,now,self.visible_windows,caret=self.caret,typing=self.activity=='typing')
            else:self.habitat.track(supporting,self.pet.motion,now)
        if (self.window_observe and now-self.last_window_poll>.2 and not self.menu_open
                and not self.held and not self.hidden and not self.desktop_locked and self.appearance_panel is None):
            surface=foreground_surface(os.getpid())
            self.visible_windows=window_surfaces(os.getpid())
            self.caret=caret_rect(os.getpid())
            alive=not self.habitat.current or client_rect(self.habitat.current) is not None
            self.habitat.observe(surface,self.pet.motion,now,self.auto_windows,alive,windows=self.visible_windows,
                pointer=None if self.hover_access.pending or self.hover_access.ready else self.pointer,
                caret=self.caret,typing=self.activity=="typing",interacting=self.hover_access.pending or self.hover_access.ready or self.stories.blocks_planner or buttons)
            if not self.hover_access.pending and not self.hover_access.ready and not self.stories.blocks_planner:
                self.habitat.avoid_work(self.pet.motion,now,self.pointer,self.caret,self.activity=="typing")
            self.last_window_poll=now
        self._protect_input(now)
        area = nearest_area((self.pet.x+self.pet.width/2, self.pet.y+self.pet.foot), self.areas)
        if self.pet.motion.mode not in ("perch","window"):
            self.pet.motion.floor = area[3] - self.pet.foot
        if self.toy and not self.toy.closed:
            self.toy.tick(dt)
            self.pet.motion.external_target = self.pet.clamp(self.toy.x-self.pet.width/2+22, self.pet.motion.ground())
            if abs(self.pet.x+self.pet.width/2-self.toy.x-22) < 62 and abs(self.pet.y-self.pet.motion.ground()) < 30:
                direction = 1 if self.toy.x < (area[0]+area[2])/2 else -1
                self.toy.nudge(direction, now)
                if now-self.toy.last_nudge < .04:
                    self.pet.react("playing", "", now, .4)
        elif self.toy:
            self.toy = None
            self.pet.motion.set_mode("roam", now)
        effective_idle = min(self.os_idle, now-self.last_presence)
        if self.activity in ("music", "watching", "reading"):
            effective_idle = 0.
        motion_pointer=None if self.window_observe and self.visible_windows and self.pet.motion.mode=="roam" else self.pointer
        story_windows=self.visible_windows if self.window_observe and self.auto_windows else ()
        self.stories.update(dt,now,activity=self.activity,pointer=self.pointer,caret=self.caret,windows=story_windows,
            busy=buttons or typing_recent,hover_ready=self.hover_access.ready,
            hovering=self.hover_access.pending or self.hover_access.ready,
            paused=self.menu_open or self.hidden or self.desktop_locked or self.appearance_panel is not None,idle_seconds=effective_idle)
        self.gestures.update(now,(local_x,local_y),ready=self.hover_access.ready,held=self.held,
            hold_seconds=now-getattr(self,'press_at',now),
            disabled=self.menu_open or self.hidden or self.desktop_locked or self.appearance_panel is not None
                or self.clickthrough or typing_recent or buttons and not self.held)
        self.pet.tick(dt, now, motion_pointer, held=self.held, hovered=self.hovered,
                      idle_seconds=effective_idle, paused=self.menu_open or self.hidden or self.desktop_locked or self.appearance_panel is not None,context=self.activity)
        self._protect_input(now)
        opacity = self.opacity * (.8 if self.night_mode and (time.localtime().tm_hour < 7 or time.localtime().tm_hour >= 22) else 1.)
        self.props.update(self.stories,now,hidden=self.hidden or self.desktop_locked,pinned=self.pinned,actor_hwnd=self.hud.hwnd,opacity=opacity)
        notification = self.focus.tick(now)
        if notification:
            self.hint, self.hint_until = notification, now+12
            self.pet.react("stretching","",now,3.)
        if self.break_reminder and now > self.next_break:
            self.next_break = now + 45*60
            if effective_idle < 60:
                self.hint, self.hint_until = "休息一下，活动活动肩膀吧", now+12
                self.pet.react("stretching","",now,3.)
        self.hover += ((1. if self.hovered else 0.)-self.hover)*(1-math.exp(-dt*12))
        target = (max(-1., min(1., (local_x-144)/180)), max(-1., min(1., (local_y-100)/180)))
        self.gaze = tuple(c+(t-c)*(1-math.exp(-dt*9)) for c,t in zip(self.gaze,target))
        active = (self.pet.effect or self.pet.following or self.held or self.hovered or self.activity != "idle"
                  or self.pet.motion.movement != "idle" or self.stories.active or now < self.pet.emotion_until)
        if not self.hidden and tick-self.last_draw >= (.014 if active else .030):
            if self.last_draw:
                self.frame_times.append(tick-self.last_draw)
            self.last_draw = tick
            hint = self.hint if now < self.hint_until else self.focus.label(now)
            self.hud.draw_pet(self.pet, tick, 0., self.gaze, self.hover, hint, now, self.activity, opacity=opacity)
        if tick-self.last_runtime > 1.5:
            locked = not desktop_unlocked()
            if locked != self.desktop_locked:
                self.desktop_locked = locked
                if self.listener:
                    self.listener.pause(locked)
            self.areas = work_areas()
            self.pet.bounds = world_bounds(self.areas)
            self.pet.motion.areas=self.areas
            self.os_idle = idle_seconds()
            if self.perch_window and self.pet.motion.mode == "perch":
                rect = window_rect(self.perch_window)
                if rect:
                    self.pet.motion.perch_target = self.pet.clamp(rect[2]-self.pet.width+15, rect[1]-self.pet.foot+3)
                else:
                    self.pet.motion.set_mode("roam", now)
                    self.pet.motion.drop(now)
                    self.perch_window = None
            self._runtime()
            self.last_runtime = tick
        if tick-self.last_save > 30:
            self._save()
            self.last_save = tick
        self.root.after(max(1, (100 if self.hidden else 16)-round((time.perf_counter()-tick)*1000)), self._tick)

    def _press(self, event):
        self.press_at=time.monotonic()
        self.held, self.dragged = True, False
        self.origin = (event.x_root, event.y_root, self.pet.x, self.pet.y)
        try:
            self.root.grab_set()
        except tk.TclError:
            pass

    def _drag(self, event):
        dx, dy = event.x_root-self.origin[0], event.y_root-self.origin[1]
        if abs(dx)+abs(dy) <= 5 and not self.dragged:
            return
        now = time.monotonic()
        if not self.dragged:
            if self.pet.sleeping:self.pet.life.wake(now)
            self.stories.cancel_rest(now)
            self.pet.motion.begin_drag(now)
        self.dragged = True
        self.pet.motion.drag_to(self.origin[2]+dx, self.origin[3]+dy, now)

    def _release(self, event):
        self.held = False
        try:
            self.root.grab_release()
        except tk.TclError:
            pass
        if self.dragged:
            now=time.monotonic()
            self.stories.stop(now)
            windows=window_surfaces(os.getpid()) if self.window_observe and self.auto_windows else []
            self.habitat.release(self.pet.motion,now,windows,caret=self.caret,typing=self.activity=='typing')
            if self.habitat.spot:self.stories.memory.learn(self.habitat.spot,user_choice=True)
            self.hover_access.release()
            self._save()
        elif self.double_click:
            self.double_click = False
        else:
            now=time.monotonic()
            if now-getattr(self,'press_at',now)<1.6:
                self.gestures.click(now,((event.x_root-self.pet.x)/self.pet.scale,(event.y_root-self.pet.y)/self.pet.scale))

    def _double(self, event):
        self.double_click = True
        self.gestures.click(time.monotonic(),((event.x_root-self.pet.x)/self.pet.scale,(event.y_root-self.pet.y)/self.pet.scale),double=True)

    def _menu(self, event=None):
        if self.context_menu:
            self.context_menu.destroy()
        self.held = False
        menu = self.context_menu = tk.Menu(self.root, tearoff=False, bg="#172131", fg="#E7EFF8",
            activebackground="#344254", font=("Microsoft YaHei UI", 10))
        def action(parent, label, name):
            parent.add_command(label=label, command=lambda: self.act(name))
        def submenu(label):
            child = tk.Menu(menu, tearoff=False, bg="#172131", fg="#E7EFF8", activebackground="#344254")
            menu.add_cascade(label=label, menu=child)
            return child
        menu.add_command(label=f"小黑  Lv.{1+int(math.sqrt(self.pet.bond/10))}   饱食 {round(self.pet.fullness)} · 好感 {self.pet.bond}", state="disabled")
        menu.add_separator()
        for label, name in (("摸摸头", "pat"), ("喂一条小鱼", "feed"), ("喝点水", "drink"), ("抱抱", "hug")):
            action(menu,label,name)
        play = submenu("玩耍和小动作")
        play.add_command(label="收起小球" if self.toy else "拿出逗猫小球", command=self.toggle_ball)
        for label,name in (("理理毛", "groom"),("伸个懒腰", "stretch"),("跳一下", "dance"),("撑伞飘下来", "parachute"),("逗逗小脾气", "tease")):
            action(play,label,name)
        menu.add_separator()
        for label,name in (("追着鼠标玩（走、跑、小跳）", "follow"),("全屏自由跑跳", "roam"),
                           ("爬到屏幕边", "climb"),("趴在窗口上", "perch"),
                           ("叫醒它" if self.pet.sleeping else "睡觉", "wake" if self.pet.sleeping else "sleep")):
            action(menu,label,name)
        action(menu,"回桌面自由玩一会","desktop")
        companion = submenu("陪你做什么")
        for label,mode in (("自动判断",None),("陪你打字","typing"),("陪你听歌","music"),("陪你看视频","watching"),("一起读书","reading")):
            companion.add_command(label=label, command=lambda m=mode:self.set_activity(m))
        companion.add_command(label="关闭自动检测" if self.auto_companion else "开启自动检测", command=self.toggle_companion)
        companion.add_command(label="关闭窗口边休息和换窗" if self.auto_windows else "开启窗口边休息和换窗",command=self.toggle_windows)
        focus = submenu("专注和休息")
        focus.add_command(label="开始 25 分钟专注 / 5 分钟休息", command=lambda:self.focus.start(time.monotonic()))
        focus.add_command(label="暂停 / 继续计时", command=lambda:self.focus.pause(time.monotonic()))
        focus.add_command(label="停止计时", command=self.focus.stop)
        focus.add_command(label="关闭 45 分钟休息提醒" if self.break_reminder else "开启 45 分钟休息提醒", command=self.toggle_reminder)
        appearance = submenu("外观和摆放")
        appearance.add_command(label="大小与透明度…",command=self.show_appearance)
        action(appearance,"换脚边光晕","color")
        appearance.add_command(label="取消置顶" if self.pinned else "始终置顶",command=self.toggle_pin)
        appearance.add_command(label="取消鼠标穿透" if self.clickthrough else "鼠标穿透（托盘可取消）",command=lambda:self.set_clickthrough(not self.clickthrough))
        appearance.add_command(label="夜间柔光：关闭" if self.night_mode else "夜间柔光：开启",command=lambda:setattr(self,"night_mode",not self.night_mode))
        menu.add_separator()
        menu.add_command(label="看看状态和玩法",command=self.show_profile)
        menu.add_command(label="关闭本地语音" if self.voice_enabled else "开启本地语音",command=self.toggle_voice)
        menu.add_command(label="隐藏小黑（托盘或 Ctrl+Alt+H 找回）",command=self.hide)
        menu.add_command(label="找回到当前屏幕",command=self.recover)
        menu.add_command(label="退出小黑",command=self.quit)
        menu.bind("<Unmap>",lambda _:setattr(self,"menu_open",False))
        self.menu_open = True
        x,y = (event.x_root,event.y_root) if event else self.pointer
        try:
            menu.tk_popup(round(x),round(y))
        except tk.TclError:
            if not self.closed:
                raise
        finally:
            self.menu_open=False
            if not self.closed:
                menu.grab_release()
        # Keep the posted menu alive until selection/dismissal; never destroy here.

    def set_activity(self, mode):
        if mode:self.stories.stop(time.monotonic())
        self.activity_override = mode
        self.pet.effect = ""
        if mode:
            self.pet.sleeping = False
            self.activity = mode
        self.hint_until = 0.

    def toggle_companion(self):
        self.auto_companion = not self.auto_companion
        self.activity_override = None
        if self.auto_companion:
            self.observer = ActivityObserver()
            self.observer.start()
        elif self.observer:
            self.observer.stop()
            self.observer = None
        self._save()

    def toggle_windows(self):
        self.auto_windows=not self.auto_windows
        if not self.auto_windows:
            self.stories.stop(time.monotonic())
            self.habitat.leave(self.pet.motion,time.monotonic())
        self._save()

    def toggle_ball(self):
        self.stories.stop(time.monotonic())
        if self.toy:
            self.toy.close()
            self.toy = None
            self.pet.motion.set_mode("roam",time.monotonic())
            return
        from .toy import BallToy
        area = nearest_area(self.pointer,self.areas)
        self.toy = BallToy(self.root,max(area[0],min(area[2]-44,self.pet.x+210)),area[3]-130,area)
        self.pet.sleeping = False
        self.pet.motion.set_mode("play",time.monotonic())

    def climb(self):
        area = nearest_area((self.pet.x+self.pet.width/2,self.pet.y),self.areas)
        self.pet.sleeping = False
        self.pet.motion.set_mode("climb",time.monotonic())
        side = area[0]-30*self.pet.scale if self.pet.x+self.pet.width/2 < (area[0]+area[2])/2 else area[2]-self.pet.width+30*self.pet.scale
        self.pet.motion.wall_target = self.pet.clamp(side,max(area[1]+15,self.pet.y-230))

    def perch(self):
        choices=window_surfaces(os.getpid())
        spots=[spot for surface in choices for spot in ledge_options(surface,self.pet,choices,self.pointer,self.caret)]
        if spots:
            self.habitat.attach(min(spots,key=lambda spot:spot.score),self.pet.motion,time.monotonic())
            return
        self.pet.sleeping = False
        self.pet.motion.set_mode("stay",time.monotonic())
        area=nearest_area(self.pointer,self.areas)
        self.pet.destination=self.pet.clamp(area[2]-self.pet.width-20,area[3]-self.pet.foot-15)

    def show_appearance(self):
        if self.appearance_panel is not None:
            self.appearance_panel.window.lift();return
        from .appearance import AppearancePanel
        self.stories.stop(time.monotonic())
        self.appearance_panel=AppearancePanel(self)

    def set_opacity(self,opacity,*,save=True):
        self.opacity=self._number(opacity,self.opacity,.01,1.)
        self.last_draw=0.
        if save:self._save()

    def set_scale(self, scale, *, save=True):
        scale=self._number(scale,self.pet.scale,.01,1.)
        if scale==self.pet.scale:return
        center,foot=self.pet.x+self.pet.width/2,self.pet.y+self.pet.foot
        self.pet.scale = scale
        if not self.habitat.current:
            self.pet.x,self.pet.y=self.pet.clamp(center-self.pet.width/2,foot-self.pet.foot)
            if self.pet.motion.mode!='perch':self.pet.motion.floor=nearest_area((center,foot),self.areas)[3]-self.pet.foot
        self.root.geometry(f"{round(WIDTH*scale)}x{round((HEIGHT+CANOPY_PAD)*scale)}")
        self.root.update_idletasks()
        self.hud.resize(scale)
        self.hud.click_through(self.clickthrough or self.auto_passthrough)
        self._applied_passthrough=self.clickthrough or self.auto_passthrough
        self.pet.x,self.pet.y = self.pet.clamp(self.pet.x,self.pet.y)
        self.last_draw=0.
        if save:self._save()

    def set_clickthrough(self, enabled):
        self.clickthrough = bool(enabled)
        self.hud.click_through(self.clickthrough or self.auto_passthrough)
        self._applied_passthrough=self.clickthrough or self.auto_passthrough

    def _protect_input(self,now):
        over_app=any(intersects(pet_bounds(self.pet),surface.rect) for surface in self.visible_windows)
        passive=self.window_observe and (self.habitat.passive or over_app or self.pet.motion.mode=='perch' or self.pet.motion.airborne)
        access=self.hover_access.ready or self.held or self.menu_open
        self.auto_passthrough=self.appearance_panel is not None or not access and (self.activity=='typing' or bool(passive and now>=self.interaction_until))
        effective=self.clickthrough or self.auto_passthrough
        if effective!=self._applied_passthrough:
            self.hud.click_through(effective);self._applied_passthrough=effective
        if effective and not self.hover_access.should_pause(now):self.hovered=False

    def toggle_pin(self):
        self.pinned = not self.pinned
        self.root.attributes("-topmost",self.pinned)

    def toggle_reminder(self):
        self.break_reminder = not self.break_reminder
        self.next_break = time.monotonic()+45*60

    def hide(self):
        self.stories.stop(time.monotonic())
        if self.toy:
            self.toy.close()
            self.toy=None
        self.hidden = True
        self.root.withdraw()

    def recover(self):
        now=time.monotonic()
        self.stories.stop(now)
        self.habitat.leave(self.pet.motion,now,20)
        self.interaction_until=now+20
        self.auto_passthrough=False
        self.hidden = False
        self.set_clickthrough(False)
        area = nearest_area(self.pointer,self.areas)
        self.pet.x,self.pet.y = self.pet.clamp(area[2]-self.pet.width-30,area[3]-self.pet.foot-15)
        self.pet.motion.set_mode("stay",time.monotonic())
        self.pet.sleeping = False
        self.root.deiconify()

    def show_profile(self):
        if self.profile_window and self.profile_window.winfo_exists():
            self.profile_window.lift()
            return
        window = self.profile_window = tk.Toplevel(self.root)
        window.title("小黑 · 状态与玩法")
        window.configure(bg="#edf2f5")
        window.resizable(False,False)
        text = (f"小黑  Lv.{1+int(math.sqrt(self.pet.bond/10))}\n\n饱食  {round(self.pet.fullness)}    水分  {round(self.pet.hydration)}\n"
            f"心情  {round(self.pet.happiness)}    精力  {round(self.pet.energy)}\n好感  {self.pet.bond}\n\n"
            "鼠标停在小黑身上约 0.7 秒，变成小手后可摸头、拖动和右键。\n移开后点击会穿过去；拖动松手后会自己找窗口蹲着。\n没有可用落点时撑伞落到桌面，不会悬空固定。\n"
            "表情随环境自动变化；闲着会吃喝、理毛、观察和拨弄小球。\n吃完会整理爪子，你回来时会回应；睡够自己醒来继续玩。\n"
            "空闲时玩纸箱、追尾巴、扑蝴蝶；看到小鱼会走过去拾取。\n右下角只保留一个小窝，回窝睡觉盖毯子；落地整理伞布。\n"
            "悬停解锁后慢慢划过头顶会蹭蹭，多摸一会儿会舒服地趴下。\n小故事隔一会儿轮换，打字点击时让路，道具始终点击穿透。\n"
            "会自己爬到窗口边趴着、打盹，也会换到附近窗口。\n普通点击会穿过它；右键小动作里可试试‘撑伞飘下来’。\n"
            "自动陪你打字、听歌、看视频；也可以一起专注。\n隐藏或穿透后，从托盘或 Ctrl+Alt+H 找回。\n\n互动完全静音，不记录输入文字，不需要模型。")
        tk.Label(window,text=text,bg="#edf2f5",fg="#344554",justify="left",font=("Microsoft YaHei UI",10),padx=24,pady=22).pack()
        controls = tk.Frame(window,bg="#edf2f5")
        controls.pack(pady=(0,16))
        for label,action in (("喂鱼","feed"),("喝水","drink"),("抱抱","hug")):
            tk.Button(controls,text=label,command=lambda a=action:self.act(a),width=9).pack(side="left",padx=5)

    def quit(self):
        if self.closed:
            return
        if self.appearance_panel is not None:self.appearance_panel.close()
        self._save()
        self.closed = True
        if self.listener:
            self.listener.stop()
        if self.observer:
            self.observer.stop()
        if self.toy:
            self.toy.close()
        self.props.close()
        if self.tray:
            self.tray.stop()
        if self.hotkey:
            ctypes.windll.user32.UnregisterHotKey(None,0xF103)
        self._runtime()
        self.hud.close()
        if self.timer_active:
            ctypes.windll.winmm.timeEndPeriod(1)
        self.root.destroy()

    def run(self):
        self.root.mainloop()
