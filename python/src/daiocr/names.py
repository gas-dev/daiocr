"""Plain names (DAIOCR 0.4, SPEC §8.5): surname, given_names, full_name and name hold only A-Z and spaces (organization
names also 0-9), like the MRZ; the name as printed goes in ``original_name`` when it has any other character."""
import json
import re
import unicodedata
from importlib import resources
from typing import Optional

_TABLE = json.loads(resources.files("daiocr").joinpath("_resources/name-transliteration.json").read_text(encoding="utf-8"))
_SCRIPTS = [(s["code"], int(s["from"], 16), int(s["to"], 16)) for s in _TABLE["scripts"]]
PERSON_PLAIN = re.compile(r"[A-Za-z ]+")
ORGANIZATION_PLAIN = re.compile(r"[A-Za-z0-9 ]+")


def is_plain(text: str, organization: bool = False) -> bool:
    """True when the printed name already has only plain characters (case aside): no original_name is needed."""
    return bool((ORGANIZATION_PLAIN if organization else PERSON_PLAIN).fullmatch(text))


def to_plain(text: Optional[str], organization: bool = False) -> Optional[str]:
    """The plain form of a name with the DAIOCR table; None for None, or when the table cannot convert it (for
    example Chinese characters: the engine must take the Latin form printed on the document or in the MRZ)."""
    if text is None:
        return None
    s = "".join(_TABLE["before"].get(c, c) for c in unicodedata.normalize("NFC", text))
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").upper()
    for pair, value in _TABLE["after_pairs"].items():
        s = s.replace(pair, value)
    s = "".join(_TABLE["after"].get(c, c) for c in s)
    out = []
    for c in s:
        if "A" <= c <= "Z" or (organization and "0" <= c <= "9"):
            out.append(c)
        elif ord(c) < 128:
            out.append(" ")
        else:
            return None
    plain = " ".join("".join(out).split())
    return plain or None


def script_of(*texts: Optional[str]) -> str:
    """ISO 15924 code of the name: the most frequent script other than Latin among its letters, else Latn."""
    count = {}
    for text in texts:
        for c in text or "":
            code = next((k for k, a, b in _SCRIPTS if a <= ord(c) <= b), None)
            if code and code != "Latn" and c.isalpha():
                count[code] = count.get(code, 0) + 1
    return max(sorted(count), key=lambda k: count[k]) if count else "Latn"


class NameNotConvertible(ValueError):
    """A printed name the DAIOCR table cannot turn into the plain form (e.g. Chinese characters)."""


PERSON_KEYS = ("full_name", "given_names", "surname")


def _place(obj: dict, value) -> None:
    """Put original_name right after the last name key, keeping the order of the other keys."""
    keys = list(obj)
    last = max(i for i, k in enumerate(keys) if k in PERSON_KEYS + ("name",))
    rebuilt = {}
    for i, k in enumerate(keys):
        if k != "original_name":
            rebuilt[k] = obj[k]
        if i == last:
            rebuilt["original_name"] = value
    obj.clear()
    obj.update(rebuilt)


def _convert(value, organization, where):
    plain = to_plain(value, organization)
    if value is not None and plain is None:
        raise NameNotConvertible(f"{where}: the name cannot be converted to plain characters with the DAIOCR table; "
                                 "analyse the original again")
    return plain


def plain_person(obj: dict, where: str) -> None:
    """surname, given_names, full_name in plain form; original_name with the printed ones when any is not plain."""
    printed = {k: obj.get(k) for k in PERSON_KEYS}
    if all(v is None or is_plain(v) for v in printed.values()):
        original = None
    else:
        original = {**printed, "script": script_of(*printed.values())}
    for k in PERSON_KEYS:
        if k in obj:
            obj[k] = _convert(obj[k], False, f"{where}.{k}")
    _place(obj, original)


def plain_single(obj: dict, where: str) -> None:
    """name in plain form (letters, digits, spaces); original_name with the printed name when it is not plain."""
    name = obj.get("name")
    original = None if name is None or is_plain(name, True) else {"name": name, "script": script_of(name)}
    obj["name"] = _convert(name, True, f"{where}.name")
    _place(obj, original)


def plain_names(doc: dict) -> dict:
    """Apply SPEC §8.5 to every name of a 0.4 document, in place (used by the 0.3 -> 0.4 migration)."""
    entities = doc.get("key_entities") if isinstance(doc.get("key_entities"), dict) else {}
    for i, p in enumerate(entities.get("persons") or []):
        if isinstance(p, dict):
            plain_person(p, f"key_entities.persons[{i}]")
            for j, a in enumerate(p.get("affiliations") or []):
                if isinstance(a, dict) and isinstance(a.get("organization"), str):
                    a["organization"] = _convert(a["organization"], True, f"key_entities.persons[{i}].affiliations[{j}].organization")
    for i, o in enumerate(entities.get("organizations") or []):
        if isinstance(o, dict):
            plain_single(o, f"key_entities.organizations[{i}]")
    data = doc.get("data") if isinstance(doc.get("data"), dict) else {}
    if isinstance(data.get("holder"), dict):
        plain_person(data["holder"], "data.holder")
    if isinstance(data.get("company"), dict):
        plain_single(data["company"], "data.company")
    for key in ("officers", "beneficial_owners"):
        for i, item in enumerate(data.get(key) or []):
            if isinstance(item, dict) and isinstance(item.get("person"), dict):
                plain_person(item["person"], f"data.{key}[{i}].person")
    for i, item in enumerate(data.get("shareholders") or []):
        if isinstance(item, dict):
            plain_single(item, f"data.shareholders[{i}]")
    for i, link in enumerate(data.get("ownership_structure") or []):
        for side in ("owner", "owned"):
            if isinstance(link, dict) and isinstance(link.get(side), dict):
                plain_single(link[side], f"data.ownership_structure[{i}].{side}")
    return doc
