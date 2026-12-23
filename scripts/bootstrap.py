"""One virtual environment for this OS user, independent of project and checkout."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]
DATA = Path.home() / ".kaggle-private-gpu-team"
ENV = DATA / "venv"
PY = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def bootstrap():
    if sys.version_info < (3, 11):
        raise SystemExit("Use Python 3.11 or later with venv, pip and Tk.")
    if ROOT == DATA or ROOT in DATA.parents:
        raise SystemExit("Keep the installation outside the data folder.")
    DATA.mkdir(exist_ok=True, mode=0o700)
    req = ROOT / "requirements.txt"
    fingerprint = hashlib.sha256(req.read_bytes()).hexdigest()
    stamp = DATA / "installed.sha256"
    fresh = not PY.exists()
    if fresh:
        venv.EnvBuilder(with_pip=True).create(ENV)
    if fresh or not stamp.exists() or stamp.read_text().strip() != fingerprint or "--repair" in sys.argv:
        subprocess.run([str(PY), "-I", "-m", "pip", "install", "-r", str(req)], check=True)
        subprocess.run([str(PY), "-I", "-m", "pip", "check"], check=True)
        stamp.write_text(fingerprint)
    else:
        print("Reusing existing environment.")
    subprocess.run([str(PY), "-I", str(ROOT / "scripts" / "team.py"), "doctor"], check=True)


if __name__ == "__main__":
    bootstrap()
