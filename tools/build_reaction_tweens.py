"""Offline build of gentle extra pose transitions. Requires opencv-python.

The original four atlases and original locomotion cache are never rewritten.
"""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from friday.pet_art import PetPainter
from tween_utils import between,rigid_between

folder=Path(__file__).resolve().parents[1]/'assets'/'xiaohei'
painter=PetPainter()
cycles={}
names=('wave','shield','chin','listen','roll','tickle','yawn','sniff','paw_tap','highfive','chicken','snack','full','drag')
for name in names:
    indices=painter.poses[name]
    pairs=list(zip(indices,indices[1:]))
    if name not in ('yawn','highfive','full'):pairs.append((indices[-1],indices[0]))
    frames=[]
    for a,b in pairs:
        frames.extend(rigid_between(painter.sprites[a],painter.sprites[b],10) if name=='roll'
            else between(painter.sprites[a],painter.sprites[b],10,clean=True,protect_face=True))
    if name in ('yawn','highfive','full'):frames.append(np.asarray(painter.sprites[indices[-1]]))
    cycles[name]=np.asarray(frames)
    if name not in ('drag',):
        if name=='roll':
            cycles['enter_'+name]=np.asarray(rigid_between(painter.sprites[44],painter.sprites[indices[0]],5))
            cycles['leave_'+name]=np.asarray(rigid_between(painter.sprites[indices[-1]],painter.sprites[44],5)+[np.asarray(painter.sprites[44])])
        else:
            cycles['enter_'+name]=np.asarray(between(painter.sprites[44],painter.sprites[indices[0]],5,clean=True,protect_face=True))
            cycles['leave_'+name]=np.asarray(between(painter.sprites[indices[-1]],painter.sprites[44],5,clean=True,protect_face=True)+[np.asarray(painter.sprites[44])])
    print(name,len(frames),flush=True)
cycles['sleep_peek']=np.asarray([np.asarray(painter.sprites[10])]*4+[np.asarray(painter.sprites[painter.poses['sleep_peek'][0]])]*7)
np.savez_compressed(folder/'reaction-tweens.npz',**cycles)
print('Extra reaction cache ready; original character assets unchanged.')
