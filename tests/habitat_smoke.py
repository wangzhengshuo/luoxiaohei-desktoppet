"""Real foreground-window visit using only a disposable child-owned test window."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from friday.config import DATA
from friday.habitat import client_rect
from friday.pet_app import PetApp

CHILD=r'''
import ctypes,json,os,tkinter as tk
from ctypes import wintypes
root=tk.Tk()
root.title("小黑 · 软件窗口活动检查")
root.geometry("720x560+400+300")
tk.Label(root,text="这是临时测试窗口，没有聊天内容。\n小黑会跳进来，窗口移动后会跟上。",font=("Microsoft YaHei UI",12)).pack(pady=50)
root.update()
u=ctypes.windll.user32
u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
u.GetAncestor.restype=wintypes.HWND
print(json.dumps({"hwnd":int(u.GetAncestor(root.winfo_id(),2)),"pid":os.getpid()}),flush=True)
root.mainloop()
'''
child=subprocess.Popen([sys.executable,"-u","-c",CHILD],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                       text=True,encoding="utf-8",creationflags=subprocess.CREATE_NO_WINDOW)
info=json.loads(child.stdout.readline())
target=info["hwnd"]
user=ctypes.windll.user32
user.GetForegroundWindow.restype=wintypes.HWND
user.SetForegroundWindow.argtypes=[wintypes.HWND]
user.BringWindowToTop.argtypes=[wintypes.HWND]
user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
user.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
user.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
previous=user.GetForegroundWindow()
app=PetApp(start_audio=False,persist=False,observe=False,tray=False,window_observe=True)
app.auto_windows=True
app.pet.motion.set_mode("roam",time.monotonic())
rectangle=client_rect(target)
app.pet.x,app.pet.y=rectangle[0]+20,rectangle[1]-app.pet.foot+100
report,finished={},False


def owned():
    owner=wintypes.DWORD()
    user.GetWindowThreadProcessId(target,ctypes.byref(owner))
    # A Windows venv executable may keep a launcher process around the real child.
    assert owner.value==info["pid"],"Target is not the disposable test window"


def finish(error=None):
    global finished
    if finished:
        return
    finished=True
    report["result"]="failed" if error else "passed"
    if error:
        report.update(error=str(error),traceback=traceback.format_exc())
    (DATA/"habitat-check.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    try:
        if child.poll() is None:
            owned();user.PostMessageW(target,0x10,0,0)
    finally:
        app.quit()
    if previous:
        user.SetForegroundWindow(previous)


def stage(function,delay):
    def checked():
        try:
            function()
        except Exception as error:
            finish(error)
    app.root.after(delay,checked)


def foreground():
    owned()
    current=ctypes.windll.kernel32.GetCurrentThreadId()
    hwnd=user.GetForegroundWindow()
    other=user.GetWindowThreadProcessId(hwnd,None) if hwnd else 0
    attached=other and other!=current and user.AttachThreadInput(current,other,True)
    try:
        user.BringWindowToTop(target)
        user.SetForegroundWindow(target)
    finally:
        if attached:user.AttachThreadInput(current,other,False)
    assert user.GetForegroundWindow()==target,"Test window did not receive foreground"
    stage(entered,2800)


def entered():
    assert app.habitat.current==target,"Foreground window was not selected as a play area"
    assert app.pet.motion.hops>0,"No window-entry hop was performed"
    assert app.habitat.phase in ('settling','perched'),app.habitat.phase
    assert abs(app.pet.y+app.pet.foot-app.habitat.spot.surface.frame[1]-2)<5,"Pet did not settle on the window edge"
    report["foreground_window_entry"]="arrived and rested on the actual window edge"
    report["hop_count"]=app.pet.motion.hops
    owned()
    assert user.SetWindowPos(target,None,650,380,0,0,0x0001|0x0004|0x0010)
    stage(moved,2600)


def moved():
    report["moved_position"]=[round(app.pet.x),round(app.pet.y)]
    report["moved_limits"]=list(app.pet.motion.limits())
    report["moving_at_check"]=bool(app.pet.motion.jumping or app.pet.motion.journey_target)
    assert app.habitat.rect==client_rect(target),"Moved client bounds were not refreshed"
    assert abs(app.pet.y+app.pet.foot-app.habitat.spot.surface.frame[1]-2)<5,"Pet did not stay on the moving window edge"
    report["window_moved"]="resting position followed the actual moving window edge"
    app.pet.motion.set_mode("stay")
    owned();user.PostMessageW(target,0x10,0,0)
    stage(closed,500)


def closed():
    assert child.poll() is not None,"Test window did not close"
    assert app.habitat.current==0 and app.pet.motion.stage is None,"Pet stayed attached to a closed window"
    report["window_closed"]="detached back to desktop"
    report["chat_or_app_content_read"]=False
    finish()


stage(foreground,300)
app.root.after(9500,lambda:finish("Window habitat check timed out"))
app.run()
try:child.wait(timeout=3)
except subprocess.TimeoutExpired:child.terminate()
if report.get("result")!="passed":raise SystemExit(1)
