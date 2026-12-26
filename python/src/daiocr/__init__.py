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
    Step,
    STEP_NAMES,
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
    verify_source,
)
from .registry import Registry, DocumentTypeEntry, registry
from .validation import Issue, validate, validate_file
from .export import to_record, export_csv
from .migrate import CURRENT_VERSION, SUPPORTED_VERSIONS, migrate, migrate_file, UnsupportedVersionError
from .names import NameNotConvertible, is_plain, plain_names, script_of, to_plain
from . import ai

SPEC_VERSION = CURRENT_VERSION
__version__ = "0.4.0"

__all__ = [
    "DaiocrFile", "DocumentType", "DocumentPart", "Identifier", "Affiliation", "Person",
    "Organization", "Page", "Notice", "Step", "STEP_NAMES",
    "SUFFIX", "sidecar_path", "original_path", "is_sidecar", "is_history_file", "find_sidecars",
    "history_files", "load", "load_folder", "save", "sha256_of", "make_source", "verify_source",
    "Registry", "DocumentTypeEntry", "registry",
    "Issue", "validate", "validate_file",
    "to_record", "export_csv", "ai",
    "CURRENT_VERSION", "SUPPORTED_VERSIONS", "migrate", "migrate_file", "UnsupportedVersionError",
    "SPEC_VERSION", "__version__",
    "NameNotConvertible", "is_plain", "plain_names", "script_of", "to_plain",
]
