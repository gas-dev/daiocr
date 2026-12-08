"""Document type registry (SPEC §5.4.2): permanent numeric IDs for every document type."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Dict, List, Optional, Union


@dataclass(frozen=True)
class DocumentTypeEntry:
    type_id: int
    category: str
    subtype: Optional[str]
    name: str
    description: str
    local_names: Dict[str, str] = field(default_factory=dict)
    since: str = "0.1"
    status: str = "active"
    replaced_by: Optional[int] = None

    @property
    def is_deprecated(self) -> bool:
        return self.status == "deprecated"


class Registry:
    """In-memory view of ``registry/document-types.json``."""

    OTHER_UNREGISTERED = 9000

    def __init__(self, data: dict):
        self.raw = data
        self.version: int = data.get("registry_version", 0)
        self.spec_version: str = data.get("spec_version", "")
        self.categories: Dict[str, dict] = {c["category"]: c for c in data.get("categories", [])}
        self.types: List[DocumentTypeEntry] = [
            DocumentTypeEntry(**{k: t.get(k) for k in DocumentTypeEntry.__dataclass_fields__ if k in t})
            for t in data.get("types", [])
        ]
        self._by_id = {t.type_id: t for t in self.types}
        self._by_key = {(t.category, t.subtype): t for t in self.types}

    @classmethod
    def from_file(cls, path: Union[str, Path]) -> "Registry":
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    def get(self, type_id: int) -> Optional[DocumentTypeEntry]:
        return self._by_id.get(type_id)

    def is_known(self, type_id: int) -> bool:
        return type_id in self._by_id

    def lookup(self, category: str, subtype: Optional[str]) -> Optional[DocumentTypeEntry]:
        """Registry entry for a category/subtype pair. An unregistered ``other`` subtype maps to 9000."""
        entry = self._by_key.get((category, subtype))
        if entry is None and category == "other":
            entry = self._by_id.get(self.OTHER_UNREGISTERED)
        return entry

    def type_id_for(self, category: str, subtype: Optional[str]) -> Optional[int]:
        entry = self.lookup(category, subtype)
        return entry.type_id if entry else None

    def current(self, type_id: int) -> Optional[DocumentTypeEntry]:
        """Follow ``replaced_by`` links to the active type that supersedes ``type_id``."""
        entry, seen = self.get(type_id), set()
        while entry and entry.replaced_by is not None and entry.type_id not in seen:
            seen.add(entry.type_id)
            entry = self.get(entry.replaced_by) or entry
        return entry

    def __iter__(self):
        return iter(self.types)

    def __len__(self) -> int:
        return len(self.types)


def _resource_text(name: str) -> str:
    return resources.files("daiocr").joinpath("_resources", name).read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def registry() -> Registry:
    """The registry bundled with this package."""
    return Registry(json.loads(_resource_text("document-types.json")))
