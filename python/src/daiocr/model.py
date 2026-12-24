"""Typed, read-friendly view of a .daiocr file.

The model is *lenient*: unknown fields are ignored (SPEC principle P6) and missing ones get
neutral defaults, so files written by newer producers can still be read. The original JSON is
always available in ``DaiocrFile.raw``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

_MISSING = object()
_PATH_TOKEN = re.compile(r"([a-z_]+)|\[(\d+)\]")


def _list(value: Any) -> list:
    return value if isinstance(value, list) else []


@dataclass(frozen=True)
class Identifier:
    """An identifier such as a tax code, VAT number or registry number (SPEC §8.2)."""

    scheme: str
    value: str
    country: Optional[str] = None
    local_name: Optional[str] = None

    @classmethod
    def from_dict(cls, d: dict) -> "Identifier":
        return cls(scheme=d.get("scheme", "OTHER"), value=str(d.get("value", "")),
                   country=d.get("country"), local_name=d.get("local_name"))


@dataclass(frozen=True)
class DocumentType:
    """Classification of a document (SPEC §5.4). ``type_id`` comes from the registry."""

    type_id: Optional[int]
    category: str
    subtype: Optional[str] = None
    label: Optional[str] = None
    country: Optional[str] = None
    confidence: Optional[float] = None

    @classmethod
    def from_dict(cls, d: Optional[dict]) -> "DocumentType":
        d = d or {}
        return cls(type_id=d.get("type_id"), category=d.get("category", "unknown"),
                   subtype=d.get("subtype"), label=d.get("label"), country=d.get("country"),
                   confidence=d.get("confidence"))

    @property
    def name(self) -> Optional[str]:
        """English name of the type from the bundled registry (``None`` if the ID is unknown)."""
        from .registry import registry
        entry = registry().get(self.type_id) if self.type_id is not None else None
        return entry.name if entry else None


@dataclass(frozen=True)
class DocumentPart:
    """One document inside a ``multiple_documents`` file (SPEC §5.4.1)."""

    pages: List[int]
    description: str
    document_type: DocumentType

    @classmethod
    def from_dict(cls, d: dict) -> "DocumentPart":
        return cls(pages=list(_list(d.get("pages"))), description=d.get("description", ""),
                   document_type=DocumentType.from_dict(d.get("document_type")))


@dataclass(frozen=True)
class Affiliation:
    organization: str
    role: Optional[str] = None


@dataclass(frozen=True)
class Person:
    """A key person (SPEC §5.5). Only ``full_name`` is guaranteed."""

    full_name: str
    given_names: Optional[str] = None
    surname: Optional[str] = None
    original_name: Optional[dict] = None    # 0.4: the name as printed, when not plain (SPEC 8.5)
    birth_date: Optional[str] = None
    roles: List[str] = field(default_factory=list)
    affiliations: List[Affiliation] = field(default_factory=list)
    identifiers: List[Identifier] = field(default_factory=list)
    context: Optional[str] = None
    is_primary: bool = False
    pages: List[int] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict) -> "Person":
        return cls(
            full_name=d.get("full_name", ""), given_names=d.get("given_names"),
            surname=d.get("surname"), original_name=d.get("original_name"), birth_date=d.get("birth_date"),
            roles=list(_list(d.get("roles"))),
            affiliations=[Affiliation(a.get("organization", ""), a.get("role"))
                          for a in _list(d.get("affiliations"))],
            identifiers=[Identifier.from_dict(i) for i in _list(d.get("identifiers"))],
            context=d.get("context"), is_primary=bool(d.get("is_primary", False)),
            pages=list(_list(d.get("pages"))),
        )

    def identifier(self, scheme: str) -> Optional[str]:
        """Value of the first identifier with the given scheme (e.g. ``"TIN"``)."""
        return next((i.value for i in self.identifiers if i.scheme == scheme), None)


@dataclass(frozen=True)
class Organization:
    """A key organization (SPEC §5.5). Only ``name`` is guaranteed."""

    name: str
    original_name: Optional[dict] = None    # 0.4: the name as printed, when not plain (SPEC 8.5)
    roles: List[str] = field(default_factory=list)
    identifiers: List[Identifier] = field(default_factory=list)
    context: Optional[str] = None
    is_primary: bool = False
    pages: List[int] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict) -> "Organization":
        return cls(
            name=d.get("name", ""), original_name=d.get("original_name"), roles=list(_list(d.get("roles"))),
            identifiers=[Identifier.from_dict(i) for i in _list(d.get("identifiers"))],
            context=d.get("context"), is_primary=bool(d.get("is_primary", False)),
            pages=list(_list(d.get("pages"))),
        )

    def identifier(self, scheme: str) -> Optional[str]:
        return next((i.value for i in self.identifiers if i.scheme == scheme), None)


STEP_NAMES = ("ocr", "classification", "summary", "key_entities", "data")


@dataclass(frozen=True)
class Step:
    """Status of one processing step (SPEC §5.2.1)."""

    name: str
    status: str
    engine: Optional[Dict[str, Any]] = None
    completed_at: Optional[str] = None
    fallback_from: Optional[Dict[str, Any]] = None
    message: Optional[str] = None

    @property
    def is_completed(self) -> bool:
        """True only for ``completed``: then empty results really mean "nothing found"."""
        return self.status == "completed"

    @property
    def engine_name(self) -> Optional[str]:
        return (self.engine or {}).get("name")


@dataclass(frozen=True)
class Page:
    number: int
    text: str
    confidence: Optional[float] = None
    language: Optional[str] = None


@dataclass(frozen=True)
class Notice:
    """An entry of ``warnings`` (named Notice to avoid clashing with Python's ``Warning``)."""

    message: str
    code: Optional[str] = None
    field: Optional[str] = None
    reason: Optional[str] = None
    """Machine-readable reason of the code (0.4), e.g. ``missing_side`` for ``INCOMPLETE_DOCUMENT``."""

    @classmethod
    def from_value(cls, v: Any) -> "Notice":
        if isinstance(v, str):
            return cls(message=v)
        return cls(message=v.get("message", ""), code=v.get("code"), field=v.get("field"), reason=v.get("reason"))


@dataclass
class DaiocrFile:
    """A loaded .daiocr file. Build it with :func:`daiocr.load` or :meth:`from_dict`."""

    raw: Dict[str, Any]
    path: Optional[Path] = None
    original_version: Optional[str] = None
    """Version found on disk, if the file was converted in memory when loaded (e.g. ``"0.1"``)."""

    # ------------------------------------------------------------------ construction
    @classmethod
    def from_dict(cls, data: Dict[str, Any], path: Optional[Path] = None, migrate: bool = True) -> "DaiocrFile":
        """Wrap a parsed document. Older versions are converted in memory to the current one
        (``original_version`` keeps the version found); pass ``migrate=False`` to keep them as they are."""
        if not isinstance(data, dict):
            raise TypeError("a .daiocr document must be a JSON object")
        original = None
        if migrate:
            from .migrate import CURRENT_VERSION, SUPPORTED_VERSIONS, migrate as _migrate
            version = data.get("daiocr_version")
            if version != CURRENT_VERSION and version in SUPPORTED_VERSIONS:
                original, data = version, _migrate(data)
        return cls(raw=data, path=Path(path) if path else None, original_version=original)

    @property
    def was_migrated(self) -> bool:
        return self.original_version is not None

    # ------------------------------------------------------------------ common blocks
    @property
    def version(self) -> Optional[str]:
        return self.raw.get("daiocr_version")

    @property
    def source(self) -> Dict[str, Any]:
        return self.raw.get("source") or {}

    @property
    def processing(self) -> Dict[str, Any]:
        return self.raw.get("processing") or {}

    @property
    def file_name(self) -> Optional[str]:
        return self.source.get("file_name")

    @property
    def page_count(self) -> Optional[int]:
        return self.source.get("page_count")

    @property
    def generated_at(self) -> Optional[str]:
        return self.processing.get("generated_at")

    @property
    def revision(self) -> Optional[int]:
        return self.processing.get("revision")

    @property
    def steps(self) -> Dict[str, Step]:
        """Processing steps by name (SPEC §5.2.1). Missing steps are reported as ``unknown``."""
        raw = self.processing.get("steps") or {}
        out = {}
        for name in STEP_NAMES:
            s = raw.get(name) or {}
            out[name] = Step(name=name, status=s.get("status", "unknown"), engine=s.get("engine"),
                             completed_at=s.get("completed_at"), fallback_from=s.get("fallback_from"),
                             message=s.get("message"))
        return out

    def step(self, name: str) -> Step:
        return self.steps[name]

    def is_completed(self, step: str) -> bool:
        """True if ``step`` was completed, i.e. its empty results mean "nothing found"."""
        return self.step(step).is_completed

    @property
    def incomplete_steps(self) -> List[str]:
        """Steps that are neither completed nor not applicable."""
        return [n for n, s in self.steps.items() if s.status not in ("completed", "not_applicable")]

    @property
    def generated_language(self) -> Optional[str]:
        return self.raw.get("generated_language")

    @property
    def summary(self) -> str:
        return self.raw.get("summary") or ""

    @property
    def document_type(self) -> DocumentType:
        return DocumentType.from_dict(self.raw.get("document_type"))

    @property
    def type_id(self) -> Optional[int]:
        return self.document_type.type_id

    @property
    def category(self) -> str:
        return self.document_type.category

    @property
    def documents(self) -> List[DocumentPart]:
        return [DocumentPart.from_dict(d) for d in _list(self.raw.get("documents"))]

    @property
    def persons(self) -> List[Person]:
        ke = self.raw.get("key_entities") or {}
        return [Person.from_dict(p) for p in _list(ke.get("persons"))]

    @property
    def organizations(self) -> List[Organization]:
        ke = self.raw.get("key_entities") or {}
        return [Organization.from_dict(o) for o in _list(ke.get("organizations"))]

    @property
    def primary_persons(self) -> List[Person]:
        return [p for p in self.persons if p.is_primary]

    @property
    def primary_organizations(self) -> List[Organization]:
        return [o for o in self.organizations if o.is_primary]

    @property
    def data(self) -> Optional[Dict[str, Any]]:
        """Type-specific structured data (SPEC §6, §7), or ``None``."""
        return self.raw.get("data")

    @property
    def pages(self) -> List[Page]:
        return [Page(number=p.get("number", i + 1), text=p.get("text", ""),
                     confidence=p.get("confidence"), language=p.get("language"))
                for i, p in enumerate(_list(self.raw.get("pages")))]

    @property
    def unreadable_fields(self) -> Dict[str, str]:
        return dict(self.raw.get("unreadable_fields") or {})

    @property
    def warnings(self) -> List[Notice]:
        return [Notice.from_value(w) for w in _list(self.raw.get("warnings"))]

    # ------------------------------------------------------------------ type helpers
    @property
    def is_identity_document(self) -> bool:
        return self.category == "identity_document"

    @property
    def is_company_registry_extract(self) -> bool:
        return self.category == "company_registry_extract"

    @property
    def is_multiple_documents(self) -> bool:
        return self.category == "multiple_documents"

    # ------------------------------------------------------------------ text
    def page_text(self, number: int) -> str:
        """Text of page ``number`` (1-based)."""
        for p in self.pages:
            if p.number == number:
                return p.text
        raise IndexError(f"page {number} not found")

    @property
    def full_text(self) -> str:
        """All page texts joined by a form feed (``\\f``), one per page."""
        return "\f".join(p.text for p in self.pages)

    # ------------------------------------------------------------------ path access
    def get(self, path: str, default: Any = None) -> Any:
        """Read a value by field path, e.g. ``"data.holder.address.city"`` or ``"pages[0].text"``.

        Uses the same notation as ``unreadable_fields`` and ``warnings[].field``.
        """
        node: Any = self.raw
        for name, index in _PATH_TOKEN.findall(path):
            if name:
                if not isinstance(node, dict) or name not in node:
                    return default
                node = node[name]
            else:
                i = int(index)
                if not isinstance(node, list) or i >= len(node):
                    return default
                node = node[i]
        return node

    def status(self, path: str) -> str:
        """Why a field has (or has not) a value.

        Returns ``"present"``, ``"absent"`` (null and not listed), ``"illegible"`` or
        ``"probably_illegible"`` (SPEC §9.1). ``"missing_field"`` if the path does not exist.
        """
        value = self.get(path, _MISSING)
        if value is _MISSING:
            return "missing_field"
        if value is not None and value != [] and value != "":
            return "present"
        return self.unreadable_fields.get(path, "absent")

    def iter_identifiers(self) -> Iterator[Identifier]:
        """Every identifier of every key entity."""
        for p in self.persons:
            yield from p.identifiers
        for o in self.organizations:
            yield from o.identifiers

    def to_record(self) -> Dict[str, Any]:
        """Flat dictionary of the most useful fields, ready for a database or CSV row."""
        from .export import to_record
        return to_record(self)

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        return f"<DaiocrFile {self.file_name!r} type_id={self.type_id} category={self.category!r}>"
