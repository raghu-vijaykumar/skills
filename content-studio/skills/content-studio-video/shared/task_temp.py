"""Isolate synchronous skill work. Only the creator owns cleanup."""

import errno
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def task_root(task):
    # Reject path components and Windows device names before joining paths.
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", task):
        raise ValueError("Use a short task name containing letters, digits, - or _")
    root = Path(os.environ.get("TEMP") or tempfile.gettempdir()).resolve()
    parent = root / "content-studio" / ("task-" + task)
    parent.mkdir(parents=True, exist_ok=True)
    if parent.resolve() != parent:
        raise ValueError("Unexpected link in the task directory")
    return parent


def scratch(task, *, parent=None):
    # TemporaryDirectory removes just its randomly allocated run, even on errors.
    base = task_root(task)
    # Reuse a requested subdirectory only inside this task's system temp tree.
    if parent is not None and Path(parent).resolve().is_relative_to(base.parent):
        base = Path(parent).resolve()
        base.mkdir(parents=True, exist_ok=True)
    return tempfile.TemporaryDirectory(dir=base, prefix="run-")


def promote(source, target):
    """Keep existing output intact if a transfer from another volume fails."""
    try:
        os.replace(source, target)
    except OSError as exc:
        if exc.errno != errno.EXDEV and getattr(exc, "winerror", None) != 17:
            raise
        # Only the final atomic commit needs a sibling on the destination volume.
        with tempfile.NamedTemporaryFile(dir=Path(target).parent, delete=False) as handle:
            staging = Path(handle.name)
        try:
            shutil.copy2(source, staging)
            os.replace(staging, target)
        finally:
            staging.unlink(missing_ok=True)


def run(task, command):
    with scratch(task) as folder:
        # Do not mutate the calling environment or reinterpret arguments in a shell.
        env = dict(os.environ, TEMP=folder, TMP=folder, TMPDIR=folder,
                   PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([arg.replace("{temp}", folder) for arg in command],
                              env=env, check=False).returncode


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[2] != "--":
        sys.exit("Usage: python task_temp.py TASK -- COMMAND [ARGS...]")
    sys.exit(run(sys.argv[1], sys.argv[3:]))
