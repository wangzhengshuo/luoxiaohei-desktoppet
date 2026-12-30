"""Render the new stories and test passive props over a disposable owned button."""
import ctypes
from ctypes import wintypes
import json
import statistics
import os
from pathlib import Path
import sys
import time
import tkinter as tk
import traceback
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from friday.pet_app import PetApp
from friday.config import DATA
from friday.habitat import Surface,client_rect,ledge_options
from friday.windows_state import window_rect

app=PetApp(start_audio=False,persist=False,observe=False,tray=False,window_observe=True)
software=tk.Toplevel(app.root);software.title('小黑 · 道具与输入检查');software.geometry('820x520+400+390')
report={'rendered':[]};done=False;clicks=0
def clicked():
    global clicks
    clicks+=1
button=tk.Button(software,text='临时软件按钮',command=clicked);button.place(x=330,y=190,width=180,height=50)
software.update()
u=ctypes.windll.user32
u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];u.GetAncestor.restype=wintypes.HWND
u.GetForegroundWindow.restype=wintypes.HWND
u.SetForegroundWindow.argtypes=[wintypes.HWND];u.BringWindowToTop.argtypes=[wintypes.HWND]
u.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
u.WindowFromPoint.argtypes=[wintypes.POINT];u.WindowFromPoint.restype=wintypes.HWND
u.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
target=u.GetAncestor(software.winfo_id(),2)
previous=u.GetForegroundWindow();old_pointer=wintypes.POINT();u.GetCursorPos(ctypes.byref(old_pointer))
surface=Surface('app',int(target),client_rect(target),window_rect(target),'story-check')
fixture=patch('friday.pet_app.window_surfaces',return_value=[surface]);fixture.start()
original_update=app.stories.update
def idle_update(dt,now,**kwargs):
    kwargs['idle_seconds']=60
    # The staged render fixture is independent of mouse use elsewhere on the
    # desktop. Work cancellation is exercised explicitly by the final stage.
    kwargs['busy']=False
    return original_update(dt,now,**kwargs)
clock_fixture=patch.object(app.stories,'update',side_effect=idle_update);clock_fixture.start()
app.stories.next_story=time.monotonic()+1000
spot=ledge_options(surface,app.pet,(surface,))[0]

class Mouse(ctypes.Structure):
    _fields_=[('dx',wintypes.LONG),('dy',wintypes.LONG),('data',wintypes.DWORD),('flags',wintypes.DWORD),('time',wintypes.DWORD),('extra',ctypes.c_size_t)]
class Payload(ctypes.Union):_fields_=[('mouse',Mouse),('padding',ctypes.c_byte*32)]
class Input(ctypes.Structure):_fields_=[('kind',wintypes.DWORD),('payload',Payload)]

