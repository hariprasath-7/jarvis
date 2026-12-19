#!/usr/bin/env python3
"""Check relative Markdown links across the JARVIS repository.

Standard library only, offline. Skips fenced code blocks, inline code, URLs,
mailto/anchor-only links, and template placeholders. Exits 1 on broken links.
"""

from __future__ import annotations

import os
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "coverage",
    "htmlcov",
    ".tox",
    ".idea",
    ".vscode",
}
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\n]+)\)")
REF_DEF_RE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*(\S+)")
INLINE_CODE_RE = re.compile(r"(`+)[^`\n]*?\1")
EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "tel:", "data:", "javascript:")


def iter_markdown_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for filename in sorted(filenames):
            if filename.lower().endswith((".md", ".markdown")):
                files.append(Path(dirpath) / filename)
    return files


def _is_within(path: Path, root: Path) -> bool:
    try:
        p = os.path.normcase(os.path.normpath(str(path)))
        r = os.path.normcase(os.path.normpath(str(root)))
        return os.path.commonpath([p, r]) == r
    except Exception:
        return False


def _extract_target(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("<") and ">" in raw:
        return raw[1 : raw.index(">")]
    if not raw:
        return ""
    return raw.split()[0]


def check_file(md_file: Path, root: Path) -> tuple[int, list[str]]:
    errors: list[str] = []
    links_checked = 0
    in_fence = False
    fence_marker = ""
    try:
        lines = md_file.read_text(encoding="utf-8").splitlines()
    except Exception as exc:
        return 0, [f"{md_file.relative_to(root)}: unable to read file: {exc}"]

    rel = md_file.relative_to(root).as_posix()
    for lineno, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif marker == fence_marker:
                in_fence = False
                fence_marker = ""
            continue
        if in_fence:
            continue

        line_no_code = INLINE_CODE_RE.sub("", line)
        candidates = [m.group(1) for m in LINK_RE.finditer(line_no_code)]
        ref_match = REF_DEF_RE.match(line_no_code)
        if ref_match:
            candidates.append(ref_match.group(1))

        for raw in candidates:
            target = _extract_target(raw)
            if not target:
                continue
            if target.startswith("#"):
                continue
            low = target.lower()
            if low.startswith(EXTERNAL_PREFIXES):
                continue
            if any(token in target for token in ("{{", "}}", "${", "<", ">")):
                continue
            path_part = target.split("#", 1)[0].split("?", 1)[0]
            if not path_part:
                continue
            path_part = urllib.parse.unquote(path_part).replace("\\", "/")
            links_checked += 1
            if path_part.startswith("/"):
                base = root
                candidate = (root / path_part.lstrip("/")).resolve(strict=False)
            else:
                base = md_file.parent
                candidate = (base / path_part).resolve(strict=False)
            if not _is_within(candidate, root):
                errors.append(f"{rel}:{lineno}: link escapes repository: {target}")
            elif not candidate.exists():
                errors.append(f"{rel}:{lineno}: broken link -> {target}")
            del base
    return links_checked, errors


def main() -> int:
    files = iter_markdown_files(ROOT)
    total_links = 0
    all_errors: list[str] = []
    for md_file in files:
        count, errors = check_file(md_file, ROOT)
        total_links += count
        all_errors.extend(errors)

    if all_errors:
        print(f"Documentation link check FAILED: {len(all_errors)} problem(s) across {len(files)} files:")
        for error in all_errors:
            print(f"  - {error}")
        return 1
    print(f"Documentation link check OK: {len(files)} Markdown files, {total_links} local links checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
