#!/usr/bin/env python3
"""Audit evidence-linked Obsidian literature notes without modifying them."""

from __future__ import annotations

import argparse
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import unquote

try:
    import yaml  # type: ignore
except ImportError as exc:  # pragma: no cover
    raise SystemExit("PyYAML is required: pip install pyyaml") from exc


REQUIRED_COMPLETED_SECTIONS = (
    "## 关键结果一览",
    "## 核心结论—证据矩阵",
    "## 实验测量边界与可信度",
    "## 复现模块",
)
MIGRATION_SECTION_ALIASES = (
    "## 对300W研究的迁移评估",
    "## 对目标系统的迁移评估",
)
def read_frontmatter(path: Path) -> Tuple[Optional[Dict[str, Any]], str]:
    text = path.read_text(encoding="utf-8-sig")
    if not text.startswith("---"):
        return None, text
    parts = text.split("---", 2)
    if len(parts) != 3:
        raise ValueError("malformed frontmatter fence")
    data = yaml.safe_load(parts[1]) or {}
    if not isinstance(data, dict):
        raise ValueError("frontmatter root is not a mapping")
    return data, text


def as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def iter_notes(notes_dir: Path) -> Iterable[Path]:
    for path in sorted(notes_dir.rglob("*.md")):
        try:
            fm, _ = read_frontmatter(path)
        except Exception:
            yield path
            continue
        if fm and "literature-note" in {str(x) for x in as_list(fm.get("tags"))}:
            yield path


def resolve_wikilink(root: Path, source: Path, target: str) -> Optional[Path]:
    clean = target.strip().replace("\\", "/")
    if not clean:
        return source
    candidates: List[Path] = []
    raw = Path(clean)
    if raw.suffix:
        candidates.extend((root / raw, source.parent / raw))
    else:
        candidates.extend(
            (
                root / f"{clean}.md",
                source.parent / f"{clean}.md",
                root / clean,
                source.parent / clean,
            )
        )
    for candidate in candidates:
        if candidate.resolve().is_file():
            return candidate.resolve()

    stem = raw.stem
    matches = [path.resolve() for path in root.rglob("*") if path.is_file() and path.stem == stem]
    return matches[0] if len(matches) == 1 else None


def audit_wikilinks(root: Path) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    for source in sorted(root.rglob("*.md")):
        relative_parts = set(source.relative_to(root).parts)
        if relative_parts & {"tmp", "output", "templates", ".obsidian"}:
            continue
        text = source.read_text(encoding="utf-8-sig")
        for raw in re.findall(r"\[\[([^\]]+)\]\]", text):
            destination = raw.split("|", 1)[0].rstrip("\\")
            target, separator, fragment = destination.partition("#")
            resolved = resolve_wikilink(root, source, target)
            label = source.relative_to(root)
            if resolved is None:
                errors.append(f"{label}: unresolved wikilink [[{raw}]]")
                continue
            if not separator or not fragment or resolved.suffix.lower() != ".md":
                continue
            target_text = resolved.read_text(encoding="utf-8-sig")
            if fragment.startswith("^"):
                anchor = re.escape(fragment[1:])
                if not re.search(rf"(?m)(?:^|\s)\^{anchor}\s*$", target_text):
                    errors.append(f"{label}: missing target block {fragment} in [[{raw}]]")
            else:
                heading = re.escape(fragment)
                if not re.search(rf"(?m)^#+\s+{heading}\s*$", target_text):
                    warnings.append(f"{label}: heading fragment not found in [[{raw}]]")
    return errors, warnings


def is_external(target: str) -> bool:
    return target.startswith(("http://", "https://", "zotero://", "data:"))


def local_image_target(raw: str) -> str:
    target = raw.strip().split(" ", 1)[0].strip("<>")
    return unquote(target)


def load_annotation_parents(sqlite_path: Path) -> Dict[str, str]:
    """Return annotation key -> parent PDF key from a read-only database snapshot."""
    with tempfile.TemporaryDirectory(prefix="zotero-audit-") as tmp:
        snapshot = Path(tmp) / "zotero.sqlite"
        shutil.copy2(sqlite_path, snapshot)
        connection = sqlite3.connect(snapshot)
        try:
            rows = connection.execute(
                """
                SELECT annotation.key, parent.key
                FROM itemAnnotations AS ia
                JOIN items AS annotation ON annotation.itemID = ia.itemID
                JOIN items AS parent ON parent.itemID = ia.parentItemID
                """
            ).fetchall()
        finally:
            connection.close()
    return {str(annotation): str(parent) for annotation, parent in rows}


