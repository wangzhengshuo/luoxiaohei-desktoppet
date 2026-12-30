"""Export the actual parachute prop and unchanged original cat without desktop capture."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw
from friday.pet import Pet
from friday.pet_art import PetPainter
from friday.parachute import compose
from friday.pet_stories import PetStories
from friday.habitat import WindowHabitat

folder=Path(__file__).resolve().parents[1]/'assets'/'xiaohei'
pet=Pet(145,100,(145,100),(0,0,960,750));pet.life.enabled=False
pet.motion.set_mode('stay',0);pet.motion.floor=430;pet.motion.drop(0)
painter=PetPainter();frames=[];stories=PetStories(pet,WindowHabitat());packed=False
for index in range(270):
    now=index/30
    stories.update(1/30,now)
    if not pet.motion.airborne and pet.motion.parachute_count and not packed:
        packed=True;stories.start('pack',now)
    pet.tick(1/30,now)
    body=painter.pet_frame(pet,0,0,(0,0),0,'',now)
    image=compose(body,pet.motion.parachute_open,now)
    background=Image.new('RGBA',(560,710),(237,243,248,255))
    ImageDraw.Draw(background).line((30,675,530,675),fill=(207,222,228,255),width=2)
    background.alpha_composite(image,(round(pet.x),round(pet.y-112)))
    frames.append(background.convert('RGB'))
frames[0].save(folder/'parachute-preview.gif',save_all=True,append_images=frames[1:],duration=33,loop=0,optimize=False)
frames[28].save(folder/'parachute-preview.png')
print('Saved parachute preview with the original character.')