def finish(error=None):
    global done
    if done:return
    done=True;report['result']='failed' if error else 'passed'
    if error:report.update(error=str(error),traceback=traceback.format_exc())
    (DATA/'stories-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    try:clock_fixture.stop();fixture.stop();app.quit()
    finally:
        u.SetCursorPos(old_pointer.x,old_pointer.y)
        if previous:u.SetForegroundWindow(previous)

def stage(fn,delay):
    def guarded():
        if done:return
        try:fn()
        except Exception as error:finish(error)
    app.root.after(delay,guarded)

def on_window():
    app.stories.stop(time.monotonic())
    app.habitat.attach(spot,app.pet.motion,time.monotonic())
    app.pet.x,app.pet.y=spot.point;app.pet.motion.cancel_journey()
    app.habitat.phase='perched';app.habitat.sleep_at=time.monotonic()+1000
    app.pet.motion.ledge_pose='lounging';app.stories.memory.learn(spot,user_choice=True)

def begin():
    current=ctypes.windll.kernel32.GetCurrentThreadId();other=u.GetWindowThreadProcessId(u.GetForegroundWindow(),None)
    attached=other and other!=current and u.AttachThreadInput(current,other,True)
    try:u.BringWindowToTop(target);u.SetForegroundWindow(target)
    finally:
        if attached:u.AttachThreadInput(current,other,False)
    assert u.GetForegroundWindow()==target
    u.SetCursorPos(app.areas[0][0]+80,app.areas[0][1]+80);on_window();app.stories.start('box',time.monotonic())
    stage(box,650)

def remember_render(kind):
    assert app.stories.kind==kind,(kind,app.stories.kind,app.stories.last_stop,app.activity,app.held,app.hover_access.ready)
    assert app.hud.painter.last_pose not in ('idle','walking','running'),app.hud.painter.last_pose
    assert u.GetForegroundWindow()==target,'A prop stole keyboard focus'
    report['rendered'].append(kind)

def box():
    remember_render('box');assert app.hud.painter.hit_mask.getpixel((120,220))>200
    app.stories.start('bone',time.monotonic());stage(bone,500)
def bone():
    remember_render('bone');app.stories.start('shadow',time.monotonic());stage(shadow,500)
def shadow():
    remember_render('shadow');app.stories.start('pack',time.monotonic()-1.4);stage(pack,600)
def pack():
    remember_render('pack');app.stories.start('nuzzle',time.monotonic());stage(nuzzle,400)
def nuzzle():
    remember_render('nuzzle');app.stories.start('contented',time.monotonic());stage(contented,500)
def contented():
    remember_render('contented');app.stories.stop(time.monotonic())
    app.habitat.leave(app.pet.motion,time.monotonic(),20)
    app.pet.x,app.pet.y=600,app.pet.motion.ground()
    app.stories.start('tail',time.monotonic());stage(tail,900)
def tail():
    assert app.stories.kind=='tail';report['rendered'].append('tail')
    on_window();app.stories.start('insect',time.monotonic()-3.2);stage(insect,1500)
def insect():
    remember_render('insect');assert app.stories.scene.data['pounced']
    assert app.props.windows['insect'].visible
    for window in app.props.windows.values():
        style=u.GetWindowLongW(window.window.hwnd,-20)
        assert style&0x20 and style&0x08000000,'A prop accepts clicks or focus'
    report['passive_props']='home and insect layers are transparent to input and never activate'
    on_window();app.stories.windows=[surface];app.stories.start('gift',time.monotonic())
    stage(gift,10500)

def gift():
    assert app.stories.completed['gift']>=1,(app.stories.kind,app.habitat.phase)
    assert app.stories.memory.gifts>=1
    report['gift_trip']='carried a gift out and back using window jumps'
    assert app.props.windows['home'].visible
    assert u.GetForegroundWindow()==target
    home=app.props.windows['home']
    assert home.window.position==tuple(round(v) for v in app.stories.home_render_point)
    report['home']='one fixed bottom-right cushion without taking focus'
    for scale in (.5,.01,.8,1.):
        app.set_scale(scale)
        app.stories.update(.02,time.monotonic(),windows=[surface],pointer=(80,80),idle_seconds=60)
        app.props.update(app.stories,time.monotonic(),actor_hwnd=app.hud.hwnd)
    home.hide()
    app.props.update(app.stories,time.monotonic(),actor_hwnd=app.hud.hwnd)
    assert_single_home()
    app.stories.next_gift_kind=2;app.stories.start('gift',time.monotonic())
    assert app.stories.kind=='fish'
    report['_fish_start']=app.pet.x;report['_fish_seen']=False;report['_fish_moved']=False
    report['_fish_deadline']=time.monotonic()+14
    stage(fish_trip,100)

def assert_single_home():
    pads=[]
    @ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    def visit(hwnd,_):
        owner=wintypes.DWORD();u.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
        if owner.value==os.getpid() and u.IsWindowVisible(hwnd):
            title=ctypes.create_unicode_buffer(80);u.GetWindowTextW(hwnd,title,80)
            if title.value=='小黑 · 道具：home':pads.append(int(hwnd))
        return True
    u.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    u.IsWindowVisible.argtypes=[wintypes.HWND]
    u.EnumWindows(visit,0)
    assert pads==[app.props.windows['home'].window.hwnd],pads
    point=app.props.windows['home'].window.position
    assert point==tuple(round(v) for v in app.stories.home_render_point)
    area=app.areas[0]
    assert point[0]>area[2]-300 and point[1]>area[3]-80

def fish_trip():
    if app.stories.fish:
        assert app.stories.kind=='fish'
        assert app.props.windows['fish'].visible
        assert app.pet.motion.story_target is not None or app.stories.scene.phase=='sniff'
        report['_fish_seen']=True
        report['_fish_moved']=report['_fish_moved'] or abs(app.pet.x-report['_fish_start'])>20
    if app.stories.completed['fish']:
        assert report.pop('_fish_seen') and report.pop('_fish_moved')
        report.pop('_fish_start');report.pop('_fish_deadline')
        assert not app.props.windows['fish'].visible and app.stories.fish is None
        assert app.pet.life.action=='eating'
        assert_single_home()
        report['fish']='visible fish had a route, was chased, picked up, and entered eating'
        report['home_singleton']='same one bottom-right bed after moves, shrink to 1%, resize and re-show'
        stage(place_gift_on_button,150)
        return
    assert time.monotonic()<report['_fish_deadline'],(app.stories.kind,app.stories.last_stop,app.pet.motion.movement)
    stage(fish_trip,100)

def place_gift_on_button():
    rect=wintypes.RECT();assert u.GetWindowRect(button.winfo_id(),ctypes.byref(rect))
    point=((rect.left+rect.right)//2,(rect.top+rect.bottom)//2)
    now=time.monotonic()
    app.stories.gift={'kind':'leaf','point':(point[0]-32,point[1]-32),'began':now-1,'until':now+10}
    report['_button_point']=point
    stage(click_through_gift,150)

def click_through_gift():
    point=report.pop('_button_point');u.SetCursorPos(*point)
    root=u.GetAncestor(u.WindowFromPoint(wintypes.POINT(*point)),2)
    assert root==target,'Gift covered the real software button'
    events=(Input*2)();events[0].payload.mouse.flags=2;events[1].payload.mouse.flags=4
    assert u.SendInput(2,events,ctypes.sizeof(Input))==2
    stage(check_click,200)

def check_click():
    assert clicks==1,'Underlying software button did not receive click'
    report['real_click']='actual button received the click through a gift'
    u.SetCursorPos(app.areas[0][0]+80,app.areas[0][1]+80)
    app.stories.start('fish',time.monotonic());stage(fish_before_work,250)

def fish_before_work():
    assert app.stories.fish is not None and app.props.windows['fish'].visible
    app.set_activity('typing');stage(quiet,700)

def quiet():
    assert not app.stories.active and not app.pet.motion.story_hold
    for key in ('gift','insect','fish'):
        if key in app.props.windows:assert not app.props.windows[key].visible
    assert u.GetForegroundWindow()==target
    intervals=list(app.frame_times)
    report['fps']=round(1/statistics.mean(intervals),1)
    report['frame_p95_ms']=round(sorted(intervals)[int(len(intervals)*.95)]*1000,1)
    assert report['frame_p95_ms']<65,'New props slowed the animation excessively'
    report.update(typing='scenes and distractions stopped for work',sound=False,original_art=True)
    finish()

stage(begin,300)
app.root.after(50000,lambda:finish('Story check timed out'))
app.run()
if report.get('result')!='passed':raise SystemExit(1)
