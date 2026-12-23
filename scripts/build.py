"""Build a clean two-cell notebook, using an opaque identity per local project."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import uuid

BASE = Path(__file__).resolve().parent
DATA = Path.home() / ".kaggle-private-gpu-team"


def project_id(project, data=DATA):
    project = Path(project).resolve(strict=True)
    if not project.is_dir():
        raise ValueError("Choose the project root directory")
    key = hashlib.sha256(os.fsencode(os.path.normcase(str(project)))).hexdigest()
    data.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(data / "projects.sqlite")
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS projects (path TEXT PRIMARY KEY, id TEXT UNIQUE)")
            db.execute("INSERT OR IGNORE INTO projects VALUES (?, ?)", (key, uuid.uuid4().hex))
            return db.execute("SELECT id FROM projects WHERE path=?", (key,)).fetchone()[0]
    finally:
        db.close()


def build(source, project, data=DATA, *, experiment_name):
    if len(experiment_name) > 72 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", experiment_name):
        raise ValueError("Use up to 72 lowercase ASCII letters, digits and separating hyphens")
    source = Path(source).resolve(strict=True)
    if source.suffix.lower() != ".py":
        raise ValueError("Expected a Python training body")
    dest = source.with_suffix(".ipynb")
    if dest.exists():
        raise FileExistsError("Choose a new body filename")
    identity = project_id(project, data)
    parts = [f'PROJECT_ID = "{identity}"\nEXPERIMENT_NAME = "{experiment_name}"\n' + (BASE / "training.py").read_text(encoding="utf-8-sig"),
             source.read_text(encoding="utf-8-sig")]
    for code in parts:
        compile(code, "cell", "exec")
    cells = [dict(cell_type="code", metadata={}, execution_count=None, outputs=[],
                  source=c.splitlines(True)) for c in parts]
    kernel = dict(display_name="Python 3", language="python", name="python3")
    with dest.open("x", encoding="utf8") as f:
        json.dump(dict(nbformat=4, nbformat_minor=4, metadata={"kernelspec": kernel}, cells=cells), f)
    print("Drive project: project-" + identity)
    print(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--experiment-name", required=True, help="Task, model and variant, e.g. linear-sum-adam")
    args = parser.parse_args()
    build(args.source, args.project, experiment_name=args.experiment_name)
