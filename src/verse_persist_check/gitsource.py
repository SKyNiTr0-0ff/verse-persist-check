"""Read ``.verse`` files as they were at a git revision (uses the ``git`` command)."""

from __future__ import annotations

import subprocess
from typing import Dict, List

from .parser import SKIP_DIRS


class GitError(Exception):
    pass


def _git(args: List[str], cwd: str) -> bytes:
    try:
        proc = subprocess.run(["git"] + args, cwd=cwd, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=False)
    except FileNotFoundError:
        raise GitError("git is not installed or not on PATH") from None
    if proc.returncode != 0:
        msg = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        raise GitError(msg[-1] if msg else f"git {' '.join(args)} failed")
    return proc.stdout


def read_tree_at_rev(path: str, rev: str) -> Dict[str, str]:
    """Return ``{path relative to 'path': text}`` for ``.verse`` files at ``rev``.

    ``path`` must be a directory inside a git work tree. Paths are relative to
    it, exactly like the working-tree scan, so both sides use the same module
    paths.
    """
    _git(["rev-parse", "--verify", "--quiet", rev + "^{commit}"], path)
    listing = _git(["ls-tree", "-r", "-z", "--name-only", rev, "--", "."], path)
    files: Dict[str, str] = {}
    for raw in listing.split(b"\0"):
        if not raw:
            continue
        rel = raw.decode("utf-8", "replace")
        parts = rel.split("/")
        if not rel.endswith(".verse") or rel.endswith(".digest.verse"):
            continue
        if any(p in SKIP_DIRS or p.startswith(".") for p in parts[:-1]):
            continue
        blob = _git(["cat-file", "blob", f"{rev}:./{rel}"], path)
        files[rel] = blob.decode("utf-8", "replace")
    return files
