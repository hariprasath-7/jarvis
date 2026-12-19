#!/usr/bin/env python3
"""PreToolUse guard for Edit / Write / NotebookEdit file paths.

Restricts writes to the JARVIS repository (and Claude session scratchpad),
protects the DAYMARK repository, Git internals, secret files, original
reference artifacts, and agent guardrail files. This is a heuristic guardrail,
not a sandbox; symlink replacement between hook check and write (TOCTOU) is
outside its control.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from _hook_common import (
    ALLOWED_ENV_TEMPLATES,
    PROTECTED_RELATIVE_PATHS,
    SECRET_DIRS,
    HookInputError,
    deny_malformed,
    deny_pre_tool,
    is_secret_filename,
    is_within,
    normalize_path,
    project_root,
    read_hook_input,
)


def _same_path(left: Path, right: Path) -> bool:
    return os.path.normcase(os.path.abspath(str(left))) == os.path.normcase(
        os.path.abspath(str(right))
    )


def evaluate(raw_path: str, cwd: Path, root: Path, scratchpad: Path | None) -> str | None:
    target = normalize_path(raw_path, cwd)

    # Explicit DAYMARK protection regardless of project root configuration.
    daymark_dir = normalize_path(str(root.parent / "daymark"))
    if is_within(target, daymark_dir):
        return "Writing files in DAYMARK is prohibited; JARVIS must never modify DAYMARK."

    in_project = is_within(target, root)
    in_scratchpad = scratchpad is not None and is_within(target, scratchpad)
    if not in_project and not in_scratchpad:
        return (
            "File writes are restricted to the JARVIS repository and the session scratchpad. "
            f"Blocked path: {target}"
        )

    for rel in PROTECTED_RELATIVE_PATHS:
        if _same_path(target, normalize_path(str(root / rel))):
            return (
                f"Writing protected reference artifact or agent guardrail file '{rel}' is blocked. "
                "Maintainers must update it through a reviewed human-controlled maintenance "
                "procedure and re-run the verification suite."
            )

    parts = [part.lower() for part in target.parts]
    if ".git" in parts:
        return "Writing inside the .git directory is blocked."

    name = target.name.lower()
    if name in ALLOWED_ENV_TEMPLATES:
        pass
    elif name == ".env" or name.startswith(".env."):
        return (
            "Writing .env files is blocked to protect secrets. Use .env.example for "
            "placeholders; the user should manage real .env files directly."
        )
    elif is_secret_filename(name):
        return f"Writing secret/credential file '{name}' is blocked."
    if any(part in SECRET_DIRS for part in parts[:-1]):
        return "Writing inside a secret directory (.ssh/.aws/.gnupg) is blocked."

    return None


def main() -> int:
    try:
        data = read_hook_input(strict=True)
    except HookInputError as exc:
        sys.stderr.write(f"guard_file_write: invalid hook input: {exc}\n")
        return deny_malformed(
            "guard_file_write invalid hook input; denying conservatively."
        )
    tool_name = data.get("tool_name")
    if not isinstance(tool_name, str) or not tool_name.strip():
        return deny_malformed(
            "guard_file_write hook input missing tool_name; denying conservatively."
        )
    if tool_name not in {"Edit", "Write", "NotebookEdit"}:
        return 0
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        return deny_malformed(
            "guard_file_write hook input missing tool_input object; denying conservatively."
        )
    for key in ("file_path", "notebook_path", "path"):
        if key in tool_input and tool_input[key] is not None and not isinstance(tool_input[key], str):
            return deny_malformed(
                f"guard_file_write hook input has invalid {key} type; denying conservatively."
            )
    raw = tool_input.get("file_path") or tool_input.get("notebook_path") or tool_input.get("path")
    if not isinstance(raw, str) or not raw.strip():
        return deny_malformed(
            "guard_file_write hook input missing file path; denying conservatively."
        )

    root = project_root()
    cwd_raw = data.get("cwd")
    try:
        cwd = Path(cwd_raw) if isinstance(cwd_raw, str) and cwd_raw else root
    except Exception:
        cwd = root

    scratch_raw = data.get("scratchpad_dir")
    scratchpad = None
    if isinstance(scratch_raw, str) and scratch_raw.strip():
        scratchpad = normalize_path(scratch_raw)

    try:
        reason = evaluate(raw, cwd, root, scratchpad)
    except Exception as exc:  # Exit 1 so settings onFailure=block fails closed.
        sys.stderr.write(f"guard_file_write error: {exc}\n")
        return 1

    if reason:
        return deny_pre_tool(reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
