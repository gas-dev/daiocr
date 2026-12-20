"""Conversion of older .daiocr versions to the current one.

The conversion is deterministic and never invents data: information that the older version did not record
is written as ``unknown`` (step statuses) or ``null`` (fields that did not exist). See
``docs/compatibility/0.1-to-0.2.md`` and ``docs/compatibility/0.2-to-0.3.md`` for the field-by-field analysis.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

CURRENT_VERSION = "0.3"
SUPPORTED_VERSIONS = ("0.1", "0.2", "0.3")
STEP_NAMES = ("ocr", "classification", "summary", "key_entities", "data")
NO_PROFILE_CATEGORIES = ("other", "unknown", "multiple_documents")
MIGRATION_NOTE = "Converted from daiocr 0.1: step status not recorded in the original file"


class UnsupportedVersionError(ValueError):
    pass


def _step(status: str, engine: Any = None, message: Optional[str] = None) -> Dict[str, Any]:
    return {"status": status, "engine": engine, "completed_at": None, "fallback_from": None, "message": message}


def _fill(obj: Any, keys: List[str], default: Any = None) -> None:
    if isinstance(obj, dict):
        for k in keys:
            obj.setdefault(k, copy.deepcopy(default))


def _from_0_1(doc: Dict[str, Any]) -> Dict[str, Any]:
    d = copy.deepcopy(doc)
    d["daiocr_version"] = "0.2"

    # processing: ocr_engine / ai_engine -> steps (statuses were not recorded in 0.1)
    proc = d.get("processing") or {}
    ocr_engine = proc.pop("ocr_engine", None)
    ai_engine = proc.pop("ai_engine", None)
    category = (d.get("document_type") or {}).get("category")
    steps = {
        "ocr": _step("unknown", ocr_engine, MIGRATION_NOTE),
        "classification": _step("unknown", ai_engine, MIGRATION_NOTE),
        "summary": _step("unknown", ai_engine, MIGRATION_NOTE),
        "key_entities": _step("unknown", ai_engine, MIGRATION_NOTE),
        "data": (_step("not_applicable") if category in NO_PROFILE_CATEGORIES
                 else _step("unknown", ai_engine, MIGRATION_NOTE)),
    }
    d["processing"] = {
        "generated_at": proc.get("generated_at"),
        "revision": proc.get("revision", 1),
        "producer": proc.get("producer"),
        "steps": steps,
        "detected_languages": proc.get("detected_languages", []),
    }

    # pages: confidence and language become mandatory
    for page in d.get("pages") or []:
        _fill(page, ["confidence", "language"])

    # warnings: plain strings become NOTE objects, field becomes mandatory
    warnings = []
    for w in d.get("warnings") or []:
        if isinstance(w, str):
            warnings.append({"code": "NOTE", "message": w, "field": None})
        elif isinstance(w, dict):
            warnings.append({"code": w.get("code") or "NOTE", "message": w.get("message", ""),
                             "field": w.get("field")})
    d["warnings"] = warnings

    # data profiles: keys that were optional become mandatory
    data = d.get("data")
    if isinstance(data, dict):
        for cat in (data.get("document") or {}).get("driving_categories") or []:
            _fill(cat, ["issue_date", "expiry_date"])
        company = data.get("company")
        if isinstance(company, dict):
            for code in company.get("activity_codes") or []:
                _fill(code, ["description"])
            if isinstance(company.get("share_capital"), dict):
                _fill(company["share_capital"], ["amount", "paid_in", "currency"])
            if "contacts" not in company or company["contacts"] is None:
                company["contacts"] = {}
            _fill(company["contacts"], ["email", "certified_email", "phone", "website"])
        for officer in data.get("officers") or []:
            person = officer.get("person") if isinstance(officer, dict) else None
            _fill(person, ["birth_date"])
            _fill(person, ["identifiers"], [])
    return d


def _from_0_2(doc: Dict[str, Any]) -> Dict[str, Any]:
    """0.3 adds document subtypes and data.document.mrz_check, computed from the MRZ already in the file."""
    from .mrz import check

    d = copy.deepcopy(doc)
    d["daiocr_version"] = "0.3"
    data = d.get("data")
    if (d.get("document_type") or {}).get("category") == "identity_document" and isinstance(data, dict):
        document = data.get("document")
        if isinstance(document, dict):
            value = check(document.get("mrz"), document, data.get("holder"))
            out = {}
            for key, item in document.items():
                out[key] = item
                if key == "mrz":
                    out["mrz_check"] = value
            if "mrz_check" not in out:
                out["mrz_check"] = value
            data["document"] = out
    return d


_MIGRATIONS: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {"0.1": _from_0_1, "0.2": _from_0_2}


def migrate(doc: Dict[str, Any], target: str = CURRENT_VERSION) -> Dict[str, Any]:
    """Return a copy of ``doc`` converted to ``target`` (default: current version).

    Files already at the target version are returned unchanged (as a copy). Raises
    :class:`UnsupportedVersionError` for versions that cannot be converted (e.g. newer than this library).
    """
    version = doc.get("daiocr_version")
    if version == target:
        return copy.deepcopy(doc)
    if version not in SUPPORTED_VERSIONS or target not in SUPPORTED_VERSIONS:
        raise UnsupportedVersionError(f"cannot convert daiocr {version!r} to {target!r}")
    out = doc
    while out.get("daiocr_version") != target:
        step = _MIGRATIONS.get(out.get("daiocr_version"))
        if step is None:
            raise UnsupportedVersionError(f"no migration from daiocr {out.get('daiocr_version')!r}")
        out = step(out)
    return out


def migrate_file(path: Union[str, Path], keep_history: bool = True, dry_run: bool = False) -> Optional[Path]:
    """Convert a sidecar on disk to the current version.

    The previous content is kept as ``.daiocr.oldN`` and ``revision`` grows by one (SPEC §3.1).
    Returns the written path, or ``None`` if the file was already current (or ``dry_run``).
    """
    import json
    from .files import save, sidecar_path

    sc = sidecar_path(path)
    with open(sc, encoding="utf-8-sig") as f:
        doc = json.load(f)
    if doc.get("daiocr_version") == CURRENT_VERSION:
        return None
    converted = migrate(doc)
    if dry_run:
        return None
    from .files import original_path
    return save(converted, original_path(sc), keep_history=keep_history)
