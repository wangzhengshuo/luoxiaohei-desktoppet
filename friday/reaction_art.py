"""Small precomputed in-betweens; no runtime optical flow, redraw or networking."""
from functools import lru_cache
import numpy as np
from PIL import Image


@lru_cache(maxsize=1)
def reaction_frames(folder):
    path=folder/'reaction-tweens.npz'
    if not path.is_file():return {}
    with np.load(path,allow_pickle=False) as data:
        return {key:tuple(Image.fromarray(frame) for frame in data[key]) for key in data.files}


class ReactionAnimation:
    def __init__(self,folder):self.frames=reaction_frames(folder)

    def sample(self,pose,elapsed,fallback,remaining=None,gaze=(0.,0.)):
        frames=self.frames.get(pose)
        if not frames:return fallback
        entry=self.frames.get('enter_'+pose)
        leave=self.frames.get('leave_'+pose)
        if elapsed<.24 and entry:return entry[min(len(entry)-1,int(elapsed/.24*len(entry)))]
        if remaining is not None and remaining<.24 and leave:
            return leave[min(len(leave)-1,max(0,int((.24-remaining)/.24*len(leave))))]
        # A yawn, high-five and full-belly sigh complete once; other actions cycle gently.
        once=pose in ('yawn','highfive','full','sleep_peek')
        duration={'roll':3.8,'wave':1.8,'shield':1.6,'chin':2.1,'listen':2.4,
            'tickle':1.8,'yawn':2.8,'sniff':1.5,'paw_tap':1.7,'highfive':2.2,
            'chicken':2.2,'snack':2.4,'full':3.2}.get(pose,2.)
        u=min(1.,elapsed/duration) if once else elapsed%duration/duration
        if pose=='listen' and gaze is not None:
            return frames[min(9,max(0,round((gaze[0]+1)*4.5)))]
        return frames[min(len(frames)-1,int(u*len(frames)))]