def audit_note(
    path: Path, annotation_parents: Optional[Dict[str, str]] = None
) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    try:
        fm, text = read_frontmatter(path)
    except Exception as exc:  # noqa: BLE001
        return [str(exc)], []
    if fm is None:
        return ["missing YAML frontmatter"], []

    for field in ("title", "zotero_item_key", "pdf_key", "reading_status"):
        if not fm.get(field):
            errors.append(f"missing frontmatter field {field!r}")

    pdf_key = str(fm.get("pdf_key") or "")
    if pdf_key and not re.fullmatch(r"[23456789ABCDEFGHIJKLMNPQRSTUVWXYZ]{8}", pdf_key):
        errors.append(f"invalid Zotero PDF key {pdf_key!r}")

    if fm.get("citation_ready") is True and fm.get("needs_metadata_fix") is True:
        errors.append("citation_ready=true conflicts with needs_metadata_fix=true")
    if fm.get("reproduced") is True and str(fm.get("reproduction_status")) in {
        "",
        "未开始",
        "参数录入",
    }:
        errors.append("reproduced=true but reproduction_status is not a completed stage")

    for field in ("comparison_metrics", "comparison_dimensions"):
        value = fm.get(field)
        if value is not None and not isinstance(value, dict):
            errors.append(f"{field} must be a mapping")

    if str(fm.get("reading_status")) in {"精读完成", "已完成"}:
        for heading in REQUIRED_COMPLETED_SECTIONS:
            if heading not in text:
                errors.append(f"completed note missing section {heading!r}")
        if not any(heading in text for heading in MIGRATION_SECTION_ALIASES):
            errors.append(
                "completed note missing migration section; expected one of "
                f"{MIGRATION_SECTION_ALIASES}"
            )

    anchors = re.findall(r"(?m)(?:^|\s)\^([A-Za-z0-9][A-Za-z0-9_-]*)\s*$", text)
    duplicate_anchors = sorted({x for x in anchors if anchors.count(x) > 1})
    if duplicate_anchors:
        errors.append(f"duplicate block anchors: {duplicate_anchors}")
    anchor_set = set(anchors)
    for target in re.findall(r"\[\[#\^([A-Za-z0-9][A-Za-z0-9_-]*)[|\]]", text):
        if target not in anchor_set:
            errors.append(f"internal block link points to missing anchor ^{target}")

    for raw in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text):
        target = local_image_target(raw)
        if not target or is_external(target):
            continue
        image_path = (path.parent / target).resolve()
        if not image_path.is_file():
            errors.append(f"missing local image: {target}")

    zotero_links = re.findall(
        r"zotero://open-pdf/library/items/([A-Z0-9]{8})\?page=(\d+)"
        r"(?:&annotation=([A-Z0-9]{8}))?",
        text,
    )
    for link_key, page, annotation in zotero_links:
        if pdf_key and link_key != pdf_key:
            errors.append(
                f"Zotero link PDF key {link_key} differs from frontmatter {pdf_key}"
            )
        if int(page) < 1:
            errors.append(f"invalid Zotero page number {page}")
        if annotation and not re.fullmatch(
            r"[23456789ABCDEFGHIJKLMNPQRSTUVWXYZ]{8}", annotation
        ):
            errors.append(f"invalid Zotero annotation key {annotation!r}")
        elif annotation and annotation_parents is not None:
            actual_parent = annotation_parents.get(annotation)
            if actual_parent is None:
                errors.append(f"Zotero annotation key {annotation} does not exist")
            elif actual_parent != link_key:
                errors.append(
                    f"Zotero annotation {annotation} belongs to {actual_parent}, "
                    f"not linked PDF {link_key}"
                )
    if pdf_key and not zotero_links:
        warnings.append("no Zotero PDF links found")

    declared_annotations = fm.get("zotero_annotation_keys") or {}
    if not isinstance(declared_annotations, dict):
        errors.append("zotero_annotation_keys must be a mapping")
    else:
        used_annotations = {annotation for _, _, annotation in zotero_links if annotation}
        for label, key in declared_annotations.items():
            key_text = str(key)
            if not re.fullmatch(
                r"[23456789ABCDEFGHIJKLMNPQRSTUVWXYZ]{8}", key_text
            ):
                errors.append(f"invalid declared annotation key {label}: {key_text!r}")
            elif key_text not in used_annotations:
                warnings.append(f"declared annotation {label}={key_text} is not linked")
            elif annotation_parents is not None:
                actual_parent = annotation_parents.get(key_text)
                if actual_parent is None:
                    errors.append(f"declared annotation {label}={key_text} does not exist")
                elif pdf_key and actual_parent != pdf_key:
                    errors.append(
                        f"declared annotation {label}={key_text} belongs to "
                        f"{actual_parent}, not {pdf_key}"
                    )

    if text.count("$$") % 2:
        errors.append("unbalanced display-math delimiter $$")
    if "\ufffd" in text:
        errors.append("Unicode replacement character found")

    if fm.get("comparison_metrics") and "## 关键结果一览" not in text:
        warnings.append("quantitative metrics exist but no key-result table was found")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--notes", type=Path)
    parser.add_argument("--zotero-sqlite", type=Path)
    args = parser.parse_args()

    root = args.root.resolve()
    notes_dir = (args.notes or root / "notes" / "literature").resolve()
    if not notes_dir.is_dir():
        raise SystemExit(f"notes directory not found: {notes_dir}")

    annotation_parents: Optional[Dict[str, str]] = None
    if args.zotero_sqlite:
        sqlite_path = args.zotero_sqlite.resolve()
        if not sqlite_path.is_file():
            raise SystemExit(f"Zotero database not found: {sqlite_path}")
        annotation_parents = load_annotation_parents(sqlite_path)

    note_paths = list(iter_notes(notes_dir))
    total_errors = 0
    total_warnings = 0
    for path in note_paths:
        errors, warnings = audit_note(path, annotation_parents)
        label = path.relative_to(root) if path.is_relative_to(root) else path
        for item in errors:
            print(f"ERROR {label}: {item}")
        for item in warnings:
            print(f"WARNING {label}: {item}")
        total_errors += len(errors)
        total_warnings += len(warnings)

    link_errors, link_warnings = audit_wikilinks(root)
    for item in link_errors:
        print(f"ERROR {item}")
    for item in link_warnings:
        print(f"WARNING {item}")
    total_errors += len(link_errors)
    total_warnings += len(link_warnings)

    print(
        f"AUDIT: {len(note_paths)} note(s), "
        f"{total_errors} error(s), {total_warnings} warning(s)"
    )
    return 1 if total_errors else 0


if __name__ == "__main__":
    sys.exit(main())
