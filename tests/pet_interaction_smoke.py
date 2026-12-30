"""Native mouse checks; every click is guarded to target this test's pet/menu only."""
import ctypes
from ctypes import wintypes
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from friday.config import DATA
from friday.pet_app import PetApp

user=ctypes.windll.user32
user.WindowFromPoint.argtypes=[wintypes.POINT]
user.WindowFromPoint.restype=wintypes.HWND
user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
user.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int]
old_pointer=wintypes.POINT()
user.GetCursorPos(ctypes.byref(old_pointer))
app=PetApp(start_audio=False,persist=False,observe=False,tray=False,window_observe=False)
app.pet.motion.set_mode("stay")
area=app.areas[0]
app.pet.x,app.pet.y=area[2]-560,area[1]+310
report,finished={},False
start_position=None


class Mouse(ctypes.Structure):
    _fields_=[("dx",wintypes.LONG),("dy",wintypes.LONG),("data",wintypes.DWORD),
              ("flags",wintypes.DWORD),("time",wintypes.DWORD),("extra",ctypes.c_size_t)]


class Payload(ctypes.Union):
    _fields_=[("mouse",Mouse),("padding",ctypes.c_byte*32)]


class Input(ctypes.Structure):
    _fields_=[("kind",wintypes.DWORD),("payload",Payload)]


def finish(error=None):
    global finished
    if finished:
        return
    finished=True
    report["result"]="failed" if error else "passed"
    if error:
        report.update(error=str(error),traceback=traceback.format_exc())
    # Release any test drag before restoring the real cursor.
    if user.GetAsyncKeyState(1)&0x8000:
        send_flags((4,),guard=False)
    user.SetCursorPos(old_pointer.x,old_pointer.y)
    (DATA/"interaction-check.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    app.quit()


def stage(function,delay):
    def check():
        try:
            function()
        except Exception as error:
            finish(error)
    app.root.after(delay,check)


def send_flags(flags,guard=True):
    point=wintypes.POINT()
    user.GetCursorPos(ctypes.byref(point))
    if guard:
        hwnd=user.WindowFromPoint(point)
        owner=wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
        assert owner.value==os.getpid(),"Click target is not the test process; no click sent"
    events=(Input*len(flags))()
    for event,flag in zip(events,flags):
        event.payload.mouse.flags=flag
    user.SendInput.argtypes=[wintypes.UINT,ctypes.POINTER(Input),ctypes.c_int]
    assert user.SendInput(len(flags),events,ctypes.sizeof(Input))==len(flags)


def pet_point():
    return round(app.pet.x+145*app.pet.scale),round(app.pet.y+160*app.pet.scale)


def native_menu():
    found=[]
    user.GetClassNameW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    user.IsWindowVisible.argtypes=[wintypes.HWND]
    callback=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    def visit(hwnd,data):
        owner=wintypes.DWORD();name=ctypes.create_unicode_buffer(64)
        user.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
        user.GetClassNameW(hwnd,name,64)
        if owner.value==os.getpid() and name.value=='#32768' and user.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    user.EnumWindows(callback(visit),0)
    return found[0] if found else None


def right_click():
    user.SetCursorPos(*pet_point())
    send_flags((8,16))
    stage(menu_stays,750)


def menu_stays():
    menu=app.context_menu
    popup=native_menu()
    assert menu is not None and popup,"Right-click native menu is not visible"
    report["native_right_click"]="menu remains visible after 750 ms"
    index=next(i for i in range(menu.index("end")+1)
               if menu.type(i)=="command" and menu.entrycget(i,"label").startswith("追着鼠标玩"))
    user.SendMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
    user.SendMessageW.restype=ctypes.c_ssize_t
    handle=user.SendMessageW(popup,0x01E1,0,0)
    user.GetMenuItemRect.argtypes=[wintypes.HWND,wintypes.HMENU,wintypes.UINT,ctypes.POINTER(wintypes.RECT)]
    rectangle=wintypes.RECT()
    assert user.GetMenuItemRect(None,handle,index,ctypes.byref(rectangle)),"Native menu entry is unavailable"
    point=((rectangle.left+rectangle.right)//2,(rectangle.top+rectangle.bottom)//2)
    user.SetCursorPos(*point)
    send_flags((2,4))
    stage(follow_started,150)


def follow_started():
    global start_position
    assert app.pet.following,"Real menu selection did not enable follow"
    assert not native_menu(),"Menu failed to close after selecting"
    start_position=(app.pet.x,app.pet.y)
    user.SetCursorPos(area[0]+200,area[1]+200)
    stage(follow_moved,700)


def follow_moved():
    distance=math.hypot(app.pet.x-start_position[0],app.pet.y-start_position[1])
    assert distance>25,"Pet did not follow the moved real cursor"
    report["native_follow"]=round(distance)
    app.pet.motion.set_mode("stay",time.monotonic())
    app.pet.vx=app.pet.vy=0.
    app.pet.effect=""
    app.pet.emotion="idle"
    stage(gentle_click,400)


def gentle_click():
    user.SetCursorPos(*pet_point())
    send_flags((2,4))
    stage(gentle_check,200)


def gentle_check():
    assert app.pet.emotion=="petting",(app.pet.emotion,app.held,app.dragged,app.double_click,app.pet.motion.movement)
    assert "winsound" not in sys.modules,"A sound module was loaded by interaction"
    report["native_left_click"]="gentle grounded petting; no sound module"
    user.SetCursorPos(*pet_point())
    send_flags((2,))
    stage(drag_move,80)


def drag_move():
    x,y=pet_point()
    user.SetCursorPos(x+70,y-60)
    stage(drag_release,100)


def drag_release():
    assert app.dragged and app.pet.motion.dragging,"Real drag did not pick up the pet"
    send_flags((4,),guard=False)
    stage(drop_check,80)


def drop_check():
    assert app.pet.motion.airborne,'An unsupported release did not descend'
    assert app.pet.motion.mode=='roam'
    report["native_drag_drop"]="released without a window and descended under the parachute"
    stage(features,5500)


def features():
    assert not app.pet.motion.airborne,"Pet never landed"
    app.toggle_ball()
    assert app.toy and not app.toy.closed
    app.set_scale(.5)
    assert app.hud.width==144
    app.set_clickthrough(True)
    assert user.GetWindowLongW(app.hud.hwnd,-20)&0x20
    app.recover()
    assert not app.clickthrough
    app.focus.start(time.monotonic(),minutes=.001)
    stage(finish_features,300)


def finish_features():
    assert app.focus.phase=="break"
    assert app.toy and app.toy.window.position is not None
    app.toggle_ball()
    app.hide()
    assert app.hidden
    app.recover()
    assert not app.hidden
    report.update(ball="active and removed",scale="50% rendered",clickthrough="set and recovered",
                  focus="entered a quiet break",hidden="recovered",sound=False)
    finish()


stage(right_click,500)
app.root.after(16000,lambda:finish("Native interaction check timed out"))
app.run()
if report.get("result")!="passed":
    raise SystemExit(1)
