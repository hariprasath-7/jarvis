"""Shared helpers for JARVIS Claude Code hooks.

Standard library only. No network access. Hooks read JSON from stdin and write
a JSON decision (or nothing) to stdout. These are best-effort guardrails, not a
security sandbox.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

# Ensure UTF-8 handling for hook JSON on Windows pipes.
for _stream in (sys.stdin, sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # pragma: no cover - best effort for unusual streams
        pass


class HookInputError(ValueError):
    """Raised when a security hook receives malformed or incomplete input."""


def read_hook_input(strict: bool = False) -> dict[str, Any]:
    """Read and parse hook JSON from stdin.

    With strict=True (used by security hooks), malformed/empty/non-object input
    raises HookInputError so callers can fail closed instead of silently allowing.
    """
    try:
        raw = sys.stdin.read()
        if not raw or not raw.strip():
            if strict:
                raise HookInputError("empty hook input")
            return {}
        data = json.loads(raw)
        if not isinstance(data, dict):
            if strict:
                raise HookInputError("hook input must be a JSON object")
            return {}
        return data
    except HookInputError:
        raise
    except Exception as exc:
        if strict:
            raise HookInputError(f"invalid hook JSON: {type(exc).__name__}") from exc
        return {}


def deny_malformed(message: str) -> int:
    """Emit a diagnostic and a conservative PreToolUse deny decision."""
    sys.stderr.write(message + "\n")
    sys.stderr.flush()
    return deny_pre_tool(message)


def deny_pre_tool(reason: str) -> int:
    """Emit a PreToolUse deny decision and return exit code 0."""
    payload = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }
    sys.stdout.write(json.dumps(payload, ensure_ascii=False))
    sys.stdout.flush()
    return 0


def project_root() -> Path:
    """Return the JARVIS repository root."""
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        try:
            return Path(env).resolve()
        except Exception:
            pass
    return Path(__file__).resolve().parents[2]


ALLOWED_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template"}
SECRET_FILENAMES = {
    ".env",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    "credentials.json",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "secrets.toml",
    ".npmrc",
    ".netrc",
    ".pypirc",
    ".git-credentials",
}
SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".keystore", ".jks", ".p8")
SECRET_DIRS = {".ssh", ".aws", ".gnupg"}

# Shared protected-path policy used by both file-write and shell hooks.
PROTECTED_RELATIVE_PATHS = (
    "JARVIS_Implementation_Plan.pdf",
    "JARVIS_Markdown_Documentation.zip",
    ".claude/settings.json",
    ".claude/hooks/guard_bash.py",
    ".claude/hooks/guard_secret_read.py",
    ".claude/hooks/guard_file_write.py",
    ".claude/hooks/_hook_common.py",
    ".claude/hooks/check_docs_hook.py",
)


def _template_safe_name(low: str) -> bool:
    if low in ALLOWED_ENV_TEMPLATES:
        return True
    if any(ch in low for ch in "*?[") and low.endswith(
        (".env.example", ".env.sample", ".env.template")
    ):
        return True
    return False


def is_secret_filename(name: str) -> bool:
    """Return True when a file basename should be treated as secret material."""
    low = name.strip().strip("'\"").lower()
    if _template_safe_name(low):
        return False
    if ".env" in low:
        return True
    if low.endswith(SECRET_SUFFIXES):
        return True
    if any(ch in low for ch in "*?["):
        if low.startswith("id_") or low.startswith("secrets"):
            return True
        if any(low.startswith(d) for d in SECRET_DIRS):
            return True
    if low.startswith(("id_rsa", "id_ed25519", "id_ecdsa", "id_dsa")):
        return True
    if low == "credentials.json" or low.startswith("secrets."):
        return True
    if low in {".npmrc", ".netrc", ".pypirc", ".git-credentials"}:
        return True
    return False


def secret_path_match(raw: str) -> str | None:
    """Return a short reason if raw path/pattern can target secret material.

    Evaluates all path components (for secret directories) and basename/wildcard
    forms, without resolving the filesystem.
    """
    text = raw.strip().strip("'\"")
    if not text:
        return None
    # Tokens containing code punctuation are expressions, not path operands;
    # interpreter file-access checks handle inline code separately.
    if any(ch in text for ch in "(){};=\t\n"):
        return None
    norm = text.replace("\\", "/")
    parts = [part for part in norm.split("/") if part not in {"", ".", ".."}]
    for part in parts:
        if part.lower() in SECRET_DIRS:
            return f"secret directory '{part}'"
    if not parts:
        return None
    base = parts[-1]
    low = base.lower()
    if _template_safe_name(low):
        return None
    if ".env" in low:
        return f"secret env file '{base}'"
    if low.endswith(SECRET_SUFFIXES):
        return f"secret key/certificate file '{base}'"
    if any(ch in low for ch in "*?["):
        if low.startswith("id_") or low.startswith("secrets"):
            return f"secret file pattern '{base}'"
        for directory in SECRET_DIRS:
            if low.startswith(directory):
                return f"secret directory pattern '{base}'"
    if low.startswith(("id_rsa", "id_ed25519", "id_ecdsa", "id_dsa")):
        return f"secret key file '{base}'"
    if low == "credentials.json" or low.startswith("secrets."):
        return f"secret credential file '{base}'"
    if low in {".npmrc", ".netrc", ".pypirc", ".git-credentials"}:
        return f"secret credential file '{base}'"
    return None


def is_secret_path(raw: str) -> bool:
    return secret_path_match(raw) is not None


def normalize_path(raw: str, base: Path | None = None) -> Path:
    """Resolve a path (relative to base/cwd when needed) without requiring existence."""
    path = Path(raw)
    if not path.is_absolute() and base is not None:
        path = base / path
    try:
        return path.resolve(strict=False)
    except Exception:
        return Path(os.path.abspath(str(path)))


def is_within(path: Path, root: Path) -> bool:
    """Case-insensitive containment check across Windows/POSIX."""
    try:
        p = os.path.normcase(os.path.normpath(str(path)))
        r = os.path.normcase(os.path.normpath(str(root)))
        return os.path.commonpath([p, r]) == r
    except Exception:
        return False


def protected_path_match(raw: str, base: Path | None, root: Path) -> str | None:
    """Return the protected relative path if raw resolves to a protected file."""
    if not raw or not raw.strip():
        return None
    try:
        target = normalize_path(raw, base)
    except Exception:
        return None
    target_norm = os.path.normcase(os.path.abspath(str(target)))
    for rel in PROTECTED_RELATIVE_PATHS:
        protected = normalize_path(str(root / rel))
        if target_norm == os.path.normcase(os.path.abspath(str(protected))):
            return rel
    return None


def is_protected_path(raw: str, base: Path | None, root: Path) -> bool:
    return protected_path_match(raw, base, root) is not None


def protected_path_or_ancestor_match(raw: str, base: Path | None, root: Path) -> str | None:
    """Return a protected relative path if raw is a protected path or its ancestor directory."""
    if not raw or not raw.strip():
        return None
    try:
        target = normalize_path(raw, base)
        target_norm = os.path.normcase(os.path.abspath(str(target)))
    except Exception:
        return None
    root_norm = os.path.normcase(os.path.abspath(str(normalize_path(str(root)))))
    target_inside_project = target_norm != root_norm and is_within(target, root)
    for rel in PROTECTED_RELATIVE_PATHS:
        protected = normalize_path(str(root / rel))
        protected_norm = os.path.normcase(os.path.abspath(str(protected)))
        if target_norm == protected_norm:
            return rel
        if target_inside_project and is_within(protected, target):
            return rel
    return None
