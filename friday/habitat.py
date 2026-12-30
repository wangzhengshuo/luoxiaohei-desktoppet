"""Read-only window geometry becomes a temporary play area for the pet overlay."""
from dataclasses import dataclass
import ctypes
from ctypes import wintypes
import math

from .windows_state import window_rect,nearest_area


@dataclass(frozen=True)
class Surface:
    kind: str
    hwnd: int = 0
    rect: tuple | None = None
    frame: tuple | None = None
    key:str=''


def window_key(hwnd):
    user=ctypes.windll.user32
    user.GetClassNameW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    name=ctypes.create_unicode_buffer(128)
    user.GetClassNameW(hwnd,name,128)
    return name.value


def client_rect(hwnd):
    if not window_rect(hwnd):
        return None
    user = ctypes.windll.user32
    user.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    rect = wintypes.RECT()
    if not user.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    first, last = wintypes.POINT(rect.left, rect.top), wintypes.POINT(rect.right, rect.bottom)
    if not user.ClientToScreen(hwnd, ctypes.byref(first)) or not user.ClientToScreen(hwnd, ctypes.byref(last)):
        return None
    return first.x, first.y, last.x, last.y


def foreground_surface(exclude_process):
    user = ctypes.windll.user32
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    hwnd, owner = user.GetForegroundWindow(), wintypes.DWORD()
    if not hwnd:
        return Surface("ignore")
    user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
    if owner.value == exclude_process:
        return Surface("ignore")
    name = ctypes.create_unicode_buffer(128)
    user.GetClassNameW(hwnd, name, 128)
    if name.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        return Surface("desktop")
    if name.value in ("#32768", "tooltips_class32"):
        return Surface("ignore")
    rect = client_rect(hwnd)
    if not rect or rect[2]-rect[0] < 410 or rect[3]-rect[1] < 370:
        return Surface("ignore")
    return Surface("app", int(hwnd), rect,window_rect(hwnd),name.value)


def surface_for_window(hwnd):
    frame=window_rect(hwnd)
    rect=client_rect(hwnd) if frame else None
    return Surface('app',int(hwnd),rect,frame,window_key(hwnd)) if rect else Surface('ignore')


def window_surfaces(exclude_process,limit=16):
    """Visible ordinary windows in front-to-back order. Geometry only, no titles/text."""
    user=ctypes.windll.user32;result=[]
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    user.GetClassNameW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    user.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int]
    @ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    def visit(hwnd,_):
        owner=wintypes.DWORD();user.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
        if owner.value==exclude_process:return True
        name=ctypes.create_unicode_buffer(128);user.GetClassNameW(hwnd,name,128)
        if name.value in ('Progman','WorkerW','Shell_TrayWnd','Shell_SecondaryTrayWnd','#32768','tooltips_class32'):return True
        if user.GetWindowLongW(hwnd,-20)&0x80:return True
        frame=window_rect(hwnd)
        if not frame or frame[2]-frame[0]<410 or frame[3]-frame[1]<300:return True
        cloaked=wintypes.DWORD()
        try:
            dwm=ctypes.windll.dwmapi
            dwm.DwmGetWindowAttribute.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
            if dwm.DwmGetWindowAttribute(hwnd,14,ctypes.byref(cloaked),ctypes.sizeof(cloaked))==0 and cloaked.value:return True
        except (OSError,AttributeError):pass
        rect=client_rect(hwnd)
        if rect:result.append(Surface('app',int(hwnd),rect,frame,name.value))
        return len(result)<limit
    user.EnumWindows(visit,0)
    return result


def intersects(a,b):
    return bool(a and b and a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1])


def pet_bounds(pet,point=None):
    x,y=point or (pet.x,pet.y);s=pet.scale
    return x+34*s,y+24*s,x+254*s,y+242*s


def occupied(pet,point,pointer=None,caret=None):
    body=pet_bounds(pet,point)
    mouse=(pointer[0]-75,pointer[1]-60,pointer[0]+75,pointer[1]+60) if pointer else None
    edit=(caret[0]-110,caret[1]-90,caret[2]+110,caret[3]+90) if caret else None
    return intersects(body,mouse) or intersects(body,edit)


@dataclass(frozen=True)
class Ledge:
    surface:Surface
    point:tuple
    edge:str
    side:float
    score:float=0.


