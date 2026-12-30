"""Render actual walking, turning and jumping on a neutral stage, without desktop capture."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw
from friday.pet import Pet
from friday.pet_art import PetPainter

assets=Path(__file__).resolve().parents[1]/'assets'/'xiaohei'
pet=Pet(36,60,(36,60),(0,0,960,420));painter=PetPainter()
pet.life.enabled=False
pet.motion.set_mode('stay',0);pet.destination=(290,60)
frames=[];strip=[];events=set()
for index in range(390):
    now=index/30;activity='idle'
    def event(at,name,fn):
        if now>=at and name not in events:events.add(name);fn()
    event(2.3,'turn',lambda:setattr(pet,'destination',(45,60)))
    event(4.7,'hop',lambda:pet.motion.request_jump((300,60),now))
    def action(name):
        pet.motion.set_mode('stay',now);pet.vx=pet.vy=0;pet.interact(name,now)
    event(5.9,'food',lambda:action('feed'))
    event(7.8,'water',lambda:action('drink'))
    event(9.3,'nap',lambda:action('sleep'))
    event(10.6,'wake',lambda:action('wake'))
    if now>11.8:
        pet.sleeping=False;pet.life.cancel(now);pet.emotion_until=0;pet.emotion='idle';activity='typing'
    pet.tick(1/30,now)
    frame=painter.pet_frame(pet,0,0,(0,0),0,'',now,activity)
    background=Image.new('RGBA',(610,350),(236,242,247,255))
    ImageDraw.Draw(background).line((20,306,590,306),fill=(214,224,233,255),width=1)
    background.alpha_composite(frame,(round(pet.x),round(pet.y)))
    frames.append(background.convert('RGB'))
    if index in (15,25,40,57,73,79,87,117,146,153,160,166,184,242,293,330):strip.append(frame)
frames[0].save(assets/'gentle-touch.gif',save_all=True,append_images=frames[1:],duration=33,loop=0,optimize=False)
sheet=Image.new('RGBA',(288*4,288*4),(236,242,247,255))
for index,frame in enumerate(strip):sheet.alpha_composite(frame,((index%4)*288,(index//4)*288))
sheet.convert('RGB').save(assets/'motion-preview.png')
print('Saved original-art motion and life previews.')
