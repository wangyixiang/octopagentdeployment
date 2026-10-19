#!/usr/bin/env python3
"""Validate an Octop expert directory without importing Octop.

Usage:
    python3 validate_expert.py <expert-dir>

Exit code 0 means no errors; warnings still return 0. Exit code 1 means the
directory would be unsafe or misleading to install.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KNOWN_TOP_LEVEL = {
    "id",
    "label",
    "description",
    "welcome_message",
    "icon_name",
    "icon_url",
    "color",
    "prompt_files",
    "quick_prompts",
    "task_examples",
    "source",
    "skillhub",
}

KNOWN_ICONS = {
    "sparkles",
    "globe",
    "book-open",
    "user",
    "users",
    "rocket",
    "fingerprint",
    "file-text",
    "video",
    "palette",
    "trending-up",
    "pen-tool",
    "candlestick-chart",
    "home",
    "baby",
    "message-square",
    "cpu",
    "server",
    "wrench",
    "heart",
    "mail",
    "zap",
    "terminal",
    "list-todo",
    "presentation",
    "activity",
    "hard-drive",
    "bar-chart-3",
    "network",
    "shield-check",
    "refresh-cw",
    "utensils",
    "bell",
    "coffee",
    "shopping-bag",
    "cloudy",
    "cloud",
    "cloud-cog",
    "laptop",
    "monitor",
    "wifi",
    "radio-tower",
    "satellite",
    "map-pin",
}

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.info: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def note(self, message: str) -> None:
        self.info.append(message)

    @property
    def ok(self) -> bool:
        return not self.errors


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_slug(value: Any) -> bool:
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 64
        and SLUG_RE.fullmatch(value) is not None
    )


def _localized(
    value: Any,
    field: str,
    report: Report,
    *,
    required: bool = True,
) -> None:
    if isinstance(value, str):
        if value.strip():
            report.warn(f"{field} is a plain string; use {{zh, en}} for shipped experts")
            return
        if required:
            report.error(f"{field} must not be empty")
        return
    if not isinstance(value, dict):
        if required:
            report.error(f"{field} must be an object with zh/en strings")
        return
    for lang in ("zh", "en"):
        item = value.get(lang)
        if not _nonempty_str(item):
            message = f"{field}.{lang} is missing or empty"
            if required:
                report.error(message)
            else:
                report.warn(message)


def _frontmatter(text: str) -> str | None:
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    return text[3:end]


def _yaml_scalar(value: str) -> str:
    text = value.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
        if text[0] == '"':
            try:
                return str(json.loads(text))
            except json.JSONDecodeError:
                pass
        return text[1:-1].replace("''", "'")
    return text


def _has_frontmatter_key(raw: str, key: str) -> bool:
    pattern = re.compile(rf"^{re.escape(key)}[ \t]*:[ \t]*(.*)$", re.MULTILINE)
    match = pattern.search(raw)
    if match is None:
        return False
    value = match.group(1).strip()
    if value in {"|", ">", "|-", ">-"}:
        start = match.end()
        for line in raw[start:].splitlines():
            stripped = line.strip()
            if stripped and not line.startswith((" ", "\t")):
                break
            if stripped:
                return True
        return False
    return bool(_yaml_scalar(value))


def _validate_skill_files(expert_dir: Path, report: Report) -> None:
    skills_dir = expert_dir / "skills"
    if not skills_dir.exists():
        report.note("no skills/ directory; the expert will only have AGENTS.md/SOUL.md")
        return
    if not skills_dir.is_dir():
        report.error("skills exists but is not a directory")
        return
    found = 0
    for entry in sorted(skills_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        skill_md = entry / "SKILL.md"
        if not skill_md.is_file():
            report.warn(
                f"skills/{entry.name}/SKILL.md is missing; this directory will not be "
                "discovered as a skill"
            )
            continue
        found += 1
        try:
            text = skill_md.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            report.error(f"skills/{entry.name}/SKILL.md is unreadable: {exc}")
            continue
        raw = _frontmatter(text)
        if raw is None:
            report.error(f"skills/{entry.name}/SKILL.md has no YAML frontmatter")
            continue
        if not _has_frontmatter_key(raw, "name"):
            report.error(f"skills/{entry.name}/SKILL.md frontmatter is missing name")
        if not _has_frontmatter_key(raw, "description"):
            report.error(f"skills/{entry.name}/SKILL.md frontmatter is missing description")
        name_match = re.search(r"^name[ \t]*:[ \t]*(.+)$", raw, re.MULTILINE)
        if name_match:
            declared = _yaml_scalar(name_match.group(1))
            if declared and declared != entry.name:
                report.error(
                    f"skills/{entry.name}: frontmatter name {declared!r} must equal "
                    f"the folder slug {entry.name!r}; the runtime will skip this skill"
                )
            if declared and not _is_slug(declared):
                report.error(
                    f"skills/{entry.name}: frontmatter name {declared!r} is not a valid "
                    "skill slug (1-64 chars, lowercase letters, digits, single hyphens)"
                )
    for nested in sorted(skills_dir.rglob("SKILL.md")):
        relative = nested.relative_to(skills_dir)
        if len(relative.parts) > 2:
            report.error(
                f"skills/{relative.as_posix()}: nested SKILL.md is not discovered; "
                "each skill must be skills/<slug>/SKILL.md"
            )
    if found == 0:
        report.warn("skills/ exists but contains no discoverable skills/<slug>/SKILL.md entries")


def _validate_subagents(expert_dir: Path, report: Report) -> None:
    agents_dir = expert_dir / "agents"
    if not agents_dir.exists():
        return
    if not agents_dir.is_dir():
        report.error("agents exists but is not a directory")
        return
    for path in sorted(agents_dir.rglob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            report.warn(f"{path.relative_to(expert_dir)} is unreadable")
            continue
        raw = _frontmatter(text)
        if raw is None:
            report.warn(f"{path.relative_to(expert_dir)} has no frontmatter")
        elif not _has_frontmatter_key(raw, "description"):
            report.warn(f"{path.relative_to(expert_dir)} has no frontmatter description")


def _validate_task_examples(value: Any, report: Report) -> None:
    if value is None:
        report.warn("task_examples is absent; the Automation page will use fallback cards")
        return
    if isinstance(value, list):
        zh = value
        en = value
    elif isinstance(value, dict):
        zh = value.get("zh")
        en = value.get("en")
        if not isinstance(zh, list) and not isinstance(en, list):
            report.error("task_examples must contain zh/en arrays")
            return
        zh = zh if isinstance(zh, list) else []
        en = en if isinstance(en, list) else []
    else:
        report.error("task_examples must be an object {zh, en} or a string array")
        return

    for lang, items in (("zh", zh), ("en", en)):
        cleaned = [item.strip() for item in items if isinstance(item, str) and item.strip()]
        if len(cleaned) != len(items):
            report.warn(f"task_examples.{lang} contains empty or non-string entries")
        count = len(cleaned)
        if count == 0:
            report.warn(f"task_examples.{lang} is empty; suggestion cards will be hidden")
        elif count in (4, 5):
            report.warn(f"task_examples.{lang} has {count} entries; Octop displays only the first 3")
        elif count > 6:
            report.warn(f"task_examples.{lang} has {count} entries; Octop caps the display at 6")
        elif count not in (3, 6):
            report.warn(f"task_examples.{lang} has {count} entries; prefer exactly 3 or 6")

    if len(zh) != len(en):
        report.warn("task_examples.zh and task_examples.en have different lengths")


def _validate_quick_prompts(value: Any, report: Report) -> None:
    if value is None:
        report.warn("quick_prompts is absent; the empty chat screen will use fallback cards")
        return
    if not isinstance(value, list):
        report.error("quick_prompts must be an array")
        return
    if not 3 <= len(value) <= 6:
        report.warn(f"quick_prompts has {len(value)} entries; prefer 3–6")
    for index, item in enumerate(value, start=1):
        label = f"quick_prompts[{index}]"
        if not isinstance(item, dict):
            report.error(f"{label} must be an object")
            continue
        for field in ("title", "description", "prompt"):
            _localized(item.get(field), f"{label}.{field}", report, required=True)
        color = item.get("color")
        if color is not None and (not isinstance(color, str) or not HEX_RE.match(color)):
            report.warn(f"{label}.color should be a 6-digit hex color, got {color!r}")
        icon = item.get("icon_name")
        if icon is not None and (not isinstance(icon, str) or icon not in KNOWN_ICONS):
            report.warn(f"{label}.icon_name {icon!r} is not in the known dashboard icon map")


def validate(expert_dir: Path) -> Report:
    report = Report()
    if not expert_dir.is_dir():
        report.error(f"expert directory does not exist: {expert_dir}")
        return report

    manifest_path = expert_dir / "manifest.json"
    if not manifest_path.is_file():
        report.error("manifest.json is missing; the expert catalog will not discover this directory")
        return report
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        report.error(f"manifest.json is not valid JSON: {exc}")
        return report
    if not isinstance(data, dict):
        report.error("manifest.json must contain a JSON object")
        return report

    unknown = sorted(set(data) - KNOWN_TOP_LEVEL)
    for field in unknown:
        report.warn(f"unknown top-level field {field!r} is ignored by Octop")

    expert_id = data.get("id")
    if not _nonempty_str(expert_id):
        report.error("id is missing or empty")
        expert_id = expert_dir.name
    elif not _is_slug(expert_id):
        report.warn("id should be a lowercase ASCII slug (1-64 chars, single hyphens)")
    if expert_id != expert_dir.name and expert_dir.name != "expert-template":
        report.warn(
            f"id {expert_id!r} differs from directory name {expert_dir.name!r}; "
            "from-expert resolves the manifest id"
        )

    _localized(data.get("label"), "label", report, required=True)
    _localized(data.get("description"), "description", report, required=True)
    _localized(
        data.get("welcome_message"),
        "welcome_message",
        report,
        required=False,
    )

    icon_name = data.get("icon_name")
    if icon_name is not None and icon_name not in KNOWN_ICONS:
        report.warn(f"icon_name {icon_name!r} is not in the known dashboard icon map")
    color = data.get("color")
    if color is not None and (not isinstance(color, str) or not HEX_RE.match(color)):
        report.warn(f"color should be a 6-digit hex color, got {color!r}")
    icon_url = data.get("icon_url")
    if icon_url is not None and not isinstance(icon_url, str):
        report.warn("icon_url should be a string")

    prompt_files = data.get("prompt_files")
    if prompt_files is None:
        report.warn("prompt_files is absent; the create preview will only show auto-discovered files")
    elif not isinstance(prompt_files, list):
        report.error("prompt_files must be an array")
    else:
        for item in prompt_files:
            if not isinstance(item, str) or not item.strip():
                report.error("prompt_files entries must be non-empty strings")
                continue
            if "/" in item or not item.endswith(".md"):
                report.warn(f"prompt_files entry {item!r} is not a root-level .md file")
            if not (expert_dir / item).is_file():
                report.warn(f"prompt_files entry {item!r} does not exist")

    _validate_quick_prompts(data.get("quick_prompts"), report)
    _validate_task_examples(data.get("task_examples"), report)
    _validate_skill_files(expert_dir, report)
    _validate_subagents(expert_dir, report)

    for name in ("AGENTS.md", "SOUL.md", "BOOTSTRAP.md", ".bootstrapped"):
        path = expert_dir / name
        if not path.exists():
            if name == "AGENTS.md":
                report.warn("AGENTS.md is absent; the expert has no operating procedure")
            elif name == "BOOTSTRAP.md":
                report.note("BOOTSTRAP.md is absent; Octop will auto-create the built-in onboarding file")
            elif name == ".bootstrapped":
                report.note(".bootstrapped is absent; first-turn persona/memory will not be preloaded")
            else:
                report.note("SOUL.md is absent; the expert has no persona file")
        elif path.stat().st_size == 0 and name in {"BOOTSTRAP.md", ".bootstrapped"}:
            report.note(f"{name} is zero bytes (valid)")

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expert_dir", type=Path)
    args = parser.parse_args()
    report = validate(args.expert_dir.resolve())

    print(f"Expert: {args.expert_dir.resolve()}")
    for message in report.info:
        print(f"INFO  {message}")
    for message in report.warnings:
        print(f"WARN  {message}")
    for message in report.errors:
        print(f"ERROR {message}")
    print(
        f"Result: {len(report.errors)} error(s), "
        f"{len(report.warnings)} warning(s), {len(report.info)} note(s)"
    )
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())

