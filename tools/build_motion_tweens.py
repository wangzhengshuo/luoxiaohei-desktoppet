"""Build in-between motion from the approved original paintings; never redraw a character."""
from pathlib import Path
import hashlib
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2
import numpy as np
from friday.pet_art import PetPainter

cv2.setNumThreads(1)
folder=Path(__file__).resolve().parents[1]/'assets'/'xiaohei'
painter=PetPainter()
source_files=('sprites.png','locomotion.png','reactions.png','expressions.png')
fingerprints={name:hashlib.sha256((folder/name).read_bytes()).hexdigest() for name in source_files}
h,w=288,288
y,x=np.mgrid[:h,:w].astype(np.float32)

def premultiply(image):
    array=np.asarray(image,dtype=np.float32)
    array[:,:,:3]*=array[:,:,3:4]/255
    return array

def between(first,second,steps):
    a,b=premultiply(first),premultiply(second)
    def grey(image):
        rgb=image[:,:,:3]+255-image[:,:,3:4]
        return cv2.cvtColor(np.uint8(np.clip(rgb,0,255)),cv2.COLOR_RGB2GRAY)
    engine=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    forward=engine.calc(grey(a),grey(b),None)
    backward=engine.calc(grey(b),grey(a),None)
    forward=np.clip(forward,-38,38);backward=np.clip(backward,-38,38)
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
        mixed=aw*(1-t)+bw*t
        alpha=mixed[:,:,3:4]
        mixed[:,:,:3]=np.divide(mixed[:,:,:3]*255,alpha,out=np.zeros_like(mixed[:,:,:3]),where=alpha>1)
        mixed[:,:,3]=np.clip((signed(aw[:,:,3])*(1-t)+signed(bw[:,:,3])*t+.5)*255,0,255)
        result.append(np.uint8(np.clip(mixed,0,255)))
    return result

cycles={}
for name,indices in {'walk':(14,13,12,15),'run':(16,17,18,19),'climb':(20,21,22,23)}.items():
    frames=[]
    for index,source in enumerate(indices):
        frames.extend(between(painter.sprites[source],painter.sprites[indices[(index+1)%len(indices)]],12))
    cycles[name]=np.asarray(frames)

# During the front paw's stance, compensate body travel in its small lower-leg area.
# Only approved paw pixels move; the head, torso and original source files stay intact.
walk=cycles['walk']
def front_paw(frame):
    valid=(frame[:,:,3]>180)&(y>230)&(x>150)
    return float(x[valid].mean())
anchor=front_paw(walk[0]);last_shift=0.
for index,frame in enumerate(walk):
    if index<=24:
        shift=anchor-index/48*64-front_paw(frame);last_shift=shift
    else:
        t=(index-24)/24
        shift=last_shift*(1-t*t*(3-2*t))
    weight=np.clip((x-144)/10,0,1)*np.clip((y-206)/22,0,1)
    walk[index]=cv2.remap(frame,x-float(shift)*weight,y,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
for name,first,second in (('launch',16,17),('extend',17,26),('land',26,27),('grip',26,25)):
    frames=between(painter.sprites[first],painter.sprites[second],12)
    frames.append(np.asarray(painter.sprites[second]));cycles[name]=np.asarray(frames)
np.savez_compressed(folder/'motion-tweens.npz',**cycles)
(folder/'appearance-lock.json').write_text(json.dumps({'original_sha256':fingerprints,'walk_sources':[14,13,12,15],'run_sources':[16,17,18,19],'steps_per_source':12},indent=2),encoding='utf-8')
assert fingerprints=={name:hashlib.sha256((folder/name).read_bytes()).hexdigest() for name in source_files}
print('Built 48 frames each for walking, running and climbing, plus 4 jump/parachute transitions; originals unchanged.')
