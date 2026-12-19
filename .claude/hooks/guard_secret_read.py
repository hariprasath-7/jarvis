#!/usr/bin/env python3
"""PreToolUse guard for Read, Grep, and Glob access to secret files.

Blocks reading/listing secret material such as .env files, private keys, and
credential files while allowing .env.example templates and ordinary docs
searches whose pattern merely mentions ".env". Like the other hooks, this is a
narrow heuristic guardrail, not a sandbox.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from _hook_common import (
    ALLOWED_ENV_TEMPLATES,
    HookInputError,
    SECRET_DIRS,
    SECRET_SUFFIXES,
    deny_malformed,
    deny_pre_tool,
    is_secret_filename,
    normalize_path,
    project_root,
    read_hook_input,
    secret_path_match,
)

READ_TOOLS = {"Read", "Grep", "Glob"}
SECRET_NAME_TOKEN_RE = re.compile(
    r"(?i)(?:\.env(?:\.[a-z0-9_.*-]+)?|"
    r"id_(?:rsa|dsa|ecdsa|ed25519)\*?|"
    r"credentials\.json|"
    r"secrets\.(?:json|ya?ml|toml)|\*?\.(?:pem|key|p12|pfx|keystore|jks|p8)|"
    r"\.npmrc|\.netrc|\.pypirc|\.git-credentials)"
)


def _token_is_secret(token: str) -> bool:
    low = token.strip().strip("'\"").lower()
    if not low:
        return False
    if low in {"env", "*.example"}:
        return False
    return secret_path_match(token) is not None


def _pattern_targets_secret(pattern: str) -> bool:
    for part in re.split(r"[/\\]", pattern):
        if not part:
            continue
        if _token_is_secret(part):
            return True
        if SECRET_NAME_TOKEN_RE.fullmatch(part):
            base = part.strip("'\"").lower()
            if base not in ALLOWED_ENV_TEMPLATES:
                return True
    return False


def _path_is_secret(raw_path: str, cwd: Path) -> str | None:
    direct = secret_path_match(raw_path)
    if direct:
        return direct
    target = normalize_path(raw_path, cwd)
    parts = [part.lower() for part in target.parts]
    if any(part in SECRET_DIRS for part in parts):
        return "secret directory"
    if is_secret_filename(target.name):
        return target.name
    return None


def evaluate(tool_name: str, tool_input: dict, cwd: Path) -> str | None:
    raw_path = tool_input.get("file_path")
    if not isinstance(raw_path, str) or not raw_path.strip():
        raw_path = tool_input.get("path")
    pattern = tool_input.get("pattern")
    glob_pattern = tool_input.get("glob")

    if isinstance(raw_path, str) and raw_path.strip():
        finding = _path_is_secret(raw_path, cwd)
        if finding:
            return (
                f"{tool_name} access to secret path ({finding}) is blocked. "
                "Use .env.example placeholders or ask the user to inspect secrets directly."
            )

    if tool_name in {"Grep", "Glob"} and isinstance(glob_pattern, str) and glob_pattern.strip():
        if _pattern_targets_secret(glob_pattern):
            return f"{tool_name} glob pattern targets secret files and is blocked."

    if tool_name == "Glob" and isinstance(pattern, str) and pattern.strip():
        if _pattern_targets_secret(pattern):
            return "Glob pattern targets secret files and is blocked."

    # Grep "pattern" is search text, not a file path; documentation searches
    # such as pattern ".env" with a safe path are intentionally allowed.
    return None


def main() -> int:
    try:
        data = read_hook_input(strict=True)
    except HookInputError as exc:
        sys.stderr.write(f"guard_secret_read: invalid hook input: {exc}\n")
        return deny_malformed(
            "guard_secret_read invalid hook input; denying conservatively."
        )
    tool_name = data.get("tool_name")
    if not isinstance(tool_name, str) or not tool_name.strip():
        return deny_malformed(
            "guard_secret_read hook input missing tool_name; denying conservatively."
        )
    if tool_name not in READ_TOOLS:
        return 0
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        return deny_malformed(
            "guard_secret_read hook input missing tool_input object; denying conservatively."
        )
    for key in ("file_path", "path", "pattern", "glob"):
        if key in tool_input and tool_input[key] is not None and not isinstance(tool_input[key], str):
            return deny_malformed(
                f"guard_secret_read hook input has invalid {key} type; denying conservatively."
            )
    if tool_name == "Read":
        raw_read = tool_input.get("file_path") or tool_input.get("path")
        if not isinstance(raw_read, str) or not raw_read.strip():
            return deny_malformed(
                "guard_secret_read hook input missing Read file_path; denying conservatively."
            )
    elif tool_name in {"Grep", "Glob"}:
        if not isinstance(tool_input.get("pattern"), str) or not tool_input["pattern"].strip():
            if tool_name == "Glob" and isinstance(tool_input.get("glob"), str) and tool_input["glob"].strip():
                pass
            else:
                return deny_malformed(
                    f"guard_secret_read hook input missing {tool_name} pattern; denying conservatively."
                )

    root = project_root()
    cwd_raw = data.get("cwd")
    try:
        cwd = Path(cwd_raw) if isinstance(cwd_raw, str) and cwd_raw else root
    except Exception:
        cwd = root

    try:
        reason = evaluate(tool_name, tool_input, cwd)
    except Exception as exc:  # Exit 1 so settings onFailure=block fails closed.
        sys.stderr.write(f"guard_secret_read error: {exc}\n")
        return 1
    if reason:
        return deny_pre_tool(reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
