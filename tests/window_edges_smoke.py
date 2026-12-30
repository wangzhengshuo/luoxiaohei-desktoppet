"""Two disposable child-owned windows: perching, hopping and real input through the pet."""
import ctypes
from ctypes import wintypes
import json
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
from friday.habitat import window_surfaces,surface_for_window
from friday.pet_app import PetApp

CHILD=r'''
import ctypes,json,os,tkinter as tk
from ctypes import wintypes
root=tk.Tk();root.title('小黑 · 临时窗口 A');root.geometry('620x450+240+350')
other=tk.Toplevel(root);other.title('小黑 · 临时窗口 B');other.geometry('620x450+820+420')
entry=tk.Entry(root,font=('Microsoft YaHei UI',14));entry.place(x=40,y=55,width=240,height=35)
entry.bind('<Key>',lambda _:print(json.dumps({'event':'typed'}),flush=True))
button=tk.Button(root,text='临时检查按钮',command=lambda:print(json.dumps({'event':'clicked'}),flush=True))
button.place(x=80,y=150,width=200,height=55)
root.update();u=ctypes.windll.user32
u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];u.GetAncestor.restype=wintypes.HWND
print(json.dumps({'pid':os.getpid(),'a':int(u.GetAncestor(root.winfo_id(),2)),
 'b':int(u.GetAncestor(other.winfo_id(),2)),'entry':entry.winfo_id(),'button':button.winfo_id()}),flush=True)
root.mainloop()
'''
child=subprocess.Popen([sys.executable,'-u','-c',CHILD],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
    text=True,encoding='utf-8',creationflags=subprocess.CREATE_NO_WINDOW)
info=json.loads(child.stdout.readline());events=queue.Queue()
def read_events():
    for line in child.stdout:
        try:events.put(json.loads(line))
        except ValueError:pass
threading.Thread(target=read_events,daemon=True).start()
u=ctypes.windll.user32
u.GetForegroundWindow.restype=wintypes.HWND
u.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
u.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
u.SetForegroundWindow.argtypes=[wintypes.HWND]
u.BringWindowToTop.argtypes=[wintypes.HWND]
u.WindowFromPoint.argtypes=[wintypes.POINT];u.WindowFromPoint.restype=wintypes.HWND
u.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
u.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
old_pointer=wintypes.POINT();u.GetCursorPos(ctypes.byref(old_pointer));old_focus=u.GetForegroundWindow()
def owned(hwnd):
    owner=wintypes.DWORD();u.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
    assert owner.value==info['pid'],'Only disposable child windows may receive test input'
def test_surfaces(excluded):
    return [s for s in window_surfaces(excluded) if s.hwnd in (info['a'],info['b'])]
fixture=patch('friday.pet_app.window_surfaces',side_effect=test_surfaces);fixture.start()
app=PetApp(start_audio=False,persist=False,observe=False,tray=False,window_observe=True)
app.pet.x,app.pet.y=552,180
app.pet.motion.set_mode('roam',time.monotonic())
report={};finished=False;saved_point=None;seen=set();freezes=[]

class Mouse(ctypes.Structure):
    _fields_=[('dx',wintypes.LONG),('dy',wintypes.LONG),('data',wintypes.DWORD),
        ('flags',wintypes.DWORD),('time',wintypes.DWORD),('extra',ctypes.c_size_t)]
class Keyboard(ctypes.Structure):
    _fields_=[('key',wintypes.WORD),('scan',wintypes.WORD),('flags',wintypes.DWORD),('time',wintypes.DWORD),('extra',ctypes.c_size_t)]
class Payload(ctypes.Union):
    _fields_=[('mouse',Mouse),('keyboard',Keyboard),('padding',ctypes.c_byte*32)]
class Input(ctypes.Structure):
    _fields_=[('kind',wintypes.DWORD),('payload',Payload)]

