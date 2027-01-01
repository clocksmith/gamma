#!/usr/bin/env python3
"""Validate recursive component charters and render their repository index."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = ROOT / "docs" / "COMPONENT_INDEX.md"
SKIP_DIRECTORIES = {
    "__pycache__",
    "data",
    "dist",
    "mind_meld_results",
    "models",
    "node_modules",
    "output",
    "reports",
    "results",
    "run_logs",
    "sessions",
}
HEADING_RE = re.compile(r"^# CATSCAN: (?P<name>[^\n]+)$", re.MULTILINE)
PARENT_RE = re.compile(r"^Parent: (?P<value>[^\n]+)$", re.MULTILINE)
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


@dataclass(frozen=True)
class Charter:
    path: Path
    name: str
    identifier: str
    parent_value: str
    target: str
    text: str
    sections: dict[str, str]


def relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def find_charter_paths() -> list[Path]:
    # A live checkout can contain another agent's uncommitted studies. The
    # published component index describes tracked source, not that private work.
    if (ROOT / ".git").exists():
        tracked = subprocess.check_output(
            ["git", "-C", str(ROOT), "ls-files", "-z", "--", "CATSCAN.md", "**/CATSCAN.md", "CATSCAN.doc.jsonl", "**/CATSCAN.doc.jsonl"],
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        )
        paths = []
        for entry in tracked.split(b"\0"):
            if not entry:
                continue
            path = Path(os.fsdecode(entry).removesuffix(".doc.jsonl") + (".md" if entry.endswith(b".doc.jsonl") else ""))
            if any(part.startswith(".") or part in SKIP_DIRECTORIES for part in path.parts[:-1]):
                continue
            paths.append(ROOT / path)
        return sorted(paths, key=lambda path: (len(path.relative_to(ROOT).parts), relative(path)))
    paths: list[Path] = []
    for directory, names, files in os.walk(ROOT):
        names[:] = sorted(
            name
            for name in names
            if not name.startswith(".") and name not in SKIP_DIRECTORIES
        )
        if "CATSCAN.md" in files or "CATSCAN.doc.jsonl" in files:
            paths.append(Path(directory) / "CATSCAN.md")
    return sorted(paths, key=lambda path: (len(path.relative_to(ROOT).parts), relative(path)))


def storage(path: Path) -> Path:
    if path.suffix == ".md" and not path.exists():
        records = path.with_suffix(".doc.jsonl")
        if records.exists():
            return records
    return path


def read_document(path: Path) -> str:
    if storage(path) == path:
        return path.read_text(encoding="utf-8")
    return subprocess.check_output(
        ["node", str(ROOT / "tools/documents.mjs"), "decode", str(path)],
        encoding="utf-8",
    )


def section_text(text: str, name: str) -> str | None:
    marker = f"## {name}\n"
    start = text.find(marker)
    if start < 0:
        return None
    body_start = start + len(marker)
    next_section = text.find("\n## ", body_start)
    return text[body_start:] if next_section < 0 else text[body_start:next_section]


def parse_charter(path: Path) -> tuple[Charter | None, list[str]]:
    errors: list[str] = []
    text = read_document(path)
    heading = HEADING_RE.search(text)
    parent = PARENT_RE.search(text)
    if heading is None:
        errors.append(f"{relative(path)}: missing '# CATSCAN: <Component>' heading")
    if parent is None:
        errors.append(f"{relative(path)}: missing Parent field")
    # Maps retain project-specific information; a universal eight-section
    # template and word ceiling must not block navigation updates.
    sections = {}
    for name in re.findall(r"^## ([^\n]+)$", text, re.MULTILINE):
        sections[name] = (section_text(text, name) or "").strip()
    target_text = " ".join(sections.get("Target", "").split())
    if not target_text:
        errors.append(f"{relative(path)}: missing or empty Target")
    if errors or heading is None or parent is None:
        return None, errors
    name = heading.group("name").strip()
    identifier = relative(path)
    if not identifier:
        errors.append(f"{relative(path)}: component name has no stable identifier")
        return None, errors
    return (
        Charter(
            path=path,
            name=name,
            identifier=identifier,
            parent_value=parent.group("value").strip(),
            target=target_text,
            text=text,
            sections=sections,
        ),
        errors,
    )


def local_link_path(charter: Charter, raw_link: str) -> Path | None:
    link = raw_link.strip().strip("<>")
    if link.startswith(("http://", "https://", "mailto:", "#")):
        return None
    path_text = unquote(link.split("#", 1)[0])
    if not path_text:
        return None
    return (charter.path.parent / path_text).resolve()


def nearest_parent_charter(path: Path, charter_paths: set[Path]) -> Path | None:
    directory = path.parent.parent
    while True:
        candidate = directory / "CATSCAN.md"
        if candidate in charter_paths:
            return candidate
        if directory == ROOT:
            return None
        if ROOT not in directory.parents:
            return None
        directory = directory.parent


def validate_charters(charters: list[Charter]) -> list[str]:
    errors: list[str] = []
    by_path = {charter.path.resolve(): charter for charter in charters}
    identifiers: dict[str, Path] = {}
    for charter in charters:
        previous = identifiers.get(charter.identifier)
        if previous is not None:
            errors.append(
                f"{relative(charter.path)}: duplicate component identifier "
                f"{charter.identifier!r} also used by {relative(previous)}"
            )
        identifiers[charter.identifier] = charter.path

        expected_parent = nearest_parent_charter(charter.path, set(by_path))
        if charter.path == ROOT / "CATSCAN.md":
            if charter.parent_value.casefold() != "none":
                errors.append("CATSCAN.md: repository root Parent must be 'none'")
        else:
            links = LINK_RE.findall(charter.parent_value)
            if len(links) != 1:
                errors.append(
                    f"{relative(charter.path)}: Parent must contain exactly one local link"
                )
            else:
                declared_parent = local_link_path(charter, links[0])
                if declared_parent != expected_parent:
                    expected = relative(expected_parent) if expected_parent else "none"
                    actual = (
                        relative(declared_parent)
                        if declared_parent is not None and ROOT in declared_parent.parents
                        else str(declared_parent)
                    )
                    errors.append(
                        f"{relative(charter.path)}: Parent resolves to {actual}; expected {expected}"
                    )

        for raw_link in LINK_RE.findall(charter.text):
            linked_path = local_link_path(charter, raw_link)
            if linked_path is None:
                continue
            if linked_path != ROOT and ROOT not in linked_path.parents:
                errors.append(
                    f"{relative(charter.path)}: link escapes repository: {raw_link}"
                )
            elif not storage(linked_path).exists():
                errors.append(
                    f"{relative(charter.path)}: missing linked path: {raw_link}"
                )

    return errors


def render_index(charters: list[Charter]) -> str:
    by_path = {charter.path.resolve(): charter for charter in charters}
    lines = [
        "# Gamma component index",
        "",
        "Generated by `python3 tools/catscan.py --write`; do not edit by hand.",
        "",
        "Charters are searchable references for component responsibilities and invariants.",
        "",
        "| Component | Charter | Parent | Target |",
        "| --- | --- | --- | --- |",
    ]
    for charter in charters:
        parent_path = nearest_parent_charter(charter.path, set(by_path))
        parent_name = by_path[parent_path.resolve()].name if parent_path else "none"
        charter_link = Path("..") / charter.path.relative_to(ROOT)
        target = charter.target.replace("|", "\\|")
        lines.append(
            f"| `{charter.name}` | [{relative(charter.path)}]({charter_link.as_posix()}) "
            f"| `{parent_name}` | {target} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="refresh the component index")
    mode.add_argument("--check", action="store_true", help="check charters and index")
    args = parser.parse_args()

    parse_errors: list[str] = []
    charters: list[Charter] = []
    for path in find_charter_paths():
        charter, errors = parse_charter(path)
        parse_errors.extend(errors)
        if charter is not None:
            charters.append(charter)
    errors = parse_errors + validate_charters(charters)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1

    rendered = render_index(charters)
    if args.write:
        records = subprocess.check_output(
            ["node", str(ROOT / "tools/documents.mjs"), "encode", "-"],
            input=rendered.encode("utf-8"),
        )
        INDEX_PATH.with_suffix(".doc.jsonl").write_bytes(records)
        print(f"wrote {relative(INDEX_PATH)} ({len(charters)} components)")
        return 0
    current = read_document(INDEX_PATH) if storage(INDEX_PATH).exists() else None
    if current != rendered:
        print(
            "component index is missing or stale; run python3 tools/catscan.py --write",
            file=sys.stderr,
        )
        return 1
    print(f"CATSCAN valid ({len(charters)} components)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
