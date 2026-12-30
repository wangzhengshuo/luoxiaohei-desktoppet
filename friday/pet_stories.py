"""Quiet, finite scenes using the original cat artwork and local window geometry."""
from dataclasses import dataclass,field
import math
from .habitat import ledge_options,occupied,intersects
from .pet_habits import PetHabits
from .windows_state import nearest_area
from .pet_reactions import REACTIONS,reaction_pose


def smooth(t):
    t=max(0.,min(1.,t));return t*t*(3-2*t)


@dataclass
class Story:
    kind:str
    began:float
    duration:float
    phase:str='play'
    phase_at:float=0.
    data:dict=field(default_factory=dict)


class PetStories:
    idle_kinds=('box','shadow','insect','gift','tail','tickle','roll','runplay','wave','heixiu',
                'heixiu_play','celebrate','stare','bored','yawn','face_wash','paw_lick','listen')
    kinds=('box','bone','tail','shadow','insect','gift','fish','pack','nuzzle','contented','home')+tuple(REACTIONS)
    def __init__(self,pet,habitat,memory_path=None):
        self.pet=pet;self.habitat=habitat;self.memory=PetHabits(memory_path)
        habitat.habits=self.memory;pet.stories=self
        self.scene=None;self.enabled=True;self.next_story=None;self.bag=[]
        self.completed={kind:0 for kind in self.kinds};self.last_work=-100.;self.last_home_trip=-100.
        self.windows=[];self.pointer=None;self.caret=None;self.quiet=False
        self.home_point=None;self.home_visible=False;self._home_area=None;self._arrival=None
        self.gift=None;self.fish=None;self.insect=None;self.next_gift_kind=0
        self.pending=[];self._ate=pet.life.completed['eating'];self._falling=False;self._canopies=0
        self._stroke_point=None;self._stroke_time=0.;self._stroke_distance=0.;self._last_nuzzle=-100.;self._touches=[]
        self.blanket=0.
        self.last_stop=''
        self.rest_intent=None;self.next_rest=0.;self.play_began=None
        self.meal_day=None
        self._place_home()

    @property
    def active(self):return self.scene is not None
    @property
    def kind(self):return self.scene.kind if self.scene else 'idle'
    @property
    def elapsed(self):return self.now-self.scene.began if self.scene else 0.
    @property
    def box_offset(self):
        if self.kind!='box':return 0.
        t=self.elapsed;s=self.scene
        if s.phase=='exit':return s.data.get('exit_offset',0)*(1-smooth((self.now-s.phase_at)/.45))
        if s.phase=='peek':
            return s.data['peek_offset']+(42-s.data['peek_offset'])*smooth((self.now-s.phase_at)/.5)
        if s.phase=='poke':return 35+8*math.sin((self.now-s.phase_at)*5)
        if t<.8:return 100*smooth(t/.8)
        if t<3.2:return 100.
        if t<4.4:return 100-48*smooth((t-3.2)/1.2)
        if t<5.6:return 52.
        if t<6.4:return 52+48*smooth((t-5.6)/.8)
        return 100*(1-smooth((t-6.4)/1.2))
    @property
    def blocks_planner(self):
        return bool(self.rest_intent or self.scene and (self.kind!='gift' or self.scene.data.get('ground')))
    @property
    def mood(self):
        return {'box':'playful','bone':'content','tail':'playful','shadow':'curious','insect':'curious',
                'gift':'waiting' if self.scene and self.scene.phase=='thanks' else 'curious',
                'fish':'curious','nuzzle':'reassured','contented':'content','pack':'focused'}.get(self.kind,'calm')

    @property
    def pose(self):
        if not self.scene:return None
        t=self.elapsed
        if self.kind in REACTIONS:return reaction_pose(self.kind,t)
        if self.kind=='box':return 'playing' if self.scene.phase=='poke' else 'curious'
        if self.kind=='bone':return 'eating' if t<1 else 'grooming' if t<4.5 else 'curious'
        if self.kind=='tail':return 'curious'
        if self.kind=='shadow':return 'curious' if t<2 else 'stretching' if t<3.8 else 'surprised'
        if self.kind=='insect':return 'curious' if t<7 else 'lounging'
        if self.kind=='pack':return 'curious' if t<1.2 else 'playing' if t<3.7 else 'grooming'
        if self.kind=='nuzzle':return 'petting'
        if self.kind=='contented':return 'petting' if t<1.1 else 'lounging'
        if self.kind=='gift':return 'waiting' if self.scene.phase=='thanks' else 'curious'
        if self.kind=='fish':return 'curious'
        if self.kind=='home' and self.scene.phase=='settle':return 'lounging'
        return None

    def queue(self,kind,when,expires=18):
        if not any(row[0]==kind for row in self.pending):self.pending.append((kind,when,when+expires))

    def stop(self,now,complete=False,reason='replaced'):
        self.last_stop=reason
        if self.scene and complete:
            self.completed[self.kind]+=1
            if self.kind in ('chicken','snack'):
                self.queue('snack' if self.kind=='chicken' else 'full',now+1.,60)
            elif self.kind=='full':self.rest_intent={'sleep':False}
            cost={'box':.5,'tail':1.1,'shadow':.3,'insect':.8,'gift':1.2}.get(self.kind,0)
            self.pet.energy=max(0.,self.pet.energy-cost)
        self.scene=None;self.insect=None;self.fish=None
        self.pet.motion.story_hold=False;self.pet.motion.story_target=None
        self.next_story=now+self.pet.motion.random.uniform(28,52)

    def phase(self,name,now):self.scene.phase=name;self.scene.phase_at=now

    def start(self,kind,now):
        if kind not in self.kinds:return False
        if self.active:self.stop(now)
        self.now=now
        durations={'box':9.,'bone':6.,'tail':5.5,'shadow':5.5,'insect':10.,'gift':35.,'fish':35.,'pack':4.8,'nuzzle':1.6,'contented':5.,'home':45.}
        duration=durations.get(kind,REACTIONS.get(kind,(4.,))[0])
        self.scene=Story(kind,now,duration,phase_at=now)
        self.pet.destination=None
        self.pet.motion.story_hold=True;self.pet.motion.story_target=None
        if kind=='runplay':
            if self.habitat.current:
                self.stop(now);return False
            self.scene.data['origin']=(self.pet.x,self.pet.y)
            offset=210*self.pet.scale*(1 if self.pet.x<(self.pet.bounds[0]+self.pet.bounds[2]-self.pet.width)/2 else -1)
            self.scene.data['goal']=self.pet.clamp(self.pet.x+offset,self.pet.motion.ground())
        if kind=='tail':
            if self.habitat.current or abs(self.pet.y-self.pet.motion.ground())>18:
                self.stop(now);return False
            self.scene.data['origin']=(self.pet.x,self.pet.y)
        if kind=='insect':self.scene.data.update(pounced=False,caught=self.pet.motion.random.random()<.55)
        if kind=='gift':return self._start_gift(now)
        if kind=='fish':return self._start_fish(now)
        if kind=='home':
            self._place_home()
            self._desktop_journey(self.home_point,now)
            self.scene.duration=max(45.,math.dist((self.pet.x,self.pet.y),self.home_point)/90+12)
            self.phase('travel',now)
        return True

    def on_action(self,action,now):
        if action not in ('sleep',):self.cancel_rest(now)
        if action=='feed':self.queue('bone',now+3.2)
        if self.kind=='box' and action in ('pat','hug'):
            self.phase('poke',now);self.scene.duration=max(self.scene.duration,now-self.scene.began+2)
            return
        if action in ('pat','hug','feed','drink','groom','stretch','dance','tease') and self.active:self.stop(now)
        if action in ('roam','follow','stay','home','come','climb','perch','desktop','parachute','play','sleep'):
            self.stop(now)

    def _learn(self,dt,now):
        h=self.habitat
        if h.spot and h.phase in ('perched','sleeping','waking','settling'):
            tag=(h.current,h.entered_count,h.transfers)
            self.memory.learn(h.spot,dt,arrival=tag!=self._arrival);self._arrival=tag
        self._place_home()
        x,y=self.home_render_point;s=self.pet.scale
        self.home_visible=self._clear((x,y,x+208*s,y+44*s))
        if self.at_home():
            edit=(self.caret[0]-100,self.caret[1]-80,self.caret[2]+100,self.caret[3]+80) if self.caret else None
            self.home_visible=not intersects((x,y,x+208*s,y+44*s),edit)

    def _place_home(self):
        # One physical home on one monitor; visiting windows never relocates it.
        p=self.pet;areas=p.motion.areas or [p.bounds]
        if self._home_area not in areas:self._home_area=areas[0]
        area=self._home_area;s=p.scale
        self.home_point=(max(area[0],area[2]-p.width+16*s),max(area[1],area[3]-p.foot-16*s))

    @property
    def home_render_point(self):
        x,y=self.home_point;s=self.pet.scale
        return x+40*s,y+208*s

    def _clear(self,rect):
        mouse=(self.pointer[0]-75,self.pointer[1]-60,self.pointer[0]+75,self.pointer[1]+60) if self.pointer else None
        edit=(self.caret[0]-100,self.caret[1]-80,self.caret[2]+100,self.caret[3]+80) if self.caret else None
        return not intersects(rect,mouse) and not intersects(rect,edit)

    def at_home(self):
        return bool(self.home_point and not self.habitat.current
                    and math.dist((self.pet.x,self.pet.y),self.home_point)<max(3.,22*self.pet.scale))

    def can_sleep(self):
        m=self.pet.motion
        return self.at_home() and not (m.airborne or m.jumping or m.dragging)

    def request_rest(self,now,*,sleep=False):
        self.rest_intent={'sleep':sleep or bool(self.rest_intent and self.rest_intent['sleep'])}
        # Asking for sleep is safe from a window, a mouse-follow mode, or low energy.
        if not self.active and not self.pet.motion.dragging:
            self._begin_rest(now)

    def cancel_rest(self,now):
        self.rest_intent=None;self.next_rest=now+180;self.play_began=now
        if self.kind=='home':self.stop(now,reason='user')

    def _begin_rest(self,now):
        intent=self.rest_intent
        if not intent:return
        self.last_home_trip=now
        self.start('home',now)
        self.scene.data['sleep']=intent['sleep']
        self.scene.data['rest_duration']=self.pet.motion.random.uniform(25,40)
        self.scene.duration+=self.scene.data['rest_duration']

    def _eligible(self,now):
        p=self.pet;m=p.motion
        supported=(self.habitat.phase=='perched' or not self.habitat.current and abs(p.y-m.ground())<18)
        return (self.enabled and self.quiet and now-self.last_work>2.5 and supported and m.mode in ('roam','window') and not p.sleeping
                and not m.jumping and not m.airborne and not m.dragging and p.life.action=='idle'
                and now>p.emotion_until and math.hypot(p.vx,p.vy)<12 and p.energy>28 and p.fullness>30 and p.hydration>30)

    def update(self,dt,now,*,activity='idle',pointer=None,caret=None,windows=(),busy=False,hover_ready=False,hovering=False,paused=False,idle_seconds=60):
        self.now=now;self.pointer=pointer;self.caret=caret;self.windows=list(windows)
        responsive=hover_ready and (self.kind in ('nuzzle','contented','box') or self.kind in REACTIONS)
        near_box=bool(self.kind=='box' and pointer and math.dist(pointer,
            (self.pet.x+144*self.pet.scale,self.pet.y+190*self.pet.scale))<165*self.pet.scale)
        working=busy or activity!='idle' and not responsive or idle_seconds<1.2 and not (hovering or near_box)
        self.quiet=not (working or hover_ready or paused)
        if working or paused:self.last_work=now
        self._learn(dt if not paused else 0,now)
        target=1. if self.at_home() and self.pet.sleeping else 0.
        self.blanket+=(target-self.blanket)*(1-math.exp(-dt*5))
        if self.pet.life.completed['eating']>self._ate:
            self._ate=self.pet.life.completed['eating'];self.queue('bone',now+.8)
            if self.pet.fullness<92:self.queue('chicken',now+10,80)
        if self._falling and not self.pet.motion.airborne and self.pet.motion.parachute_count>self._canopies:
            self._canopies=self.pet.motion.parachute_count;self.queue('pack',now+.35)
        self._falling=self.pet.motion.airborne
        # Old fish gifts have no owner/route. Never leave one visible as inert bait.
        if self.gift and self.gift.get('kind')=='fish':
            self.gift=None;self.queue('fish',now)
        if self.gift and (now>self.gift['until'] or working or paused or not self._clear((*self.gift['point'],self.gift['point'][0]+44,self.gift['point'][1]+36))):self.gift=None
        resting=self.kind=='home' or bool(self.rest_intent)
        # Media playback can accompany a quiet walk home; actual typing/clicking wins.
        rest_blocked=busy or paused or hover_ready and not self.can_sleep() or self.pet.motion.dragging
        if resting and not rest_blocked:working=False
        if paused or working or self.pet.motion.dragging or (self.pet.energy<22 and not resting) or min(self.pet.fullness,self.pet.hydration)<28:
            if self.kind=='box' and not paused and not self.pet.motion.dragging:
                if self.scene.phase!='exit':
                    self.scene.data['exit_offset']=self.box_offset;self.phase('exit',now)
                    self.scene.duration=now-self.scene.began+.45
                self._step_scene(dt,now)
            elif self.active:self.stop(now,reason='work' if working else 'paused' if paused else 'dragging' if self.pet.motion.dragging else 'needs')
            self.insect=None;return
        if self.active:
            if hover_ready and self.kind not in ('box','nuzzle','contented') and self.kind not in REACTIONS and not (self.kind=='home' and self.can_sleep()):
                self.stop(now,reason='hover');return
            self._step_scene(dt,now)
            return
        if self.rest_intent and not rest_blocked and not self.pet.sleeping:
            self._begin_rest(now);return
        if self.next_story is None:self.next_story=now+self.pet.motion.random.uniform(12,20)
        if self.play_began is None:self.play_began=now
        if (self.enabled and not self.pet.sleeping and not rest_blocked and now>=self.next_rest
                and self.pet.motion.mode in ('roam','window')
                and (self.pet.energy<30 or idle_seconds>180 or now-self.play_began>240)):
            self.request_rest(now,sleep=self.pet.energy<30 or idle_seconds>180);return
        if not self._eligible(now):return
        import time
        local=time.localtime()
        meal=(local.tm_year,local.tm_yday,local.tm_hour)
        if local.tm_hour in (12,18) and self.meal_day!=meal and self.pet.fullness<90:
            self.meal_day=meal;self.start('chicken',now);return
        self.pending=[row for row in self.pending if now<row[2]]
        ready=next((row for row in self.pending if now>=row[1]),None)
        if ready:
            self.pending.remove(ready);self.start(ready[0],now);return
        played=sum(self.completed[k] for k in ('box','tail','shadow','insect','gift'))
        rest_due=played>=2 and now-self.last_home_trip>240
        if self.home_point and rest_due and not self.at_home() and now-self.last_home_trip>90:
            self.request_rest(now);return
        if now<self.next_story:return
        if not self.bag:
            self.bag=list(self.idle_kinds);self.pet.motion.random.shuffle(self.bag)
        kind=self.bag.pop()
        if not self.start(kind,now):self.next_story=now+8

    def _start_gift(self,now):
        s=self.scene;p=self.pet;h=self.habitat
        s.data.update(origin=(p.x,p.y),source=h.spot,kind=('leaf','paper','fish')[self.next_gift_kind%3])
        self.next_gift_kind+=1
        if s.data['kind']=='fish':return self.start('fish',now)
        if h.current:
            choices=[spot for w in self.windows for spot in ledge_options(w,p,self.windows,self.pointer,self.caret)
                     if 65*p.scale<math.dist(spot.point,(p.x,p.y))<340*p.scale]
            if not choices:self.stop(now);return False
            goal=min(choices,key=lambda spot:spot.score);s.data['target_hwnd']=goal.surface.hwnd
            p.motion.story_hold=False;h.attach(goal,p.motion,now,transfer=goal.surface.hwnd!=h.current)
        else:
            s.data['ground']=True
            offset=100*p.scale if p.x+p.width/2<(p.bounds[0]+p.bounds[2])/2 else -100*p.scale
            p.motion.story_target=p.clamp(p.x+offset,p.motion.ground())
        self.phase('out',now);return True

    def _arrived(self):
        if self.scene.data.get('ground'):
            target=self.pet.motion.story_target
            return target is not None and math.dist(target,(self.pet.x,self.pet.y))<8 and math.hypot(self.pet.vx,self.pet.vy)<12
        return self.habitat.current==self.scene.data.get('target_hwnd') and self.habitat.phase=='perched'

    def _return_with_gift(self,now):
        s=self.scene;p=self.pet
        if s.data.get('ground'):p.motion.story_target=s.data['origin']
        else:
            original=s.data['source'];choices=[spot for w in self.windows for spot in ledge_options(w,p,self.windows,self.pointer,self.caret)
                if original and w.hwnd==original.surface.hwnd]
            goal=min(choices,key=lambda q:abs(q.side-original.side)) if choices else self.habitat.spot
            if not goal:self.stop(now);return
            s.data['target_hwnd']=goal.surface.hwnd
            self.habitat.attach(goal,p.motion,now,transfer=goal.surface.hwnd!=self.habitat.current)
        self.phase('carry',now)

    def _deposit(self,now):
        p=self.pet;area=nearest_area(self.pointer or (p.x,p.y),p.motion.areas)
        center=self.pointer or (p.x+180*p.scale,p.y+160*p.scale)
        for ox,oy in ((135,65),(-160,65),(140,-95),(-165,-95)):
            x=max(area[0]+20,min(area[2]-55,center[0]+ox));y=max(area[1]+25,min(area[3]-55,center[1]+oy))
            if self._clear((x,y,x+44,y+36)):
                self.gift={'kind':self.scene.data['kind'],'point':(x,y),'origin':(p.x+170*p.scale,p.y+175*p.scale),'began':now,'until':now+18}
                self.memory.gifts+=1;self.memory.dirty=True;break
        self.phase('thanks',now)
        p.motion.story_target=None;p.motion.story_hold=True

    def _desktop_journey(self,goal,now):
        p=self.pet;m=p.motion
        self.habitat.leave(m,now,20)
        m.ground_only=True
        if p.y<m.ground()-18 and not m.jumping:m.drop(now)
        m.story_hold=True;m.story_target=goal

    def _start_fish(self,now):
        p=self.pet;m=p.motion;s=p.scale
        area=nearest_area((p.x+p.width/2,p.y+p.foot),m.areas)
        direction=1 if p.x+p.width/2<(area[0]+area[2])/2 else -1
        goal=None
        for offset in (direction*170,-direction*170,direction*100,-direction*100):
            x=max(area[0]-16*s,min(area[2]-p.width+16*s,p.x+offset*s))
            candidate=p.clamp(x,area[3]-p.foot)
            if not occupied(p,candidate,self.pointer,self.caret):goal=candidate;break
        if goal is None:self.stop(now,reason='no_safe_food_spot');return False
        self.gift=None
        self.scene.data['goal']=goal
        self._desktop_journey(goal,now)
        self.phase('landing' if m.airborne else 'chase',now)
        if not m.airborne:self._show_fish(now)
        return True

    def _show_fish(self,now):
        p=self.pet;x,y=self.scene.data['goal'];s=p.scale
        if self.fish is None:
            self.fish={'point':(x+138*s,y+p.foot-46*s),'began':now,'until':self.scene.began+self.scene.duration}

    def _goal_reached(self,goal):
        p=self.pet;m=p.motion
        return (not m.airborne and not m.jumping and math.dist((p.x,p.y),goal)<max(6.,8*p.scale)
                and math.hypot(p.vx,p.vy)<12)

    def _step_scene(self,dt,now):
        s=self.scene;p=self.pet;t=now-s.began
        if t>s.duration:self.stop(now,complete=True);return
        if self.kind=='runplay':
            p.motion.story_target=s.data['goal'] if t<3 else s.data['origin']
        elif self.kind in ('celebrate','highfive') and t>2.2 and not s.data.get('jumped'):
            s.data['jumped']=True
            p.motion.request_jump(p.clamp(p.x+12*p.scale,p.y),now,'play')
        elif self.kind=='tail':
            origin=s.data['origin'];u=min(1.,t/3.4)
            theta=u*math.pi
            target=p.clamp(origin[0]+18*p.scale*(1-math.cos(theta)),origin[1]-5*p.scale*math.sin(theta))
            p.motion.story_target=target if t<3.4 else origin
        elif self.kind=='box':
            if s.phase=='play' and .8<t<6.4 and self.pointer and math.dist(self.pointer,
                    (p.x+144*p.scale,p.y+190*p.scale))<165*p.scale:
                s.data['peek_offset']=self.box_offset;self.phase('peek',now)
            elif (s.phase=='peek' and now-s.phase_at>1.8) or (s.phase=='poke' and now-s.phase_at>1.2):
                s.data['exit_offset']=self.box_offset;self.phase('exit',now);s.duration=t+.5
        elif self.kind=='insect':
            area=nearest_area((p.x,p.y),p.motion.areas)
            point=(max(area[0]+25,min(area[2]-55,p.x+(144+70*math.sin(t*1.1))*p.scale)),
                   max(area[1]+25,p.y+(42-23*math.sin(t*1.8))*p.scale))
            if t>6 and s.data['caught']:
                u=smooth((t-6)/1.2);paw=(p.x+205*p.scale,p.y+210*p.scale)
                point=(point[0]+(paw[0]-point[0])*u,point[1]+(paw[1]-point[1])*u)
                if t>8:point=(point[0]+(t-8)*25*p.scale,point[1]-(t-8)*45*p.scale)
            self.insect={'point':point,'phase':t,'firefly':self.local_hour>=18 or self.local_hour<6} if self._clear((point[0]-20,point[1]-20,point[0]+35,point[1]+35)) else None
            if t>3 and not s.data['pounced']:
                s.data['pounced']=True
                target=p.motion.restrict((p.x+(38 if p.motion.facing>0 else -38)*p.scale,p.y))
                p.motion.request_jump(target,now,'play')
        elif self.kind=='gift':
            if s.phase=='out' and self._arrived():self.phase('sniff',now)
            elif s.phase=='sniff' and now-s.phase_at>1.1:self._return_with_gift(now)
            elif s.phase=='carry' and self._arrived():self._deposit(now)
            elif s.phase=='thanks' and now-s.phase_at>3:self.stop(now,complete=True)
        elif self.kind=='fish':
            if s.phase=='landing':
                if not p.motion.airborne and not p.motion.jumping and now>=p.motion.landing_until:
                    self.phase('chase',now);self._show_fish(now)
            elif s.phase=='chase':
                self._show_fish(now)
                if self._goal_reached(s.data['goal']):
                    p.motion.story_target=None;self.phase('sniff',now)
            elif s.phase=='sniff' and now-s.phase_at>.45:
                self.stop(now,complete=True);p.life.start('eating',now,2.8)
        elif self.kind=='home':
            if s.phase=='travel':
                p.motion.story_target=self.home_point
                if self._goal_reached(self.home_point) or self.can_sleep() and math.hypot(p.vx,p.vy)<12:
                    p.motion.story_target=None;self.phase('settle',now)
            elif s.phase=='settle' and now-s.phase_at>1.2:
                if s.data.get('sleep',True):
                    self.stop(now,complete=True);self.rest_intent=None
                    if p.life.request_sleep(now):p.life.sleep_until=now+p.motion.random.uniform(60,110)
                    self.next_rest=now+240;self.play_began=now
                elif now-s.phase_at>s.data.get('rest_duration',30):
                    self.stop(now,complete=True);self.rest_intent=None
                    self.next_rest=now+240;self.play_began=now
                    p.motion.ground_only=False

    @property
    def local_hour(self):
        import time
        return time.localtime().tm_hour

    def stroke(self,now,local_point,ready,buttons=False):
        if not ready or buttons or self.kind=='box' or not (65<local_point[0]<235 and 28<local_point[1]<170):
            self._stroke_point=None;self._stroke_distance=0;return
        if self._stroke_point is not None:
            distance=math.dist(local_point,self._stroke_point);dt=max(.01,now-self._stroke_time)
            if 12<distance/dt<190:self._stroke_distance+=distance
            elif distance/dt>260:self._stroke_distance=0
        self._stroke_point=local_point;self._stroke_time=now
        if self._stroke_distance>36 and now-self._last_nuzzle>2:
            self._stroke_distance=0;self._last_nuzzle=now
            self._touches=[t for t in self._touches if now-t<18]+[now]
            self.pet.interact('pat',now)
            self.start('contented' if len(self._touches)>=3 else 'nuzzle',now)

    def save(self):self.memory.save()
