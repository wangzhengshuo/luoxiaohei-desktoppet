"""Animate the approved whole paintings, keeping facial artwork and proportions intact."""
from functools import lru_cache
import math
import numpy as np
from PIL import Image,ImageOps
from .config import HOME


@lru_cache(maxsize=1)
def motion_frames():
    path=HOME/'assets'/'xiaohei'/'motion-tweens.npz'
    if not path.exists():return {}
    with np.load(path,allow_pickle=False) as data:
        return {name:tuple(Image.fromarray(frame) for frame in data[name]) for name in data.files}


class PaintedMotion:
    def __init__(self):
        self.frames=motion_frames()
        self.tail=0.;self.tail_velocity=0.;self.last_time=None
        self.last_tail_offset=0.
        self.last_cycle_index=0
        self.lean=0.;self.lean_time=None

    def posture(self,image,pose,pet,now):
        """Tilt a whole painting toward travel, anchored at the feet, then ease upright."""
        m=pet.motion
        target=0.
        speed=abs(pet.vx)/max(.01,pet.scale)
        if pose=='walking':target=3.+min(3.,speed/40)
        elif pose=='running':target=7.+min(4.,speed/70)
        elif pose=='climb':target=11.
        elif pose=='takeoff':target=8.
        elif pose=='pounce':
            target=12.
            if m.jumping:
                u=max(0.,min(1.,(now-m.jumping.began-m.jumping.prepare)/m.jumping.duration))
                target=10.+3.*math.sin(u*math.pi)
        elif pose=='landing':target=5.
        dt=min(.08,max(.001,now-self.lean_time)) if self.lean_time is not None else .016
        self.lean_time=now
        self.lean+=(target-self.lean)*(1-math.exp(-dt*12))
        # A roll/chin/meal owns a different outline; do not carry a gait tilt into it.
        if pose not in ('walking','running','climb','takeoff','pounce','landing','idle','sitting','curious','happy'):
            self.lean=0.
        if self.lean<.08:return image
        from .geometry import FOOT_Y
        tilted=image.rotate(-self.lean,Image.Resampling.BICUBIC,center=(144,FOOT_Y))
        bounds=tilted.getchannel('A').point(lambda a:255 if a>45 else 0).getbbox()
        if bounds:
            settled=Image.new('RGBA',image.size)
            settled.alpha_composite(tilted,(0,FOOT_Y-bounds[3]))
            return settled
        return tilted

    def sample(self,pose,pet,now,elapsed,fallback,sprites):
        motion=pet.motion
        if pose in ('walking','running','climb'):
            frames=self.frames.get('run' if pose=='running' else 'climb' if pose=='climb' else 'walk')
            if frames:
                self.last_cycle_index=int(motion.gait_phase*len(frames))%len(frames)
                return frames[self.last_cycle_index]
        if pose=='turning':
            frames=self.frames.get('walk')
            if frames:
                body=frames[int(motion.gait_phase*len(frames))%len(frames)]
                progress=motion.turn_progress
                if .3<progress<.7:return sprites[44]
                facing=motion.turn_from if progress<=.3 else -motion.turn_from
                return ImageOps.mirror(body) if facing<0 else body
        if pose=='takeoff':return sprites[16]
        if pose=='pounce' and motion.jumping:
            hop=motion.jumping
            u=max(0.,min(1.,(now-hop.began-hop.prepare)/hop.duration))
            name,t=('launch',u/.32) if u<.32 else ('extend',max(0.,(u-.48)/.45))
            frames=self.frames.get(name)
            if frames:return frames[round(min(1.,t)*(len(frames)-1))]
        if pose=='landing':
            frames=self.frames.get('land')
            if frames:return frames[round(min(1.,elapsed/.16)*(len(frames)-1))]
        if pose=='fall' and motion.parachute_open>.02:
            frames=self.frames.get('grip')
            if frames:return frames[round(min(1.,motion.parachute_open)*(len(frames)-1))]
            if motion.parachute_open>.7:return sprites[25]
        return fallback

    def animate_tail(self,image,pose,pet,now):
        dt=min(.04,max(.001,now-self.last_time)) if self.last_time is not None else .016
        self.last_time=now
        moving=pose in ('walking','running','turning','pounce','fall','drag','landing')
        if pose in ('sleeping','sleep_peek','watching','reading','typing','music','stretching','drinking','grooming','pawing','playing',
                    'wave','shield','chin','listen','roll','tickle','yawn','sniff','paw_tap','highfive','chicken','snack','full','crouch','peek_side'):
            self.tail*=math.exp(-dt*8)
            return image
        desired=math.sin(pet.motion.gait_phase*math.tau-.5)*3.2 if moving else math.sin(now*1.05)*1.3
        desired+=max(-2.,min(2.,-pet.vx/120)) if moving else 0.
        self.tail_velocity+=(desired-self.tail)*65*dt-self.tail_velocity*15*dt
        self.tail=max(-5.,min(5.,self.tail+self.tail_velocity*dt))
        self.last_tail_offset=self.tail
        if abs(self.tail)<.06:return image
        mirror_turn=pose=='turning' and not .3<pet.motion.turn_progress<.7 and (pet.motion.turn_from if pet.motion.turn_progress<=.3 else -pet.motion.turn_from)<0
        if mirror_turn:image=ImageOps.mirror(image)
        left=pose in ('walking','running','turning','pounce','fall','drag','landing','takeoff')
        if pose=='turning' and .3<pet.motion.turn_progress<.7:left=False
        region=(28,92,120,220) if left else (197,133,271,238)
        x0,y0,x1,y1=region;w,h=x1-x0,y1-y0
        mesh=[]
        def source(x,y):
            gx,gy=x+x0,y+y0
            if left:
                weight=max(0.,min(1.,(120-gx)/36))*max(0.,min(1.,(220-gy)/70))*max(0.,min(1.,(gy-92)/16))
                protection=max((95-gx)/12,(gy-184)/16)
            else:
                weight=max(0.,min(1.,(gx-197)/36))*max(0.,min(1.,(238-gy)/70))*max(0.,min(1.,(gy-133)/16))
                protection=max((gx-224)/12,(gy-184)/16)
            weight*=max(0.,min(1.,protection))
            return x-self.tail*weight,y-self.tail*.28*weight
        for y in range(0,h,8):
            for x in range(0,w,8):
                right,bottom=min(w,x+8),min(h,y+8)
                quad=source(x,y)+source(x,bottom)+source(right,bottom)+source(right,y)
                mesh.append(((x,y,right,bottom),quad))
        crop=image.crop(region).transform((w,h),Image.Transform.MESH,mesh,Image.Resampling.BICUBIC)
        output=image.copy();output.paste(crop,(x0,y0))
        output.paste(image.crop((94,25,225,184)),(94,25))
        return ImageOps.mirror(output) if mirror_turn else output
