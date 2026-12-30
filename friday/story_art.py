"""Small props and occlusion around unchanged original sprite paintings."""
from functools import lru_cache
import math
from PIL import Image,ImageDraw,ImageFilter
from .geometry import WIDTH,HEIGHT
from .pet_stories import smooth


@lru_cache(maxsize=24)
def item(kind,size=38):
    image=Image.new('RGBA',(size*2,size*2));d=ImageDraw.Draw(image);s=size/38*2
    def p(points):return [(x*s,y*s) for x,y in points]
    if kind=='leaf':
        d.polygon(p(((5,28),(9,13),(28,5),(32,18),(23,29),(5,28))),fill=(155,197,159,255),outline=(81,127,105,255))
        d.line(p(((4,33),(26,11))),fill=(85,128,104,255),width=max(1,round(1.5*s)))
        d.line(p(((12,24),(13,16))),fill=(198,224,186,255),width=max(1,round(s)))
    elif kind=='paper':
        d.polygon(p(((8,10),(20,6),(31,13),(32,27),(22,33),(9,28),(5,18))),fill=(235,224,205,255),outline=(136,126,121,255))
        for pts in (((8,10),(18,18),(9,28)),((31,13),(18,18),(22,33)),((18,18),(20,6))):d.line(p(pts),fill=(190,177,161,255),width=max(1,round(s)))
    elif kind=='fish':
        d.ellipse((8*s,11*s,32*s,27*s),fill=(165,207,221,255),outline=(87,125,147,255),width=max(1,round(s)))
        d.polygon(p(((9,17),(2,11),(3,27),(9,22))),fill=(164,202,221,255),outline=(87,125,147,255))
        d.ellipse((26*s,16*s,28*s,18*s),fill=(61,82,103,255))
    elif kind=='bone':
        d.line(p(((8,21),(31,21))),fill=(162,191,202,255),width=max(1,round(2*s)))
        for x in (13,19,25):
            d.line(p(((x-3,14),(x,21),(x-3,28))),fill=(162,191,202,255),width=max(1,round(1.5*s)))
        d.polygon(p(((6,21),(1,16),(1,26))),fill=(180,207,215,255))
    elif kind=='bundle':
        d.rounded_rectangle((5*s,12*s,33*s,29*s),radius=7*s,fill=(166,207,197,255),outline=(82,119,121,255),width=max(1,round(s)))
        d.polygon(p(((10,13),(22,12),(29,27),(18,29))),fill=(193,189,217,255))
        d.line(p(((17,11),(17,29))),fill=(93,127,126,255),width=max(1,round(2*s)))
    return image.resize((size,size),Image.Resampling.LANCZOS)


def put(canvas,prop,center,angle=0,opacity=1):
    if abs(angle)>.2:prop=prop.rotate(angle,Image.Resampling.BICUBIC,expand=True)
    if opacity<.999:
        prop=prop.copy();prop.putalpha(prop.getchannel('A').point([round(i*max(0,opacity)) for i in range(256)]))
    canvas.alpha_composite(prop,(round(center[0]-prop.width/2),round(center[1]-prop.height/2)))


