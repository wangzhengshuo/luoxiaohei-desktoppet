"""Only local pet paths and the microphone preference; no credentials or providers."""
from dataclasses import dataclass
import json
from pathlib import Path
import sys

FROZEN = bool(getattr(sys, 'frozen', False))
HOME = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1]))
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else HOME
DATA = APP_DIR / "data"
MODEL_NAME = 'vosk-model-small-cn-0.22'


def voice_model_path():
    downloaded = DATA / MODEL_NAME
    return downloaded if (downloaded/'am'/'final.mdl').is_file() else HOME/'models'/MODEL_NAME


@dataclass
class Settings:
    microphone: int | None = None

    @classmethod
    def load(cls):
        try:
            value = json.loads((DATA / "preferences.json").read_text(encoding="utf-8")).get("microphone")
            return cls(value if type(value) is int and value >= 0 else None)
        except (OSError, ValueError, TypeError):
            return cls()
