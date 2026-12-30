"""Export actual silent playback; no screenshots or third-party animation frames."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw,ImageFont,ImageOps
from friday.pet import Pet
from friday.pet_art import PetPainter
from friday.pet_stories import PetStories
from friday.habitat import WindowHabitat
from friday.story_art import home_frame

folder=Path(__file__).resolve().parents[1]/'assets'/'xiaohei'
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',18)
cases=[('wave','挥挥爪'),('shield','害羞护脸'),('tickle','挠痒痒'),('roll','打个滚'),
       ('listen','侧耳听听'),('heixiu_play','黑咻陪玩'),('chicken','吃鸡腿'),('full','满足摸肚子')]
actors=[]
for kind,_ in cases:
    p=Pet(400,802,(400,802),(0,0,1920,1040));s=PetStories(p,WindowHabitat());s.start(kind,0)
    actors.append((p,s,PetPainter()))
frames=[]
for index in range(96):
    now=index/24
    canvas=Image.new('RGB',(1152,624),(239,245,247));d=ImageDraw.Draw(canvas)
    for panel,((kind,label),(p,s,art)) in enumerate(zip(cases,actors)):
        s.now=now
        body=art.pet_frame(p,0,0,(0,0),0,'',now)
        x,y=panel%4*288,panel//4*312
        canvas.paste(body,(x,y),body)
        d.text((x+144-d.textlength(label,font=font)/2,y+282),label,font=font,fill=(70,89,91))
    frames.append(canvas)
frames[0].save(folder/'reactions-preview.gif',save_all=True,append_images=frames[1:],duration=42,loop=0,optimize=True)
frames[36].save(folder/'reactions-preview.png')

# Compare movement posture with the exact same original body frames.
sheet=Image.new('RGB',(288*4,312*3),(239,245,247));draw=ImageDraw.Draw(sheet)
for row,(pose,source,label) in enumerate((('running',17,'小跑'),('climb',21,'爬升'),('pounce',17,'起跳'))):
    p,s,art=actors[0];p.vx=180
    base=art.sprites[source]
    for i in range(60):lean=art.motion_art.posture(base,pose,p,row*3+i/60)
    for col,body in enumerate((base,lean,ImageOps.mirror(base),ImageOps.mirror(lean))):
        sheet.paste(body,(col*288,row*312),body)
        text=label+(' · 原姿势' if col%2==0 else ' · 向前倾')
        draw.text((col*288+30,row*312+282),text,font=font,fill=(70,89,91))
sheet.save(folder/'forward-lean-preview.png')
print('Saved new reaction GIF, overview and bidirectional posture comparison.')
