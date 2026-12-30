"""Mandarin pet commands only; audio stays in memory and unrelated speech is ignored."""
import json
import os
import queue
import sys
import threading
import time

import numpy as np
import sounddevice as sd
from vosk import KaldiRecognizer, Model, SetLogLevel

from .audio_frontend import AudioFrontEnd, SpeechWindow
from .config import voice_model_path
from .pet import voice_action


def emit(kind, **fields):
    print(json.dumps({"kind": kind, **fields}, ensure_ascii=True), flush=True)


def load_model():
    # Kaldi's Windows file loader needs ASCII relative names. This worker owns
    # its current directory; the parent application's resource/save paths stay absolute.
    os.chdir(voice_model_path().resolve())
    return Model('.')


def main(device):
    commands, chunks = queue.Queue(), queue.Queue(maxsize=60)
    def read_commands():
        for line in sys.stdin:
            try:
                commands.put(json.loads(line))
            except ValueError:
                pass
        commands.put({"command": "stop"})
    threading.Thread(target=read_commands, daemon=True).start()
    SetLogLevel(-1)
    model = load_model()
    rate = 16000
    try:
        sd.check_input_settings(device=device, samplerate=rate, channels=1, dtype="float32")
    except sd.PortAudioError:
        rate = int(sd.query_devices(device, "input")["default_samplerate"])
    recognizer = KaldiRecognizer(model, rate)
    frontend, window = AudioFrontEnd(), SpeechWindow(rate)
    enabled, running, last_level = True, True, 0.
    def callback(data, frames, timing, status):
        try:
            chunks.put_nowait(data[:, 0].copy())
        except queue.Full:
            pass
    with sd.InputStream(device=device, samplerate=rate, channels=1, dtype="float32",
                        blocksize=round(rate * .02), callback=callback) as stream:
        emit("voice_ready")
        while running:
            try:
                while True:
                    command = commands.get_nowait()
                    if command.get("command") == "stop":
                        running = False
                    elif command.get("command") == "enabled":
                        enabled = bool(command.get("value"))
                        stream.start() if enabled else stream.stop()
                        recognizer.Reset()
                        window.reset()
                        while not chunks.empty():
                            chunks.get_nowait()
            except queue.Empty:
                pass
            if not running:
                break
            try:
                raw = chunks.get(timeout=.08)
            except queue.Empty:
                continue
            if not enabled:
                continue
            now = time.monotonic()
            if now - last_level > .08:
                emit("level", value=min(1., float(np.sqrt(np.mean(raw * raw))) * 35))
                last_level = now
            audio, voiced, _ = frontend.process(raw)
            finished = recognizer.AcceptWaveform((audio * 32767).astype(np.int16).tobytes())
            partial = json.loads(recognizer.PartialResult()).get("partial", "").replace(" ", "") if not finished else ""
            window.feed(audio, voiced, partial)
            if window.length > rate * 12:
                recognizer.Reset()
                window.reset()
                continue
            if not finished and not window.should_finish():
                continue
            text = json.loads(recognizer.Result() if finished else recognizer.FinalResult()).get("text", "").replace(" ", "")
            recognizer.Reset()
            window.reset()
            if voice_action(text):
                emit("speech_input", text=text)


def run_cli():
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if '--check-model' in sys.argv:
            SetLogLevel(-1)
            model=load_model()
            emit('voice_model_ready',model_loaded=True,microphone_opened=False)
        else:main(json.loads(sys.argv[1]).get("device"))
    except Exception:
        emit("voice_error")
        raise SystemExit(1)


if __name__ == "__main__":
    run_cli()
