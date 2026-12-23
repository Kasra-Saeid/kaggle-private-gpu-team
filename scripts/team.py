"""Run with the dedicated virtual environment and Python -I."""
import argparse
import contextlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys

BASE = Path(__file__).resolve().parent


def isolate(home):
    # The SDK also reads ~/.kaggle directly, independent of KAGGLE_CONFIG_DIR.
    profile = home / ".kaggle-private-gpu-team" / "profile"
    config = profile / ".kaggle"
    profile.mkdir(parents=True, exist_ok=True, mode=0o700)
    config.mkdir(exist_ok=True, mode=0o700)
    for key in list(os.environ):
        if key.upper().startswith("KAGGLE_"):
            del os.environ[key]
    os.environ.update(HOME=str(profile), USERPROFILE=str(profile),
                      KAGGLE_CONFIG_DIR=str(config))
    return config


def cli(*args, **kwargs):
    # The module launcher can print an authentication error before parsing login.
    executable = Path(sys.executable).with_name("kaggle.exe" if os.name == "nt" else "kaggle")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
    env["PYTHONNOUSERSITE"] = "1"
    if not executable.is_file():
        raise SystemExit("Missing Kaggle CLI. Run bootstrap.py --repair.")
    return subprocess.run([str(executable), *args], env=env, **kwargs)


def account(config):
    if not (config / "credentials.json").is_file():
        raise SystemExit("No team login. Run login in your local terminal.")
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from kaggle import api
            owner = api.config_values.get(api.CONFIG_NAME_USER, "")
        if not re.fullmatch("[a-z0-9_]{1,50}", owner):
            raise ValueError
        result = cli("kernels", "list", "--mine", "--page-size", "1",
                     capture_output=True, timeout=60)
        if result.returncode:
            raise ValueError
    except (Exception, SystemExit):
        raise SystemExit("Kaggle check failed. Check network and team login.") from None
    print("Authenticated Kaggle account:", owner, flush=True)
    return owner


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("login", "check", "drive", "doctor", "remember-drive", "forget-drive"):
        sub.add_parser(action)
    for action in ("preview", "run"):
        p = sub.add_parser(action)
        p.add_argument("owner")
        p.add_argument("script", type=Path)
    for action in ("status", "output"):
        p = sub.add_parser(action)
        p.add_argument("ref")
        if action == "output":
            p.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.action == "doctor":
        import tempfile
        import tkinter
        with tempfile.TemporaryDirectory() as temp:
            isolate(Path(temp))
            if cli("auth", "login", "--help", capture_output=True, timeout=45).returncode:
                raise SystemExit("Kaggle CLI failed. Run bootstrap.py --repair.")
        import google_auth_oauthlib
        from importlib.metadata import version
        print("Kaggle", version("kaggle"), "Tk", tkinter.TkVersion)
        print("Dependencies available. Login, display and GPU have not been tested.")
        return
    if args.action == "drive":
        raise SystemExit(subprocess.call([sys.executable, "-I", str(BASE / "connect.py")]))
    if args.action in ("preview", "run"):
        sys.path.insert(0, str(BASE))
        import gpu
        if args.action == "preview":
            gpu.run(args.owner, args.script, preview=True)
            return
    config = isolate(Path.home())
    if args.action == "login":
        raise SystemExit(cli("auth", "login", "--force").returncode)
    if args.action == "run":
        if account(config) != args.owner:
            raise SystemExit("Wrong Kaggle account. Cancelled.")
        gpu.run(args.owner, args.script)
        return
    owner = account(config)
    marker = config.parent / ("drive-" + owner + ".ready")
    if args.action == "remember-drive":
        marker.write_text("User confirmed setup. Live access is checked in Kaggle.")
        print("Drive preference saved for this account.")
        return
    if args.action == "forget-drive":
        marker.unlink(missing_ok=True)
        print("Local preference cleared. Remote access unchanged.")
        return
    if args.action == "check":
        print("Drive setup previously confirmed (not a live test)." if marker.exists()
              else "Drive optional. No local confirmation for this account.")
        return
    if not re.fullmatch(re.escape(owner) + "/[a-z0-9_-]+", args.ref):
        raise SystemExit("Expected your own OWNER/SLUG.")
    extra = []
    if args.action == "output":
        dest = args.destination.resolve()
        dest.mkdir(parents=True, exist_ok=False)
        extra = ["-p", str(dest)]
    raise SystemExit(cli("kernels", args.action, args.ref, *extra).returncode)


if __name__ == "__main__":
    main()