def finish(error=None):
    global finished
    if finished:return
    finished=True;report['result']='failed' if error else 'passed'
    if error:report.update(error=str(error),traceback=traceback.format_exc())
    (DATA/'window-edges-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    try:
        if child.poll() is None:owned(info['a']);u.PostMessageW(info['a'],0x10,0,0)
    finally:
        for freezing in reversed(freezes):freezing.stop()
        fixture.stop();app.quit()
        u.SetCursorPos(old_pointer.x,old_pointer.y)
        if old_focus:u.SetForegroundWindow(old_focus)

def stage(fn,delay):
    def guarded():
        if finished:return
        try:fn()
        except Exception as error:finish(error)
    app.root.after(delay,guarded)

def clicked_events():
    while not events.empty():seen.add(events.get_nowait().get('event'))

def foreground():
    owned(info['a']);owned(info['b'])
    u.SetWindowPos(info['b'],0,0,0,0,0,0x0001|0x0002|0x0010)
    current=ctypes.windll.kernel32.GetCurrentThreadId()
    other=u.GetWindowThreadProcessId(u.GetForegroundWindow(),None)
    attached=other and other!=current and u.AttachThreadInput(current,other,True)
    try:
        u.BringWindowToTop(info['a'])
        u.SetForegroundWindow(info['a'])
    finally:
        if attached:u.AttachThreadInput(current,other,False)
    assert u.GetForegroundWindow()==info['a'],('Could not activate disposable window A',int(u.GetForegroundWindow()),info['a'])
    u.SetCursorPos(1650,950)
    stage(perched,2300)

def perched():
    global saved_point
    assert app.habitat.current==info['a'],(app.habitat.current,app.habitat.phase)
    assert app.habitat.phase in ('perched','settling'),app.habitat.phase
    assert app.auto_passthrough
    assert u.GetForegroundWindow()==info['a'],'The pet stole focus'
    saved_point=(app.pet.x,app.pet.y)
    report['edge_rest']='arrived at A and rested without activating the pet'
    u.SetCursorPos(round(app.pet.x+175),round(app.pet.y+140))
    stage(check_window_hover,900)

def check_window_hover():
    assert app.hover_access.ready and not app.auto_passthrough
    assert app.habitat.current==info['a'],'Window pet moved away before hover could unlock it'
    report['window_hover']='dwelling on the perched pet unlocked interaction without it moving away'
    u.SetCursorPos(1650,950)
    stage(start_passthrough_checks,250)

def start_passthrough_checks():
    assert app.auto_passthrough
    for name in ('track','observe'):
        freezing=patch.object(app.habitat,name,return_value=None);freezing.start();freezes.append(freezing)
    app.pet.motion.window_target=None;app.pet.vx=app.pet.vy=0
    cover_control(info['button'])
    stage(click_button,100)

def cover_control(hwnd):
    owned(hwnd);rect=wintypes.RECT();assert u.GetWindowRect(hwnd,ctypes.byref(rect))
    point=((rect.left+rect.right)//2,(rect.top+rect.bottom)//2)
    app.pet.x,app.pet.y=point[0]-144,point[1]-150
    return point

def real_click(point):
    u.SetCursorPos(*point)
    owned(u.WindowFromPoint(wintypes.POINT(*point)))
    inputs=(Input*2)()
    for i,flag in enumerate((2,4)):inputs[i].payload.mouse.flags=flag
    assert u.SendInput(2,inputs,ctypes.sizeof(Input))==2

def click_button():
    assert app.auto_passthrough
    real_click(cover_control(info['button']))
    stage(check_button,250)

def check_button():
    clicked_events();assert 'clicked' in seen,'Underlying button did not receive the real click'
    cover_control(info['entry'])
    stage(type_into_entry,100)

def type_into_entry():
    real_click(cover_control(info['entry']))
    assert u.GetForegroundWindow()==info['a']
    owned(u.GetForegroundWindow())
    inputs=(Input*2)()
    for index,flag in enumerate((0,2)):
        inputs[index].kind=1;inputs[index].payload.keyboard.key=0x41;inputs[index].payload.keyboard.flags=flag
    assert u.SendInput(2,inputs,ctypes.sizeof(Input))==2
    stage(check_typing,250)

def check_typing():
    clicked_events();assert 'typed' in seen,'Underlying entry did not receive keyboard input'
    report['input_passthrough']='real click reached the covered button; covered entry received test keystrokes'
    app.pet.x,app.pet.y=saved_point;app.pet.motion.window_target=saved_point
    for freezing in reversed(freezes):freezing.stop()
    freezes.clear()
    app.activity_override='typing';app.habitat.visit_until=time.monotonic()-1
    app.habitat.sleep_at=time.monotonic()+1000
    stage(no_hop_during_typing,450)

def no_hop_during_typing():
    assert app.habitat.current==info['a'] and app.habitat.transfers==0
    report['typing']='no window transfer during typing'
    app.activity_override=None
    stage(begin_transfer,800)

def begin_transfer():
    u.SetCursorPos(1650,950)
    app.habitat.visit_until=time.monotonic()-1
    stage(transferred,2100)

def transferred():
    assert app.habitat.current==info['b'],(app.habitat.current,app.habitat.phase)
    assert app.habitat.phase in ('settling','perched'),app.habitat.phase
    assert app.habitat.transfers>=1
    assert u.GetForegroundWindow()==info['a'],'Window hopping changed foreground focus'
    report['window_hop']='jumped from A to B while A kept keyboard focus'
    app.habitat.sleep_at=time.monotonic()-1
    stage(sleeping,850)

def sleeping():
    assert app.pet.sleeping
    before=(app.pet.x,app.pet.y)
    owned(info['b']);rect=wintypes.RECT();assert u.GetWindowRect(info['b'],ctypes.byref(rect))
    assert u.SetWindowPos(info['b'],0,rect.left+50,rect.top+25,0,0,0x0001|0x0004|0x0010)
    report['_sleep_before']=before
    stage(moved_sleep,250)

def moved_sleep():
    before=report.pop('_sleep_before')
    assert app.pet.sleeping
    assert abs(app.pet.x-before[0]-50)<3 and abs(app.pet.y-before[1]-25)<3
    report['sleep_on_moving_edge']='sleeping pet followed the supporting window'
    app.pet.life.sleep_until=time.monotonic()+.05
    stage(woke,350)

def woke():
    assert not app.pet.sleeping
    assert app.pet.life.action=='stretching'
    report['wake']='woke and stretched on the same edge'
    owned(info['b']);u.PostMessageW(info['b'],0x10,0,0)
    stage(closed,600)

def closed():
    assert app.habitat.current==info['a'] and not app.pet.sleeping,(app.habitat.current,app.habitat.phase)
    assert app.pet.motion.mode=='window'
    report['closed_window']='B closed; the remaining visible A was chosen as the new support'
    report.update(sound=False,original_art=True,screen_capture=False,text_recorded=False)
    finish()

stage(foreground,250)
app.root.after(16000,lambda:finish('Window-edge check timed out'))
app.run()
try:child.wait(timeout=3)
except subprocess.TimeoutExpired:child.terminate()
if report.get('result')!='passed':raise SystemExit(1)
