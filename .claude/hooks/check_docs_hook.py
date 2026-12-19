#!/usr/bin/env python3
"""PostToolUse hook: after Markdown edits, check relative documentation links.

Cheap (<1s), no network. Exits 2 on broken links so stderr feedback is shown
to Claude; exits 0 otherwise.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from _hook_common import is_within, normalize_path, project_root, read_hook_input

EDIT_TOOLS = {"Edit", "Write", "NotebookEdit"}
MARKDOWN_SUFFIXES = {".md", ".markdown"}


def main() -> int:
    data = read_hook_input()
    if data.get("tool_name") not in EDIT_TOOLS:
        return 0

    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0
    raw = tool_input.get("file_path") or tool_input.get("notebook_path") or tool_input.get("path")
    if not isinstance(raw, str) or not raw.strip():
        return 0

    root = project_root()
    cwd_raw = data.get("cwd")
    try:
        cwd = Path(cwd_raw) if isinstance(cwd_raw, str) and cwd_raw else root
    except Exception:
        cwd = root

    target = normalize_path(raw, cwd)
    if target.suffix.lower() not in MARKDOWN_SUFFIXES:
        return 0
    if not is_within(target, root):
        return 0

    script = root / "scripts" / "check_docs.py"
    if not script.exists():
        return 0

    try:
        proc = subprocess.run(
            [sys.executable, str(script)],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=30,
            encoding="utf-8",
            errors="replace",
        )
    except Exception as exc:
        sys.stderr.write(f"Documentation link check skipped: {exc}\n")
        return 1

    if proc.returncode != 0:
        output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        sys.stderr.write("Documentation link check failed after Markdown edit:\n")
        sys.stderr.write(output[:4000] + "\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
