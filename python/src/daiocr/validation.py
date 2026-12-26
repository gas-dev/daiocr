"""Validation of .daiocr documents: JSON Schema of the file's own version + rules a schema cannot express."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .migrate import CURRENT_VERSION, NO_PROFILE_CATEGORIES, SUPPORTED_VERSIONS
from .model import DaiocrFile
from .names import NameNotConvertible
from .registry import Registry, _resource_text, registry as bundled_registry

ERROR = "error"
WARNING = "warning"
EMPTY_STATUSES = ("not_performed", "failed")


@dataclass(frozen=True)
class Issue:
    level: str  # "error" | "warning"
    path: str   # field path, "" for the whole document
    message: str

    def __str__(self) -> str:
        where = f" at {self.path}" if self.path else ""
        return f"{self.level.upper()}{where}: {self.message}"


@lru_cache(maxsize=None)
def schema(version: str = CURRENT_VERSION) -> dict:
    """The official JSON Schema of a format version, bundled with this package."""
    if version not in SUPPORTED_VERSIONS:
        raise ValueError(f"no schema for daiocr {version!r}")
    return json.loads(_resource_text(f"daiocr-{version}.schema.json"))


def _schema_issues(data: Any, version: str, skipped: str = WARNING) -> List[Issue]:
    try:
        import jsonschema
    except ImportError:
        return [Issue(skipped, "", "JSON Schema check skipped: install 'daiocr[validate]' (jsonschema)")]
    validator = jsonschema.Draft202012Validator(schema(version), format_checker=jsonschema.FormatChecker())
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


def _check_steps(doc: DaiocrFile, out: List[Issue]) -> None:
    steps = doc.steps
    data = doc.raw
    category = doc.category

    for name, st in steps.items():
        if st.status == "unknown" and not doc.was_migrated:
            out.append(Issue(WARNING, f"processing.steps.{name}.status",
                             "'unknown' is reserved for files converted from 0.1; new files must record the real status"))
        if st.status == "failed" and not st.message:
            out.append(Issue(WARNING, f"processing.steps.{name}.message", "a failed step should explain why"))

    # ocr
    if steps["ocr"].status in EMPTY_STATUSES:
        if any((p.get("text") or "") != "" for p in data.get("pages") or [] if isinstance(p, dict)):
            out.append(Issue(ERROR, "pages", "ocr step is not completed, page texts must be empty"))
    # classification -> data
    cls_done = steps["classification"].status in ("completed", "unknown")
    if steps["data"].status == "completed" and not cls_done:
        out.append(Issue(ERROR, "processing.steps.data.status", "data cannot be completed without classification"))
    if cls_done:
        if category in NO_PROFILE_CATEGORIES and steps["data"].status not in ("not_applicable", "unknown"):
            out.append(Issue(ERROR, "processing.steps.data.status",
                             f"category '{category}' has no data profile: data step must be 'not_applicable'"))
        if category not in NO_PROFILE_CATEGORIES and steps["data"].status == "not_applicable":
            out.append(Issue(ERROR, "processing.steps.data.status",
                             f"category '{category}' has a data profile: data step cannot be 'not_applicable'"))
        if category not in NO_PROFILE_CATEGORIES and steps["data"].status == "completed" and data.get("data") is None:
            out.append(Issue(ERROR, "data", "data step is completed but data is null"))
    # summary
    if steps["summary"].status in EMPTY_STATUSES:
        if any((p.get("description") or "") != "" for p in data.get("documents") or [] if isinstance(p, dict)):
            out.append(Issue(ERROR, "documents", "summary step is not completed, descriptions must be empty"))
    elif steps["summary"].status == "completed":
        if not doc.summary:
            out.append(Issue(ERROR, "summary", "summary step is completed but summary is empty"))
        for i, p in enumerate(data.get("documents") or []):
            if isinstance(p, dict) and not p.get("description"):
                out.append(Issue(ERROR, f"documents[{i}].description", "required when the summary step is completed"))


def validate(document: Union[DaiocrFile, Dict[str, Any]], registry: Optional[Registry] = None,
             sidecar_file: Optional[Union[str, Path]] = None, strict: bool = False) -> List[Issue]:
    """Return every problem found. An empty list (or warnings only) means the document is valid.

    The file is checked against the JSON Schema **of its own version** (``daiocr_version``); a file of an
    older version also gets a warning suggesting ``daiocr migrate``. Semantic checks: pages vs ``page_count``,
    ``type_id`` vs registry, page coverage of ``documents``, ``unreadable_fields`` paths, key entity pages,
    processing steps (0.2+) and, when the file path is known, ``source.file_name``.

    Malformed content never raises: it is reported as errors. When a check cannot run (``jsonschema`` not
    installed, version unknown to this library, legacy names that cannot be converted) the result has a
    warning; with ``strict=True`` it is an error, so "no errors" means that every check was really made.
    """
    skipped = ERROR if strict else WARNING
    raw = document.raw if isinstance(document, DaiocrFile) else document
    version = raw.get("daiocr_version") if isinstance(raw, dict) else None
    issues: List[Issue] = []

    if version in SUPPORTED_VERSIONS:
        issues += _schema_issues(raw, version, skipped)
    else:
        issues.append(Issue(skipped, "daiocr_version",
                            f"version {version!r} is not known to this library (newer?); schema check skipped"))
    if version in SUPPORTED_VERSIONS and version != CURRENT_VERSION:
        issues.append(Issue(WARNING, "daiocr_version",
                            f"legacy version {version}; convert with 'daiocr migrate' (current: {CURRENT_VERSION})"))

    if not isinstance(raw, dict):
        return [Issue(ERROR, "", "a .daiocr document must be a JSON object")]
    try:
        _semantic_checks(raw, registry or bundled_registry(), sidecar_file, issues)
    except NameNotConvertible as e:
        issues.append(Issue(skipped, "", f"semantic checks skipped, the file cannot be converted to {CURRENT_VERSION}: {e}"))
    except Exception as e:  # wrong types anywhere in the file: an invalid document, not a failure of the caller
        issues.append(Issue(ERROR, "", f"malformed content, semantic checks not completed ({type(e).__name__}: {e})"))
    return issues


def _semantic_checks(raw: Dict[str, Any], reg: Registry, sidecar_file: Optional[Union[str, Path]],
                     issues: List[Issue]) -> None:
    """Rules a schema cannot express, checked on the current-version view of the file."""
    doc = DaiocrFile.from_dict(raw)
    data = doc.raw

    page_count = doc.page_count
    pages = data.get("pages") if isinstance(data.get("pages"), list) else []
    if isinstance(page_count, int):
        if len(pages) != page_count:
            issues.append(Issue(ERROR, "pages", f"{len(pages)} page entries, source.page_count is {page_count}"))
        numbers = [p.get("number") for p in pages if isinstance(p, dict)]
        if numbers != list(range(1, len(numbers) + 1)):
            issues.append(Issue(ERROR, "pages", "page numbers must be 1, 2, 3… in order"))

    _check_type(data.get("document_type"), "document_type", reg, issues)
    parts = data.get("documents") if isinstance(data.get("documents"), list) else []
    for i, part in enumerate(parts):
        if isinstance(part, dict):
            _check_type(part.get("document_type"), f"documents[{i}].document_type", reg, issues)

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

    for path in doc.unreadable_fields:
        value = doc.get(path, KeyError)
        if value is KeyError:
            issues.append(Issue(ERROR, f"unreadable_fields.{path}", "path does not exist in the document"))
        elif value is not None:
            issues.append(Issue(ERROR, f"unreadable_fields.{path}", "field has a value; only null fields can be unreadable"))

    if isinstance(page_count, int):
        ke = data.get("key_entities") or {}
        for kind in ("persons", "organizations"):
            for i, ent in enumerate(ke.get(kind) or []):
                bad = [n for n in (ent.get("pages") or []) if isinstance(n, int) and not 1 <= n <= page_count]
                if bad:
                    issues.append(Issue(ERROR, f"key_entities.{kind}[{i}].pages", f"pages out of range: {bad}"))

    if doc.version == CURRENT_VERSION:
        _check_steps(doc, issues)

    if sidecar_file is not None and doc.file_name:
        expected = Path(sidecar_file).name
        if expected.endswith(".daiocr") and expected[: -len(".daiocr")] != doc.file_name:
            issues.append(Issue(ERROR, "source.file_name",
                                f"'{doc.file_name}' does not match the sidecar name '{expected}'"))


def validate_file(path: Union[str, Path], registry: Optional[Registry] = None, strict: bool = False,
                  check_source: bool = False) -> List[Issue]:
    """Load and validate a sidecar file (JSON syntax errors are reported as issues).

    ``strict``: see :func:`validate`. ``check_source=True`` also compares the original document with
    ``source.sha256`` (:func:`daiocr.verify_source`): a mismatch is an error; an original that is missing or
    cannot be verified is a warning, or an error with ``strict``.
    """
    from .files import MATCH, MISMATCH, sidecar_path, verify_source
    sc = sidecar_path(path)
    try:
        with open(sc, encoding="utf-8") as f:
            data = json.load(f)
    except (ValueError, RecursionError) as e:
        return [Issue(ERROR, "", f"invalid JSON or encoding: {e}")]
    issues = validate(data, registry=registry, sidecar_file=sc, strict=strict)
    if check_source:
        result = verify_source(sc)
        if result == MISMATCH:
            issues.append(Issue(ERROR, "source.sha256", "the original document is not the file that was processed (mismatch)"))
        elif result != MATCH:
            issues.append(Issue(ERROR if strict else WARNING, "source.sha256", f"original document not verified ({result})"))
    return issues