def render(body,stories,pet,now,tail=None):
    """Return the decorated image and hit mask; the source image is never mutated."""
    if not stories:return body,body.getchannel('A')
    kind=stories.kind;t=stories.elapsed
    canvas=Image.new('RGBA',body.size);hit=body.getchannel('A')
    if kind=='box':
        d=ImageDraw.Draw(canvas);exit_t=(now-stories.scene.phase_at)/.45 if stories.scene.phase=='exit' else (t-7.6)/1.4
        collapse=smooth(exit_t) if stories.scene.phase=='exit' or t>7.6 else 0.
        lip=177+61*collapse;bottom=243
        d.polygon(((62,lip),(99,lip-18*(1-collapse)),(222,lip-12*(1-collapse)),(240,lip+3),(213,lip+17),(82,lip+13)),fill=(201,174,143,255),outline=(123,108,102,255))
        if tail is not None:canvas.alpha_composite(tail,(228,142))
        cat=Image.new('RGBA',body.size);cat.alpha_composite(body,(0,round(stories.box_offset)))
        if collapse<.05:
            cat=cat.crop((0,0,WIDTH,round(lip+3)))
            canvas.alpha_composite(cat,(0,0))
        else:canvas.alpha_composite(cat)
        if collapse<.99:
            d=ImageDraw.Draw(canvas)
            d.polygon(((62,lip),(150,lip+8),(240,lip),(232,bottom),(73,bottom)),fill=(216,190,155,255),outline=(129,110,99,255))
            d.line((150,lip+8,150,bottom),fill=(174,145,119,255),width=2)
            d.line((74,lip+12,137,lip+17),fill=(234,213,182,255),width=2)
            d.rounded_rectangle((174,lip+19,208,min(bottom-5,lip+30)),radius=3,fill=(185,159,131,255)) if bottom-lip>40 else None
        hit=canvas.getchannel('A')
    else:
        if kind in ('heixiu','heixiu_play'):
            # A tiny procedural companion; no imported third-party character frames.
            d=ImageDraw.Draw(canvas)
            for index in range(2 if kind=='heixiu_play' else 1):
                a=t*2.2+index*math.pi
                x=83+index*132+14*math.sin(a)
                y=222-abs(math.sin(a))*32
                d.ellipse((x-17,y-22,x+17,y+9),fill=(43,44,50,255),outline=(91,101,113,255),width=1)
                d.polygon(((x-14,y-15),(x-13,y-28),(x-3,y-20)),fill=(43,44,50,255))
                d.polygon(((x+4,y-20),(x+13,y-28),(x+15,y-13)),fill=(43,44,50,255))
                for ex in (x-7,x+5):
                    d.ellipse((ex-3,y-13,ex+3,y-5),fill=(187,224,178,255))
                    d.ellipse((ex-1,y-12,ex+1,y-7),fill=(31,35,37,255))
        if kind=='shadow':
            d=ImageDraw.Draw(canvas);alpha=round(55*min(smooth(t/.5),smooth((5.5-t)/.6)))
            d.ellipse((174,218,257,239),fill=(100,117,134,alpha))
            d.polygon(((187,222),(188,212),(201,219),(224,219),(238,211),(241,225)),fill=(100,117,134,alpha))
        dx=3*math.sin(t*math.pi/1.6) if kind in ('nuzzle','rub','sniff','invite') else 0
        dy=2*math.sin(t*math.pi/1.6) if kind in ('nuzzle','rub') else 0
        canvas.alpha_composite(body,(round(dx),round(dy)))
        if kind=='nuzzle':hit=canvas.getchannel('A')
        if kind=='bone':
            u=smooth((t-1)/3);center=(177+49*u,191+42*u)
            put(canvas,item('bone',38),center,angle=-12*u,opacity=min(smooth(t/.35),smooth((6-t)/.7)))
        if kind=='pack':
            u=smooth(t/1.3)
            put(canvas,item('bundle',90),(130-48*u,116+99*u),angle=5*math.sin(t*6)*(1-smooth((t-3.7)/1.1)),opacity=min(smooth(t/.25),smooth((4.8-t)/.7)))
        if kind=='gift' and stories.scene.phase=='carry':
            moving=pet.motion.movement in ('walking','running','turning','climb','pounce')
            x,y=(205,161) if moving else (163,180)
            if moving and pet.motion.facing<0:x=288-x
            put(canvas,item(stories.scene.data['kind'],28),(x,y),angle=math.sin(t*2)*3)
    if stories.blanket>.01:
        blanket=Image.new('RGBA',body.size);d=ImageDraw.Draw(blanket)
        d.rounded_rectangle((156,210,239,242),radius=12,fill=(173,208,202,round(245*stories.blanket)),outline=(111,154,151,round(240*stories.blanket)),width=2)
        d.line((165,217,232,217),fill=(212,230,218,round(210*stories.blanket)),width=2)
        canvas.alpha_composite(blanket)
    return canvas,hit


@lru_cache(maxsize=4)
def home_frame():
    image=Image.new('RGBA',(208,44));d=ImageDraw.Draw(image)
    d.ellipse((5,6,202,42),fill=(112,153,145,130))
    d.ellipse((6,2,201,34),fill=(183,215,203,255),outline=(108,148,141,255),width=2)
    d.arc((21,7,185,28),0,350,fill=(217,233,211,255),width=2)
    return image


def insect_frame(phase,firefly):
    image=Image.new('RGBA',(64,64));d=ImageDraw.Draw(image)
    flap=4+8*abs(math.sin(phase*11))
    if firefly:
        glow=Image.new('RGBA',(64,64));ImageDraw.Draw(glow).ellipse((15,17,49,51),fill=(214,233,152,70))
        image=glow.filter(ImageFilter.GaussianBlur(6));d=ImageDraw.Draw(image)
        d.ellipse((27,29,37,40),fill=(226,238,147,245))
        color=(199,222,207,170)
    else:color=(210,188,215,235)
    d.ellipse((31-flap,22,32,36),fill=color,outline=(133,143,153,180))
    d.ellipse((32,22,33+flap,36),fill=color,outline=(133,143,153,180))
    d.line((32,25,32,38),fill=(107,122,128,240),width=2)
    return image
