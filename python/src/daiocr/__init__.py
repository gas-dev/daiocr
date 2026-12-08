"""Python connector for the .daiocr format (Duevio AI OCR sidecar files).

Quick start::

    import daiocr

    doc = daiocr.load("scans/id_card.pdf")          # original or .daiocr path
    print(doc.type_id, doc.summary)
    for person in doc.persons:
        print(person.full_name, person.roles)
    print(doc.get("data.document.expiry_date"))

    for doc in daiocr.load_folder("scans"):           # every valid sidecar in a folder
        print(doc.to_record())
"""

from .model import (
    DaiocrFile,
    DocumentType,
    DocumentPart,
    Identifier,
    Affiliation,
    Person,
    Organization,
    Page,
    Notice,
)
from .files import (
    SUFFIX,
    sidecar_path,
    original_path,
    is_sidecar,
    is_history_file,
    find_sidecars,
    history_files,
    load,
    load_folder,
    save,
    sha256_of,
    make_source,
)
from .registry import Registry, DocumentTypeEntry, registry
from .validation import Issue, validate, validate_file
from .export import to_record, export_csv
from . import ai

SPEC_VERSION = "0.1"
__version__ = "0.1.0"

__all__ = [
    "DaiocrFile", "DocumentType", "DocumentPart", "Identifier", "Affiliation", "Person",
    "Organization", "Page", "Notice",
    "SUFFIX", "sidecar_path", "original_path", "is_sidecar", "is_history_file", "find_sidecars",
    "history_files", "load", "load_folder", "save", "sha256_of", "make_source",
    "Registry", "DocumentTypeEntry", "registry",
    "Issue", "validate", "validate_file",
    "to_record", "export_csv", "ai",
    "SPEC_VERSION", "__version__",
]
