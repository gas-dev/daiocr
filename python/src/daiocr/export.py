"""Flatten .daiocr files into records for databases, spreadsheets and search indexes."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Union

from .model import DaiocrFile, Identifier

SEP = "; "

RECORD_FIELDS: List[str] = [
    # file
    "sidecar", "file_name", "sha256", "page_count", "generated_at", "revision",
    # classification
    "type_id", "type_name", "category", "subtype", "label", "country", "confidence", "summary",
    "documents_count",
    # entities
    "primary_persons", "primary_organizations", "persons", "organizations",
    # identity document
    "document_number", "issue_date", "expiry_date", "is_expired",
    "holder_full_name", "holder_birth_date", "holder_nationalities", "holder_tax_id",
    # company registry extract
    "company_name", "company_legal_form", "company_status", "company_vat", "company_tax_id",
    "company_registry_number", "company_euid", "company_lei", "company_city", "company_country",
    # reliability
    "unreadable_fields_count", "warning_codes",
    # processing (0.2+)
    "daiocr_version", "incomplete_steps",
]


def _first(ids: List[Identifier], scheme: str) -> Optional[str]:
    return next((i.value for i in ids if i.scheme == scheme), None)


def _ids(raw: Any) -> List[Identifier]:
    return [Identifier.from_dict(i) for i in (raw or []) if isinstance(i, dict)]


def to_record(doc: DaiocrFile) -> Dict[str, Any]:
    """One flat dict per file with the most useful fields (see ``RECORD_FIELDS``).

    Lists are joined with ``"; "``. Type-specific columns are ``None`` for other types.
    """
    dt = doc.document_type
    rec: Dict[str, Any] = {k: None for k in RECORD_FIELDS}
    rec.update(
        sidecar=str(doc.path) if doc.path else None,
        file_name=doc.file_name, sha256=doc.source.get("sha256"), page_count=doc.page_count,
        generated_at=doc.generated_at, revision=doc.revision,
        type_id=dt.type_id, type_name=dt.name, category=dt.category, subtype=dt.subtype,
        label=dt.label, country=dt.country, confidence=dt.confidence, summary=doc.summary,
        documents_count=len(doc.documents) or 1,
        primary_persons=SEP.join(p.full_name for p in doc.primary_persons),
        primary_organizations=SEP.join(o.name for o in doc.primary_organizations),
        persons=SEP.join(p.full_name for p in doc.persons),
        organizations=SEP.join(o.name for o in doc.organizations),
        unreadable_fields_count=len(doc.unreadable_fields),
        warning_codes=SEP.join(sorted({w.code for w in doc.warnings if w.code})),
        daiocr_version=doc.original_version or doc.version,
        incomplete_steps=SEP.join(doc.incomplete_steps),
    )
    if doc.is_identity_document:
        d, h = doc.get("data.document", {}) or {}, doc.get("data.holder", {}) or {}
        ids = _ids(h.get("identifiers"))
        rec.update(
            document_number=d.get("number"), issue_date=d.get("issue_date"),
            expiry_date=d.get("expiry_date"), is_expired=d.get("is_expired"),
            holder_full_name=h.get("full_name"), holder_birth_date=h.get("birth_date"),
            holder_nationalities=SEP.join(h.get("nationalities") or []),
            holder_tax_id=_first(ids, "TIN"),
        )
    elif doc.is_company_registry_extract:
        c = doc.get("data.company", {}) or {}
        ids = _ids(c.get("identifiers"))
        office = c.get("registered_office") or {}
        rec.update(
            company_name=c.get("name"), company_legal_form=c.get("legal_form"),
            company_status=c.get("status"), company_vat=_first(ids, "VAT"),
            company_tax_id=_first(ids, "TIN"),
            company_registry_number=_first(ids, "COMPANY_REGISTRY_NUMBER"),
            company_euid=_first(ids, "EUID"), company_lei=_first(ids, "LEI"),
            company_city=office.get("city"), company_country=office.get("country"),
        )
    return rec


def export_csv(docs: Iterable[DaiocrFile], destination: Union[str, Path],
               delimiter: str = ",") -> int:
    """Write one CSV row per document (UTF-8 with BOM, so Excel opens it correctly). Returns the row count."""
    n = 0
    with open(destination, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RECORD_FIELDS, delimiter=delimiter)
        writer.writeheader()
        for doc in docs:
            writer.writerow(to_record(doc))
            n += 1
    return n
