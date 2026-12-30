"""A small animated prop behind the unchanged original cat painting."""
import math
from PIL import Image,ImageDraw
from .geometry import WIDTH,HEIGHT

CANOPY_PAD=112


def parachute_layer(opening,now):
    canvas=Image.new('RGBA',(WIDTH*2,(HEIGHT+CANOPY_PAD)*2))
    if opening<.015:return canvas.resize((WIDTH,HEIGHT+CANOPY_PAD))
    opening=max(0.,min(1.,opening));eased=opening*opening*(3-2*opening)
    cx=144+math.sin(now*2.1)*3*eased
    radius=11+69*eased;height=11+48*eased
    base=CANOPY_PAD-37+5*(1-eased)
    draw=ImageDraw.Draw(canvas)
    def xy(points):return [(round(x*2),round(y*2)) for x,y in points]
    def top(x):return base-height*math.sqrt(max(0.,1-((x-cx)/radius)**2))
    def bottom(x):
        t=(x-cx+radius)/(2*radius)
        return base+6*eased*abs(math.sin(t*math.pi*4))
    for index in (0,1,3,4):
        x=cx-radius+index*radius/2
        attach=99 if index<2 else 190 if index>2 else 144
        draw.line(xy(((x,bottom(x)),(attach,CANOPY_PAD+172))),fill=(100,114,121,215),width=2)
    colors=((158,209,195,250),(191,220,210,250),(197,195,222,250),(169,207,207,250))
    for panel,color in enumerate(colors):
        first=cx-radius+panel*radius/2;last=first+radius/2
        upper=[(first+(last-first)*i/12,top(first+(last-first)*i/12)) for i in range(13)]
        lower=[(last-(last-first)*i/12,bottom(last-(last-first)*i/12)) for i in range(13)]
        draw.polygon(xy(upper+lower),fill=color)
        if panel:draw.line(xy(((first,top(first)),(first,bottom(first)))),fill=(104,140,143,230),width=2)
    upper=[(cx-radius+2*radius*i/48,top(cx-radius+2*radius*i/48)) for i in range(49)]
    lower=[(cx+radius-2*radius*i/48,bottom(cx+radius-2*radius*i/48)) for i in range(49)]
    outline=xy(upper+lower+[upper[0]])
    draw.line(outline,fill=(69,94,103,245),width=4,joint='curve')
    return canvas.resize((WIDTH,HEIGHT+CANOPY_PAD),Image.Resampling.LANCZOS)


def compose(body,opening,now):
    if opening<.015:
        frame=Image.new('RGBA',(WIDTH,HEIGHT+CANOPY_PAD))
        frame.paste(body,(0,CANOPY_PAD))
        return frame
    frame=parachute_layer(opening,now)
    frame.alpha_composite(body,(0,CANOPY_PAD))
    return frame
