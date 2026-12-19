#!/usr/bin/env python3
"""PreToolUse guard for Bash and PowerShell commands.

Blocks a conservative set of destructive or secret-accessing commands. This is
a deterministic heuristic guardrail for development safety, NOT a sandbox or
security boundary. It does not implement a full shell parser and can be
bypassed by arbitrary obfuscation, aliases, encoded commands, or scripts.
Allows return no output and exit 0, leaving normal permission handling intact.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from _hook_common import (
    ALLOWED_ENV_TEMPLATES,
    HookInputError,
    deny_malformed,
    deny_pre_tool,
    is_secret_filename,
    is_secret_path,
    is_within,
    normalize_path,
    project_root,
    protected_path_match,
    protected_path_or_ancestor_match,
    read_hook_input,
    secret_path_match,
)

MAX_RECURSION_DEPTH = 4
SEARCH_CMD_NAMES = {"grep", "egrep", "fgrep", "rg", "findstr", "select-string", "sls"}
SEARCH_CMD_RE = re.compile(
    r"^\s*(?:grep|egrep|fgrep|rg|findstr|select-string|sls|git\s+grep)\b", re.IGNORECASE
)
DELETE_COMMANDS = {"rm", "remove-item", "ri", "del", "erase", "rd", "rmdir"}
INTERPRETER_RE = re.compile(
    r"(?i)\b(?:python\d*(?:\.exe)?|py(?:\.exe)?|node(?:\.exe)?|perl|ruby|php)\b"
)
SECRET_ACCESS_RE = re.compile(
    r"(?i)(?:"
    r"(?:^|[;&|]\s*)(?:source|jq|sort|tar|zip|unzip|gzip|gunzip|bzip2|xz|zcat|nl|cut|paste|diff|cmp|"
    r"cat|type|head|tail|less|more|Get-Content|gc|Select-String|sls|Import-Csv|"
    r"grep|egrep|fgrep|rg|awk|sed|strings|xxd|hexdump|base64|od|"
    r"cp|copy|copy-item|mv|move|move-item|tee|scp|rsync|dd|rm|del|erase|rd|rmdir|"
    r"Remove-Item|ri|Move-Item|Rename-Item|ren|touch|Set-Item|Clear-Item|"
    r"Set-Content|Add-Content|Out-File|curl|wget|Invoke-WebRequest|iwr|irm|"
    r"python\d*(?:\.exe)?|py(?:\.exe)?|node(?:\.exe)?|perl|ruby|php)\b"
    r"|(?:^|[;&|]\s*)\.(?:\s|$)"
    r"|\bgit\s+show\b"
    r")"
)
INTERPRETER_FILE_ACCESS_RE = re.compile(
    r"(?i)(?:\bopen\s*\(|\bread_text\b|\bread_bytes\b|\bwrite_text\b|\bwrite_bytes\b|"
    r"\bPath\s*\(|\bos\.(?:open|remove|unlink|rename|rmdir|stat)\b|\bshutil\.|"
    r"\.unlink\s*\(|\.write\s*\(|\brequire\s*\(|"
    r"\bfs\.(?:readFile|writeFile|unlink|rm|rmdir|rename|stat)\w*\b|"
    r"\bFile\.(?:open|read|write|delete|unlink)\b)"
)
SECRET_MENTION_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9_.-])(?:[A-Za-z0-9_.-]*[\\/])?(?:"
    r"\.env(?:\.[A-Za-z0-9_-]+)?|"
    r"id_(?:rsa|dsa|ecdsa|ed25519)|"
    r"credentials\.json|"
    r"secrets\.(?:json|ya?ml|toml)|"
    r"[A-Za-z0-9_.-]+\.(?:pem|key|p12|pfx|keystore|jks|p8)|"
    r"\.npmrc|\.netrc|\.pypirc|\.git-credentials)"
)
TEMPLATE_COPY_RE = re.compile(
    r"(?i)^\s*(?:cp|copy|copy-item)(?:\.exe)?\s+(?:['\"])?\.env\.(?:example|sample|template)"
    r"(?:['\"])?\s+(?:['\"])?\.env(?:['\"])?(?:\s|$)"
)
REDIRECT_TARGET_RE = re.compile(r"(?i)[<>]{1,2}\s*([^\s;&|]+)")

DAYMARK_PATH_RE = re.compile(
    r"(?i)(?:^|[\s'\"(=:])(?:"
    r"[A-Za-z]:[\\/]|\.\.?[\\/]|[\\/]|"
    r"(?:[A-Za-z]:)?[^\s'\"`;&|()]*[\\/]"
    r")daymark(?=$|[\s'\"`;&|),\\/])"
)
DAYMARK_SHELL_WRITE_RE = re.compile(
    r"(?i)(?:^|[;&|]\s*|\s)(?:"
    r"rm|rmdir|rd|ri|del|erase|unlink|shred|truncate|mv|cp|touch|mkdir|chmod|chown|tee|Tee-Object|"
    r"sed\s+-i|perl\s+-i|"
    r"Set-Content|Add-Content|Clear-Content|Out-File|"
    r"Copy-Item|Move-Item|Remove-Item|Rename-Item|New-Item|"
    r"shutdown|Restart-Computer|Stop-Computer|format"
    r")(?=\s|$)"
)
GIT_DAYMARK_MUTATION_RE = re.compile(
    r"(?i)\bgit(?:\s+(?:-C\s+\S+|-c\s+\S+|--\S+))*\s+(?:"
    r"reset|clean|checkout|restore|commit|add|rm|mv|push|rebase|merge|switch|"
    r"apply|am|cherry-pick|revert|init|clone|gc|prune|pull|fetch|"
    r"stash\s+(?!list\b)|"
    r"branch\s+(?!-)|tag\s+(?!-)|"
    r"branch\b[^;&|]*\s-[dD]\b|tag\b[^;&|]*\s-d\b|"
    r"config\s+(?!-+get\b|--list\b|-l\b)|"
    r"remote\s+(?!-v\b|--verbose\b|show\b|get-url\b)"
    r")"
)
DAYMARK_INTERPRETER_WRITE_RE = re.compile(
    r"(?i)(?:open\s*\([^)]*['\"][wax+]|write_text|write_bytes|\bwrite\s*\(|"
    r"os\.(?:remove|unlink|rename|replace|rmdir|mkdir|makedirs|truncate)\b|"
    r"shutil\.|\.unlink\s*\(|\.rmdir\s*\(|"
    r"fs\.(?:writeFile|appendFile|unlink|rm|rmdir|rename|truncate)\w*\b|"
    r"File\.(?:write|delete|unlink|rename)\b)"
)
READONLY_GIT_SUBCMDS = {
    "status",
    "log",
    "diff",
    "show",
    "grep",
    "rev-parse",
    "ls-files",
    "blame",
    "cat-file",
    "describe",
    "show-ref",
    "symbolic-ref",
    "for-each-ref",
    "shortlog",
    "rev-list",
    "name-rev",
}

SHELL_WRAPPER_RE = re.compile(
    r"(?i)^\s*(?:bash|sh|zsh|cmd(?:\.exe)?|powershell(?:\.exe)?|pwsh(?:\.exe)?)"
    r"\s+(?:(?:-\w+|/\w+)\s+)*(?:-c|-command|/c)\s+(.+)$"
)
EVAL_WRAPPER_RE = re.compile(r"(?i)^(?:eval|invoke-expression|iex)\s+(.+)$")
XARGS_RE = re.compile(r"(?i)^xargs(?:\.exe)?(?:\s+(.*))?$")
FIND_RE = re.compile(r"(?i)^find(?:\.exe)?(?:\s+(.*))?$")

REMOTE_PIPE_RE = re.compile(
    r"(?i)\b(?:curl|wget|Invoke-WebRequest|iwr|irm|Invoke-RestMethod)\b([^|;]*)\|\s*"
    r"(?:sudo\s+)?(sh|bash|zsh|pwsh|powershell|iex|Invoke-Expression|python\d*|node)\b"
)
REMOTE_IEX_RE = re.compile(
    r"(?i)\b(?:iex|Invoke-Expression)\s*\(?\s*(?:New-Object\s+Net\.WebClient|iwr|irm|"
    r"Invoke-WebRequest|Invoke-RestMethod|curl)\b"
)
URL_RE = re.compile(r"(?i)https?://[^\s'\"`;|)]+")
LOOPBACK_URL_RE = re.compile(
    r"(?i)^https?://(?:127\.0\.0\.1|localhost|\[::1\]|::1)(?::\d+)?(?:/|\?|#|$)"
)

HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")

DB_DOCKER_PATTERNS = [
    (re.compile(r"(?i)\bdrop\s+(?:database|schema)\b"), "Dropping a database/schema is blocked."),
    (
        re.compile(r"(?i)\btruncate\s+(?:table\s+)?\w+"),
        "TRUNCATE statements are blocked; ask the user before wiping data.",
    ),
    (
        re.compile(r"(?i)\bdocker\s+(?:volume\s+(?:rm|remove)|system\s+prune)\b"),
        "Destructive Docker volume/system prune commands are blocked.",
    ),
    (
        re.compile(r"(?i)\bdocker(?:\s+compose)?\b[^;&|]*\bdown\b[^;&|]*(?:-v\b|--volumes\b)"),
        "docker compose down -v / --volumes deletes data volumes and is blocked.",
    ),
]

SYSTEM_PATTERNS = [
    (re.compile(r"(?i)(?:^|[;&|]\s*)\s*(?:sudo|runas)\b"), "Elevated privilege commands (sudo/runas) are blocked."),
    (re.compile(r"(?i)\bSet-ExecutionPolicy\b"), "Changing PowerShell execution policy is blocked."),
    (
        re.compile(r"(?i)\breg(?:\.exe)?\s+(?:add|delete|import|restore)\b"),
        "Windows registry modifications are blocked.",
    ),
    (
        re.compile(r"(?i)\b(?:takeown|icacls|bcdedit|diskpart|mkfs(?:\.\w+)?)\b"),
        "System ownership/boot/disk modification commands are blocked.",
    ),
    (re.compile(r"(?i)\bformat\s+[a-z]:"), "Formatting a drive is blocked."),
    (
        re.compile(r"(?i)\bnet(?:\.exe)?\s+user\b|\b(?:New|Remove|Set)-LocalUser\b"),
        "Local user account management commands are blocked.",
    ),
    (
        re.compile(r"(?i)\b(?:shutdown|Restart-Computer|Stop-Computer)\b"),
        "Shutdown/restart commands are blocked.",
    ),
    (re.compile(r":\s*\(\s*\)\s*\{.*:\|:&.*\}\s*;\s*:"), "Fork bombs are blocked."),
]

DANGEROUS_TARGETS = {
    "*",
    ".*",
    "/*",
    "~",
    "~/",
    "~/*",
    "$home",
    "${home}",
    "$home/",
    "${home}/*",
    "$env:userprofile",
    "$env:systemroot",
    "$env:windir",
    "$env:appdata",
    "$env:localappdata",
    "$env:programfiles",
    "$env:programfiles(x86)",
    "$env:programdata",
    "$env:homepath",
    "%userprofile%",
    "%systemroot%",
    "%windir%",
    "%appdata%",
    "%localappdata%",
    "%programfiles%",
    "%programdata%",
    "/",
    "c:",
    "d:",
    "c:/",
    "d:/",
    "/c/",
    "/d/",
    ".",
    "./",
    "..",
    "../",
    "../..",
}


def _unquote(token: str) -> str:
    return token.strip().strip("'\"")


def _command_basename(token: str) -> str:
    raw = _unquote(token).strip()
    if not raw:
        return ""
    base = re.split(r"[\\/]", raw)[-1].lower()
    if base.endswith(".exe"):
        base = base[:-4]
    return base


def _tokenize(text: str) -> list[str]:
    """Tokenize respecting single/double quotes and backslash escapes.

    Quote characters are retained in tokens so callers can use _unquote for
    outer-quoted arguments; embedded quoted values such as FOO="a b" remain one
    token.
    """
    tokens: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if quote:
            if ch == "\\" and quote == '"' and i + 1 < n:
                buf.append(ch)
                buf.append(text[i + 1])
                i += 2
                continue
            buf.append(ch)
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            if text[i + 1].isspace():
                # Keep a trailing Windows-style backslash attached to its token;
                # a backslash-space escape is outside the guard's token grammar.
                buf.append(ch)
                i += 1
                continue
            buf.append(ch)
            buf.append(text[i + 1])
            i += 2
            continue
        if ch.isspace():
            if buf:
                tokens.append("".join(buf))
                buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    if buf:
        tokens.append("".join(buf))
    return tokens


CONTROL_PREFIX_WORDS = {
    "if",
    "then",
    "else",
    "elif",
    "while",
    "until",
    "for",
    "select",
    "case",
    "do",
}
SIMPLE_PREFIX_COMMANDS = {"nohup", "time", "nice", "command", "exec", "call", "builtin", "!"}


def _strip_prefix(segment: str) -> str:
    s = segment.strip()
    # Remove grouping punctuation that can remain after chain splitting. Balanced
    # group bodies are also evaluated separately by _extract_group_expressions.
    while s[:1] in "({" and s[-1:] in ")}":
        s = s[1:-1].strip()
    while s[:1] in "({":
        s = s[1:].lstrip()
    while s[-1:] in ")}":
        s = s[:-1].rstrip()

    tokens = _tokenize(s)
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        low = _command_basename(tok)
        if re.match(r"(?i)^[A-Za-z_][A-Za-z0-9_]*=", tok):
            i += 1
            continue
        if low in CONTROL_PREFIX_WORDS or low in {"done", "fi", "esac"}:
            i += 1
            continue
        if low in {"&", "!"}:
            i += 1
            continue
        if low == "env":
            i += 1
            while i < len(tokens):
                t = _unquote(tokens[i])
                tl = t.lower()
                if re.match(r"(?i)^[A-Za-z_][A-Za-z0-9_]*=", t):
                    i += 1
                    continue
                if tl == "--":
                    i += 1
                    break
                if tl in {"-u", "--unset", "-c", "--chdir"}:
                    i += 2
                    continue
                if tl in {"-s", "--split-string"}:
                    if i + 1 < len(tokens):
                        inner = _unquote(tokens[i + 1]).strip()
                        tokens = tokens[:i] + _tokenize(inner) + tokens[i + 2 :]
                        continue
                    i += 1
                    continue
                if tl.startswith("-"):
                    i += 1
                    continue
                break
            continue
        if low == "nohup":
            i += 1
            if i < len(tokens) and _unquote(tokens[i]) == "--":
                i += 1
            continue
        if low == "time":
            i += 1
            while i < len(tokens):
                t = _unquote(tokens[i])
                tl = t.lower()
                if tl == "--":
                    i += 1
                    break
                if tl in {"-f", "-o"}:
                    i += 2
                    continue
                if tl.startswith("-") and tl != "-":
                    i += 1
                    continue
                break
            continue
        if low == "nice":
            i += 1
            while i < len(tokens):
                t = _unquote(tokens[i])
                tl = t.lower()
                if tl == "--":
                    i += 1
                    break
                if tl in {"-n", "--adjustment"}:
                    i += 2
                    continue
                if tl.startswith("--adjustment=") or re.fullmatch(r"-\d+", t):
                    i += 1
                    continue
                if tl.startswith("-") and tl != "-":
                    i += 1
                    continue
                break
            continue
        if low == "command":
            i += 1
            if i < len(tokens):
                nxt = _unquote(tokens[i]).lower()
                if nxt in {"-v", "-V".lower()}:
                    # `command -v` queries a path; it does not execute the argument.
                    return " ".join(tokens[i:])
                if nxt in {"-p", "--"}:
                    i += 1
            continue
        if low == "exec":
            i += 1
            while i < len(tokens):
                t = _unquote(tokens[i])
                tl = t.lower()
                if tl == "--":
                    i += 1
                    break
                if tl == "-a":
                    i += 2
                    continue
                if tl.startswith("-") and tl != "-":
                    i += 1
                    continue
                break
            continue
        if low in {"call", "builtin"}:
            i += 1
            continue
        break
    result = " ".join(tokens[i:])
    # Multi-call dispatchers such as BusyBox/Toybox run the following applet.
    mt = _tokenize(result)
    if mt and _command_basename(mt[0]) in {"busybox", "toybox"}:
        j = 1
        while j < len(mt) and _unquote(mt[j]).startswith("-"):
            j += 1
        if j < len(mt):
            return " ".join(mt[j:])
        return ""
    return result


SHELL_SINK_BASENAMES = {
    "sh", "bash", "zsh", "dash", "ksh", "ash", "fish", "hush",
    "pwsh", "powershell", "cmd", "eval", "iex", "invoke-expression",
}


def _find_heredoc_operator(line: str):
    """Quote/escape-aware scan for a real << or <<- heredoc operator.

    Returns (operator_start, after_operator_end, delimiter) or None.
    """
    i = 0
    n = len(line)
    quote = None
    while i < n:
        ch = line[i]
        if quote:
            if ch == "\\" and quote == '"' and i + 1 < n:
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "<" and i + 1 < n and line[i + 1] == "<":
            if i + 2 < n and line[i + 2] == "<":
                i += 3
                continue
            j = i + 2
            if j < n and line[j] == "-":
                j += 1
            while j < n and line[j] in " \t":
                j += 1
            delim_chars: list[str] = []
            dquote = None
            while j < n:
                c = line[j]
                if dquote:
                    if c == dquote:
                        dquote = None
                    else:
                        delim_chars.append(c)
                    j += 1
                    continue
                if c in ("'", '"'):
                    dquote = c
                    j += 1
                    continue
                if c == "\\" and j + 1 < n:
                    delim_chars.append(line[j + 1])
                    j += 2
                    continue
                if c.isspace() or c in ";&|<>()":
                    break
                delim_chars.append(c)
                j += 1
            delimiter = "".join(delim_chars)
            if not delimiter:
                return None
            return (i, j, delimiter)
        i += 1
    return None


def _text_has_shell_sink(text: str) -> bool:
    if not text or not text.strip():
        return False
    try:
        groups = _split_chain(text)
    except Exception:
        groups = [[text]]
    for group in groups:
        for segment in group:
            if _first_command_basename(segment) in SHELL_SINK_BASENAMES:
                return True
    return False


def _strip_herestrings(command: str) -> str:
    lines = command.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.rstrip()
        if stripped.endswith("@'") or stripped.endswith('@"'):
            terminator = "'@" if stripped.endswith("@'") else '"@'
            prefix = stripped[:-2]
            j = i + 1
            body: list[str] = []
            while j < len(lines) and lines[j].strip() != terminator:
                body.append(lines[j])
                j += 1
            suffix = ""
            if j < len(lines):
                k = lines[j].find(terminator)
                if k != -1:
                    suffix = lines[j][k + len(terminator) :]
            sink = _text_has_shell_sink(prefix + " " + suffix)
            if sink:
                # Drop the here-string quote markers so newlines in the body are
                # visible to the command splitter as separate statements.
                if prefix.strip():
                    out.append(prefix)
                out.extend(body)
                if suffix.strip():
                    out.append(suffix)
            elif suffix.strip():
                out.append(suffix)
            i = j + 1 if j < len(lines) else len(lines)
            continue
        out.append(line)
        i += 1
    return "\n".join(out)


def _strip_heredocs(command: str) -> str:
    lines = command.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        op = _find_heredoc_operator(line)
        if op is None:
            out.append(line)
            i += 1
            continue
        start, end, delimiter = op
        before = line[:start]
        after = line[end:]
        sink = _text_has_shell_sink(before) or _text_has_shell_sink(after)
        out.append(line)
        i += 1
        if sink:
            while i < len(lines) and lines[i].strip() != delimiter:
                out.append(lines[i])
                i += 1
        else:
            while i < len(lines) and lines[i].strip() != delimiter:
                i += 1
        if i < len(lines):
            i += 1
    return "\n".join(out)


def _extract_substitutions(command: str) -> list[str]:
    subs: list[str] = []
    i = 0
    n = len(command)
    quote: str | None = None
    while i < n:
        ch = command[i]
        if quote == "'":
            if ch == "'":
                quote = None
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            # Backslash escapes the next character outside single quotes.
            i += 2
            continue
        if ch == "$" and i + 1 < n and command[i + 1] == "(":
            depth = 1
            j = i + 2
            inner_quote: str | None = None
            while j < n and depth > 0:
                c = command[j]
                if inner_quote:
                    if c == "\\" and inner_quote == '"' and j + 1 < n:
                        j += 2
                        continue
                    if c == inner_quote:
                        inner_quote = None
                elif c == "\\" and j + 1 < n:
                    j += 2
                    continue
                elif c in ("'", '"'):
                    inner_quote = c
                elif c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                j += 1
            if depth == 0:
                subs.append(command[i + 2 : j - 1])
                i = j
                continue
            i += 1
            continue
        if ch == "`":
            j = i + 1
            while j < n:
                if command[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if command[j] == "`":
                    break
                j += 1
            if j < n:
                subs.append(command[i + 1 : j])
                i = j + 1
                continue
        if ch == '"' and quote == '"':
            quote = None
            i += 1
            continue
        if ch == '"' and quote is None:
            quote = '"'
            i += 1
            continue
        if ch == "'" and quote is None:
            quote = "'"
            i += 1
            continue
        i += 1
    return subs


def _extract_group_expressions(command: str) -> list[str]:
    """Return contents of top-level parenthesized/brace groups (outside quotes)."""
    groups: list[str] = []
    i = 0
    n = len(command)
    quote: str | None = None
    while i < n:
        ch = command[i]
        if quote:
            if ch == "\\" and quote == '"' and i + 1 < n:
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch in "({":
            if ch == "{" and i > 0 and command[i - 1] == "$":
                i += 1
                continue
            if ch == "(" and i > 0 and command[i - 1] == "$":
                # Command substitutions are handled by _extract_substitutions;
                # this also avoids treating escaped \$(...) as a group.
                i += 1
                continue
            open_ch = ch
            close_ch = ")" if ch == "(" else "}"
            depth = 1
            j = i + 1
            inner_quote: str | None = None
            while j < n and depth > 0:
                c = command[j]
                if inner_quote:
                    if c == "\\" and inner_quote == '"' and j + 1 < n:
                        j += 2
                        continue
                    if c == inner_quote:
                        inner_quote = None
                    j += 1
                    continue
                if c in ("'", '"'):
                    inner_quote = c
                    j += 1
                    continue
                if c == "\\" and j + 1 < n:
                    j += 2
                    continue
                if c == open_ch:
                    depth += 1
                elif c == close_ch:
                    depth -= 1
                j += 1
            if depth == 0:
                inner = command[i + 1 : j - 1]
                if inner.strip():
                    groups.append(inner)
                i = j
                continue
            rest = command[i + 1 :]
            if rest.strip():
                groups.append(rest)
            break
        i += 1
    return groups


def _split_chain(command: str) -> list[list[str]]:
    groups: list[list[str]] = []
    group: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    i = 0
    n = len(command)

    def flush_segment() -> None:
        seg = "".join(buf).strip()
        buf.clear()
        if seg:
            group.append(seg)

    def flush_group() -> None:
        flush_segment()
        if group:
            groups.append(list(group))
            group.clear()

    while i < n:
        ch = command[i]
        if quote:
            if ch == "\\" and quote == '"' and i + 1 < n:
                buf.append(ch)
                buf.append(command[i + 1])
                i += 2
                continue
            buf.append(ch)
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            buf.append(ch)
            buf.append(command[i + 1])
            i += 2
            continue
        if command.startswith("&&", i) or command.startswith("||", i):
            flush_group()
            i += 2
            continue
        if ch in (";", "\n"):
            flush_group()
            i += 1
            continue
        if ch == "|":
            flush_segment()
            if i + 1 < n and command[i + 1] == "&":
                i += 2
            else:
                i += 1
            continue
        if ch == "&":
            prev_ch = command[i - 1] if i > 0 else ""
            next_ch = command[i + 1] if i + 1 < n else ""
            # Preserve redirections such as 2>&1, >&2, and &>file.
            if prev_ch in "<>" or next_ch in "<>":
                buf.append(ch)
                i += 1
                continue
            # A single ampersand separates commands; PowerShell also uses it
            # as an invocation operator, so the following command is inspected.
            flush_group()
            i += 1
            continue
        buf.append(ch)
        i += 1
    flush_group()
    return groups


def _split_segments(command: str) -> list[str]:
    return [segment for group in _split_chain(command) for segment in group]


def _redirect_write_targets(segment: str) -> list[str]:
    targets = []
    for match in REDIRECT_TARGET_RE.finditer(segment):
        target = match.group(1).strip("'\"")
        if target and not target.startswith("&"):
            targets.append(target)
    return targets


def _is_dangerous_delete_target(target: str, cwd: Path, root: Path) -> bool:
    t = _unquote(target)
    if not t:
        return False
    low = t.lower().replace("\\", "/")
    # Treat unresolved shell/PowerShell variables conservatively.
    if re.search(r"\$(?:env:|[A-Za-z_{(0-9])|%[A-Za-z_][A-Za-z0-9_]*%", t, re.IGNORECASE):
        return True
    if low in DANGEROUS_TARGETS:
        return True
    if re.fullmatch(r"[a-z]:/?", low) or re.fullmatch(r"/[a-z]/", low):
        return True
    if low.endswith("/*") and low[:-2] in {"c:", "d:", "/c", "/d", "~", "$home", "${home}", ""}:
        return True

    path = Path(t).expanduser()
    if not path.is_absolute():
        path = cwd / path
    try:
        resolved = path.resolve(strict=False)
    except Exception:
        resolved = Path(os.path.abspath(str(path)))

    try:
        home = Path.home().resolve(strict=False)
    except Exception:
        home = Path.home()
    try:
        root_resolved = root.resolve(strict=False)
    except Exception:
        root_resolved = root

    if resolved == Path(resolved.anchor) or resolved == home or resolved == root_resolved:
        return True
    if ".git" in [part.lower() for part in resolved.parts]:
        return True
    return False


_PS_PATH_PARAM_NAMES = {"path", "literalpath", "filepath", "destination"}


def _ps_path_param_canonical(name: str) -> str | None:
    low = name.lower()
    if low in _PS_PATH_PARAM_NAMES:
        return low
    if len(low) >= 3 and "path".startswith(low):
        return "path"
    if len(low) >= 3 and "literalpath".startswith(low):
        return "literalpath"
    if len(low) >= 4 and "filepath".startswith(low):
        return "filepath"
    if len(low) >= 4 and "destination".startswith(low):
        return "destination"
    return None


def _ps_colon_path_value(raw: str) -> tuple[str, str] | None:
    """Return (canonical parameter name, value) for known PowerShell -Param:Value tokens."""
    if not raw.startswith("-") or ":" not in raw:
        return None
    name, value = raw.split(":", 1)
    canon = _ps_path_param_canonical(name[1:])
    if canon is None:
        return None
    return canon, _unquote(value)


def _parse_delete_command(segment: str) -> tuple[str, bool, list[str]] | None:
    match = re.match(r"(?i)^([a-z][a-z0-9-]*)(?:\.exe)?(?:\s+(.*))?$", segment.strip())
    if not match:
        return None
    name = match.group(1).lower()
    if name not in DELETE_COMMANDS:
        return None
    args = match.group(2) or ""
    tokens = _tokenize(args)
    recursive = False
    targets: list[str] = []
    for token in tokens:
        raw = _unquote(token)
        low = raw.lower()
        if raw.startswith("-"):
            if re.fullmatch(r"(?i)-rec[a-z]*(?::(?:\$true|true|1))?", raw):
                recursive = True
            elif re.fullmatch(r"(?i)-rec[a-z]*:(?:\$false|false|0)", raw) or re.fullmatch(r"(?i)-r(?:e?c?)?:(?:\$false|false|0)", raw):
                pass
            elif low in {"-r", "-recurse", "-rec", "--recursive"}:
                recursive = True
            elif re.fullmatch(r"-[A-Za-z]{1,4}", raw) and "r" in low[1:]:
                recursive = True
            else:
                colon = _ps_colon_path_value(raw)
                if colon is not None:
                    _param, value = colon
                    if value:
                        targets.append(value)
            continue
        if name in {"del", "erase", "rd", "rmdir"} and re.fullmatch(r"/[A-Za-z?]", raw):
            if low == "/s":
                recursive = True
            continue
        targets.append(token)
    return name, recursive, targets


def _check_recursive_delete(segment: str, cwd: Path, root: Path) -> str | None:
    parsed = _parse_delete_command(segment)
    if not parsed:
        return None
    name, recursive, targets = parsed
    if not recursive or not targets:
        return None
    for target in targets:
        if _is_dangerous_delete_target(target, cwd, root):
            clean = _unquote(target)
            return (
                f"Recursive delete via '{name}' of a protected/dangerous or unresolved target "
                f"({clean}) is blocked. Use a specific, literal, non-destructive path or ask the user."
            )
    return None


def _segment_targets(segment: str) -> list[str]:
    tokens = _tokenize(_strip_prefix(segment))
    targets: list[str] = []
    for token in tokens[1:]:
        raw = _unquote(token)
        if raw.startswith("-"):
            continue
        if re.fullmatch(r"/[A-Za-z?]", raw):
            continue
        targets.append(token)
    return targets


def _is_delete_without_target(segment: str) -> bool:
    parsed = _parse_delete_command(_strip_prefix(segment))
    return bool(parsed and parsed[1] and not parsed[2])


def _check_pipeline_destructive(group: list[str], cwd: Path, root: Path) -> str | None:
    if len(group) < 2:
        return None
    for idx in range(1, len(group)):
        seg = group[idx]
        is_delete = _is_delete_without_target(seg)
        xargs_remainder = _xargs_remainder(seg)
        xargs_delete = False
        if xargs_remainder:
            parsed = _parse_delete_command(_strip_prefix(xargs_remainder))
            xargs_delete = bool(parsed and parsed[1])
        if not is_delete and not xargs_delete:
            continue
        for upstream in group[:idx]:
            for target in _segment_targets(upstream):
                if _is_dangerous_delete_target(target, cwd, root):
                    return (
                        "Pipelined recursive delete from a protected/dangerous or unresolved source "
                        "is blocked."
                    )
    return None


def _git_prefix() -> str:
    return r"\bgit(?:\s+(?:-C\s+\S+|-c\s+\S+|--\S+))*\s+"


def _parse_git_invocation(segment: str) -> tuple[str, list[str]] | None:
    tokens = _tokenize(_strip_prefix(segment))
    if not tokens or _command_basename(tokens[0]) != "git":
        return None
    i = 1
    while i < len(tokens):
        tok = _unquote(tokens[i])
        if tok in {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}:
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        return tok.lower(), tokens[i + 1 :]
    return None


def _git_daymark_readonly(subcommand: str, args: list[str]) -> bool:
    """Strict read-only validation for git commands run against DAYMARK."""
    vals = [_unquote(a) for a in args]
    lows = [v.lower() for v in vals]
    if any(
        low.startswith("--output") or low in {"-o", "--ext-diff", "--textconv", "--open-files-in-pager"}
        for low in lows
    ):
        return False

    if subcommand in {
        "status",
        "log",
        "diff",
        "show",
        "grep",
        "rev-parse",
        "ls-files",
        "blame",
        "describe",
        "show-ref",
        "for-each-ref",
        "shortlog",
        "rev-list",
        "name-rev",
        "cat-file",
    }:
        return True

    if subcommand == "branch":
        if not vals:
            return True
        if vals == ["--show-current"]:
            return True
        mutation_flags = {
            "-m",
            "-M",
            "-c",
            "-C",
            "-d",
            "-D",
            "-f",
            "--force",
            "--delete",
            "--move",
            "--copy",
            "--edit-description",
            "-u",
            "--set-upstream-to",
            "--unset-upstream",
            "--track",
            "--no-track",
            "--create-reflog",
            "--recurse-submodules",
        }
        if any(v in mutation_flags for v in vals):
            return False
        list_flags = {"-l", "--list", "-a", "--all", "-r", "--remotes", "-v", "-vv", "--verbose"}
        if not any(v in list_flags for v in vals):
            return False
        allowed_flags = list_flags | {"--show-current"}
        i = 0
        while i < len(vals):
            v = vals[i]
            if v in {"--contains", "--merged", "--no-merged", "--points-at"}:
                if i + 1 >= len(vals):
                    return False
                i += 2
                continue
            if v.startswith(
                ("--format=", "--sort=", "--contains=", "--merged=", "--no-merged=", "--points-at=")
            ):
                i += 1
                continue
            if v.startswith("-"):
                if v in allowed_flags:
                    i += 1
                    continue
                return False
            i += 1
        return True

    if subcommand == "tag":
        if not vals:
            return True
        saw_list = False
        for v in vals:
            if v in {"-l", "--list"}:
                saw_list = True
                continue
            if re.fullmatch(r"-n\d*", v):
                continue
            if v.startswith(("--sort=", "--format=")):
                continue
            if v.startswith("-"):
                return False
            if not saw_list:
                return False
        return True

    if subcommand == "stash":
        return [v.lower() for v in vals] == ["list"]

    if subcommand == "remote":
        if not vals:
            return True
        if vals[0].lower() in {"-v", "--verbose"} and len(vals) == 1:
            return True
        if vals[0].lower() in {"show", "get-url"} and len(vals) >= 2:
            return True
        return False

    if subcommand == "config":
        if not vals:
            return False
        first = vals[0].lower()
        if first in {"-l", "--list"} and len(vals) == 1:
            return True
        if first in {"--get", "--get-all", "--get-regexp"} and len(vals) >= 2:
            return True
        return False

    if subcommand == "symbolic-ref":
        pos = []
        for v in vals:
            if v in {"-q", "--quiet", "--short"}:
                continue
            if v.startswith("-"):
                return False
            pos.append(v)
        return len(pos) == 1

    return False


def _is_readonly_git_segment(segment: str) -> bool:
    parsed = _parse_git_invocation(segment)
    if not parsed:
        return False
    sub, args = parsed
    return _git_daymark_readonly(sub, args)


def _check_git(segment: str) -> str | None:
    parsed = _parse_git_invocation(segment)
    if parsed and parsed[0] == "clean":
        vals = [_unquote(a) for a in parsed[1]]
        opts_before_dd = []
        for v in vals:
            if v == "--":
                break
            opts_before_dd.append(v)
        dry_run = any(
            v == "--dry-run" or (v.startswith("-") and not v.startswith("--") and "n" in v[1:])
            for v in opts_before_dd
        )
        force = any(
            v == "--force" or (v.startswith("-") and not v.startswith("--") and "f" in v[1:])
            for v in opts_before_dd
        )
        if force and not dry_run:
            return "git clean -f removes untracked files and is blocked."
        return None

    prefix = _git_prefix()
    patterns = [
        (prefix + r"reset\s+--hard\b", "git reset --hard discards uncommitted work and is blocked."),
        (
            prefix + r"push\b[^;&|]*(?:\s--force(?:-with-lease)?\b|\s-f(?:\s|$))",
            "Force push is blocked.",
        ),
        (prefix + r"push\b[^;&|]*\s--delete\b", "Deleting remote refs/branches is blocked."),
        (prefix + r"checkout\s+--\s+\.(?:\s|$)", "git checkout -- . discards working tree changes."),
        (
            prefix + r"restore\s+(?!--staged\b)(?:-\S+\s+)*\.(?:\s|$)",
            "git restore . discards working tree changes.",
        ),
        (prefix + r"branch\b[^;&|]*\s-D(?:\s|$)", "git branch -D force-deletes a branch."),
        (prefix + r"stash\s+(?:drop|clear)\b", "Dropping/clearing stashes is blocked."),
        (prefix + r"filter-branch\b", "git filter-branch rewrites history and is blocked."),
        (prefix + r"update-ref\s+-d\b", "Deleting Git refs is blocked."),
        (prefix + r"reflog\s+expire\b", "Expiring the reflog rewrites history and is blocked."),
    ]
    for pattern, reason in patterns:
        if re.search(pattern, segment, re.IGNORECASE):
            return reason
    return None


def _search_pattern_indices(tokens: list[str]) -> set[int]:
    if not tokens:
        return set()
    first = tokens[0].lower()
    if first == "git" and len(tokens) > 1 and tokens[1].lower() == "grep":
        start = 2
    elif first in SEARCH_CMD_NAMES:
        start = 1
    else:
        return set()
    ignore: set[int] = set()
    pattern_seen = False
    value_flags = {
        "-a",
        "-b",
        "-c",
        "-m",
        "-d",
        "-D",
        "-j",
        "--after-context",
        "--before-context",
        "--context",
        "--max-count",
        "--color",
        "--colour",
        "--binary-files",
        "--label",
        "--threads",
        "--device",
    }
    pattern_flags = {"-e", "--regexp", "-pattern"}
    i = start
    while i < len(tokens):
        tok = tokens[i]
        low = tok.lower()
        if tok == "--":
            i += 1
            if not pattern_seen and i < len(tokens):
                ignore.add(i)
                pattern_seen = True
                i += 1
            continue
        if low in pattern_flags:
            if i + 1 < len(tokens):
                ignore.add(i + 1)
                pattern_seen = True
            i += 2
            continue
        if low.startswith("--regexp="):
            pattern_seen = True
            i += 1
            continue
        if low in value_flags:
            i += 2
            continue
        if low.startswith("-") and low != "-":
            i += 1
            continue
        if not pattern_seen:
            ignore.add(i)
            pattern_seen = True
        break
    return ignore


def _secret_candidates(segment: str) -> list[str]:
    tokens = _tokenize(segment)
    ignore = _search_pattern_indices(tokens)
    candidates: list[str] = []
    for idx, token in enumerate(tokens):
        if idx in ignore:
            continue
        values = [token]
        if "=" in token:
            values.append(token.split("=", 1)[1])
        if ":" in token and not token.lower().startswith(("http://", "https://")):
            values.append(token.split(":", 1)[1])
        for value in values:
            raw = _unquote(value).lstrip("<>")
            if raw:
                candidates.append(raw)
    return candidates


def _secret_matches_in_segment(segment: str) -> list[tuple[str, str]]:
    matches: list[tuple[str, str]] = []
    for raw in _secret_candidates(segment):
        reason = secret_path_match(raw)
        if reason:
            name = raw.replace("\\", "/").rsplit("/", 1)[-1]
            matches.append((name, reason))
    return matches


def _secret_names_in_segment(segment: str) -> list[str]:
    return [name for name, _reason in _secret_matches_in_segment(segment)]


def _check_secret_access(segment: str) -> str | None:
    # Redirection into a secret file (e.g. `echo x > ~/.ssh/authorized_keys`).
    for target in _redirect_write_targets(segment):
        reason = secret_path_match(target)
        if reason:
            return (
                f"Command redirects output into secret path ({reason}). Use .env.example "
                "placeholders or ask the user to manage secrets directly."
            )

    matches = _secret_matches_in_segment(segment)
    if matches:
        names = [name for name, _reason in matches]
        if set(names) == {".env"} and TEMPLATE_COPY_RE.match(segment):
            return None
        if _is_secret_access_command(segment):
            name, reason = matches[0]
            return (
                f"Command appears to access secret file '{name}' ({reason}). Use .env.example "
                "placeholders or ask the user to handle secrets directly."
            )

    # Interpreter inline code that reads/writes a secret file.
    if INTERPRETER_RE.search(segment) and INTERPRETER_FILE_ACCESS_RE.search(segment):
        for raw in _secret_candidates(segment):
            reason = secret_path_match(raw)
            if reason:
                name = raw.replace("\\", "/").rsplit("/", 1)[-1]
                return (
                    f"Interpreter command appears to read or write secret file '{name}' ({reason}). "
                    "Secrets must not be accessed by the agent."
                )
        for match in SECRET_MENTION_RE.finditer(segment):
            name = match.group(0).replace("\\", "/").rsplit("/", 1)[-1]
            if is_secret_filename(name):
                return (
                    f"Interpreter command appears to read or write secret file '{name}'. "
                    "Secrets must not be accessed by the agent."
                )
    return None


def _first_command_basename(segment: str) -> str:
    toks = _tokenize(_strip_prefix(segment))
    while toks:
        base = _command_basename(toks[0])
        if base in {"sudo", "runas"}:
            toks = toks[1:]
            while toks and _unquote(toks[0]).startswith("-"):
                toks = toks[1:]
            toks = _tokenize(_strip_prefix(" ".join(toks)))
            continue
        return base
    return ""


def _check_remote_pipe(command: str) -> str | None:
    remote_fetch = {"curl", "wget", "iwr", "irm", "invoke-webrequest", "invoke-restmethod"}
    execution_targets = {
        "sh",
        "bash",
        "zsh",
        "dash",
        "ksh",
        "ash",
        "fish",
        "pwsh",
        "powershell",
        "cmd",
        "iex",
        "invoke-expression",
        "python",
        "py",
        "node",
        "perl",
        "ruby",
        "php",
    }

    def is_exec_target(base: str) -> bool:
        return (
            base in execution_targets
            or base.startswith("python")
            or base.startswith("node")
            or base == "py"
        )

    for group in _split_chain(command):
        if len(group) < 2:
            continue
        for idx, seg in enumerate(group):
            toks = _tokenize(_strip_prefix(seg))
            if not toks or _command_basename(toks[0]) not in remote_fetch:
                continue
            urls = [u.rstrip("'\";,)") for u in URL_RE.findall(seg)]
            loopback = bool(urls) and all(LOOPBACK_URL_RE.match(u) for u in urls)
            for downstream in group[idx + 1 :]:
                target = _first_command_basename(downstream)
                if not target or not is_exec_target(target):
                    continue
                if target.startswith("python") or target in {"python", "py"}:
                    if loopback:
                        continue
                return "Piping remote content into a shell/interpreter is blocked."
    if REMOTE_IEX_RE.search(command):
        return "Invoking remote content as code is blocked."
    return None


def _path_in_daymark(raw: str, base: Path, root: Path) -> bool:
    text = _unquote(raw).strip()
    if not text:
        return False
    if re.search(r"(?i)\$(?:env:|[A-Za-z_{(0-9])|%[A-Za-z_][A-Za-z0-9_]*%", text):
        # Unresolved target variables are conservatively treated as touching DAYMARK.
        return True
    daymark_dir = normalize_path(str(root.parent / "daymark"))
    try:
        target = normalize_path(text, base)
    except Exception:
        return True
    return is_within(target, daymark_dir)


def _resolves_in_daymark(raw: str, base: Path, root: Path) -> bool:
    text = _unquote(raw).strip()
    if not text:
        return False
    if re.search(r"(?i)\$(?:env:|[A-Za-z_{(0-9])|%[A-Za-z_][A-Za-z0-9_]*%", text):
        return False
    daymark_dir = normalize_path(str(root.parent / "daymark"))
    try:
        target = normalize_path(text, base)
    except Exception:
        return False
    return is_within(target, daymark_dir)


def _resolve_cd_cwd(segment: str, current_cwd: Path, root: Path) -> Path | None:
    tokens = _tokenize(_strip_prefix(segment))
    if not tokens:
        return current_cwd
    target: str | None = None
    i = 1
    while i < len(tokens):
        raw = _unquote(tokens[i])
        low = raw.lower()
        if low in {"-path", "-literalpath"} and i + 1 < len(tokens):
            target = _unquote(tokens[i + 1])
            break
        if low in {"/d", "-d", "--"}:
            i += 1
            continue
        if raw.startswith("-") and raw != "-":
            i += 1
            continue
        target = raw
        break
    if target is None:
        try:
            return normalize_path(str(Path.home()), current_cwd)
        except Exception:
            return current_cwd
    if target == "-":
        return None
    try:
        return normalize_path(target, current_cwd)
    except Exception:
        return None


def _cd_enters_daymark(segment: str, cd_daymark: bool, cwd: Path, root: Path) -> bool:
    daymark_dir = normalize_path(str(root.parent / "daymark"))
    base = daymark_dir if cd_daymark else cwd
    new_cwd = _resolve_cd_cwd(segment, base, root)
    if new_cwd is None:
        return cd_daymark
    return is_within(new_cwd, daymark_dir)


def _parse_copy_move(segment: str) -> tuple[str, bool, list[str], str | None] | None:
    tokens = _tokenize(_strip_prefix(segment))
    if not tokens:
        return None
    cmd = _command_basename(tokens[0])
    copy_cmds = {"cp", "copy", "copy-item", "xcopy", "robocopy", "rsync", "scp"}
    move_cmds = {"mv", "move", "move-item", "ren", "rename-item"}
    if cmd not in copy_cmds | move_cmds:
        return None
    is_move = cmd in move_cmds
    positional: list[str] = []
    explicit_sources: list[str] = []
    dest: str | None = None
    value_opts = {
        "-destination",
        "-path",
        "-literalpath",
        "-filter",
        "-include",
        "-exclude",
        "-credential",
        "-tosession",
        "-fromsession",
        "-target-directory",
        "--target-directory",
        "-s",
        "--suffix",
    }
    i = 1
    while i < len(tokens):
        raw = _unquote(tokens[i])
        low = raw.lower()
        if raw == "--":
            i += 1
            while i < len(tokens):
                positional.append(_unquote(tokens[i]))
                i += 1
            break
        if low.startswith("--target-directory="):
            dest = raw.split("=", 1)[1]
            i += 1
            continue
        if low in {"-destination", "-t", "--target-directory"}:
            if i + 1 < len(tokens):
                dest = _unquote(tokens[i + 1])
            i += 2
            continue
        if low in {"-path", "-literalpath"}:
            if i + 1 < len(tokens):
                explicit_sources.append(_unquote(tokens[i + 1]))
            i += 2
            continue
        colon = _ps_colon_path_value(raw)
        if colon is not None:
            param, value = colon
            if value:
                if param == "destination":
                    dest = value
                else:
                    explicit_sources.append(value)
            i += 1
            continue
        if raw.startswith("-") and raw != "-":
            option_name = raw.lstrip("-")
            canon = _ps_path_param_canonical(option_name)
            if canon is not None and i + 1 < len(tokens):
                value = _unquote(tokens[i + 1])
                if canon == "destination":
                    dest = value
                else:
                    explicit_sources.append(value)
                i += 2
                continue
        if low in value_opts:
            i += 2
            continue
        if raw.startswith("-") and raw != "-":
            i += 1
            continue
        positional.append(raw)
        i += 1
    if dest is None and positional:
        dest = positional[-1]
        positional = positional[:-1]
    sources = positional + explicit_sources
    return cmd, is_move, sources, dest


def _copy_move_daymark(segment: str, base: Path, root: Path) -> tuple[bool, bool]:
    """Return (handled, mutates_daymark) for copy/move commands."""
    parsed = _parse_copy_move(segment)
    if not parsed:
        return False, False
    _cmd, is_move, sources, dest = parsed
    daymark_dir = normalize_path(str(root.parent / "daymark"))
    dest_in_dm = dest is not None and _resolves_in_daymark(dest, base, root)
    source_in_dm = any(_resolves_in_daymark(src, base, root) for src in sources)
    if is_move:
        return True, dest_in_dm or source_in_dm
    return True, dest_in_dm


def _git_context_paths(segment: str, base: Path | None = None) -> list[str]:
    tokens = _tokenize(_strip_prefix(segment))
    if not tokens or _command_basename(tokens[0]) != "git":
        return []
    paths: list[str] = []
    i = 1
    while i < len(tokens):
        raw = _unquote(tokens[i])
        low = raw.lower()
        if raw == "--":
            break
        if low == "-c":
            if i + 1 < len(tokens):
                paths.append(_unquote(tokens[i + 1]))
            i += 2
            continue
        if low in {"--git-dir", "--work-tree"}:
            if "=" in raw:
                paths.append(raw.split("=", 1)[1])
            elif i + 1 < len(tokens):
                paths.append(_unquote(tokens[i + 1]))
            i += 2
            continue
        if low.startswith(("--git-dir=", "--work-tree=")):
            paths.append(raw.split("=", 1)[1])
            i += 1
            continue
        if low in {"--namespace", "--config-env"}:
            i += 2
            continue
        if raw.startswith("-"):
            i += 1
            continue
        break
    return paths


def _relative_daymark_reference(segment: str, base: Path, root: Path) -> bool:
    daymark_dir = normalize_path(str(root.parent / "daymark"))
    pattern = re.compile(r"(?i)(?<![A-Za-z0-9_.-])(?:\.{1,2}[\\/])?daymark(?:[\\/][^\s'\"`;&|()]*)?")
    for match in pattern.finditer(segment):
        candidate = match.group(0).strip().strip("'\"")
        if not candidate:
            continue
        try:
            target = normalize_path(candidate, base)
        except Exception:
            continue
        if is_within(target, daymark_dir):
            return True
    return False


def _check_daymark_mutation(command: str, cwd: Path, root: Path) -> str | None:
    message = (
        "Modifying the DAYMARK repository is prohibited. Only read-only inspection is "
        "allowed, and JARVIS must never modify DAYMARK."
    )
    segments = _split_segments(command)
    effective_cwd = cwd
    daymark_dir = normalize_path(str(root.parent / "daymark"))
    for segment in segments:
        seg = _strip_prefix(segment)
        if not seg:
            continue
        if re.match(r"(?i)^(?:cd|chdir|set-location|sl|pushd)\b", seg):
            new_cwd = _resolve_cd_cwd(seg, effective_cwd, root)
            if new_cwd is not None:
                effective_cwd = new_cwd
            continue

        copy_handled, copy_mutates = _copy_move_daymark(seg, effective_cwd, root)
        if copy_handled:
            if copy_mutates:
                return message
            continue

        redirect_targets = _redirect_write_targets(seg)
        redirect_in_dm = any(
            _resolves_in_daymark(t, effective_cwd, root) for t in redirect_targets
        )
        if redirect_in_dm:
            return message

        git_paths = _git_context_paths(seg, effective_cwd)
        git_path_in_dm = any(_resolves_in_daymark(p, effective_cwd, root) for p in git_paths)

        tokens = _tokenize(seg)
        token_path_in_dm = False
        for token in tokens[1:]:
            raw = _unquote(token)
            if raw.startswith("-"):
                continue
            if _resolves_in_daymark(raw, effective_cwd, root):
                token_path_in_dm = True
                break

        has_context = (
            is_within(effective_cwd, daymark_dir)
            or bool(DAYMARK_PATH_RE.search(seg))
            or _relative_daymark_reference(seg, effective_cwd, root)
            or redirect_in_dm
            or git_path_in_dm
            or token_path_in_dm
        )
        if not has_context:
            continue
        if SEARCH_CMD_RE.match(seg):
            continue
        parsed_git = _parse_git_invocation(seg)
        if parsed_git:
            sub, args = parsed_git
            if _git_daymark_readonly(sub, args):
                continue
            return message
        if tokens and _command_basename(tokens[0]) == "git":
            return message
        if DAYMARK_SHELL_WRITE_RE.search(seg):
            return message
        if INTERPRETER_RE.search(seg) and DAYMARK_INTERPRETER_WRITE_RE.search(seg):
            return message
    return None


def _is_dangerous_find_target(target: str, cwd: Path, root: Path) -> bool:
    low = _unquote(target).lower().replace("\\", "/")
    if low in {".", "./"}:
        return False
    return _is_dangerous_delete_target(target, cwd, root)


def _inner_command_is_destructive(
    inner_text: str, cwd: Path, root: Path, depth: int
) -> bool:
    if depth > MAX_RECURSION_DEPTH + 2:
        return True
    stripped = _strip_prefix(inner_text)
    if not stripped:
        return False
    if _parse_delete_command(stripped):
        return True
    if _evaluate_text(stripped.replace("{}", "/"), cwd, root, depth + 1):
        return True
    wrapper_handled, inner = _parse_shell_wrapper(stripped)
    if wrapper_handled:
        if inner and _inner_command_is_destructive(inner, cwd, root, depth + 1):
            return True
    tokens = _tokenize(stripped)
    if tokens:
        base = _command_basename(tokens[0])
        if base in {"eval", "invoke-expression", "iex"}:
            rest = " ".join(_unquote(t) for t in tokens[1:]).strip()
            if rest and _inner_command_is_destructive(rest, cwd, root, depth + 1):
                return True
        if base == "xargs":
            remainder = _xargs_remainder(stripped)
            if remainder and _inner_command_is_destructive(remainder, cwd, root, depth + 1):
                return True
    segments = _split_segments(stripped)
    if len(segments) > 1:
        for segment in segments:
            if _inner_command_is_destructive(segment, cwd, root, depth + 1):
                return True
    return False


def _check_find_delete(
    segment: str, cwd: Path, root: Path, depth: int = 0
) -> str | None:
    match = FIND_RE.match(segment)
    if not match:
        return None
    args = match.group(1) or ""
    tokens = _tokenize(args)
    value_predicates = {
        "-name", "-iname", "-path", "-ipath", "-wholename", "-regex", "-iregex",
        "-type", "-mtime", "-mmin", "-size", "-newer", "-user", "-group", "-perm",
        "-printf", "-fprintf", "-maxdepth", "-mindepth", "-inum", "-links", "-uid",
        "-gid", "-lname", "-ilname", "-samefile", "-regextype", "-used", "-amin",
        "-atime", "-cmin", "-ctime",
    }
    safe_filters = {
        "-name", "-iname", "-path", "-ipath", "-wholename", "-regex", "-iregex",
        "-type", "-mtime", "-mmin", "-size", "-newer", "-user", "-perm",
    }
    actions = {"-exec", "-execdir", "-ok", "-okdir"}
    paths: list[str] = []
    predicate_started = False
    delete_idx: int | None = None
    filters_before: set[str] = set()
    unsafe_before = False
    i = 0
    while i < len(tokens):
        raw = _unquote(tokens[i])
        low = raw.lower()
        if not predicate_started and not (raw.startswith("-") or raw in {"(", "!", "\\("}):
            paths.append(tokens[i])
            i += 1
            continue
        predicate_started = True
        if low in actions:
            action_name = low
            j = i + 1
            inner_tokens: list[str] = []
            terminated = False
            while j < len(tokens):
                term = _unquote(tokens[j])
                if term in {";", "+", "\\;"}:
                    terminated = True
                    break
                inner_tokens.append(tokens[j])
                j += 1
            if not inner_tokens:
                return f"find {action_name} missing an action command and is blocked conservatively."
            if not terminated:
                return (
                    f"find {action_name} action without a ;/+ terminator is blocked conservatively."
                )
            if _inner_command_is_destructive(" ".join(inner_tokens), cwd, root, depth):
                return (
                    f"find {action_name} executes a destructive command and is blocked."
                )
            i = j + 1
            continue
        if raw in {"(", "\\(", "!"}:
            if raw == "!":
                unsafe_before = True
                filters_before.clear()
            i += 1
            continue
        if raw in {")", "\\)", "\\"}:
            i += 1
            continue
        if low in {"-o", "-or", "-not", "-a", "-and"}:
            if low in {"-o", "-or", "-not"}:
                unsafe_before = True
                filters_before.clear()
            i += 1
            continue
        if low == "-delete":
            if delete_idx is None:
                delete_idx = i
            i += 1
            continue
        if low in value_predicates:
            if delete_idx is None and low in safe_filters and not unsafe_before:
                filters_before.add(low)
            i += 2
            continue
        if low in safe_filters:
            if delete_idx is None and not unsafe_before:
                filters_before.add(low)
        i += 1
    if delete_idx is None:
        return None
    if not paths:
        paths = ["."]
    for path in paths:
        if _is_dangerous_find_target(path, cwd, root):
            return "find -delete on a protected/dangerous or unresolved path is blocked."
    if unsafe_before:
        return (
            "find -delete after OR/negation/grouping is unsafe and is blocked; "
            "use a clearly narrowed expression before -delete."
        )
    if not filters_before:
        return (
            "find -delete requires a narrowing filter (for example -name/-path/-type) "
            "before -delete; filters after -delete do not protect earlier deletion."
        )
    return None


_PS_VALUE_OPTS = {
    "-executionpolicy",
    "-windowstyle",
    "-inputformat",
    "-outputformat",
    "-configurationname",
    "-workingdirectory",
    "-version",
    "-psconsolefile",
    "-custompipename",
    "-settingsfile",
    "-encodedcommand",
    "-file",
    "-args",
}
_PS_FLAG_OPTS = {
    "-noprofile",
    "-nologo",
    "-noninteractive",
    "-noexit",
    "-mta",
    "-sta",
    "-login",
    "-help",
    "-?",
}
_PS_ALIASES = {
    "-e": "-encodedcommand",
    "-ec": "-encodedcommand",
    "-ep": "-executionpolicy",
    "-ex": "-executionpolicy",
    "-w": "-windowstyle",
    "-if": "-inputformat",
    "-of": "-outputformat",
    "-v": "-version",
    "-ps": "-psconsolefile",
    "-wd": "-workingdirectory",
    "-f": "-file",
    "-nop": "-noprofile",
}


def _ps_resolve_option(low: str) -> str | None:
    if low in {"-command", "-c"}:
        return "-command"
    if low in _PS_VALUE_OPTS or low in _PS_FLAG_OPTS:
        return low
    if low in _PS_ALIASES:
        return _PS_ALIASES[low]
    if low.startswith("-") and len(low) >= 3:
        all_opts = _PS_VALUE_OPTS | _PS_FLAG_OPTS | {"-command"}
        candidates = [opt for opt in all_opts if opt.startswith(low)]
        if len(candidates) == 1:
            return candidates[0]
    return None


def _parse_shell_wrapper(segment: str) -> tuple[bool, str | None]:
    """Parse shell interpreter invocations that execute inline command text."""
    tokens = _tokenize(segment)
    if not tokens:
        return False, None
    cmd = _command_basename(tokens[0])
    rest = tokens[1:]

    if cmd in {"bash", "sh", "zsh", "dash", "ksh", "ash", "fish"}:
        saw_c = False
        i = 0
        while i < len(rest):
            tok = _unquote(rest[i])
            if tok == "--":
                i += 1
                break
            if tok.startswith("--"):
                name = tok.split("=", 1)[0].lower()
                if "=" not in tok and name in {"--rcfile", "--init-file"}:
                    i += 2
                else:
                    i += 1
                continue
            if tok.startswith("-") or tok.startswith("+"):
                chars = tok[1:]
                consume_next = False
                for idx, ch in enumerate(chars):
                    low_ch = ch.lower()
                    if low_ch == "c" and tok.startswith("-"):
                        saw_c = True
                    if low_ch in {"o", "O"} and idx == len(chars) - 1:
                        consume_next = True
                i += 2 if consume_next else 1
                continue
            break
        if saw_c and i < len(rest):
            return True, _unquote(rest[i]).strip()
        return True, None

    if cmd == "cmd":
        i = 0
        while i < len(rest):
            tok = _unquote(rest[i])
            if tok.lower() in {"/c", "/k"}:
                inner = " ".join(_unquote(t) for t in rest[i + 1 :]).strip()
                return True, inner or None
            if tok.startswith("/"):
                i += 1
                continue
            break
        return True, None

    if cmd in {"powershell", "pwsh"}:
        i = 0
        while i < len(rest):
            tok = _unquote(rest[i]).strip()
            low = tok.lower()
            if low == "--":
                i += 1
                if i < len(rest):
                    inner = " ".join(_unquote(t) for t in rest[i:]).strip()
                    return True, inner or None
                return True, None
            if tok.startswith("-"):
                resolved = _ps_resolve_option(low)
                if resolved == "-command":
                    inner = " ".join(_unquote(t) for t in rest[i + 1 :]).strip()
                    return True, inner or None
                if resolved in _PS_VALUE_OPTS:
                    # Skip the option value (including encoded commands, which
                    # remain a documented limitation and are not decoded here).
                    i += 2 if i + 1 < len(rest) else 1
                    continue
                if resolved in _PS_FLAG_OPTS:
                    i += 1
                    continue
                # Unknown/ambiguous option: skip it but keep inspecting; any
                # following non-option text is treated as potential command text.
                i += 1
                continue
            # PowerShell positional command text (e.g. -Command omitted).
            inner = " ".join(_unquote(t) for t in rest[i:]).strip()
            return True, inner or None
        return True, None

    return False, None


def _xargs_remainder(segment: str) -> str | None:
    tokens = _tokenize(segment)
    if not tokens or _command_basename(tokens[0]) != "xargs":
        return None
    i = 1
    while i < len(tokens):
        tok = _unquote(tokens[i])
        if tok in {"-I", "-n", "-P", "-L", "-s", "-d", "-E", "-a", "-i"}:
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        break
    return " ".join(tokens[i:]) if i < len(tokens) else ""


def _check_wrapper_and_nested(segment: str, cwd: Path, root: Path, depth: int) -> tuple[bool, str | None]:
    wrapper_handled, inner = _parse_shell_wrapper(segment)
    if wrapper_handled:
        if not inner:
            return True, None
        return True, _evaluate_text(inner, cwd, root, depth + 1)

    tokens = _tokenize(segment)
    if tokens:
        cmd = _command_basename(tokens[0])
        if cmd in {"eval", "invoke-expression", "iex"}:
            inner = " ".join(_unquote(t) for t in tokens[1:]).strip()
            if not inner:
                return True, None
            return True, _evaluate_text(inner, cwd, root, depth + 1)
        if cmd == "xargs":
            remainder = _xargs_remainder(segment)
            if remainder:
                return True, _evaluate_text(remainder, cwd, root, depth + 1)
            return True, None
    return False, None


SECRET_COMMAND_BASENAMES = {
    "cat", "type", "head", "tail", "less", "more", "get-content", "gc",
    "ls", "dir", "get-childitem", "gci", "tree", "find", "select-string", "sls", "import-csv", "grep", "egrep", "fgrep", "rg", "awk",
    "sed", "strings", "xxd", "hexdump", "base64", "od", "source", "jq", "sort",
    "tar", "zip", "unzip", "gzip", "gunzip", "bzip2", "xz", "zcat", "nl", "cut",
    "paste", "diff", "cmp", "cp", "copy", "copy-item", "mv", "move", "move-item",
    "tee", "scp", "rsync", "dd", "rm", "del", "erase", "rd", "rmdir",
    "remove-item", "ri", "set-content", "add-content", "out-file", "curl",
    "wget", "invoke-webrequest", "iwr", "irm", "python", "python3", "py", "node",
    "perl", "ruby", "php",
}


def _protected_write_reason(segment: str, cwd: Path, root: Path) -> str | None:
    for target in _redirect_write_targets(segment):
        rel = protected_path_match(target, cwd, root)
        if rel:
            return (
                f"Modifying protected reference artifact or agent guardrail file '{rel}' "
                "is blocked. Maintainers must update it through a reviewed human-controlled "
                "maintenance procedure and re-run the verification suite."
            )
    parsed_copy = _parse_copy_move(segment)
    if parsed_copy:
        _cmd, is_move, sources, dest = parsed_copy
        if dest:
            rel = protected_path_match(_unquote(dest), cwd, root)
            if rel:
                return f"Copying/moving into protected file '{rel}' is blocked."
            for src in sources:
                src_clean = _unquote(src).rstrip("/\\")
                if not src_clean:
                    continue
                name = re.split(r"[\\/]", src_clean)[-1]
                if not name or any(ch in name for ch in "*?["):
                    continue
                candidate = str(Path(_unquote(dest)) / name)
                rel = protected_path_match(candidate, cwd, root)
                if rel:
                    return (
                        f"Copying/moving into protected file '{rel}' via directory "
                        "destination is blocked."
                    )
        if is_move:
            for src in sources:
                rel = protected_path_match(_unquote(src), cwd, root)
                if rel:
                    return f"Moving protected file '{rel}' is blocked."
    parsed_delete = _parse_delete_command(_strip_prefix(segment))
    if parsed_delete:
        name, _recursive, targets = parsed_delete
        for target in targets:
            clean_target = _unquote(target)
            rel = protected_path_match(clean_target, cwd, root) or protected_path_or_ancestor_match(
                clean_target, cwd, root
            )
            if rel:
                return f"Deleting protected file '{rel}' via '{name}' is blocked."
    tokens = _tokenize(_strip_prefix(segment))
    if not tokens:
        return None
    cmd = _command_basename(tokens[0])
    write_cmds = {
        "set-content", "add-content", "out-file", "clear-content", "tee-object",
        "tee", "touch", "truncate", "new-item", "set-item",
    }
    if cmd in write_cmds:
        path_opts = {"-path", "-literalpath", "-filepath"}
        skip_value_opts = {
            "-value", "-encoding", "-stream", "-width", "-inputobject",
            "-itemtype", "-type", "-filter", "-include", "-exclude",
        }
        targets: list[str] = []
        i = 1
        while i < len(tokens):
            raw = _unquote(tokens[i])
            low = raw.lower()
            if raw == "--":
                i += 1
                continue
            colon = _ps_colon_path_value(raw)
            if colon is not None:
                _param, value = colon
                if value:
                    targets.append(value)
                i += 1
                continue
            if low in path_opts and i + 1 < len(tokens):
                targets.append(_unquote(tokens[i + 1]))
                i += 2
                continue
            if raw.startswith("-") and raw != "-":
                option_name = raw.lstrip("-")
                canon = _ps_path_param_canonical(option_name)
                if canon is not None and i + 1 < len(tokens):
                    targets.append(_unquote(tokens[i + 1]))
                    i += 2
                    continue
            if low in skip_value_opts:
                i += 2
                continue
            if raw.startswith("-"):
                i += 1
                continue
            targets.append(raw)
            i += 1
        for target in targets:
            rel = protected_path_match(target, cwd, root)
            if rel:
                return f"Modifying protected file '{rel}' via '{cmd}' is blocked."
    if cmd == "dd":
        for tok in tokens[1:]:
            raw = _unquote(tok)
            if raw.lower().startswith("of="):
                rel = protected_path_match(raw.split("=", 1)[1], cwd, root)
                if rel:
                    return f"Writing protected file '{rel}' via dd is blocked."
    if cmd in {"sed", "perl"}:
        in_place = any(
            _unquote(t).lower() == "-i"
            or _unquote(t).lower().startswith("-i")
            or _unquote(t).lower().startswith("--in-place")
            for t in tokens[1:]
        )
        if in_place:
            for tok in tokens[1:]:
                raw = _unquote(tok)
                if raw.startswith("-"):
                    continue
                rel = protected_path_match(raw, cwd, root)
                if rel:
                    return f"In-place editing protected file '{rel}' is blocked."
    return None


def _is_secret_access_command(segment: str) -> bool:
    if SECRET_ACCESS_RE.search(segment):
        return True
    tokens = _tokenize(_strip_prefix(segment))
    if not tokens:
        return False
    base = _command_basename(tokens[0])
    return base in SECRET_COMMAND_BASENAMES or base.startswith(("python", "node"))


def _check_segment(segment: str, cwd: Path, root: Path, depth: int = 0) -> str | None:
    if depth > MAX_RECURSION_DEPTH:
        return (
            f"Nested command recursion depth exceeds the limit ({MAX_RECURSION_DEPTH}); "
            "refusing to evaluate an ambiguous command."
        )
    seg = _strip_prefix(segment)
    if not seg:
        return None

    reason = _protected_write_reason(seg, cwd, root)
    if reason:
        return reason

    handled, reason = _check_wrapper_and_nested(seg, cwd, root, depth)
    if handled:
        return reason

    reason = _check_secret_access(seg)
    if reason:
        return reason

    for pattern, reason in SYSTEM_PATTERNS:
        if pattern.search(seg):
            return reason

    reason = _check_find_delete(seg, cwd, root, depth)
    if reason:
        return reason

    if SEARCH_CMD_RE.match(seg):
        return None

    for pattern, reason in DB_DOCKER_PATTERNS:
        if pattern.search(seg):
            return reason

    reason = _check_recursive_delete(seg, cwd, root)
    if reason:
        return reason

    reason = _check_git(seg)
    if reason:
        return reason

    return None


def _evaluate_text(command: str, cwd: Path, root: Path, depth: int = 0) -> str | None:
    if depth > MAX_RECURSION_DEPTH:
        return (
            f"Nested command recursion depth exceeds the limit ({MAX_RECURSION_DEPTH}); "
            "refusing to evaluate an ambiguous command."
        )
    if not isinstance(command, str) or not command.strip():
        return None
    cleaned = _strip_heredocs(_strip_herestrings(command))

    for sub in _extract_substitutions(cleaned):
        if sub.strip():
            reason = _evaluate_text(sub, cwd, root, depth + 1)
            if reason:
                return reason

    for group_expr in _extract_group_expressions(cleaned):
        reason = _evaluate_text(group_expr, cwd, root, depth + 1)
        if reason:
            return reason

    reason = _check_remote_pipe(cleaned)
    if reason:
        return reason

    reason = _check_daymark_mutation(cleaned, cwd, root)
    if reason:
        return reason

    effective_cwd = cwd
    for group in _split_chain(cleaned):
        reason = _check_pipeline_destructive(group, effective_cwd, root)
        if reason:
            return reason
        for segment in group:
            preview = _strip_prefix(segment)
            if re.match(r"(?i)^(?:cd|chdir|set-location|sl|pushd)\b", preview):
                new_cwd = _resolve_cd_cwd(preview, effective_cwd, root)
                if new_cwd is not None:
                    effective_cwd = new_cwd
            reason = _check_segment(segment, effective_cwd, root, depth)
            if reason:
                return reason
    return None


def evaluate(command: str, cwd: Path, root: Path) -> str | None:
    """Return a denial reason, or None when the command is allowed."""
    return _evaluate_text(command, cwd, root, 0)


def main() -> int:
    try:
        data = read_hook_input(strict=True)
    except HookInputError as exc:
        sys.stderr.write(f"guard_bash: invalid hook input: {exc}\n")
        return deny_malformed(
            "guard_bash invalid hook input; denying conservatively."
        )
    tool_name = data.get("tool_name")
    if not isinstance(tool_name, str) or not tool_name.strip():
        return deny_malformed(
            "guard_bash hook input missing tool_name; denying conservatively."
        )
    if tool_name not in {"Bash", "PowerShell"}:
        return 0
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        return deny_malformed(
            "guard_bash hook input missing tool_input object; denying conservatively."
        )
    for key in ("command", "script"):
        if key in tool_input and tool_input[key] is not None and not isinstance(tool_input[key], str):
            return deny_malformed(
                f"guard_bash hook input has invalid {key} type; denying conservatively."
            )
    command = tool_input.get("command")
    if command is None:
        command = tool_input.get("script")
    if not isinstance(command, str) or not command.strip():
        return deny_malformed(
            "guard_bash hook input missing command/script; denying conservatively."
        )

    root = project_root()
    cwd_raw = data.get("cwd")
    try:
        cwd = Path(cwd_raw) if isinstance(cwd_raw, str) and cwd_raw else root
    except Exception:
        cwd = root

    try:
        reason = evaluate(command, cwd, root)
    except Exception as exc:  # Exit 1: settings onFailure=block makes this fail closed.
        sys.stderr.write(f"guard_bash error: {exc}\n")
        return 1
    if reason:
        return deny_pre_tool(reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
