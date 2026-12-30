"""Exercise the real transparent pet window; no recording, capture or computer actions."""
import json
from pathlib import Path
import sys
import time
import traceback

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from friday.config import DATA
from friday.pet_app import PetApp

app = PetApp(start_audio=False, persist=False, observe=False,window_observe=False)
report = {}
finished = False
durations = []


def finish(error=None):
    global finished
    if finished:
        return
    finished = True
    if error:
        report.update(result="failed", error=str(error), traceback=traceback.format_exc())
    else:
        ticks = list(app.frame_times)[3:]
        report.update(result="passed", fps=round(1 / np.mean(ticks), 1),
                      frame_p95_ms=round(float(np.percentile(ticks, 95)) * 1000, 1),
                      model_loaded="friday.model" in sys.modules,
                      desktop_tools_loaded="friday.desktop" in sys.modules)
        if report["model_loaded"] or report["desktop_tools_loaded"] or report["frame_p95_ms"] > 60:
            report["result"] = "failed"
    (DATA / "pet-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    app.quit()


def stage(function, delay):
    def guarded():
        try:
            function()
        except Exception as error:
            finish(error)
    app.root.after(delay, guarded)


def feed():
    app.pet.fullness = 40
    app.act("feed")
    assert app.pet.fullness == 64
    report["feed"] = "eating animation"


def pat():
    app.act("pat")
    assert app.pet.effect == "hearts"
    report["pat"] = "hearts"


def tease():
    app.act("tease")
    assert app.pet.emotion == "pout"
    report["tease"] = "pout"


def voice():
    app.emit("speech_input", {"text": "抱抱"})
    app.emit("speech_input", {"text": "打开微信"})


def sleep():
    assert app.pet.emotion == "shy"
    app.act("sleep")
    assert app.pet.sleeping and not app.pet.following
    report["voice"] = "pet command accepted; computer command ignored"


def wake():
    app.act("wake")
    app.act("follow")
    assert not app.pet.sleeping and app.pet.following
    report["wake_follow"] = "passed"


def activities():
    app.pet.effect = ""
    app.set_activity("typing")
    assert app.activity_override == "typing"
    app.set_activity("music")
    assert app.activity_override == "music"
    app.set_activity("watching")
    assert app.activity_override == "watching"
    app.set_activity(None)
    report["companion_modes"] = "typing, headphones, television and automatic reset"


stage(feed, 250)
stage(pat, 800)
stage(tease, 1400)
stage(voice, 1900)
stage(sleep, 2200)
stage(wake, 3000)
stage(activities, 3800)
stage(finish, 5500)
app.run()
if report.get("result") != "passed":
    raise SystemExit(1)
