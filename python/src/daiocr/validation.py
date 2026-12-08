"""Validation of .daiocr documents: JSON Schema + the rules a schema cannot express."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .model import DaiocrFile
from .registry import Registry, _resource_text, registry as bundled_registry

ERROR = "error"
WARNING = "warning"


@dataclass(frozen=True)
class Issue:
    level: str  # "error" | "warning"
    path: str   # field path, "" for the whole document
    message: str

    def __str__(self) -> str:
        where = f" at {self.path}" if self.path else ""
        return f"{self.level.upper()}{where}: {self.message}"


@lru_cache(maxsize=1)
def schema() -> dict:
    """The official JSON Schema bundled with this package."""
    return json.loads(_resource_text("daiocr-0.1.schema.json"))


def _schema_issues(data: Any) -> List[Issue]:
    try:
        import jsonschema
    except ImportError:
        return [Issue(WARNING, "", "JSON Schema check skipped: install 'daiocr[validate]' (jsonschema)")]
    validator = jsonschema.Draft202012Validator(schema(), format_checker=jsonschema.FormatChecker())
    issues = []
    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path)):
        path = ""
        for part in err.absolute_path:
            path += f"[{part}]" if isinstance(part, int) else (f".{part}" if path else str(part))
        issues.append(Issue(ERROR, path, err.message))
    return issues


def _check_type(dt: Any, path: str, reg: Registry, out: List[Issue]) -> None:
    if not isinstance(dt, dict) or not isinstance(dt.get("type_id"), int):
        return
    tid, cat, sub = dt["type_id"], dt.get("category"), dt.get("subtype")
    entry = reg.get(tid)
    if entry is None:
        out.append(Issue(WARNING, f"{path}.type_id",
                         f"type_id {tid} is not in registry v{reg.version} (newer registry?); "
                         f"readers fall back on category/subtype"))
        return
    if entry.category != cat:
        out.append(Issue(ERROR, f"{path}.type_id",
                         f"type_id {tid} is category '{entry.category}', file says '{cat}'"))
    elif tid == Registry.OTHER_UNREGISTERED:
        registered = reg._by_key.get((cat, sub))
        if registered is not None:
            out.append(Issue(ERROR, f"{path}.type_id",
                             f"subtype '{sub}' is registered as {registered.type_id}; use that ID instead of 9000"))
    elif entry.subtype != sub:
        out.append(Issue(ERROR, f"{path}.subtype",
                         f"type_id {tid} is subtype '{entry.subtype}', file says '{sub}'"))
    if entry.is_deprecated:
        out.append(Issue(WARNING, f"{path}.type_id",
                         f"type_id {tid} is deprecated (replaced by {entry.replaced_by})"))


def validate(document: Union[DaiocrFile, Dict[str, Any]], registry: Optional[Registry] = None,
             sidecar_file: Optional[Union[str, Path]] = None) -> List[Issue]:
    """Return every problem found. An empty list means the document is valid.

    Checks the JSON Schema (if ``jsonschema`` is installed) plus: pages vs ``page_count``,
    ``type_id`` vs registry, page coverage of ``documents``, ``unreadable_fields`` paths,
    key entity page numbers and, when the file path is known, ``source.file_name``.
    """
    doc = document if isinstance(document, DaiocrFile) else DaiocrFile.from_dict(document)
    reg = registry or bundled_registry()
    data = doc.raw
    issues = _schema_issues(data)

    # pages
    page_count = doc.page_count
    pages = data.get("pages") if isinstance(data.get("pages"), list) else []
    if isinstance(page_count, int):
        if len(pages) != page_count:
            issues.append(Issue(ERROR, "pages", f"{len(pages)} page entries, source.page_count is {page_count}"))
        numbers = [p.get("number") for p in pages if isinstance(p, dict)]
        if numbers != list(range(1, len(numbers) + 1)):
            issues.append(Issue(ERROR, "pages", "page numbers must be 1, 2, 3… in order"))

    # classification
    _check_type(data.get("document_type"), "document_type", reg, issues)
    parts = data.get("documents") if isinstance(data.get("documents"), list) else []
    for i, part in enumerate(parts):
        if isinstance(part, dict):
            _check_type(part.get("document_type"), f"documents[{i}].document_type", reg, issues)

    # multiple documents: every page exactly once
    if parts and isinstance(page_count, int):
        seen: Dict[int, int] = {}
        for i, part in enumerate(parts):
            for n in part.get("pages", []) if isinstance(part, dict) else []:
                if n in seen:
                    issues.append(Issue(ERROR, f"documents[{i}].pages",
                                        f"page {n} already belongs to documents[{seen[n]}]"))
                seen[n] = i
        missing = sorted(set(range(1, page_count + 1)) - set(seen))
        extra = sorted(set(seen) - set(range(1, page_count + 1)))
        if missing:
            issues.append(Issue(ERROR, "documents", f"pages not assigned to any document: {missing}"))
        if extra:
            issues.append(Issue(ERROR, "documents", f"pages beyond page_count: {extra}"))
        firsts = [min(p["pages"]) for p in parts if isinstance(p, dict) and p.get("pages")]
        if firsts != sorted(firsts):
            issues.append(Issue(WARNING, "documents", "documents should be ordered by their first page"))

    # unreadable fields must point to existing null values
    for path in doc.unreadable_fields:
        value = doc.get(path, KeyError)
        if value is KeyError:
            issues.append(Issue(ERROR, f"unreadable_fields.{path}", "path does not exist in the document"))
        elif value is not None:
            issues.append(Issue(ERROR, f"unreadable_fields.{path}", "field has a value; only null fields can be unreadable"))

    # key entity pages
    if isinstance(page_count, int):
        ke = data.get("key_entities") or {}
        for kind in ("persons", "organizations"):
            for i, ent in enumerate(ke.get(kind) or []):
                bad = [n for n in (ent.get("pages") or []) if isinstance(n, int) and not 1 <= n <= page_count]
                if bad:
                    issues.append(Issue(ERROR, f"key_entities.{kind}[{i}].pages", f"pages out of range: {bad}"))

    # file name rule
    if sidecar_file is not None and doc.file_name:
        expected = Path(sidecar_file).name
        if expected.endswith(".daiocr") and expected[: -len(".daiocr")] != doc.file_name:
            issues.append(Issue(ERROR, "source.file_name",
                                f"'{doc.file_name}' does not match the sidecar name '{expected}'"))
    return issues


def validate_file(path: Union[str, Path], registry: Optional[Registry] = None) -> List[Issue]:
    """Load and validate a sidecar file (JSON syntax errors are reported as issues)."""
    from .files import sidecar_path
    sc = sidecar_path(path)
    try:
        with open(sc, encoding="utf-8") as f:
            data = json.load(f)
    except ValueError as e:
        return [Issue(ERROR, "", f"invalid JSON or encoding: {e}")]
    return validate(data, registry=registry, sidecar_file=sc)
