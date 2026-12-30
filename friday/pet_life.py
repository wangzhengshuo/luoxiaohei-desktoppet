"""Needs-driven independent routines and naps; user affection stays a separate need."""
from dataclasses import dataclass


@dataclass
class Routine:
    kind: str
    began: float
    duration: float


class PetLife:
    def __init__(self,pet):
        self.pet=pet
        self.enabled=True
        self.routine=None
        self.next_decision=None
        self.food_due=self.water_due=None
        self.groom_due=self.stretch_due=0.
        self.sleep_began=None
        self.sleep_until=0.
        self.next_nap=0.
        self.resume_mode="roam"
        self.was_away=False
        self.return_pending=False
        self.wake_walk=False
        self.followup=None
        self.scene_due=0.
        self.last_scene=""
        self.next_greeting=0.
        self.last_idle=0.
        self.mood="calm"
        self.next_mood=0.
        self.completed={kind:0 for kind in ("eating","drinking","grooming","stretching","sleeping","pawing","looking","greeting")}

    @property
    def action(self):
        return self.routine.kind if self.routine else "idle"

    def initialize(self,now):
        if self.food_due is not None:
            return
        random=self.pet.motion.random
        self.next_decision=now+random.uniform(7,12) if self.next_decision is None else max(self.next_decision,now+.1)
        self.food_due=now+random.uniform(25,45)
        self.water_due=now+random.uniform(12,25)
        self.groom_due=now+random.uniform(18,35)
        self.stretch_due=now+random.uniform(35,60)
        self.scene_due=now+random.uniform(25,45)

    def cancel(self,now,delay=3.):
        self.routine=None
        self.wake_walk=False
        self.followup=None
        self.next_decision=now+delay

    def begin_sleep(self,now):
        # Every production sleep entry shares this physical-location check.
        if self.pet.stories and not self.pet.stories.can_sleep():
            self.pet.sleeping=False
            self.pet.stories.request_rest(now,sleep=True)
            return False
        self.initialize(now)
        self.resume_mode=self.pet.motion.mode if self.pet.motion.mode in ("roam","follow","stay","window") else "roam"
        self.routine=None
        self.followup=None
        self.sleep_began=now
        self.sleep_until=now+self.pet.motion.random.uniform(90,170)
        self.was_away=self.last_idle>45
        self.return_pending=False
        self.wake_walk=False
        return True

    def request_sleep(self,now):
        if not self.begin_sleep(now):return False
        self.pet.sleeping=True
        self.pet.following=False
        self.pet.destination=None
        self.pet.motion.set_mode('window' if not self.pet.stories and self.resume_mode=='window' else 'stay',now)
        return True

    def wake(self,now):
        pet=self.pet
        if pet.stories:pet.stories.cancel_rest(now)
        pet.sleeping=False
        pet.motion.set_mode(self.resume_mode,now)
        pet.react("sleepy","",now,2.)
        self.sleep_began=None
        self.next_nap=now+100
        self.next_decision=now+5
        self.completed["sleeping"]+=1
        self.wake_walk=self.resume_mode=="roam"
        self.start("stretching",now,3.)

    def start(self,kind,now,duration=None):
        pet=self.pet
        self.routine=Routine(kind,now,duration or {"eating":5.,"drinking":4.,"grooming":5.,"stretching":3.5,"pawing":4.5,"looking":3.2}.get(kind,4.))
        pet.destination=None
        pet.motion_until=now+self.routine.duration+.25
        pet.motion.next_choice=now+self.routine.duration+1.
        self.mood="content" if kind in ("eating","drinking") else "calm"

    def finish(self,now):
        pet=self.pet
        kind=self.routine.kind
        self.completed[kind]+=1
        if kind=="eating":
            pet.fullness=min(100.,pet.fullness+(22 if pet.fullness<70 else 5))
            pet.happiness=min(100.,pet.happiness+4)
            pet.energy=min(100.,pet.energy+3)
            self.food_due=now+pet.motion.random.uniform(240,420)
            self.followup=("grooming",now+.8)
        elif kind=="drinking":
            pet.hydration=min(100.,pet.hydration+(30 if pet.hydration<70 else 6))
            self.water_due=now+pet.motion.random.uniform(150,300)
        elif kind=="grooming":
            self.groom_due=now+pet.motion.random.uniform(45,100)
        elif kind=="stretching":
            self.stretch_due=now+pet.motion.random.uniform(75,130)
            pet.energy=min(100.,pet.energy+1)
            if self.wake_walk and pet.motion.mode=="roam":
                pet.destination=pet.motion._roam_target()
                pet.motion_until=now+.15
                pet.motion.next_choice=now+5
            self.wake_walk=False
        elif kind in ("pawing","looking"):
            self.scene_due=now+pet.motion.random.uniform(45,85)
            pet.happiness=min(100.,pet.happiness+1.5)
        self.routine=None
        self.next_decision=now+pet.motion.random.uniform(5,10)

    def expression(self,now,context):
        pet=self.pet
        if pet.emotion!="idle" and now<pet.emotion_until:
            return {"petting":"reassured","eating":"content","drinking":"content","landing":"surprised"}.get(pet.emotion,pet.emotion)
        if pet.sleeping:
            return "sleepy"
        if self.routine and self.routine.kind in ("eating","drinking"):
            return "content"
        if self.routine and self.routine.kind in ("pawing","looking"):
            return "playful" if self.routine.kind=="pawing" else "curious"
        if pet.energy<22:
            return "sleepy"
        if pet.fullness<35 or pet.hydration<35:
            return "waiting"
        if context=="typing":
            return "focused"
        if context=="music":
            return "content"
        if context in ("watching","reading"):
            return "curious" if context=="watching" else "focused"
        if pet.stories and pet.stories.active:return pet.stories.mood
        if now<pet.motion.interested_until:
            return "curious"
        if now>=self.next_mood:
            self.mood=pet.motion.random.choice(("calm","curious","content","playful","shy"))
            self.next_mood=now+pet.motion.random.uniform(15,30)
        return self.mood

    def step(self,dt,now,context="idle",idle_seconds=0.,paused=False,held=False,hovered=False):
        self.initialize(now)
        pet=self.pet
        returned=self.last_idle>40 and idle_seconds<4
        if returned:self.return_pending=True
        self.last_idle=idle_seconds
        if paused or held or pet.motion.dragging:
            if self.routine:self.routine.began+=dt
            if self.sleep_began is not None:
                self.sleep_began+=dt;self.sleep_until+=dt
            return
        if pet.sleeping:
            if pet.stories and not pet.stories.can_sleep():
                pet.sleeping=False;self.sleep_began=None
                pet.stories.request_rest(now,sleep=True)
                return
            if self.sleep_began is None:self.begin_sleep(now)
            elapsed=now-self.sleep_began
            if self.enabled and ((self.return_pending and elapsed>=15) or (now>=self.sleep_until and pet.energy>=35) or elapsed>300):
                self.wake(now)
            return
        self.sleep_began=None
        if not self.enabled:
            self.routine=None
            return
        if pet.stories and pet.stories.active:return
        if returned and now>self.next_greeting and not self.routine and not pet.motion.jumping and not pet.motion.airborne:
            pet.react("happy","",now,1.6)
            pet.motion_until=now+1.1
            self.next_greeting=now+90
            self.completed["greeting"]+=1
        if self.routine:
            pet.motion_until=max(pet.motion_until,now+.2)
            if now-self.routine.began>=self.routine.duration:self.finish(now)
            return
        if pet.motion.jumping or pet.motion.airborne or now<pet.emotion_until or hovered:
            return
        if pet.motion.mode=="window" and not pet.motion.ledge_pose:
            return
        if pet.motion.mode=='roam' and pet.motion.seeking_window:
            return
        critical=pet.fullness<30 or pet.hydration<30
        if context!="idle" and not critical:
            return
        if self.followup and now>=self.followup[1] and pet.motion.mode not in ("follow","play","climb"):
            kind=self.followup[0];self.followup=None
            self.start(kind,now,2.6)
            return
        if (pet.energy<25 or idle_seconds>180) and now>self.next_nap:
            self.request_sleep(now)
            return
        if now<self.next_decision or pet.motion.mode in ("follow","play","climb"):
            return
        self.next_decision=now+pet.motion.random.uniform(2,5)
        speed=(pet.vx*pet.vx+pet.vy*pet.vy)**.5
        # A need can interrupt a long wander, but does not compete with a window jump.
        if pet.motion.journey_target is not None:
            return
        choice=None
        if pet.hydration<55 or now>=self.water_due and pet.hydration<99:
            choice="drinking"
        elif pet.fullness<55 or now>=self.food_due and pet.fullness<98:
            choice="eating"
        elif speed<20:
            if now>=self.groom_due:choice="grooming"
            elif now>=self.stretch_due:choice="stretching"
            elif now>=self.scene_due:
                choices=[kind for kind in ("pawing","looking") if kind!=self.last_scene]
                choice=pet.motion.random.choice(choices);self.last_scene=choice
        if choice:self.start(choice,now)
