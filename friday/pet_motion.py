"""A whole-screen play space, distance-aware pursuit, and short physical hops."""
from dataclasses import dataclass
import math
import random


@dataclass
class Hop:
    start: tuple
    target: tuple
    began: float
    duration: float
    height: float
    reason: str
    prepare:float=.18


class MotionController:
    def __init__(self, pet):
        self.pet, self.mode, self.movement = pet, "stay", "idle"
        self.facing = 1
        self.airborne = self.dragging = False
        self.next_choice = 0.
        self.floor = self.wall_target = self.perch_target = self.external_target = None
        self.follow_side = -1
        self.random = random.Random()
        self._drag_at, self._drag_velocity = 0., (0., 0.)
        self.stage = None
        self.areas = [pet.bounds]
        self.jumping = None
        self.journey_target, self.journey_reason = None, ""
        self.last_hop = -100.
        self.hops = 0
        self.pointer_before = None
        self.pointer_speed = 0.
        self.interested_until = 0.
        self.pose_hold_until = 0.
        self.distance_walked=0.
        self.last_turn=-100.
        self.landing_until=0.
        self.after_landing=""
        self.companion_until=0.
        self.heading=0.
        self.turning=False
        self.turn_from=1
        self.turn_progress=0.
        self.gait_phase=0.
        self.stride=64.
        self.interest_began=-100.
        self.curious_stops=0
        self.window_target=None
        self.window_climbing=False
        self.ledge_pose=""
        self.yielding_until=0.
        self.fall_started=0.;self.fall_start_y=pet.y
        self.parachute_open=0.;self.parachute_deployed=False;self.parachute_count=0
        self.seeking_window=False;self.ground_only=False
        self.story_hold=False;self.story_target=None

    def steer(self,dx,dt):
        if abs(dx)<8:
            self.turning=False
            return 0.
        target=0. if dx>0 else math.pi
        delta=(target-self.heading+math.pi)%(2*math.pi)-math.pi
        self.heading+=max(-7.5*dt,min(7.5*dt,delta))
        self.facing=1 if math.cos(self.heading)>=0 else -1
        remaining=(target-self.heading+math.pi)%(2*math.pi)-math.pi
        self.turning=abs(remaining)>.1
        return abs(remaining)

    def set_mode(self, mode, now=0.):
        self.mode, self.pet.following = mode, mode == "follow"
        self.seeking_window=False
        self.pet.destination, self.pet.motion_until = None, now
        self.airborne = False
        self.parachute_open=0.;self.parachute_deployed=False
        if mode=='stay':self.pet.vx=self.pet.vy=0.
        self.landing_until=0.
        self.after_landing=""
        self.turning=False
        self.turn_progress=0.
        self.yielding_until=0.
        self.perch_target = self.wall_target = None
        self.window_climbing=False
        self.ledge_pose=""
        if mode!="window":self.window_target=None
        self.cancel_journey()
        self.set_stage(None)
        self.next_choice = now+.6

    def set_stage(self, rect):
        if rect!=self.stage:
            self.pet.destination=None
            self.interested_until=0.
        self.stage = rect

    def cancel_journey(self):
        self.jumping = None
        self.journey_target = None

    def limits(self, area=None):
        pet = self.pet
        left, top, right, bottom = area or self.stage or pet.bounds
        inset = 18*pet.scale
        min_x = left-35*pet.scale+inset
        max_x = max(min_x, right-pet.width+35*pet.scale-inset)
        min_y = top+(55 if self.stage else 20)*pet.scale
        max_y = max(min_y, bottom-pet.foot-12*pet.scale)
        return min_x, min_y, max_x, max_y

    def restrict(self, point, area=None):
        left, top, right, bottom = self.limits(area)
        return self.pet.clamp(max(left,min(right,point[0])),max(top,min(bottom,point[1])))

    def contains(self, point):
        left, top, right, bottom = self.limits()
        return left-2 <= point[0] <= right+2 and top-2 <= point[1] <= bottom+2

    def ground(self):
        return self.floor if self.floor is not None else self.pet.bounds[3]-self.pet.foot

    def request_jump(self, target, now, reason="play",direct_limit=270):
        if self.jumping:
            return
        target = self.pet.clamp(*target)
        distance = math.hypot(target[0]-self.pet.x,target[1]-self.pet.y)
        self.journey_target, self.journey_reason = target, reason
        if distance <= direct_limit:
            self._start_hop(target,now,reason)

    def _start_hop(self,target,now,reason):
        pet = self.pet
        distance = math.hypot(target[0]-pet.x,target[1]-pet.y)
        duration=max(.42,min(.88,distance/300))
        target_heading=0. if target[0]>=pet.x else math.pi
        angle=abs((target_heading-self.heading+math.pi)%(2*math.pi)-math.pi)
        self.turn_from=self.facing
        self.jumping = Hop((pet.x,pet.y),target,now,duration,
                           max(24.,min(68.,850*duration*duration/8))*pet.scale,reason,max(.18,angle/7.5+.06))
        self.journey_target = None
        self.last_hop, self.hops = now, self.hops+1
        self.movement = "takeoff"
        pet.vx = pet.vy = 0.

    def _hop_step(self,now,dt=.016):
        hop, pet = self.jumping, self.pet
        self.steer(hop.target[0]-hop.start[0],dt)
        if now-hop.began<hop.prepare:
            self.turn_progress=math.acos(max(-1.,min(1.,math.cos(self.heading)*self.turn_from)))/math.pi
            self.movement="turning" if self.turning and now-hop.began<hop.prepare-.12 else "takeoff"
            return
        u = max(0.,min(1.,(now-hop.began-hop.prepare)/hop.duration))
        progress = u
        x = hop.start[0]+(hop.target[0]-hop.start[0])*progress
        y = hop.start[1]+(hop.target[1]-hop.start[1])*progress-hop.height*4*u*(1-u)
        pet.x,pet.y = pet.clamp(x,y)
        self.movement = "pounce"
        if u>=1:
            pet.x,pet.y = hop.target
            self.jumping = None
            self.movement="landing"
            pet.vx = pet.vy = 0.
            pet.motion_until = now+.22
            pet.react("landing","",now,.25)
            self.landing_until=now+.24
            self.after_landing="surprised" if hop.reason=="window" else "playful" if hop.reason in ("pursuit","toy") else "curious"
            self.next_choice = now+self.random.uniform(1.5,3.)

    def begin_drag(self,now):
        self.pet.life.cancel(now)
        self.cancel_journey()
        self.dragging,self.airborne = True,False
        self.parachute_open=0.;self.parachute_deployed=False
        self.movement = "drag"
        self.pet.destination = None
        self.pet.vx = self.pet.vy = 0.
        self._drag_at,self._drag_velocity = now,(0.,0.)

    def drag_to(self,x,y,now):
        pet=self.pet
        dt=max(.01,min(.1,now-self._drag_at))
        x,y=pet.clamp(x,y)
        dx,dy=(x-pet.x)/dt,(y-pet.y)/dt
        self._drag_velocity=(.5*self._drag_velocity[0]+.5*dx,.5*self._drag_velocity[1]+.5*dy)
        pet.x,pet.y=x,y
        self._drag_at=now

    def drop(self,now):
        self.cancel_journey()
        self.dragging,self.airborne=False,True
        self.movement="fall"
        self.pet.vx=max(-100,min(100,self.pet.vx))
        self.pet.vy=max(0,min(140,self.pet.vy))
        self.fall_started=now;self.fall_start_y=self.pet.y
        self.parachute_open=0.;self.parachute_deployed=False
        self.pet.motion_until=now+.65

    def _roam_target(self):
        area=self.stage or self.random.choice(self.areas)
        left,top,right,bottom=self.limits(area)
        x,y=self.random.uniform(left,right),self.random.uniform(top,bottom)
        if self.ground_only:return self.pet.clamp(x,self.ground())
        if self.stage and self.random.random()<.7:
            if self.random.random()<.5:
                x=self.random.choice((left,right))
            else:
                y=bottom
        return self.restrict((x,y),area)

    def _pursuit(self,pointer,now):
        pet=self.pet
        px,py=pointer
        center=pet.x+pet.width/2
        if px-center>80:
            self.follow_side=-1
        elif px-center< -80:
            self.follow_side=1
        target=self.restrict((px-pet.width/2+self.follow_side*108*pet.scale,
                              py-pet.foot*.55))
        distance=math.hypot(target[0]-pet.x,target[1]-pet.y)
        if 100<distance<255 and now-self.last_hop>4.5 and (self.pointer_speed>90 or distance>210):
            self.request_jump(target,now,"pursuit")
        return target

    def step(self,dt,now,pointer,held,hovered,idle_seconds=0.,paused=False):
        pet=self.pet
        if not self.airborne and self.parachute_open>0:
            self.parachute_open*=math.exp(-dt*13)
            if self.parachute_open<.015:self.parachute_open=0.
        if pointer is not None:
            if self.pointer_before is not None:
                self.pointer_speed=min(1500,math.hypot(pointer[0]-self.pointer_before[0],pointer[1]-self.pointer_before[1])/max(.01,dt))
            self.pointer_before=pointer
        if paused or held or self.dragging or pet.sleeping:
            pet.vx=pet.vy=0.
            if self.jumping:
                self.jumping.began+=dt
            self.movement="drag" if self.dragging else "idle"
            return
        if self.airborne:
            tall=self.ground()-self.fall_start_y>120*pet.scale
            if tall and now-self.fall_started>.12 and pet.y-self.fall_start_y>20*pet.scale:
                if not self.parachute_deployed:
                    self.parachute_deployed=True;self.parachute_count+=1
                self.parachute_open+=(1-self.parachute_open)*(1-math.exp(-dt*11))
            drag=self.parachute_open*5.3
            pet.vy=max(0.,min(600*pet.scale,pet.vy+dt*(1000*pet.scale-drag*pet.vy)))
            pet.vx*=math.exp(-dt*(1.2+self.parachute_open*3))
            pet.x,pet.y=pet.clamp(pet.x+pet.vx*dt,pet.y+pet.vy*dt)
            if pet.y>=self.ground()-1:
                pet.y=self.ground()
                pet.vx=pet.vy=0.
                self.airborne=False
                pet.react("landing","",now,.3)
                pet.motion_until=now+.3
                self.movement="landing"
                self.landing_until=now+.28
                self.after_landing="surprised"
            return
        if self.jumping:
            self._hop_step(now,dt)
            return
        if now<self.landing_until:
            self.movement="landing"
            return
        if self.after_landing:
            pet.react(self.after_landing,"",now,1.)
            self.after_landing=""
        target=pet.destination
        if self.story_hold:
            target=self.story_target
        elif pet.emotion in ("waiting","lonely","sulking") and now<pet.emotion_until and now>=self.yielding_until:
            target=None
        elif self.journey_target is not None:
            target=self.journey_target
            if math.hypot(target[0]-pet.x,target[1]-pet.y)<250:
                self._start_hop(target,now,self.journey_reason)
                return
        elif self.mode=="roam":
            distance=math.hypot(pointer[0]-pet.x-pet.width/2,pointer[1]-pet.y-130*pet.scale) if pointer else 9999
            cursor_in_stage=(not self.stage or self.stage[0]<=pointer[0]<=self.stage[2] and self.stage[1]<=pointer[1]<=self.stage[3]) if pointer else False
            if pointer and distance<240*pet.scale and self.pointer_speed>25 and cursor_in_stage and not hovered:
                if now>self.interested_until:
                    self.interest_began=now
                    self.curious_stops+=1
                    pet.react("curious","",now,.7)
                    pet.motion_until=now+.45
                self.interested_until=now+2.6
            if pointer and now<self.interested_until and cursor_in_stage and not hovered:
                target=self._pursuit(pointer,now)
            elif target is None and now>self.next_choice and now>pet.emotion_until and not hovered:
                self.next_choice=now+self.random.uniform(3,7)
                choice=self.random.random()
                if choice<.62:
                    pet.destination=target=self._roam_target()
                elif choice<.8:
                    hop=self.restrict((pet.x+self.random.uniform(-150,150),pet.y+self.random.uniform(-90,90)))
                    if self.ground_only:hop=pet.clamp(hop[0],self.ground())
                    self.request_jump(hop,now,"roam")
                else:
                    pet.react(self.random.choice(("grooming","stretching","curious","playful","sitting")),"",now,self.random.uniform(3,5))
        elif self.mode=="follow" and pointer is not None and not hovered and now>=pet.motion_until:
            target=self._pursuit(pointer,now)
        elif self.mode=="perch":
            target=self.perch_target
            if target and math.hypot(target[0]-pet.x,target[1]-pet.y)>15 and self.journey_target is None:
                self.request_jump(target,now,"perch")
        elif self.mode=="climb":
            target=self.wall_target
        elif self.mode=="window":
            target=self.window_target
        elif self.mode=="play":
            target=self.external_target
            if target and 100<math.hypot(target[0]-pet.x,target[1]-pet.y)<240 and now-self.last_hop>5:
                self.request_jump(target,now,"toy")
        if self.jumping:
            return
        if self.mode=="roam" and target is not None and not self.story_hold:
            target=self.restrict(target)
        if self.mode=="roam" and not self.story_hold and now<self.companion_until and self.journey_target is None and now>=self.yielding_until:
            target=None
        escaping=pet.emotion=="pout" and target is not None
        if (hovered and not escaping) or (now<pet.motion_until and not escaping):
            target=None
        if target is None:
            pet.vx*=math.exp(-dt*14)
            pet.vy*=math.exp(-dt*14)
            self.movement="walking" if math.hypot(pet.vx,pet.vy)>12 else "idle"
        else:
            dx,dy=target[0]-pet.x,target[1]-pet.y
            distance=math.hypot(dx,dy)
            if distance<5 and math.hypot(pet.vx,pet.vy)<12:
                self.yielding_until=0.
                pet.destination=None
                pet.vx=pet.vy=0.
                self.movement="sitting" if self.mode in ("perch","climb") else "idle"
            else:
                target_heading=0. if dx>0 else math.pi
                turn_error=abs((target_heading-self.heading+math.pi)%(2*math.pi)-math.pi) if abs(dx)>8 else 0.
                speed=math.hypot(pet.vx,pet.vy)
                if turn_error>.1:
                    if not self.turning:
                        self.turn_from=self.facing
                    self.turning=True
                    pet.vx*=math.exp(-dt*18);pet.vy*=math.exp(-dt*18)
                    if speed<24:self.steer(dx,dt)
                    # Heading may wrap in either direction; measure from the initial side.
                    self.turn_progress=math.acos(max(-1.,min(1.,math.cos(self.heading)*self.turn_from)))/math.pi
                    self.movement="turning"
                else:
                    self.turning=False
                    pet.vx+=(dx*8-pet.vx*6)*dt
                    pet.vy+=(dy*8-pet.vy*6)*dt
                speed=math.hypot(pet.vx,pet.vy)
                maximum=120+120*max(0.,min(1.,(distance-80)/360))
                maximum*=max(.18,1-min(1.,turn_error/math.pi)*.82)
                if self.mode=="window":maximum=min(maximum,92. if self.window_climbing else 130.)
                if self.mode=="roam" and now<self.interest_began+1.8:
                    maximum=min(maximum,95.)
                if speed>maximum:
                    pet.vx*=maximum/speed
                    pet.vy*=maximum/speed
                    speed=maximum
                if self.turning:
                    self.movement="turning"
                elif (self.mode=="climb" or self.mode=="window" and self.window_climbing) and abs(dx)<30:
                    self.movement="climb"
                elif speed>125 or self.movement=="running" and speed>90:
                    self.movement="running"
                else:
                    self.movement="walking" if speed>12 else "idle"
        previous=(pet.x,pet.y)
        pet.x,pet.y=pet.clamp(pet.x+pet.vx*dt,pet.y+pet.vy*dt)
        self.distance_walked+=math.hypot(pet.x-previous[0],pet.y-previous[1])
        speed=math.hypot(pet.vx,pet.vy)/pet.scale
        desired_stride=64+26*max(0.,min(1.,(speed-100)/100))
        self.stride+=(desired_stride-self.stride)*(1-math.exp(-dt*5))
        self.gait_phase+=math.hypot(pet.x-previous[0],pet.y-previous[1])/max(1.,self.stride*pet.scale)
