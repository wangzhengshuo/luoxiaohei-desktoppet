"""Clear anchored frames: no ghost blending, pulsating scale or continuous rocking."""
from __future__ import annotations
import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
from .config import HOME
from .geometry import WIDTH, HEIGHT, FOOT_Y
from .layered_window import LayeredWindow
from .sprite_motion import PaintedMotion
from .parachute import CANOPY_PAD,compose
from .story_art import render as render_story
from .reaction_art import ReactionAnimation

SHEET=HOME/"assets"/"xiaohei"/"sprites.png"


class PetPainter:
    def __init__(self,sheet=SHEET):
        self.sprites=[]
        self._load(sheet,3)
        self.poses={"idle":(0,1),"eating":(2,),"pout":(3,),"typing":(4,5),"music":(6,7),
            "watching":(8,9),"sleeping":(10,),"happy":(1,),"petting":(1,),"reassured":(1,),
            "shy":(1,),"waiting":(0,),"lonely":(0,),"sulking":(3,),"sleepy":(1,),
            "skeptical":(3,),"playful":(0,),"surprised":(0,),"dancing":(11,),
            "landing":(0,),"takeoff":(11,),"pounce":(11,),"drag":(11,),"fall":(11,),
            "walking":(0,1),"running":(0,1),"climb":(11,),"grooming":(1,),
            "stretching":(1,),"drinking":(2,),"playing":(11,),"sitting":(1,),"reading":(1,),
            "hungry":(0,),"curious":(0,)}
        folder=sheet.parent
        if (folder/"locomotion.png").exists():
            start=len(self.sprites)
            self._load(folder/"locomotion.png",4)
            for name,offsets in {"walking":range(4),"running":range(4,8),"climb":range(8,12),
                "drag":(12,13),"fall":(14,),"landing":(15,),"takeoff":(4,),"pounce":(5,14)}.items():
                self.poses[name]=tuple(start+i for i in offsets)
        if (folder/"reactions.png").exists():
            start=len(self.sprites)
            self._load(folder/"reactions.png",4)
            for name,offsets in {"petting":(1,2,2,3),"grooming":range(4,8),"drinking":(8,9),
                "playing":(10,11),"stretching":(12,13),"reading":(14,15),"sitting":(7,)}.items():
                self.poses[name]=tuple(start+i for i in offsets)
        if (folder/"expressions.png").exists():
            start=len(self.sprites)
            self._load(folder/"expressions.png",3)
            for name,index in {"curious":1,"happy":2,"surprised":3,"shy":4,"waiting":5,
                "hungry":5,"lonely":6,"sulking":7,"pout":7,"sleepy":8,"playful":9,
                "reassured":10,"skeptical":11}.items():
                self.poses[name]=(start+index,)
            self.poses["idle"]=(start,start+10)
        self.poses["calm"]=self.poses["focused"]=self.poses["idle"]
        self.poses["content"]=self.poses["happy"]
        self.poses["lounging"]=(16,)
        self.poses["sniffing"]=self.poses["looking"]=self.poses["curious"]
        self.poses["pawing"]=self.poses["playing"]
        self.poses["looking"]=(self.poses["curious"][0],self.poses["skeptical"][0],self.poses["curious"][0])
        for filename,mapping in (
            ('interactions.png',{'wave':(0,1),'shield':(2,3),'chin':(4,5),'listen':(6,7),
                'roll':(8,9,10,11),'tickle':(12,13),'yawn':(14,15)}),
            ('daily-actions.png',{'sniff':(0,1),'paw_tap':(2,3),'highfive':(4,5),'chicken':(6,7),
                'snack':(8,9),'full':(10,11),'sleep_peek':(12,),'crouch':(14,),'peek_side':(15,)})):
            if (folder/filename).exists():
                start=len(self.sprites);self._load(folder/filename,4,trim=True)
                self.poses.update({name:tuple(start+i for i in offsets) for name,offsets in mapping.items()})
        self.reaction_art=ReactionAnimation(folder)
        self.motion_art=PaintedMotion()
        self.box_tail=self.sprites[45].crop((228,142,269,226))
        for font in ('C:/Windows/Fonts/msyh.ttc','C:/Windows/Fonts/segoeui.ttf','C:/Windows/Fonts/arial.ttf'):
            try:self.font=ImageFont.truetype(font,12);break
            except OSError:continue
        else:self.font=ImageFont.load_default()
        self.halos=[]
        for color in ((126,199,202),(237,164,197),(161,214,173),(241,205,133)):
            glow=Image.new("RGBA",(WIDTH,HEIGHT))
            ImageDraw.Draw(glow).ellipse((82,FOOT_Y-16,208,FOOT_Y+8),fill=(*color,28))
            self.halos.append(glow.filter(ImageFilter.GaussianBlur(9)))
        self.pose_key=None
        self.pose_started=0.
        self.pending_key=None
        self.pending_since=0.
        self.last_pose="idle"
        self.last_body=None
        self.hit_mask=None

    def _load(self,path,rows,trim=False):
        with Image.open(path) as source:
            atlas=source.convert("RGBA")
        cw,ch=atlas.width/4,atlas.height/rows
        row_edges={'interactions.png':(0,290,556,826,1086),
                   'daily-actions.png':(0,300,594,869,1086)}.get(path.name)
        extra_scale=.82 if path.name=='interactions.png' else .77
        for index in range(rows*4):
            row,column=divmod(index,4)
            y0,y1=row_edges[row:row+2] if row_edges else (round(row*ch),round((row+1)*ch))
            cell=atlas.crop((round(column*cw),y0,round((column+1)*cw),y1))
            if trim:
                box=cell.getchannel('A').point(lambda value:255 if value>45 else 0).getbbox()
                if box:
                    cropped=cell.crop(box)
                    ratio=min(extra_scale,258/cropped.width,218/cropped.height)
                    cropped=cropped.resize((round(cropped.width*ratio),round(cropped.height*ratio)),Image.Resampling.LANCZOS)
                    surface=Image.new('RGBA',(WIDTH,HEIGHT))
                    surface.alpha_composite(cropped,(round(WIDTH/2+(box[0]-cw/2)*ratio),FOOT_Y-cropped.height))
                    self.sprites.append(surface)
                    continue
            cell.thumbnail((258,242),Image.Resampling.LANCZOS)
            bounds=cell.getchannel("A").point(lambda value:255 if value>45 else 0).getbbox()
            bottom=bounds[3] if bounds else cell.height
            surface=Image.new("RGBA",(WIDTH,HEIGHT))
            surface.alpha_composite(cell,((WIDTH-cell.width)//2,FOOT_Y-bottom))
            self.sprites.append(surface)

    def _choose_pose(self,pet,now,activity):
        move=pet.motion.movement
        if move in ("drag","fall","takeoff","pounce","landing"):
            return move
        if pet.sleeping and pet.gestures and now<pet.gestures.peek_until:return 'sleep_peek'
        if pet.sleeping or move=="napping":
            return "sleeping"
        if pet.stories and pet.stories.active:
            if move in ("walking","running","turning","climb"):return move
            if pet.stories.pose:return pet.stories.pose
        if pet.life.action!="idle":
            return pet.life.action
        if move in ("walking","running","turning","climb"):
            return move
        if pet.emotion!="idle" and (now<pet.emotion_until or pet.emotion in ("sleepy","hungry")):
            return pet.emotion
        if pet.motion.mode=="window" and pet.motion.ledge_pose:
            return pet.motion.ledge_pose
        if activity!="idle":return activity
        mood=pet.life.expression(now,activity)
        return mood if mood in self.poses and mood not in ("calm","focused") else "sitting" if move=="sitting" else "idle"

    def _sequence(self,pose,pet,now,elapsed):
        choices=self.poses.get(pose,self.poses["idle"])
        if len(choices)==1:
            return self.sprites[choices[0]]
        if pose=="idle":
            index=1 if now%5.4>5.25 else 0
        elif pose in ("walking","running"):
            index=int(pet.motion.distance_walked/max(15.,24*pet.scale))%len(choices)
        elif pose=="pounce" and pet.motion.jumping:
            hop=pet.motion.jumping
            index=0 if (now-hop.began-hop.prepare)/hop.duration<.5 else len(choices)-1
        elif pose=="petting":
            index=min(len(choices)-1,int(max(0.,now-pet.effect_started)/.95*len(choices)))
        else:
            speed={"climb":3.,"typing":3.5,"music":.85,"grooming":1.8,"watching":.7,
                "drag":.9,"drinking":1.4,"playing":1.8,"pawing":1.6,"looking":.85,"reading":.6}.get(pose,1.2)
            index=int(elapsed*speed)%len(choices)
        return self.sprites[choices[index]]

    def pet_frame(self,pet,phase,energy,gaze,hover,hint,now,activity="idle"):
        requested=self._choose_pose(pet,now,activity)
        flip=pet.motion.facing<0 and requested in ("walking","running","climb","fall","pounce","takeoff","landing")
        key=requested,flip
        urgent=requested in ("drag","fall","takeoff","pounce","landing","petting","reassured")
        if self.pose_key is None:
            self.pose_key,self.pose_started=key,now
        elif key!=self.pose_key:
            if key!=self.pending_key:
                self.pending_key,self.pending_since=key,now
            if urgent or now-self.pending_since>=.10:
                self.pose_key,self.pose_started=key,now
                self.pending_key=None
        else:
            self.pending_key=None
        pose,flip=self.pose_key
        elapsed=max(0.,now-self.pose_started)
        body=self._sequence(pose,pet,now,elapsed)
        remaining=pet.stories.scene.duration-pet.stories.elapsed if pet.stories and pet.stories.active else None
        tracked=gaze if pet.stories and pet.stories.kind in ('gaze_track','tail_curl','peekaboo') else None
        body=self.reaction_art.sample(pose,elapsed,body,remaining,tracked)
        body=self.motion_art.sample(pose,pet,now,elapsed,body,self.sprites)
        self.last_body=body
        body=self.motion_art.animate_tail(body,pose,pet,now)
        body=self.motion_art.posture(body,pose,pet,now)
        if flip:
            body=ImageOps.mirror(body)
        body,self.hit_mask=render_story(body,pet.stories,pet,now,self.box_tail)
        self.last_pose=pose
        frame=self.halos[pet.color%4].copy()
        frame.alpha_composite(body)
        draw=ImageDraw.Draw(frame)
        age=max(0.,now-pet.effect_started)
        if pet.effect=="hearts" and age<.9:
            px,py=WIDTH/2+50,83-age*12
            points=[]
            for step in range(25):
                a=step*math.tau/24
                points.append((px+4*math.sin(a)**3,py-.24*(13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a))))
            draw.polygon(points,fill=(248,152,177,round(145*(1-age/.9))))
        if pose=="sleeping":
            draw.text((214,73),"z Z",font=self.font,fill=(158,179,222,170))
        label=hint
        if not label and hover>.5:
            label={"typing":"陪你打字","music":"陪你听歌","watching":"陪你看视频","reading":"一起读书"}.get(activity,"")
        if label:
            label=label[:25]+("…" if len(label)>25 else "")
            bounds=draw.textbbox((0,0),label,font=self.font)
            draw.text(((WIDTH-bounds[2]+bounds[0])/2,7),label,font=self.font,fill=(66,78,98,240),
                      stroke_width=2,stroke_fill=(249,252,255,195))
        return frame


class PetHUD(LayeredWindow):
    def __init__(self,root,scale=1.):
        self.painter,self.scale=PetPainter(),scale
        super().__init__(root,round(WIDTH*scale),round((HEIGHT+CANOPY_PAD)*scale))

    def resize(self,scale):
        position=self.position
        self.close()
        self.scale=scale
        LayeredWindow.__init__(self,self.root,round(WIDTH*scale),round((HEIGHT+CANOPY_PAD)*scale))
        self.position=position

    def draw_pet(self,pet,phase,energy,gaze,hover,hint,now,activity="idle",opacity=1.):
        frame=self.painter.pet_frame(pet,phase,energy,gaze,hover,hint,now,activity)
        frame=compose(frame,pet.motion.parachute_open,now)
        self.position=(round(pet.x),round(pet.y-CANOPY_PAD*self.scale))
        if self.scale!=1.:
            frame=frame.resize((self.width,self.height),Image.Resampling.LANCZOS)
        if opacity<.999:
            frame.putalpha(frame.getchannel("A").point([round(index*opacity) for index in range(256)]))
        self.present(frame.convert("RGBa").tobytes("raw","BGRa"))

    def hit_test(self,x,y):
        mask=self.painter.hit_mask
        return bool(mask and 0<=x<WIDTH and 0<=y<HEIGHT and mask.getpixel((int(x),int(y)))>48)
