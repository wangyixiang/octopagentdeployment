#!/usr/bin/env python3
"""Assemble an installable Octop expert from user-provided sources.

The config file is the contract between the coding agent and this script. It
contains the manifest metadata plus the source paths. See
``assets/build.example.json`` in this skill for a complete example.

Usage:
    python3 package_expert.py --config build.json --out /tmp/my-expert
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
KNOWN_CONFIG_KEYS = {"manifest", "sources", "audit", "packaging"}


class BuildError(RuntimeError):
    pass


def _is_slug(value: Any) -> bool:
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 64
        and SLUG_RE.fullmatch(value) is not None
    )


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise BuildError(f"config not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise BuildError(f"config is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise BuildError("config must contain a JSON object")
    return data


def _resolve(base: Path, value: Any, field: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise BuildError(f"{field} must be a non-empty path string")
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = base / path
    return path.resolve()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _localized(value: Any, field: str, errors: list[str]) -> None:
    if not isinstance(value, dict):
        errors.append(f"{field} must be an object with zh/en strings")
        return
    for lang in ("zh", "en"):
        item = value.get(lang)
        if not isinstance(item, str) or not item.strip():
            errors.append(f"{field}.{lang} is missing or empty")


def _validate_manifest(manifest: Any, errors: list[str], warnings: list[str]) -> None:
    if not isinstance(manifest, dict):
        errors.append("manifest must be an object")
        return
    expert_id = manifest.get("id")
    if not isinstance(expert_id, str) or not expert_id.strip():
        errors.append("manifest.id is required")
    elif not _is_slug(expert_id):
        errors.append("manifest.id must be a lowercase ASCII slug (1-64 chars)")

    _localized(manifest.get("label"), "manifest.label", errors)
    _localized(manifest.get("description"), "manifest.description", errors)
    _localized(manifest.get("welcome_message"), "manifest.welcome_message", errors)

    quick_prompts = manifest.get("quick_prompts")
    if not isinstance(quick_prompts, list):
        errors.append("manifest.quick_prompts must be an array")
    elif not 3 <= len(quick_prompts) <= 6:
        errors.append("manifest.quick_prompts must contain 3–6 cards")
    else:
        for index, card in enumerate(quick_prompts, start=1):
            if not isinstance(card, dict):
                errors.append(f"manifest.quick_prompts[{index}] must be an object")
                continue
            for field in ("title", "description", "prompt"):
                _localized(card.get(field), f"manifest.quick_prompts[{index}].{field}", errors)

    task_examples = manifest.get("task_examples")
    if isinstance(task_examples, list):
        task_examples = {"zh": task_examples, "en": task_examples}
    if not isinstance(task_examples, dict):
        errors.append("manifest.task_examples must be an object {zh,en} or an array")
    else:
        for lang in ("zh", "en"):
            items = task_examples.get(lang)
            if not isinstance(items, list):
                errors.append(f"manifest.task_examples.{lang} must be an array")
                continue
            if len(items) not in (3, 6):
                warnings.append(
                    f"manifest.task_examples.{lang} has {len(items)} entries; use exactly 3 or 6"
                )
        zh = task_examples.get("zh") if isinstance(task_examples.get("zh"), list) else []
        en = task_examples.get("en") if isinstance(task_examples.get("en"), list) else []
        if len(zh) != len(en):
            warnings.append("manifest.task_examples.zh and .en have different lengths")

    color = manifest.get("color")
    if color is not None and (not isinstance(color, str) or not re.match(r"^#[0-9a-fA-F]{6}$", color)):
        warnings.append(f"manifest.color should be a 6-digit hex color, got {color!r}")


def _find_skill_root(path: Path) -> Path:
    if path.is_file():
        if path.name != "SKILL.md":
            raise BuildError(f"skill file must be named SKILL.md: {path}")
        return path
    if not path.is_dir():
        raise BuildError(f"skill source does not exist: {path}")
    has_agents = (path / "AGENTS.md").is_file()
    direct = path / "SKILL.md"
    if direct.is_file():
        if has_agents:
            raise BuildError(
                f"{path} looks like an expert root (contains AGENTS.md and SKILL.md); "
                "pass a SKILL.md file or a dedicated skill directory instead"
            )
        return path
    matches = sorted(path.rglob("SKILL.md"))
    if has_agents and matches:
        raise BuildError(
            f"{path} looks like an expert root (contains AGENTS.md and nested SKILL.md files); "
            "pass one skill directory at a time instead"
        )
    if len(matches) == 1:
        return matches[0].parent
    if not matches:
        raise BuildError(f"no SKILL.md found under {path}")
    raise BuildError(f"multiple SKILL.md files found under {path}; pass one skill directory at a time")


def _validate_sources(
    sources: Any,
    base: Path,
    errors: list[str],
) -> dict[str, Any]:
    if not isinstance(sources, dict):
        raise BuildError("sources must be an object")
    agents = _resolve(base, sources.get("agents"), "sources.agents")
    if not agents.is_file():
        errors.append(f"sources.agents does not exist: {agents}")

    raw_skills = sources.get("skills")
    if not isinstance(raw_skills, list) or not raw_skills:
        errors.append("sources.skills must be a non-empty array")
        raw_skills = []
    resolved_skills: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    for index, item in enumerate(raw_skills, start=1):
        if not isinstance(item, dict):
            errors.append(f"sources.skills[{index}] must be an object")
            continue
        slug = item.get("slug")
        if not _is_slug(slug):
            errors.append(
                f"sources.skills[{index}].slug must be a lowercase ASCII slug (1-64 chars)"
            )
            continue
        if slug in seen_slugs:
            errors.append(f"sources.skills[{index}].slug duplicates {slug!r}")
            continue
        seen_slugs.add(slug)
        path = _resolve(base, item.get("path"), f"sources.skills[{index}].path")
        try:
            root = _find_skill_root(path)
        except BuildError as exc:
            errors.append(str(exc))
            continue
        resolved_skills.append(
            {
                "slug": slug,
                "path": root,
                "description": item.get("description"),
            }
        )

    soul = sources.get("soul")
    soul_path = _resolve(base, soul, "sources.soul") if soul else None
    if soul_path is not None and not soul_path.is_file():
        errors.append(f"sources.soul does not exist: {soul_path}")

    bootstrap = sources.get("bootstrap")
    bootstrap_path = _resolve(base, bootstrap, "sources.bootstrap") if bootstrap else None
    if bootstrap_path is not None and not bootstrap_path.is_file():
        errors.append(f"sources.bootstrap does not exist: {bootstrap_path}")

    raw_extra = sources.get("extra")
    if raw_extra is None:
        raw_extra = []
    if not isinstance(raw_extra, list):
        errors.append("sources.extra must be an array")
        raw_extra = []
    resolved_extra: list[dict[str, Any]] = []
    for index, item in enumerate(raw_extra, start=1):
        if not isinstance(item, dict):
            errors.append(f"sources.extra[{index}] must be an object")
            continue
        path = _resolve(base, item.get("path"), f"sources.extra[{index}].path")
        if not path.exists():
            errors.append(f"sources.extra[{index}].path does not exist: {path}")
            continue
        target = item.get("target")
        if not isinstance(target, str) or not target.strip():
            errors.append(f"sources.extra[{index}].target must be a non-empty relative path")
            continue
        target_path = Path(target)
        if target_path.is_absolute() or ".." in target_path.parts or target_path.as_posix() in {"", "."}:
            errors.append(f"sources.extra[{index}].target must stay inside the expert directory")
            continue
        if target_path.as_posix() in {"manifest.json", "AGENTS.md", "BOOTSTRAP.md", ".bootstrapped"}:
            errors.append(f"sources.extra[{index}].target would overwrite a core expert file")
            continue
        if target_path.parts and target_path.parts[0] == "skills":
            errors.append(
                f"sources.extra[{index}].target must not write into skills/; "
                "use sources.skills or a skill directory"
            )
            continue
        resolved_extra.append({"path": path, "target": target_path.as_posix()})

    return {
        "agents": agents,
        "skills": resolved_skills,
        "soul": soul_path,
        "bootstrap": bootstrap_path,
        "extra": resolved_extra,
    }


def _frontmatter_value(raw: str, key: str) -> str | None:
    match = re.search(rf"^{re.escape(key)}[ \t]*:[ \t]*(.*)$", raw, re.MULTILINE)
    if match is None:
        return None
    value = match.group(1).strip()
    if value in {"|", ">", "|-", ">-"}:
        start = match.end()
        for line in raw[start:].splitlines():
            stripped = line.strip()
            if stripped and not line.startswith((" ", "\t")):
                break
            if stripped:
                return "multiline"
        return ""
    return value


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


def _yaml_quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _set_frontmatter_value(raw: str, key: str, value: str) -> str:
    pattern = re.compile(rf"^{re.escape(key)}[ \t]*:.*$", re.MULTILINE)
    line = f"{key}: {_yaml_quote(value)}"
    if pattern.search(raw):
        return pattern.sub(line, raw, count=1)
    return raw.rstrip("\n") + "\n" + line + "\n"


def _derive_description(text: str) -> str:
    body = text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            body = text[end + 4 :]
    for line in body.splitlines():
        stripped = line.strip().lstrip("#").strip()
        stripped = re.sub(r"^[-*+]\s+", "", stripped)
        if stripped:
            return stripped[:180]
    return "Describe what this skill does and when to use it."


def _ensure_frontmatter(
    text: str,
    *,
    name: str,
    description: str,
    label: str,
) -> tuple[str, list[str]]:
    changes: list[str] = []
    if text.startswith("---"):
        start = text.find("\n", 3)
        end = text.find("\n---", start) if start != -1 else -1
        if start != -1 and end != -1:
            raw = text[start + 1 : end]
            body = text[end + 4 :]
            name_value = _frontmatter_value(raw, "name")
            description_value = _frontmatter_value(raw, "description")
            if description_value is not None:
                description_value = _yaml_scalar(description_value)
            if name_value:
                declared = _yaml_scalar(name_value)
                if declared != name:
                    raise BuildError(
                        f"{label}: frontmatter name {declared!r} must equal the skill slug "
                        f"{name!r}; change the source or slug, then rebuild"
                    )
                if not _is_slug(declared):
                    raise BuildError(
                        f"{label}: frontmatter name {declared!r} is not a valid skill slug"
                    )
            else:
                raw = _set_frontmatter_value(raw, "name", name)
                changes.append("added frontmatter name")
            if not description_value:
                raw = _set_frontmatter_value(raw, "description", description)
                changes.append("added frontmatter description")
            if changes:
                return f"---\n{raw.strip()}\n---\n{body.lstrip('\n')}", changes
            return text, changes
        raise BuildError(f"{label}: malformed YAML frontmatter; fix the closing --- marker")

    frontmatter = (
        "---\n"
        f"name: {_yaml_quote(name)}\n"
        f"description: {_yaml_quote(description)}\n"
        "---\n\n"
    )
    return frontmatter + text.lstrip("\n"), ["added YAML frontmatter"]


def _copy_skill(source: dict[str, Any], target_root: Path, changes: list[str]) -> Path:
    target = target_root / "skills" / source["slug"]
    target.mkdir(parents=True, exist_ok=True)
    path: Path = source["path"]
    if path.is_dir():
        shutil.copytree(
            path,
            target,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git", ".DS_Store"),
        )
        skill_md = target / "SKILL.md"
        changes.append(f"copied skill directory {path} -> skills/{source['slug']}")
    else:
        skill_md = target / "SKILL.md"
        shutil.copy2(path, skill_md)
        changes.append(f"copied skill file {path} -> skills/{source['slug']}/SKILL.md")

    if not skill_md.is_file():
        raise BuildError(f"assembled skill is missing SKILL.md: {skill_md}")
    text = skill_md.read_text(encoding="utf-8")
    description = source.get("description") or _derive_description(text)
    updated, frontmatter_changes = _ensure_frontmatter(
        text,
        name=source["slug"],
        description=str(description),
        label=f"skills/{source['slug']}/SKILL.md",
    )
    if frontmatter_changes:
        skill_md.write_text(updated, encoding="utf-8")
        changes.extend(f"skills/{source['slug']}/SKILL.md: {item}" for item in frontmatter_changes)
    nested = sorted(path for path in target.rglob("SKILL.md") if path != skill_md)
    if nested:
        relative = [str(path.relative_to(target_root)) for path in nested]
        raise BuildError(
            f"skills/{source['slug']}: nested SKILL.md is not discovered by the runtime: "
            f"{', '.join(relative)}; each skill must be skills/<slug>/SKILL.md"
        )
    return target


def _preflight_skill(source: dict[str, Any]) -> None:
    """Validate a skill before the output directory is created."""
    path: Path = source["path"]
    skill_md = path / "SKILL.md" if path.is_dir() else path
    if not skill_md.is_file():
        raise BuildError(f"skill source is missing SKILL.md: {skill_md}")
    try:
        text = skill_md.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise BuildError(f"{skill_md} is unreadable: {exc}") from exc
    description = source.get("description") or _derive_description(text)
    _ensure_frontmatter(
        text,
        name=source["slug"],
        description=str(description),
        label=f"skills/{source['slug']}/SKILL.md",
    )
    if path.is_dir():
        nested = sorted(candidate for candidate in path.rglob("SKILL.md") if candidate != skill_md)
        if nested:
            names = ", ".join(str(candidate.relative_to(path)) for candidate in nested)
            raise BuildError(
                f"skills/{source['slug']}: nested SKILL.md is not discovered by the runtime: "
                f"{names}; each skill must be skills/<slug>/SKILL.md"
            )


def _safe_remove_tree(path: Path) -> None:
    if path in {Path("/"), Path.home()}:
        raise BuildError(f"refusing to remove unsafe output path: {path}")
    shutil.rmtree(path)


def _run_validator(out: Path) -> tuple[bool, str, str]:
    candidates = [
        Path(__file__).resolve().parent / "validate_expert.py",
        Path(__file__).resolve().parent.parent.parent
        / "octop-expert-builder"
        / "scripts"
        / "validate_expert.py",
    ]
    validator = next((path for path in candidates if path.is_file()), None)
    if validator is None:
        return False, "", f"validator not found; tried: {', '.join(map(str, candidates))}"
    proc = subprocess.run(
        [sys.executable, str(validator), str(out)],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0, proc.stdout, proc.stderr


def build(config_path: Path, out: Path, *, force: bool = False, skip_validate: bool = False) -> dict[str, Any]:
    config = _read_json(config_path)
    base = config_path.parent.resolve()
    errors: list[str] = []
    warnings: list[str] = []
    changes: list[str] = []

    for key in sorted(set(config) - KNOWN_CONFIG_KEYS):
        errors.append(
            f"unknown build config field {key!r}; supported fields are "
            f"{', '.join(sorted(KNOWN_CONFIG_KEYS))}"
        )

    manifest = config.get("manifest")
    _validate_manifest(manifest, errors, warnings)
    if not isinstance(manifest, dict):
        raise BuildError("manifest must be an object")
    sources = _validate_sources(config.get("sources"), base, errors)
    for skill in sources["skills"]:
        try:
            _preflight_skill(skill)
        except BuildError as exc:
            errors.append(str(exc))
    packaging = config.get("packaging")
    if not isinstance(packaging, dict):
        packaging = {}
    include_bootstrapped = packaging.get("include_bootstrapped", True)
    if not isinstance(include_bootstrapped, bool):
        errors.append("packaging.include_bootstrapped must be true or false")
    if errors:
        raise BuildError("\n".join(errors))

    out = out.expanduser().resolve()
    if out.exists() and not out.is_dir():
        raise BuildError(f"output path exists and is not a directory: {out}")
    if out.exists() and any(out.iterdir()):
        if not force:
            raise BuildError(f"output directory is not empty: {out} (pass --force to replace it)")
        _safe_remove_tree(out)
    out.mkdir(parents=True, exist_ok=True)

    shutil.copy2(sources["agents"], out / "AGENTS.md")
    changes.append(f"copied {sources['agents']} -> AGENTS.md")

    skill_targets = [_copy_skill(skill, out, changes) for skill in sources["skills"]]

    for item in sources["extra"]:
        target = out / item["target"]
        if item["path"].is_dir():
            shutil.copytree(
                item["path"],
                target,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git", ".DS_Store"),
            )
            changes.append(f"copied extra directory {item['path']} -> {item['target']}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item["path"], target)
            changes.append(f"copied extra file {item['path']} -> {item['target']}")

    manifest = dict(manifest)
    if sources["soul"] is not None:
        shutil.copy2(sources["soul"], out / "SOUL.md")
        changes.append(f"copied {sources['soul']} -> SOUL.md")
    if sources["bootstrap"] is not None:
        shutil.copy2(sources["bootstrap"], out / "BOOTSTRAP.md")
        changes.append(f"copied {sources['bootstrap']} -> BOOTSTRAP.md")
    else:
        (out / "BOOTSTRAP.md").touch()
        changes.append("created zero-byte BOOTSTRAP.md")
    if include_bootstrapped:
        (out / ".bootstrapped").touch()
        changes.append("created zero-byte .bootstrapped")

    if not manifest.get("prompt_files"):
        prompt_files = ["AGENTS.md", "BOOTSTRAP.md"]
        if sources["soul"] is not None:
            prompt_files.insert(0, "SOUL.md")
        manifest["prompt_files"] = prompt_files
        changes.append("filled manifest.prompt_files from assembled files")

    manifest_path = out / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    validation_ok, validation_stdout, validation_stderr = (True, "", "")
    if not skip_validate:
        validation_ok, validation_stdout, validation_stderr = _run_validator(out)

    report = {
        "expert_id": manifest.get("id"),
        "manifest": manifest,
        "output": str(out),
        "config": str(config_path.resolve()),
        "audit": config.get("audit"),
        "sources": {
            "agents": {"path": str(sources["agents"]), "sha256": _sha256(sources["agents"])},
            "skills": [
                {
                    "slug": skill["slug"],
                    "path": str(skill["path"]),
                    "sha256": _sha256(skill["path"] / "SKILL.md")
                    if skill["path"].is_dir()
                    else _sha256(skill["path"]),
                }
                for skill in sources["skills"]
            ],
            "soul": str(sources["soul"]) if sources["soul"] else None,
            "bootstrap": str(sources["bootstrap"]) if sources["bootstrap"] else None,
            "extra": [
                {"path": str(item["path"]), "target": item["target"]}
                for item in sources["extra"]
            ],
        },
        "changes": changes,
        "warnings": warnings,
        "files": sorted(
            str(path.relative_to(out)) for path in out.rglob("*") if path.is_file()
        ),
        "skill_targets": [str(path.relative_to(out)) for path in skill_targets],
        "validation": {
            "ok": validation_ok,
            "stdout": validation_stdout,
            "stderr": validation_stderr,
        },
    }
    return report


def _write_report(report: dict[str, Any], report_path: Path | None, out: Path) -> Path:
    path = report_path or (out.parent / f"{out.name}.build-report.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path, help="build config JSON")
    parser.add_argument("--out", required=True, type=Path, help="output expert directory")
    parser.add_argument("--report", type=Path, help="report path (default: <out>.build-report.json)")
    parser.add_argument("--force", action="store_true", help="replace a non-empty output directory")
    parser.add_argument("--skip-validate", action="store_true", help="skip the structural validator")
    args = parser.parse_args()

    try:
        report = build(
            args.config.resolve(),
            args.out,
            force=args.force,
            skip_validate=args.skip_validate,
        )
    except BuildError as exc:
        print(f"BUILD ERROR: {exc}", file=sys.stderr)
        return 1

    report_path = _write_report(report, args.report.resolve() if args.report else None, args.out.resolve())
    print(f"Built expert: {report['output']}")
    print(f"Report: {report_path}")
    print(f"Validation: {'PASS' if report['validation']['ok'] else 'FAIL'}")
    if report["warnings"]:
        print("Warnings:")
        for warning in report["warnings"]:
            print(f"- {warning}")
    if report["validation"]["stdout"]:
        print(report["validation"]["stdout"].rstrip())
    if report["validation"]["stderr"]:
        print(report["validation"]["stderr"].rstrip(), file=sys.stderr)
    return 0 if report["validation"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

