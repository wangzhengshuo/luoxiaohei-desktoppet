"""Independent, silent reactions inspired by familiar desktop-pet interactions.

No global clicks are recorded. Only an explicitly hovered pet receives clicks.
"""
import math

# Seconds, then a small pose timeline. All pictures belong to this project's atlas.
REACTIONS={
    'tickle':(4.6,((0,'tickle'),(3.4,'roll'))),
    'roll':(4.8,((0,'roll'),(4.1,'sitting'))),
    'runplay':(6.,((0,'curious'),)),
    'wave':(2.6,((0,'wave'),)),
    'heixiu':(5.,((0,'curious'),(1.5,'paw_tap'))),
    'heixiu_play':(6.5,((0,'paw_tap'),(3.5,'tickle'))),
    'celebrate':(3.2,((0,'highfive'),(2.,'happy'))),
    'chicken':(5.,((0,'chicken'),)),
    'snack':(4.5,((0,'snack'),)),
    'full':(4.,((0,'full'),)),
    'stare':(5.,((0,'curious'),(2.5,'listen'))),
    'bored':(5.,((0,'skeptical'),(3.,'yawn'))),
    'yawn':(3.2,((0,'yawn'),)),
    'face_wash':(4.,((0,'grooming'),)),
    'paw_lick':(4.2,((0,'grooming'),(3.,'sitting'))),
    'listen':(3.8,((0,'listen'),)),
    'blink':(2.4,((0,'chin'),)),
    'shield':(3.,((0,'shield'),)),
    'chin':(3.2,((0,'chin'),)),
    'paw':(2.8,((0,'paw_tap'),)),
    'highfive':(3.,((0,'highfive'),(2.2,'happy'))),
    'tail_curl':(3.,((0,'listen'),)),
    'sniff':(2.6,((0,'sniff'),)),
    'startle':(2.2,((0,'surprised'),(1.2,'listen'))),
    'rub':(3.,((0,'chin'),)),
    'gaze_track':(3.,((0,'listen'),)),
    'peekaboo':(4.,((0,'crouch'),(2.1,'peek_side'))),
    'invite':(3.,((0,'sniff'),(1.5,'paw_tap'))),
}


def reaction_pose(kind,elapsed):
    timeline=REACTIONS.get(kind)
    if not timeline:return None
    pose=timeline[1][0][1]
    for when,name in timeline[1]:
        if elapsed>=when:pose=name
    return pose


