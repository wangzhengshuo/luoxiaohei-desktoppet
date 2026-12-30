"""Optional local pet voice process. No wake model, voiceprint, TTS or network."""
import json
import subprocess
import sys
import threading

from .config import HOME,APP_DIR,FROZEN


class Listener:
    def __init__(self, emit, device=None):
        self.emit, self.device = emit, device
        self.ready, self.level = False, 0.
        self.process = None
        self.closed = threading.Event()
        self.write_lock = threading.Lock()

    def command(self, name, **fields):
        with self.write_lock:
            if self.process and self.process.poll() is None:
                try:
                    self.process.stdin.write(json.dumps({"command": name, **fields}) + "\n")
                    self.process.stdin.flush()
                except (OSError, ValueError):
                    pass

    def start(self):
        if self.process and self.process.poll() is None:
            return
        self.closed.clear()
        options=json.dumps({"device": self.device})
        command=([str(APP_DIR/'luoXiaohei-voice.exe'),options] if FROZEN else
                 [sys.executable,'-u','-m','friday.voice_worker',options])
        try:
            self.process = subprocess.Popen(command, cwd=APP_DIR if FROZEN else HOME, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            self.emit('voice_error',{});return
        threading.Thread(target=self._read, args=(self.process,), daemon=True).start()

    def _read(self, process):
        try:
            for line in process.stdout:
                try:
                    message = json.loads(line)
                    kind = message.pop("kind")
                except (ValueError, KeyError, TypeError):
                    continue
                if kind == "level":
                    self.level = message.get("value", 0.)
                elif kind == "voice_ready":
                    self.ready = True
                    self.emit(kind, "")
                elif kind in ("speech_input", "voice_error"):
                    self.emit(kind, message)
        except (OSError, ValueError):
            pass
        finally:
            self.ready, self.level = False, 0.
            if not self.closed.is_set():
                self.emit("voice_error", {})

    def pause(self, paused):
        self.command("enabled", value=not paused)

    def stop(self):
        self.closed.set()
        self.command("stop")
        process = self.process
        if process:
            def cleanup():
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.terminate()
            threading.Thread(target=cleanup, daemon=True).start()
