#!/usr/bin/env python3
"""Validate the JARVIS Phase 0 workspace structure.

Checks required files, skill/agent frontmatter and sections, rules, hook settings,
and placeholder hygiene in .env.example. Standard library only, offline.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SKILLS = [
    "project-context",
    "repository-foundation",
    "architecture-and-adr",
    "python-fastapi",
    "react-typescript",
    "ai-provider-ollama",
    "agent-runtime-safety",
    "security-privacy-review",
    "testing-verification",
    "daymark-integration",
    "documentation-maintenance",
    "git-workflow-review",
]
AGENTS = [
    "software-architect",
    "security-reviewer",
    "test-quality-reviewer",
    "documentation-reviewer",
]
RULES = [
    "documentation.md",
    "python-backend.md",
    "typescript-frontend.md",
    "security.md",
    "testing.md",
    "git-and-change-management.md",
]
SKILL_HEADINGS = [
    "When to use",
    "Required documents to read",
    "Workflow",
    "Constraints and safety rules",
    "Verification checklist",
    "Expected deliverables",
]
REQUIRED_DOCS = [
    "docs/README.md",
    "docs/PRODUCT_SPEC.md",
    "docs/PRD.md",
    "docs/FEATURE_SPECIFICATIONS.md",
    "docs/ARCHITECTURE.md",
    "docs/COMPONENT_BOUNDARIES.md",
    "docs/DATA_ARCHITECTURE.md",
    "docs/API_CONVENTIONS.md",
    "docs/TECH_STACK.md",
    "docs/SECURITY_AND_PRIVACY.md",
    "docs/THREAT_MODEL.md",
    "docs/DAYMARK_INTEGRATION.md",
    "docs/DAYMARK_DISCOVERY_REPORT.md",
    "docs/REPOSITORY_STRUCTURE.md",
    "docs/IMPLEMENTATION_ROADMAP.md",
    "docs/DEVELOPMENT_WORKFLOW.md",
    "docs/TESTING_STRATEGY.md",
    "docs/RELEASE_STRATEGY.md",
    "docs/DECISIONS.md",
    "docs/ENVIRONMENT_REPORT.md",
    "docs/AGENT_WORKSPACE.md",
    "docs/BASELINE_REVIEW.md",
]
REQUIRED_ROOT = [
    "README.md",
    "AGENTS.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CHANGELOG.md",
    ".gitignore",
    ".env.example",
    ".claude/settings.json",
    ".claude/hooks/_hook_common.py",
    ".claude/hooks/guard_bash.py",
    ".claude/hooks/guard_file_write.py",
    ".claude/hooks/guard_secret_read.py",
    ".claude/hooks/check_docs_hook.py",
    ".github/workflows/ci.yml",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml",
    ".github/ISSUE_TEMPLATE/config.yml",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "scripts/check_docs.py",
    "scripts/validate_workspace.py",
    "scripts/test_hooks.py",
]


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end is None:
        return {}, text
    meta: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith(("#", "-", " ")):
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return meta, "\n".join(lines[end + 1 :])


def main() -> int:
    errors: list[str] = []
    checks = 0

    def require(path: str) -> Path:
        nonlocal checks
        checks += 1
        p = ROOT / path
        if not p.is_file():
            errors.append(f"Missing required file: {path}")
        elif p.stat().st_size == 0:
            errors.append(f"Required file is empty: {path}")
        return p

    for rel in REQUIRED_ROOT + REQUIRED_DOCS:
        require(rel)
    for rule in RULES:
        require(f".claude/rules/{rule}")
    for skill in SKILLS:
        require(f".claude/skills/{skill}/SKILL.md")
    for agent in AGENTS:
        require(f".claude/agents/{agent}.md")

    skill_dirs = sorted(p for p in (ROOT / ".claude/skills").iterdir() if p.is_dir())
    if [p.name for p in skill_dirs] != sorted(SKILLS):
        errors.append(
            f"Skill directories mismatch: found {[p.name for p in skill_dirs]}, expected {sorted(SKILLS)}"
        )
    for skill_dir in skill_dirs:
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.is_file():
            continue
        checks += 1
        text = skill_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(text)
        if not meta.get("name"):
            errors.append(f"{skill_file.relative_to(ROOT)}: missing frontmatter 'name'")
        elif meta["name"] != skill_dir.name:
            errors.append(
                f"{skill_file.relative_to(ROOT)}: frontmatter name '{meta['name']}' "
                f"does not match directory '{skill_dir.name}'"
            )
        if not meta.get("description") or len(meta["description"]) < 30:
            errors.append(f"{skill_file.relative_to(ROOT)}: missing or too-short description")
        if "allowed-tools" in meta:
            errors.append(f"{skill_file.relative_to(ROOT)}: skills should not declare allowed-tools")
        for heading in SKILL_HEADINGS:
            if heading.lower() not in body.lower():
                errors.append(f"{skill_file.relative_to(ROOT)}: missing section '{heading}'")

    agent_names: set[str] = set()
    for agent_file in sorted((ROOT / ".claude/agents").glob("*.md")):
        checks += 1
        text = agent_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(text)
        name = meta.get("name", "")
        if not name:
            errors.append(f"{agent_file.relative_to(ROOT)}: missing 'name'")
        elif name != agent_file.stem:
            errors.append(f"{agent_file.relative_to(ROOT)}: name '{name}' does not match filename")
        if name in agent_names:
            errors.append(f"Duplicate agent name: {name}")
        agent_names.add(name)
        if not meta.get("description") or len(meta["description"]) < 30:
            errors.append(f"{agent_file.relative_to(ROOT)}: missing or too-short description")
        tools = {t.strip() for t in meta.get("tools", "").split(",") if t.strip()}
        if not tools:
            errors.append(f"{agent_file.relative_to(ROOT)}: missing read-only 'tools' list")
        elif not tools.issubset({"Read", "Grep", "Glob"}):
            errors.append(
                f"{agent_file.relative_to(ROOT)}: agents must be read-only (Read/Grep/Glob), got {sorted(tools)}"
            )
        if "## Output format" not in body:
            errors.append(f"{agent_file.relative_to(ROOT)}: missing '## Output format' section")

    for rule_file in sorted((ROOT / ".claude/rules").glob("*.md")):
        checks += 1
        text = rule_file.read_text(encoding="utf-8")
        if not text.strip():
            errors.append(f"{rule_file.relative_to(ROOT)}: rule is empty")

    settings_file = ROOT / ".claude/settings.json"
    if settings_file.is_file():
        checks += 1
        try:
            settings = json.loads(settings_file.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f".claude/settings.json: invalid JSON: {exc}")
            settings = {}
        hooks = settings.get("hooks", {})
        if not isinstance(hooks, dict):
            errors.append(".claude/settings.json: 'hooks' must be an object")
            hooks = {}
        hook_count = 0
        for event, groups in hooks.items():
            if not isinstance(groups, list):
                errors.append(f".claude/settings.json: hooks.{event} must be a list")
                continue
            for group in groups:
                for hook in group.get("hooks", []) if isinstance(group, dict) else []:
                    hook_count += 1
                    command = hook.get("command", "")
                    match = re.search(r"\$\{CLAUDE_PROJECT_DIR\}[\\/]([^\"']+)", command)
                    if not match:
                        errors.append(
                            f".claude/settings.json: hook command must reference "
                            f"${{CLAUDE_PROJECT_DIR}}: {command}"
                        )
                        continue
                    script_rel = match.group(1).replace("\\", "/").strip()
                    if not (ROOT / script_rel).is_file():
                        errors.append(f".claude/settings.json: hook script not found: {script_rel}")
                    if not isinstance(hook.get("timeout"), int):
                        errors.append(f".claude/settings.json: hook timeout missing for {script_rel}")
                    if event == "PreToolUse" and hook.get("onFailure") != "block":
                        errors.append(
                            f".claude/settings.json: PreToolUse hook {script_rel} must set onFailure=block"
                        )
        if hook_count != 4:
            errors.append(f".claude/settings.json: expected 4 hook handlers, found {hook_count}")
        permissions = settings.get("permissions")
        if isinstance(permissions, dict):
            allow = permissions.get("allow", [])
            if allow:
                errors.append(f".claude/settings.json: unexpected broad permission allow rules: {allow}")

    claude_md = ROOT / "CLAUDE.md"
    if claude_md.is_file() and "@AGENTS.md" not in claude_md.read_text(encoding="utf-8"):
        errors.append("CLAUDE.md must import AGENTS.md with '@AGENTS.md'")

    gitignore = ROOT / ".gitignore"
    if gitignore.is_file():
        checks += 1
        lines = {line.strip() for line in gitignore.read_text(encoding="utf-8").splitlines()}
        if ".env" not in lines:
            errors.append(".gitignore must ignore .env")
        if "!.env.example" not in lines:
            errors.append(".gitignore must un-ignore .env.example")

    env_example = ROOT / ".env.example"
    if env_example.is_file():
        checks += 1
        secret_like = re.compile(r"(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[A-Z0-9]{16}|-----BEGIN )")
        for lineno, line in enumerate(env_example.read_text(encoding="utf-8").splitlines(), start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            _, value = stripped.split("=", 1)
            value = value.strip()
            if secret_like.search(value):
                errors.append(f".env.example:{lineno}: value looks like a real secret")
            if len(value) >= 32 and re.fullmatch(r"[A-Za-z0-9_\-+/=]{32,}", value):
                errors.append(f".env.example:{lineno}: suspicious long token value")

    if errors:
        print(f"Workspace validation FAILED: {len(errors)} problem(s):")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(
        f"Workspace validation OK: {checks} checks, "
        f"{len(SKILLS)} skills, {len(AGENTS)} agents, {len(RULES)} rules, 4 hooks."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
