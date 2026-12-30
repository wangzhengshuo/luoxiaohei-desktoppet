"""Render the shipped scenes on a neutral background, without desktop capture."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from friday.pet import Pet
from friday.pet_art import PetPainter
from friday.pet_stories import PetStories
from friday.habitat import WindowHabitat
from friday.parachute import compose
from friday.story_art import insect_frame,home_frame

folder=Path(__file__).resolve().parents[1]/'assets'/'xiaohei'
cases=[('box',2),('box',4.8),('box',7.4),('bone',3),('shadow',3),('tail',2),
       ('insect',2),('gift',3),('nuzzle',.8),('contented',3),('pack',2.2),('sleep',2)]
sheet=Image.new('RGBA',(288*4,400*3),(237,243,248,255))
frames=[]
for index,(kind,t) in enumerate(cases):
    p=Pet(300,802,(300,802),(0,0,1920,1040));p.motion.set_mode('roam',0)
    s=PetStories(p,WindowHabitat());painter=PetPainter()
    if kind=='sleep':p.sleeping=True;s.blanket=1
    else:
        s.start(kind,0);s.now=t
        if kind=='gift':s.scene.phase='carry'
    body=painter.pet_frame(p,0,0,(0,0),0,'',t)
    canvas=compose(body,0,t)
    if kind=='insect':canvas.alpha_composite(insect_frame(t,False),(201,117))
    if kind=='sleep':
        home=Image.new('RGBA',canvas.size);home.alpha_composite(home_frame(),(40,334));home.alpha_composite(canvas);canvas=home
    sheet.alpha_composite(canvas,((index%4)*288,(index//4)*400))
sheet.convert('RGB').save(folder/'stories-preview.png')
for index in range(270):
    now=index/30
    if index==0:
        p=Pet(300,802,(300,802),(0,0,1920,1040));s=PetStories(p,WindowHabitat());s.start('box',0);painter=PetPainter()
    s.now=now;body=painter.pet_frame(p,0,0,(0,0),0,'',now)
    canvas=Image.new('RGBA',(288,288),(237,243,248,255));canvas.alpha_composite(body);frames.append(canvas.convert('RGB'))
frames[0].save(folder/'box-preview.gif',save_all=True,append_images=frames[1:],duration=33,loop=0,optimize=False)
print('Saved scene overview and box animation with the original artwork.')