def ledge_options(surface,pet,windows=(),pointer=None,caret=None,typing=False):
    if not surface.rect:return []
    frame=surface.frame or surface.rect
    left,top,right,bottom=frame
    area=nearest_area(((left+right)/2,(top+bottom)/2),pet.motion.areas)
    span=max(0.,right-left-pet.width-32*pet.scale)
    positions=[(fraction,left+16*pet.scale+span*fraction) for fraction in (0.,1.,.15,.85,.35,.65)]
    options=[];higher=[]
    for other in windows:
        if other.hwnd==surface.hwnd:break
        higher.append(other.frame or other.rect)
    for edge,baseline in (('top',top+2*pet.scale),('bottom',min(bottom,area[3])-3*pet.scale)):
        y=baseline-pet.foot
        if y<area[1]-18*pet.scale or baseline>area[3]+2:continue
        for side,x in positions:
            x=max(area[0]-18*pet.scale,min(area[2]-pet.width+18*pet.scale,x))
            point=pet.clamp(x,y)
            if abs(point[1]-y)>2:continue
            body=pet_bounds(pet,point)
            if occupied(pet,point,pointer,caret) or any(intersects(body,r) for r in higher):continue
            if typing and edge=='bottom' and not caret:
                edit_zone=(left+(right-left)*.2,bottom-190*pet.scale,left+(right-left)*.8,bottom)
                if intersects(body,edit_zone):continue
            distance=math.hypot(point[0]-pet.x,point[1]-pet.y)
            options.append(Ledge(surface,point,edge,side,distance+(0 if edge=='top' else 160)))
    if any(spot.edge=='top' for spot in options):options=[spot for spot in options if spot.edge=='top']
    return sorted(options,key=lambda spot:spot.score)