class PetGestures:
    def __init__(self,pet,stories):
        self.pet=pet;self.stories=stories;pet.gestures=self
        self.cooldowns={};self.last_point=None;self.last_at=None
        self.zone=None;self.entered=0.;self.stroke_distance=0.
        self.last_click=None;self.click_at=-100.;self.flank=0;self.ear=0
        self.peek_until=0.;self.long_fired=False
        self.angle=None;self.orbit=0.;self.direction=0
        self.hidden_at=None;self.face_at=-100.;self.far=True
        self.triggered={};self.enabled=True

    @staticmethod
    def region(point):
        x,y=point
        if y<68:return 'left_ear' if x<149 else 'right_ear'
        if x>218 and y>154:return 'tail'
        if y<112:return 'forehead'
        if 130<x<184 and y<143:return 'nose'
        if y<170:return 'chin'
        if y>210:return 'paws'
        if x<104 or x>204:return 'flank'
        return 'chest'

    def trigger(self,kind,now,cooldown=4.,force=False):
        p=self.pet;m=p.motion;s=self.stories
        if (not self.enabled or p.sleeping or m.airborne or m.jumping or m.dragging
                or s.kind=='home' or s.rest_intent or min(p.fullness,p.hydration)<28):return False
        if not force and now<self.cooldowns.get(kind,0):return False
        if s.active and s.kind not in REACTIONS and s.kind not in ('nuzzle','contented'):return False
        if not s.start(kind,now):return False
        self.cooldowns[kind]=now+cooldown
        self.triggered[kind]=self.triggered.get(kind,0)+1
        p.last_affection=now;p.neglect_stage='content';p.next_social=now+180
        return True

    def click(self,now,point,double=False):
        p=self.pet
        if p.sleeping:
            if now<self.peek_until:
                self.peek_until=0.;p.life.wake(now)
            else:self.peek_until=now+2.2
            return
        region=self.region(point)
        repeated=now-self.click_at<1.1 and region in ('forehead','chest') and self.last_click in ('forehead','chest')
        self.last_click=region;self.click_at=now
        kind='shield' if repeated else {
            'left_ear':'wave','forehead':'blink','nose':'wave','chin':'chin',
            'paws':'paw','chest':'listen','tail':'tail_curl'}.get(region)
        if region=='right_ear':
            kind=('heixiu','heixiu_play')[self.ear%2];self.ear+=1
        if region=='flank':
            kind=('tickle','roll','runplay')[self.flank%3];self.flank+=1
        if region=='paws' and (p.life.action=='stretching' or p.emotion=='stretching'):kind='highfive'
        if self.trigger(kind or 'rub',now,force=True):
            p.happiness=min(100.,p.happiness+2);p.bond+=1

    def update(self,now,point,*,ready=False,held=False,hold_seconds=0.,disabled=False):
        dt=max(.01,now-self.last_at) if self.last_at is not None else .016
        speed=math.dist(point,self.last_point)/dt if self.last_point else 0.
        previous=self.last_point
        self.last_point=point;self.last_at=now
        x,y=point;near=42<x<280 and 20<y<252
        if disabled or not self.enabled:
            self.stroke_distance=0.;self.angle=None;self.orbit=0.;return
        if self.pet.sleeping:return
        if held:
            if not self.long_fired and hold_seconds>=1.6 and self.region(point)=='forehead':
                self.trigger('blink',now,force=True);self.long_fired=True
            return
        self.long_fired=False
        if not near:
            if y>245 and now-self.face_at<2.:
                self.hidden_at=now
            self.zone=None;self.stroke_distance=0.;self.angle=None;self.orbit=0.;self.far=True
            return
        if self.far and speed>700:self.trigger('startle',now,10.)
        elif self.far and speed<190:self.trigger('sniff',now,10.)
        self.far=False
        zone=self.region(point)
        if zone!=self.zone:self.zone=zone;self.entered=now;self.stroke_distance=0.
        if y<155:self.face_at=now
        if self.hidden_at is not None and now-self.hidden_at<2. and y<180:
            self.trigger('peekaboo',now,15.);self.hidden_at=None
        if now-self.entered>.55 and speed<15 and zone in ('nose','chin'):
            self.trigger('sniff',now,12.)
        if now-self.entered>.8 and speed<12 and (x<75 or x>250) and 70<y<190:
            self.trigger('invite',now,18.)
        if ready and previous and 10<speed<220 and zone in ('forehead','chin'):
            self.stroke_distance+=math.dist(point,previous)
            if self.stroke_distance>32:
                self.trigger('chin' if zone=='chin' else 'rub',now,3.5)
                self.stroke_distance=0.
        radius=math.hypot(x-151,y-108)
        if 32<radius<125:
            angle=math.atan2(y-108,x-151)
            if self.angle is not None:
                delta=(angle-self.angle+math.pi)%math.tau-math.pi
                if .003<abs(delta)<.55:
                    direction=1 if delta>0 else -1
                    if self.direction and direction!=self.direction:self.orbit=0.
                    self.direction=direction;self.orbit+=abs(delta)
                    if self.orbit>math.tau*2.8:
                        self.trigger('paw',now,8.);self.orbit=0.
                    elif self.orbit>math.tau:self.trigger('gaze_track',now,8.)
            self.angle=angle
        else:self.angle=None;self.orbit=0.

