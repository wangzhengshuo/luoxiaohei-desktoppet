"""Real hover interaction and support-aware release in an owned disposable window."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import traceback
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from friday.config import DATA
from friday.pet_app import PetApp
from friday.habitat import window_surfaces

CHILD=r'''
import ctypes,json,os,tkinter as tk
from ctypes import wintypes
root=tk.Tk();root.title('小黑 · 悬停互动检查');root.geometry('800x480+400+380')
button=tk.Button(root,text='临时软件按钮',command=lambda:print(json.dumps({'event':'clicked'}),flush=True))
button.place(x=200,y=220,width=200,height=55)
root.update();u=ctypes.windll.user32;u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];u.GetAncestor.restype=wintypes.HWND
print(json.dumps({'pid':os.getpid(),'hwnd':int(u.GetAncestor(root.winfo_id(),2)),'button':button.winfo_id()}),flush=True)
root.mainloop()
'''
child=subprocess.Popen([sys.executable,'-u','-c',CHILD],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
    text=True,encoding='utf-8',creationflags=subprocess.CREATE_NO_WINDOW)
info=json.loads(child.stdout.readline());events=queue.Queue();clicks=0
def read_events():
    for line in child.stdout:
        try:events.put(json.loads(line))
        except ValueError:pass
threading.Thread(target=read_events,daemon=True).start()
u=ctypes.windll.user32
u.GetForegroundWindow.restype=wintypes.HWND
u.WindowFromPoint.argtypes=[wintypes.POINT];u.WindowFromPoint.restype=wintypes.HWND
u.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
u.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
u.SetForegroundWindow.argtypes=[wintypes.HWND];u.BringWindowToTop.argtypes=[wintypes.HWND]
u.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
previous=u.GetForegroundWindow();old_pointer=wintypes.POINT();u.GetCursorPos(ctypes.byref(old_pointer))
def owner(hwnd):
    value=wintypes.DWORD();u.GetWindowThreadProcessId(hwnd,ctypes.byref(value));return value.value
def center(hwnd):
    assert owner(hwnd)==info['pid'];r=wintypes.RECT();assert u.GetWindowRect(hwnd,ctypes.byref(r))
    return (r.left+r.right)//2,(r.top+r.bottom)//2
button_point=center(info['button'])
def own_surfaces(excluded):return [s for s in window_surfaces(excluded) if s.hwnd==info['hwnd']]
fixture=patch('friday.pet_app.window_surfaces',side_effect=own_surfaces);fixture.start()
app=PetApp(start_audio=False,persist=False,observe=False,tray=False,window_observe=True)
app.auto_windows=False
app.pet.x,app.pet.y=button_point[0]-145,button_point[1]-160
app.pet.motion.set_mode('stay',time.monotonic())
report={};finished=False;release_point=None

class Mouse(ctypes.Structure):
    _fields_=[('dx',wintypes.LONG),('dy',wintypes.LONG),('data',wintypes.DWORD),('flags',wintypes.DWORD),('time',wintypes.DWORD),('extra',ctypes.c_size_t)]
class Payload(ctypes.Union):_fields_=[('mouse',Mouse),('padding',ctypes.c_byte*32)]
class Input(ctypes.Structure):_fields_=[('kind',wintypes.DWORD),('payload',Payload)]

def send(flags,expected=None):
    if expected is not None:
        point=wintypes.POINT();u.GetCursorPos(ctypes.byref(point))
        assert owner(u.WindowFromPoint(point))==expected,'No input sent outside the intended test window'
    items=(Input*len(flags))()
    for item,flag in zip(items,flags):item.payload.mouse.flags=flag
    assert u.SendInput(len(flags),items,ctypes.sizeof(Input))==len(flags)

def drain():
    global clicks
    while not events.empty():
        if events.get_nowait().get('event')=='clicked':clicks+=1

def pet_point():return round(app.pet.x+145),round(app.pet.y+160)

def finish(error=None):
    global finished
    if finished:return
    finished=True;report['result']='failed' if error else 'passed'
    if error:report.update(error=str(error),traceback=traceback.format_exc())
    if app.held:send((4,))
    (DATA/'hover-parachute-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    try:
        if child.poll() is None:
            assert owner(info['hwnd'])==info['pid'];u.PostMessageW(info['hwnd'],0x10,0,0)
    finally:
        fixture.stop();app.quit();u.SetCursorPos(old_pointer.x,old_pointer.y)
        if previous:u.SetForegroundWindow(previous)

def stage(fn,delay):
    def guarded():
        if finished:return
        try:fn()
        except Exception as error:finish(error)
    app.root.after(delay,guarded)

def foreground():
    assert owner(info['hwnd'])==info['pid']
    thread=ctypes.windll.kernel32.GetCurrentThreadId();other=u.GetWindowThreadProcessId(u.GetForegroundWindow(),None)
    attached=other and other!=thread and u.AttachThreadInput(thread,other,True)
    try:u.BringWindowToTop(info['hwnd']);u.SetForegroundWindow(info['hwnd'])
    finally:
        if attached:u.AttachThreadInput(thread,other,False)
    assert u.GetForegroundWindow()==info['hwnd']
    u.SetCursorPos(1600,950);stage(quick_click,250)

def quick_click():
    u.SetCursorPos(*button_point);send((2,4),info['pid'])
    stage(check_click,180)

def check_click():
    drain();assert clicks==1,'Ordinary click was intercepted'
    assert not app.hover_access.ready
    report['normal_software_click']='immediate click passed to the button under the pet'
    u.SetCursorPos(*pet_point());stage(hovered,950)

def hovered():
    assert app.hover_access.ready and not app.auto_passthrough
    assert owner(u.WindowFromPoint(wintypes.POINT(*pet_point())))==os.getpid()
    report['hover_unlock']='stationary pointer enabled interaction without a hotkey'
    send((2,4),os.getpid());stage(patted,150)

def patted():
    assert app.pet.emotion=='petting'
    report['petting']='real left click reached the pet'
    send((8,16),os.getpid());stage(menu_ready,250)

def menu_ready():
    menu=app.context_menu
    assert menu is not None and app.menu_open,'Hover-unlocked right menu was not retained'
    found=[]
    u.GetClassNameW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    @ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    def visit(hwnd,_):
        name=ctypes.create_unicode_buffer(64);u.GetClassNameW(hwnd,name,64)
        if owner(hwnd)==os.getpid() and name.value=='#32768' and u.IsWindowVisible(hwnd):found.append(hwnd)
        return True
    u.EnumWindows(visit,0);assert found
    u.SendMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM];u.SendMessageW.restype=ctypes.c_ssize_t
    handle=u.SendMessageW(found[0],0x01E1,0,0)
    assert all(menu.entrycget(i,'label')!='固定在这里' for i in range(menu.index('end')+1) if menu.type(i)=='command')
    index=next(i for i in range(menu.index('end')+1) if menu.type(i)=='command' and menu.entrycget(i,'label')=='全屏自由跑跳')
    r=wintypes.RECT();u.GetMenuItemRect.argtypes=[wintypes.HWND,wintypes.HMENU,wintypes.UINT,ctypes.POINTER(wintypes.RECT)]
    assert u.GetMenuItemRect(None,handle,index,ctypes.byref(r))
    u.SetCursorPos((r.left+r.right)//2,(r.top+r.bottom)//2);send((2,4),os.getpid())
    report['right_menu']='fixed-position command removed; real menu selected free activity'
    stage(prepare_drag,200)

def prepare_drag():
    assert app.pet.motion.mode=='roam' and not app.menu_open
    u.SetCursorPos(*pet_point());stage(begin_drag,850)

def begin_drag():
    assert app.hover_access.ready
    app.auto_windows=True
    send((2,),os.getpid());stage(move_drag,80)

def move_drag():
    assert app.held and u.GetAsyncKeyState(1)&0x8000
    x,y=pet_point();x+=75;y-=40
    left,top=u.GetSystemMetrics(76),u.GetSystemMetrics(77)
    width,height=u.GetSystemMetrics(78),u.GetSystemMetrics(79)
    movement=Input();movement.payload.mouse.dx=round((x-left)*65535/max(1,width-1))
    movement.payload.mouse.dy=round((y-top)*65535/max(1,height-1))
    movement.payload.mouse.flags=0x0001|0x8000|0x4000|0x2000
    assert u.SendInput(1,ctypes.byref(movement),ctypes.sizeof(Input))==1
    stage(end_drag,200)

def end_drag():
    global release_point
    assert app.dragged and app.pet.motion.dragging,(app.held,app.dragged,app.double_click,app.hover_access.ready,app.auto_passthrough,app.pet.motion.movement,getattr(app,'origin',None))
    send((4,));release_point=(app.pet.x,app.pet.y)
    u.SetCursorPos(1600,950);stage(supported,3000)

def supported():
    assert app.habitat.current==info['hwnd'],(app.habitat.current,app.habitat.phase)
    assert app.habitat.phase in ('perched','settling'),app.habitat.phase
    assert app.pet.motion.mode=='window'
    assert (app.pet.x,app.pet.y)!=release_point
    assert not app.hover_access.ready and app.auto_passthrough
    report['drag_release']='released pet went to the visible window edge instead of floating in place'
    assert owner(info['hwnd'])==info['pid'];u.PostMessageW(info['hwnd'],0x10,0,0)
    stage(opened,650)

def opened():
    assert app.pet.motion.airborne and app.pet.motion.parachute_open>.3
    assert app.hud.painter.last_pose=='fall'
    report['parachute']='supporting window closed; pet opened its parachute and descended'
    app.pet.motion.next_choice=time.monotonic()+10
    stage(landed,4200)

def landed():
    assert not app.pet.motion.airborne and app.pet.motion.parachute_open==0
    assert abs(app.pet.y-app.pet.motion.ground())<2
    report.update(landing='landed and folded the canopy',sound=False,appearance_unchanged=True)
    finish()

stage(foreground,300)
app.root.after(22000,lambda:finish('Hover and parachute check timed out'))
app.run()
try:child.wait(timeout=3)
except subprocess.TimeoutExpired:child.terminate()
if report.get('result')!='passed':raise SystemExit(1)
