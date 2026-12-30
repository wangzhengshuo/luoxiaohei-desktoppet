"""Install the official Vosk Mandarin model inside this project."""
from pathlib import Path
import urllib.request
import zipfile

from friday.config import DATA

MODEL_NAME = "vosk-model-small-cn-0.22"
URL = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"


def install():
    DATA.mkdir(exist_ok=True)
    destination = DATA / MODEL_NAME
    if (destination / "am" / "final.mdl").is_file():
        print("Speech recognition model is ready.")
        return
    archive = DATA / (MODEL_NAME + ".zip")
    print(f"Downloading official speech model {MODEL_NAME} (about 40 MB)...", flush=True)
    with urllib.request.urlopen(URL, timeout=45) as source, archive.open("wb") as target:
        total = 0
        while block := source.read(256 * 1024):
            total += len(block)
            if total > 100_000_000:
                raise ValueError("Unexpected model archive size")
            target.write(block)
    with zipfile.ZipFile(archive) as packed:
        for member in packed.infolist():
            if not (DATA / member.filename).resolve().is_relative_to(DATA.resolve()):
                raise ValueError("Invalid archive path")
        packed.extractall(DATA)
    if not (destination / "am" / "final.mdl").is_file():
        raise ValueError("Model archive is incomplete")
    archive.unlink()
    print("Speech model installed.", flush=True)


if __name__ == "__main__":
    install()
