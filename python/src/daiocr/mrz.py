"""Machine-readable zone (ICAO Doc 9303): check digits and comparison with the visual zone.

``check(mrz, document, holder)`` returns the ``data.document.mrz_check`` object of DAIOCR 0.3, or ``None`` when
there is no MRZ. It is deterministic: it recomputes the check digits of the MRZ lines and compares the MRZ values
with the values written in ``data.document`` / ``data.holder`` (the visual zone as read from the scan).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional

_ALPHABET = re.compile(r"[A-Z0-9<]+")


def check_digit(value: str) -> Optional[str]:
    """ICAO 9303-3 §4.9: weights 7, 3, 1; A=10 … Z=35; "<" = 0. None if the value has other characters."""
    if not _ALPHABET.fullmatch(value or ""):
        return None
    total = sum((0 if c == "<" else int(c, 36)) * (7, 3, 1)[i % 3] for i, c in enumerate(value))
    return str(total % 10)


def _ok(field: str, digit: str) -> bool:
    # An optional-data field made only of fillers may carry "<" as its check digit (ICAO 9303-4 / 9303-5).
    if digit == "<" and not field.strip("<"):
        return True
    return check_digit(field) == digit


def parse(mrz: str) -> Optional[Dict[str, Any]]:
    """Split a raw MRZ (one line per row) into its fields and check results. None if it is not TD1, TD2 or TD3."""
    rows = [re.sub(r"\s+", "", r) for r in (mrz or "").splitlines() if r.strip()]
    # Name rows carry no check digit: trailing "<" fillers the reader dropped are restored.
    if len(rows) == 3 and len(rows[0]) == len(rows[1]) == 30 and 25 <= len(rows[2]) < 30:
        rows[2] = rows[2].ljust(30, "<")
    if len(rows) == 2 and len(rows[1]) in (36, 44) and len(rows[1]) - 8 <= len(rows[0]) < len(rows[1]):
        rows[0] = rows[0].ljust(len(rows[1]), "<")
    if len(rows) == 3 and all(len(r) == 30 for r in rows):
        a, b, c = rows
        number, number_cd, optional1 = a[5:14], a[14], a[15:30]
        if number_cd == "<":                       # 9303-5 note j: long number continues in the optional data
            tail = re.match(r"([A-Z0-9]+?)([0-9])<", optional1 + "<")
            if tail:
                number, number_cd = number + tail[1], tail[2]
                optional1 = "<"
        checks = {"document_number": _ok(number, number_cd), "birth_date": _ok(b[0:6], b[6]),
                  "expiry_date": _ok(b[8:14], b[14]),
                  "composite": _ok(a[5:30] + b[0:7] + b[8:15] + b[18:29], b[29])}
        return {"format": "TD1", "number": number, "birth": b[0:6], "sex": b[7], "expiry": b[8:14],
                "names": c, "checks": checks}
    if len(rows) == 2 and len(rows[0]) == len(rows[1]) and len(rows[0]) in (36, 44):
        a, b = rows
        size = len(a)
        checks = {"document_number": _ok(b[0:9], b[9]), "birth_date": _ok(b[13:19], b[19]),
                  "expiry_date": _ok(b[21:27], b[27])}
        if size == 44:
            checks["optional_data"] = _ok(b[28:42], b[42])
            checks["composite"] = _ok(b[0:10] + b[13:20] + b[21:43], b[43])
        else:
            checks["composite"] = _ok(b[0:10] + b[13:20] + b[21:35], b[35])
        return {"format": "TD3" if size == 44 else "TD2", "number": b[0:9], "birth": b[13:19], "sex": b[20],
                "expiry": b[21:27], "names": a[5:], "checks": checks}
    return None


def _plain(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]", "", text)


def _yymmdd(value: Any) -> Optional[str]:
    m = re.fullmatch(r"\d{2}(\d{2})-(\d{2})-(\d{2})", str(value or ""))
    return "".join(m.groups()) if m else None


def check(mrz: Optional[str], document: Optional[Dict[str, Any]] = None,
          holder: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The ``mrz_check`` object for ``data.document``; None when ``mrz`` is empty."""
    if not isinstance(mrz, str) or not mrz.strip():
        return None
    parsed = parse(mrz)
    if parsed is None:
        return {"format": "other", "check_digits": "invalid", "failed_checks": [],
                "visual_zone": "not_compared", "mismatched_fields": []}
    failed = [name for name, ok in parsed["checks"].items() if not ok]
    result: Dict[str, Any] = {"format": parsed["format"], "check_digits": "invalid" if failed else "valid",
                              "failed_checks": failed, "visual_zone": "not_compared", "mismatched_fields": []}
    if failed:
        return result                                  # an MRZ that fails its own checks is not a reference
    document, holder = document or {}, holder or {}
    surname = parsed["names"].replace("0", "O").split("<<", 1)[0].replace("<", "")
    pairs = {
        "number": (parsed["number"].replace("<", ""), _plain(document.get("number"))),
        "birth_date": (parsed["birth"], _yymmdd(holder.get("birth_date"))),
        "expiry_date": (parsed["expiry"], _yymmdd(document.get("expiry_date"))),
        "surname": (surname, _plain(holder.get("surname"))),
        "sex": (parsed["sex"] if parsed["sex"] in "MF" else None, holder.get("sex") if holder.get("sex") in ("M", "F") else None),
    }
    compared: List[str] = []
    for field, (mrz_value, visual) in pairs.items():
        if not mrz_value or not visual or "<" in str(mrz_value):
            continue
        compared.append(field)
        same = visual.startswith(mrz_value) if field == "surname" else mrz_value == visual  # MRZ names may be truncated
        if not same:
            result["mismatched_fields"].append(field)
    if compared:
        result["visual_zone"] = "mismatch" if result["mismatched_fields"] else "match"
    return result