class WindowHabitat:
    def __init__(self):
        self.current=0;self.rect=None;self.spot=None
        self.candidate=None;self.candidate_since=0.
        self.cooldown=0.;self.visit_until=0.;self.entered_count=0
        self.phase='free';self.phase_since=0.;self.sleep_at=0.
        self.transfers=0;self.naps=0;self.avoidance_moves=0;self.climbs=0
        self.next_avoid=0.;self.sleep_allowed=True
        self.windows=[]
        self.scale=1.
        self.habits=None

    @property
    def passive(self):return bool(self.current)

    def _stage(self,motion):
        if not self.spot:return
        pet=motion.pet;x,y=self.spot.point
        frame=self.spot.surface.frame or self.spot.surface.rect
        motion.set_stage((frame[0],y-65*pet.scale,frame[2],y+pet.foot+12*pet.scale))
        motion.floor=y

    def leave(self,motion,now,cooldown=20.,drop=False):
        owned=motion.mode=='window'
        self.current=0;self.rect=None;self.spot=None;self.phase='free'
        motion.set_stage(None);motion.cancel_journey();motion.window_target=None
        motion.window_climbing=False;motion.ledge_pose='';motion.pet.destination=None
        if owned:
            motion.pet.life.cancel(now)
            motion.pet.sleeping=False
            motion.set_mode('roam',now)
        area=nearest_area((motion.pet.x+motion.pet.width/2,motion.pet.y+motion.pet.foot),motion.areas)
        motion.floor=area[3]-motion.pet.foot
        if drop and owned and motion.pet.y<motion.floor-8:motion.drop(now)
        self.cooldown=now+cooldown

    def attach(self,spot,motion,now,transfer=False):
        pet=motion.pet
        if transfer:self.transfers+=1
        else:self.entered_count+=1
        pet.life.cancel(now);pet.sleeping=False
        self.current=spot.surface.hwnd;self.rect=spot.surface.rect;self.spot=spot
        self.scale=pet.scale
        motion.set_mode('window',now);self._stage(motion)
        motion.window_target=spot.point
        motion.ledge_pose='';self.phase_since=now
        distance=math.dist((pet.x,pet.y),spot.point)
        if distance<=360*pet.scale:
            self.phase='hopping'
            motion.request_jump(spot.point,now,'window',360*pet.scale)
        else:
            self.phase='approach'
            frame=spot.surface.frame or spot.surface.rect
            base_y=max(spot.point[1],min(frame[3]-pet.foot,spot.point[1]+250*pet.scale))
            motion.window_target=pet.clamp(spot.point[0],base_y)
        self.visit_until=now+45
        self.sleep_at=now+20

    def choices(self,motion,windows,pointer=None,caret=None,typing=False,foreground=None):
        spots=[spot for window in windows for spot in ledge_options(window,motion.pet,windows,pointer,caret,typing)]
        preferred=foreground.hwnd if foreground and foreground.kind=='app' else 0
        return sorted(spots,key=lambda spot:(spot.surface.hwnd!=preferred if preferred else False,
            spot.score-(self.habits.bias(spot) if self.habits else 0)))

    def release(self,motion,now,windows=(),*,pointer=None,caret=None,typing=False):
        """A released pet seeks visible support; unsupported releases fall with the canopy."""
        previous=self.current
        self.leave(motion,now,0)
        motion.pet.life.cancel(now);motion.pet.sleeping=False;motion.dragging=False
        motion.set_mode('roam',now);motion.pet.life.resume_mode='roam'
        self.windows=list(windows)
        spots=self.choices(motion,self.windows,pointer,caret,typing)
        if spots:
            motion.ground_only=False
            self.attach(spots[0],motion,now,transfer=bool(previous and previous!=spots[0].surface.hwnd))
            return True
        motion.ground_only=True
        motion.drop(now)
        return False

    def track(self,surface,motion,now):
        if not self.current:return
        if motion.mode!='window':
            self.leave(motion,now,15);return
        if surface.hwnd!=self.current or not surface.rect:
            self.leave(motion,now,5,drop=True);return
        old=self.spot
        if not old:return
        frame=surface.frame or surface.rect
        previous=old.surface.frame or old.surface.rect
        pet=motion.pet
        if frame==previous and surface.rect==self.rect and self.scale==pet.scale:return
        self.scale=pet.scale
        span=max(0.,frame[2]-frame[0]-pet.width-32*pet.scale)
        x=frame[0]+16*pet.scale+span*old.side
        area=nearest_area(((frame[0]+frame[2])/2,(frame[1]+frame[3])/2),motion.areas)
        x=max(area[0]-18*pet.scale,min(area[2]-pet.width+18*pet.scale,x))
        baseline=frame[1]+2*pet.scale if old.edge=='top' else min(frame[3],area[3])-3*pet.scale
        point=pet.clamp(x,baseline-pet.foot)
        if point[1]<area[1]-18*pet.scale or abs(point[1]-(baseline-pet.foot))>2:
            self.leave(motion,now,3,drop=True);return
        self.spot=Ledge(surface,point,old.edge,old.side)
        self.rect=surface.rect;self._stage(motion)
        if self.phase in ('perched','sleeping','waking','settling') and not motion.jumping:
            dx,dy=point[0]-old.point[0],point[1]-old.point[1]
            pet.x,pet.y=pet.clamp(pet.x+dx,pet.y+dy)
            motion.window_target=point
        elif self.phase=='climbing':motion.window_target=(point[0],point[1]+55*pet.scale)
        elif self.phase=='approach':
            motion.window_target=pet.clamp(point[0],max(point[1],min(frame[3]-pet.foot,point[1]+250*pet.scale)))

    def _rest(self,motion,now):
        self.phase='settling';self.phase_since=now
        motion.window_climbing=False;motion.window_target=self.spot.point
        motion.ledge_pose='lounging'
        self.visit_until=now+motion.random.uniform(35,60)
        wants_nap=motion.pet.energy<55 or motion.random.random()<.4
        self.sleep_at=now+motion.random.uniform(12,24) if wants_nap else now+motion.random.uniform(75,110)

    def _progress(self,motion,now,typing):
        pet=motion.pet
        if motion.jumping or motion.airborne:return
        if self.phase=='approach' and math.dist((pet.x,pet.y),motion.window_target)<12:
            self.phase_since=now
            if self.spot.edge=='bottom':
                self.phase='hopping';motion.window_target=self.spot.point
                motion.request_jump(self.spot.point,now,'window',360*pet.scale)
            else:
                self.phase='climbing';self.climbs+=1;motion.window_climbing=True
                motion.window_target=pet.clamp(self.spot.point[0],self.spot.point[1]+55*pet.scale)
        elif self.phase=='climbing' and math.dist((pet.x,pet.y),motion.window_target)<12:
            self.phase='hopping';motion.window_climbing=False
            motion.window_target=self.spot.point
            motion.request_jump(self.spot.point,now,'window',360*pet.scale)
        elif self.phase=='hopping':
            if math.dist((pet.x,pet.y),self.spot.point)>12:
                # A window moved during flight. Land first, then correct the landing.
                if now>=motion.landing_until and now>=pet.motion_until:
                    motion.window_target=self.spot.point
                    motion.request_jump(self.spot.point,now,'window',360*pet.scale)
            elif now>=motion.landing_until:self._rest(motion,now)
        elif self.phase=='settling' and now-self.phase_since>.7:
            self.phase='perched';self.phase_since=now
        elif self.phase=='sleeping' and not pet.sleeping:
            self.phase='waking';self.phase_since=now
            motion.ledge_pose='lounging';motion.window_target=self.spot.point
        elif self.phase=='waking' and pet.life.action=='idle':
            self.phase='perched';self.phase_since=now;self.sleep_at=now+75
            self.visit_until=now+motion.random.uniform(12,22)
        if pet.sleeping and self.phase in ('perched','settling'):
            self.phase='sleeping'
        if (self.phase=='perched' and now>=self.sleep_at and self.sleep_allowed
                and pet.life.action=='idle' and now>pet.emotion_until):
            if pet.life.request_sleep(now):
                pet.life.sleep_until=now+motion.random.uniform(50,90)
                motion.ledge_pose='lounging';self.phase='sleeping';self.naps+=1
            else:self.sleep_at=now+90

    def observe(self,surface,motion,now,enabled=True,current_alive=True,*,windows=None,pointer=None,caret=None,typing=False,interacting=False):
        pet=motion.pet
        self.windows=list(windows) if windows is not None else ([surface] if surface.kind=='app' else [])
        if self.current and (not current_alive or not enabled):
            self.leave(motion,now,5,drop=True);return
        if self.current and motion.mode!='window':
            # An explicit follow, stay, drag or other user action wins.
            self.leave(motion,now,15);return
        if not enabled or motion.mode not in ('roam','window') or motion.dragging:return
        if self.current:
            tracked=next((w for w in self.windows if w.hwnd==self.current),None)
            if windows is not None and not tracked:
                self.leave(motion,now,5,drop=True);return
            if tracked:self.track(tracked,motion,now)
            if not self.current:return
            self._stage(motion)
            if interacting:return
            self._progress(motion,now,typing)
            if motion.jumping or motion.airborne:return
            if self.phase in ('perched','sleeping','settling','waking'):
                blocked=occupied(pet,self.spot.point,pointer,caret)
                allowed=ledge_options(self.spot.surface,pet,self.windows,pointer,caret,typing)
                if not any(s.edge==self.spot.edge and s.side==self.spot.side for s in allowed):blocked=True
                if blocked and now>=self.next_avoid:
                    choices=allowed
                    choices=[s for s in choices if math.dist(s.point,self.spot.point)>60*pet.scale]
                    if choices:
                        self.avoidance_moves+=1;self.next_avoid=now+3
                        self.attach(choices[0],motion,now)
                    else:
                        self.avoidance_moves+=1;self.leave(motion,now,8,drop=True)
                    return
            if self.phase!='perched' or pet.life.action!='idle':return
            if typing:
                self.visit_until=max(self.visit_until,now+12);return
            if now<self.visit_until:return
            choices=[]
            for other in self.windows:
                if other.hwnd==self.current:continue
                choices.extend(s for s in ledge_options(other,pet,self.windows,pointer,caret)
                               if 35*pet.scale<math.dist(s.point,self.spot.point)<=360*pet.scale)
            if choices:
                if self.habits and motion.random.random()<.2:
                    chosen=motion.random.choice(choices[:min(4,len(choices))])
                else:chosen=min(choices,key=lambda s:s.score-(self.habits.bias(s) if self.habits else 0))
                self.attach(chosen,motion,now,transfer=True)
            else:self.visit_until=now+15
            return
        if interacting or motion.jumping or motion.airborne or pet.sleeping or now<self.cooldown or now<pet.motion_until:return
        choices=self.choices(motion,self.windows,pointer,caret,typing,surface)
        motion.seeking_window=bool(choices);motion.ground_only=not choices
        if not choices:
            self.candidate=None
            area=nearest_area((pet.x+pet.width/2,pet.y+pet.foot),motion.areas)
            motion.floor=area[3]-pet.foot
            if pet.y<motion.floor-25*pet.scale:motion.drop(now)
            return
        spot=choices[0]
        token=spot.surface.hwnd
        if token!=self.candidate:
            self.candidate=token;self.candidate_since=now;return
        if now-self.candidate_since<.45:return
        self.attach(spot,motion,now)

    def avoid_work(self,motion,now,pointer=None,caret=None,typing=False):
        """Keep free-roaming pet away from the user's immediate editing area too."""
        pet=motion.pet
        if self.current or motion.mode!='roam' or motion.jumping or motion.airborne or now<self.next_avoid:return
        if not typing or not occupied(pet,(pet.x,pet.y),pointer,caret):return
        options=[]
        for area in motion.areas:
            for x in (area[0]+15,area[2]-pet.width-15):
                for y in (area[1]+25,area[3]-pet.foot-15):
                    point=pet.clamp(x,y)
                    if not occupied(pet,point,pointer,caret):options.append(point)
        if options:
            pet.life.cancel(now);pet.destination=min(options,key=lambda p:math.dist((pet.x,pet.y),p))
            motion.companion_until=0.;pet.motion_until=now
            motion.yielding_until=now+8
            self.next_avoid=now+4;self.avoidance_moves+=1
