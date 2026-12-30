"""Small always-click-through prop windows; no fullscreen surface and no focus capture."""
import ctypes
import tkinter as tk
import math
from PIL import Image
from .layered_window import LayeredWindow
from .story_art import home_frame,item,insect_frame
from .pet_stories import smooth


class PropWindow:
    def __init__(self,parent,size,scale=1.,name='prop'):
        self.root=tk.Toplevel(parent);self.root.withdraw();self.root.overrideredirect(True)
        self.root.title('小黑 · 道具：'+name)
        self.root.attributes('-topmost',True)
        self.size=size;self.scale=scale;self.visible=False;self.last=None
        self.pinned=True
        width,height=max(1,round(size[0]*scale)),max(1,round(size[1]*scale))
        self.root.geometry(f'{width}x{height}+0+0');self.root.update_idletasks()
        self.window=LayeredWindow(self.root,width,height);self.window.click_through(True)

    def show(self,frame,point,scale,pinned,opacity=1.):
        if scale!=self.scale:
            self.window.close();self.scale=scale
            width,height=max(1,round(self.size[0]*scale)),max(1,round(self.size[1]*scale))
            self.root.geometry(f'{width}x{height}')
            self.root.update_idletasks();self.window=LayeredWindow(self.root,width,height)
            self.window.click_through(True);self.last=None
        if pinned!=self.pinned:self.root.attributes('-topmost',pinned);self.pinned=pinned
        self.window.position=tuple(round(v) for v in point)
        if scale!=1:frame=frame.resize((self.window.width,self.window.height),Image.Resampling.LANCZOS)
        if opacity<.999:
            frame=frame.copy();frame.putalpha(frame.getchannel('A').point([round(i*opacity) for i in range(256)]))
        raw=frame.convert('RGBa').tobytes('raw','BGRa')
        state=(self.window.position,raw)
        if not self.visible:self.root.deiconify();self.visible=True;self.last=None
        if state!=self.last:self.window.present(raw);self.last=state

    def hide(self):
        if self.visible:self.root.withdraw();self.visible=False

    def close(self):self.window.close();self.root.destroy()


class PassiveProps:
    def __init__(self,parent):
        self.parent=parent;self.windows={}

    def _show(self,name,frame,point,scale,pinned,opacity):
        if name not in self.windows:self.windows[name]=PropWindow(self.parent,frame.size,scale,name)
        self.windows[name].show(frame,point,scale,pinned,opacity)

    def update(self,stories,now,*,hidden=False,pinned=True,actor_hwnd=None,opacity=1.):
        visible=set();scale=stories.pet.scale
        if not hidden:
            if stories.home_visible and stories.home_point:
                self._show('home',home_frame(),stories.home_render_point,scale,pinned,opacity);visible.add('home')
                if actor_hwnd:
                    from ctypes import wintypes
                    user=ctypes.windll.user32
                    user.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
                    user.SetWindowPos(self.windows['home'].window.hwnd,actor_hwnd,0,0,0,0,0x0001|0x0002|0x0010)
            if stories.gift:
                gift=stories.gift;frame=Image.new('RGBA',(64,64));frame.alpha_composite(item(gift['kind'],38),(13,16))
                alpha=min(1.,(now-gift['began'])/.4,(gift['until']-now)/1.5)
                if alpha<1:frame.putalpha(frame.getchannel('A').point([round(i*max(0,alpha)) for i in range(256)]))
                u=smooth((now-gift['began'])/.8);start=gift.get('origin',gift['point'])
                point=(start[0]+(gift['point'][0]-start[0])*u,start[1]+(gift['point'][1]-start[1])*u-26*math.sin(u*math.pi))
                self._show('gift',frame,point,scale,pinned,opacity);visible.add('gift')
            if stories.fish and stories.kind=='fish' and stories.quiet:
                fish=stories.fish;frame=Image.new('RGBA',(64,64));frame.alpha_composite(item('fish',38),(13,16))
                alpha=min(1.,max(0.,(now-fish['began'])/.25))
                frame.putalpha(frame.getchannel('A').point([round(i*alpha) for i in range(256)]))
                self._show('fish',frame,fish['point'],scale,pinned,opacity);visible.add('fish')
            if stories.insect and stories.quiet:
                insect=stories.insect
                self._show('insect',insect_frame(insect['phase'],insect['firefly']),
                           (insect['point'][0]-32*scale,insect['point'][1]-32*scale),scale,pinned,opacity);visible.add('insect')
        for name,window in self.windows.items():
            if name not in visible:window.hide()

    def close(self):
        for window in self.windows.values():window.close()
        self.windows.clear()
