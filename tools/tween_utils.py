import cv2
import numpy as np
from PIL import Image
cv2.setNumThreads(1)
h,w=288,288
y,x=np.mgrid[:h,:w].astype(np.float32)

def rigid_between(first,second,steps):
    """Roll a whole drawing. Never stretch a face across radically different poses."""
    import math
    def angle(image):
        a=np.asarray(image)
        mask=(a[:,:,1]>a[:,:,0]+8)&(a[:,:,0]>100)&(a[:,:,3]>180)
        yy,xx=np.where(mask)
        if not len(xx):return -math.pi/2
        return math.atan2(float(yy.mean())-205,float(xx.mean())-144)
    aa,bb=angle(first),angle(second)
    delta=(bb-aa+math.pi)%(2*math.pi)-math.pi
    frames=[]
    for i in range(steps):
        t=i/steps;source=first if t<.5 else second
        rotation=delta*(t if t<.5 else t-1)
        tilted=source.rotate(-math.degrees(rotation),Image.Resampling.BICUBIC,center=(144,205))
        box=tilted.getchannel('A').point(lambda a:255 if a>45 else 0).getbbox()
        canvas=Image.new('RGBA',first.size)
        if box:canvas.alpha_composite(tilted,(0,238-box[3]))
        frames.append(np.asarray(canvas))
    return frames

def premultiply(image):
    array=np.asarray(image,dtype=np.float32)
    array[:,:,:3]*=array[:,:,3:4]/255
    return array

def between(first,second,steps,clean=False,protect_face=False):
    a,b=premultiply(first),premultiply(second)
    def grey(image):
        rgb=image[:,:,:3]+255-image[:,:,3:4]
        return cv2.cvtColor(np.uint8(np.clip(rgb,0,255)),cv2.COLOR_RGB2GRAY)
    engine=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    forward=engine.calc(grey(a),grey(b),None)
    backward=engine.calc(grey(b),grey(a),None)
    forward=np.clip(forward,-38,38);backward=np.clip(backward,-38,38)
    if protect_face:
        # The approved face stays one whole painting. Do not morph pupils/ears.
        weight=np.clip((y-145)/40,0,1)[:,:,None]
        forward*=weight;backward*=weight
    def signed(alpha):
        mask=np.uint8(alpha>127)
        return cv2.distanceTransform(mask,cv2.DIST_L2,3)-cv2.distanceTransform(1-mask,cv2.DIST_L2,3)
    def warp(image,flow,amount):
        mx,my=x.copy(),y.copy()
        for _ in range(4):
            sampled=cv2.remap(flow,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
            mx,my=x-amount*sampled[:,:,0],y-amount*sampled[:,:,1]
        return cv2.remap(image,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    result=[]
    for step in range(steps):
        t=step/steps
        if not step:result.append(np.asarray(first));continue
        aw=warp(a,forward,t)
        bw=warp(b,backward,1-t)
        if clean:
            # One opaque source per instant: never overlay two eyes or two bodies.
            mixed=aw.copy() if t<.5 else bw.copy()
            alpha=mixed[:,:,3:4]
            mixed[:,:,:3]=np.divide(mixed[:,:,:3]*255,alpha,out=np.zeros_like(mixed[:,:,:3]),where=alpha>1)
            result.append(np.uint8(np.clip(mixed,0,255)))
            continue
        mixed=aw*(1-t)+bw*t
        alpha=mixed[:,:,3:4]
        mixed[:,:,:3]=np.divide(mixed[:,:,:3]*255,alpha,out=np.zeros_like(mixed[:,:,:3]),where=alpha>1)
        mixed[:,:,3]=np.clip((signed(aw[:,:,3])*(1-t)+signed(bw[:,:,3])*t+.5)*255,0,255)
        result.append(np.uint8(np.clip(mixed,0,255)))
    return result

