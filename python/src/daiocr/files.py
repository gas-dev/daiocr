"""File-system rules of the format: naming, discovery, history (SPEC §3, §3.1), load and save."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Union

from .model import DaiocrFile

SUFFIX = ".daiocr"
_HISTORY = re.compile(r"^(?P<base>.+\.daiocr)\.old(?P<n>[1-9][0-9]*)$")

PathLike = Union[str, "os.PathLike[str]"]


# ---------------------------------------------------------------------- naming
def is_sidecar(path: PathLike) -> bool:
    """True for a valid sidecar name (``*.daiocr``); history files are not valid sidecars."""
    return str(path).endswith(SUFFIX)


def is_history_file(path: PathLike) -> bool:
    """True for ``*.daiocr.oldN`` history files."""
    return bool(_HISTORY.match(Path(path).name))


def sidecar_path(original: PathLike) -> Path:
    """``scan.pdf`` -> ``scan.pdf.daiocr``. A sidecar path is returned unchanged."""
    p = Path(original)
    return p if is_sidecar(p) else p.with_name(p.name + SUFFIX)


def original_path(sidecar: PathLike) -> Path:
    """``scan.pdf.daiocr`` -> ``scan.pdf``."""
    p = Path(sidecar)
    if not is_sidecar(p):
        raise ValueError(f"not a .daiocr file: {p}")
    return p.with_name(p.name[: -len(SUFFIX)])


def history_files(original_or_sidecar: PathLike) -> List[Path]:
    """History files of a document, oldest first (``.old1``, ``.old2``…)."""
    sc = sidecar_path(original_or_sidecar)
    found = []
    if sc.parent.is_dir():
        for entry in sc.parent.iterdir():
            m = _HISTORY.match(entry.name)
            if m and m.group("base") == sc.name:
                found.append((int(m.group("n")), entry))
    return [p for _, p in sorted(found)]


def find_sidecars(folder: PathLike, recursive: bool = True) -> Iterator[Path]:
    """Every valid ``.daiocr`` file in ``folder`` (history files are skipped), sorted by path."""
    root = Path(folder)
    pattern = "**/*" + SUFFIX if recursive else "*" + SUFFIX
    yield from sorted(p for p in root.glob(pattern) if p.is_file())


# ---------------------------------------------------------------------- reading
def load(path: PathLike, migrate: bool = True) -> DaiocrFile:
    """Load a .daiocr file. ``path`` may be the original document or the sidecar itself.

    Files of an older version are converted in memory to the current one (the file on disk is not touched;
    see ``DaiocrFile.original_version`` and ``daiocr.migrate_file``).
    """
    sc = sidecar_path(path)
    with open(sc, encoding="utf-8-sig") as f:
        return DaiocrFile.from_dict(json.load(f), path=sc, migrate=migrate)


def load_folder(folder: PathLike, recursive: bool = True) -> Iterator[DaiocrFile]:
    """Load every valid sidecar of a folder."""
    for p in find_sidecars(folder, recursive):
        yield load(p)


# ---------------------------------------------------------------------- writing
def sha256_of(path: PathLike, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def make_source(original: PathLike, page_count: int, mime_type: Optional[str] = None) -> Dict[str, Any]:
    """Build the ``source`` block (SPEC §5.1) from the original file on disk."""
    p = Path(original)
    return {
        "file_name": p.name,
        "mime_type": mime_type or mimetypes.guess_type(p.name)[0] or "application/octet-stream",
        "size_bytes": p.stat().st_size,
        "sha256": sha256_of(p),
        "page_count": page_count,
    }


MATCH, MISMATCH, MISSING, UNVERIFIED = "match", "mismatch", "missing", "unverified"
_SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")


def verify_source(path: PathLike) -> str:
    """Compare the original document with the hash in its sidecar. ``path`` may be either of the two.

    Returns ``"match"``, ``"mismatch"`` (the original is not the file that was processed), ``"missing"``
    (no original next to the sidecar) or ``"unverified"`` (the sidecar has no usable ``source.sha256``).
    Raises like :func:`load` if the sidecar itself cannot be read.
    """
    sc = sidecar_path(path)
    with open(sc, encoding="utf-8-sig") as f:
        data = json.load(f)
    original = original_path(sc)
    if not original.is_file():
        return MISSING
    source = data.get("source") if isinstance(data, dict) else None
    expected = source.get("sha256") if isinstance(source, dict) else None
    if not isinstance(expected, str) or not _SHA256.match(expected):
        return UNVERIFIED
    return MATCH if sha256_of(original) == expected.lower() else MISMATCH


def _previous_revision(sc: Path) -> int:
    try:
        with open(sc, encoding="utf-8-sig") as f:
            rev = json.load(f).get("processing", {}).get("revision")
        return rev if isinstance(rev, int) and rev >= 1 else 0
    except (OSError, ValueError, AttributeError):
        return 0


def save(
    document: Union[DaiocrFile, Dict[str, Any]],
    original: PathLike,
    keep_history: bool = True,
    max_history: Optional[int] = None,
    set_revision: bool = True,
) -> Path:
    """Write the sidecar of ``original`` following SPEC §3.1 and return its path.

    - If a sidecar already exists it becomes ``.daiocr.old<N>`` (N = highest + 1), unless
      ``keep_history`` is False, in which case it is overwritten.
    - ``max_history`` keeps only the N most recent history files (the oldest are deleted).
    - ``set_revision`` sets ``processing.revision`` to previous revision + 1 (1 for a new file).
    - The new file is fully written first and then replaces the current one in a single step: if anything
      fails, the current sidecar stays valid and in place. UTF-8 without BOM.
    """
    data = document.raw if isinstance(document, DaiocrFile) else document
    data = json.loads(json.dumps(data))  # deep copy; also checks it is serialisable
    sc = sidecar_path(original)
    existing = sc.exists()

    if set_revision:
        rev = (_previous_revision(sc) or len(history_files(sc))) + 1 if existing else 1
        data.setdefault("processing", {})["revision"] = rev

    fd, tmp = tempfile.mkstemp(prefix=".daiocr-", dir=str(sc.parent))
    history = None
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        if existing and keep_history:
            olds = history_files(sc)
            last = int(_HISTORY.match(olds[-1].name).group("n")) if olds else 0
            history = sc.with_name(f"{sc.name}.old{last + 1}")
            shutil.copy2(sc, history)  # a copy: the current sidecar never disappears
        os.replace(tmp, sc)
    except BaseException:
        for leftover in (tmp, history):
            if leftover is not None and os.path.exists(leftover):
                os.unlink(leftover)
        raise
    if history is not None and max_history is not None:
        olds = history_files(sc)
        for old in olds[: max(0, len(olds) - max_history)]:
            old.unlink()
    return sc
