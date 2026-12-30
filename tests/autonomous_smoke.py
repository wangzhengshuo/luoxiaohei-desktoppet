"""Exercise automatic care and wake-up in the actual pet renderer with shortened timers."""
import json
from pathlib import Path
import sys
import time
import traceback
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from friday.config import DATA
from friday.pet_app import PetApp

app=PetApp(start_audio=False,persist=False,observe=False,window_observe=False)
left,top,right,bottom=app.areas[0]
px,py=app.root.winfo_pointerxy()
app.pet.x=left+60 if px>(left+right)/2 else right-app.pet.width-60
app.pet.y=top+70 if py>(top+bottom)/2 else bottom-app.pet.foot-70
app.pet.interact('stay',time.monotonic())
app.pet.motion.random.seed(4)
app.pet.life.initialize(time.monotonic())
report={};done=False

def finish(error=None):
    global done
    if done:return
    done=True
    report.update(result='failed' if error else 'passed')
    if error:report.update(error=str(error),traceback=traceback.format_exc())
    (DATA/'autonomy-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    app.quit()

def stage(fn,delay):
    def guarded():
        try:fn()
        except Exception as error:finish(error)
    app.root.after(delay,guarded)

def thirst():
    app.pet.emotion_until=0
    app.pet.hydration=20
    app.pet.life.next_decision=time.monotonic()
    stage(drink,300)

def drink():
    assert app.pet.life.action=='drinking'
    assert app.hud.painter.last_pose=='drinking'
    app.pet.life.routine.duration=.01
    stage(hunger,150)

def hunger():
    assert app.pet.hydration>40
    app.pet.fullness=20
    app.pet.hydration=80
    app.pet.life.next_decision=time.monotonic()
    stage(eat,300)

def eat():
    assert app.pet.life.action=='eating'
    assert app.hud.painter.last_pose=='eating'
    app.pet.life.routine.duration=.01
    stage(nap,150)

def nap():
    assert app.pet.fullness>35
    report['automatic_care']='drinking and eating entered and completed without user commands'
    app.pet.interact('roam',time.monotonic())
    app.pet.interact('sleep',time.monotonic())
    stage(wake_deadline,250)

def wake_deadline():
    assert app.hud.painter.last_pose=='sleeping'
    app.pet.life.sleep_until=time.monotonic()+.05
    stage(woke,200)

def woke():
    assert not app.pet.sleeping
    assert app.pet.motion.mode=='roam'
    assert app.hud.painter.last_pose=='stretching'
    app.pet.motion.next_choice=time.monotonic()+.2
    stage(check_moving,3400)

def check_moving():
    assert app.pet.life.completed['sleeping']==1
    assert app.pet.life.completed['stretching']==1
    assert app.pet.motion.movement in ('walking','running','turning','takeoff','pounce','landing'),(app.pet.motion.movement,app.hovered,app.pet.motion.mode,app.pet.life.action,app.pet.emotion)
    report.update(automatic_wake='woke, stretched and resumed autonomous movement',
                  expressions='automatic',sound=False)
    finish()

stage(thirst,100)
app.root.after(9000,lambda:finish('Automatic care check timed out'))
app.run()
if report.get('result')!='passed':raise SystemExit(1)
