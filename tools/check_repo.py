"""Repository consistency check, run by CI.

    python tools/check_repo.py          # check only (exit code 1 on problems)
    python tools/check_repo.py --fix    # also regenerate the derived files

Checks:
  1. bundled copies (Python package, .NET library) equal the sources in schema/, registry/, ai/;
  2. ai/tool-definition.json and ai/structured-output-schema.json are up to date;
  3. the registry is valid, IDs unique and inside their category range, listed in registry/README.md;
  4. every example is valid (schema + semantic rules + registry) and uses the current version;
     every legacy fixture (tests/fixtures/v*) is valid for its own version and migrates to a valid current file;
  5. examples contain no e-mail address outside the reserved .example domain.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python" / "src"))

import daiocr  # noqa: E402
from daiocr import ai  # noqa: E402

SOURCES = {
    "schema/daiocr-0.1.schema.json": ["python/src/daiocr/_resources", "dotnet/src/Duevio.Daiocr/Resources"],
    "schema/daiocr-0.2.schema.json": ["python/src/daiocr/_resources", "dotnet/src/Duevio.Daiocr/Resources"],
    "schema/daiocr-0.3.schema.json": ["python/src/daiocr/_resources", "dotnet/src/Duevio.Daiocr/Resources"],
    "schema/daiocr-0.4.schema.json": ["python/src/daiocr/_resources", "dotnet/src/Duevio.Daiocr/Resources"],
    "registry/document-types.json": ["python/src/daiocr/_resources", "dotnet/src/Duevio.Daiocr/Resources"],
    "registry/name-transliteration.json": ["python/src/daiocr/_resources", "dotnet/src/Duevio.Daiocr/Resources"],
    "ai/INSTRUCTIONS.md": ["python/src/daiocr/_resources"],
}
TOOL_FILE = ROOT / "ai" / "tool-definition.json"
PORTABLE_FILE = ROOT / "ai" / "structured-output-schema.json"
EMAIL = re.compile(r"[\w.+-]+@([\w-]+\.)+[\w-]+")


def main() -> int:
    fix = "--fix" in sys.argv
    problems: list[str] = []

    # 1. bundled copies
    for src, targets in SOURCES.items():
        content = (ROOT / src).read_bytes()
        for t in targets:
            dest = ROOT / t / Path(src).name
            if not dest.exists() or dest.read_bytes() != content:
                if fix:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ROOT / src, dest)
                    print(f"updated {dest.relative_to(ROOT)}")
                else:
                    problems.append(f"{dest.relative_to(ROOT)} differs from {src} (run with --fix)")

    # 2. tool definition (built from the bundled schema, so after step 1)
    daiocr.validation.schema.cache_clear()  # pick up freshly synced copies
    tool_text = json.dumps(ai.tool_definition(), ensure_ascii=False, indent=2) + "\n"
    if not TOOL_FILE.exists() or TOOL_FILE.read_text(encoding="utf-8") != tool_text:
        if fix:
            with open(TOOL_FILE, "w", encoding="utf-8", newline="\n") as f:
                f.write(tool_text)
            print(f"updated {TOOL_FILE.relative_to(ROOT)}")
        else:
            problems.append("ai/tool-definition.json is out of date (run with --fix)")
    portable_text = json.dumps(ai.portable_content_schema(), ensure_ascii=False, indent=2) + "\n"
    if not PORTABLE_FILE.exists() or PORTABLE_FILE.read_text(encoding="utf-8") != portable_text:
        if fix:
            with open(PORTABLE_FILE, "w", encoding="utf-8", newline="\n") as f:
                f.write(portable_text)
            print(f"updated {PORTABLE_FILE.relative_to(ROOT)}")
        else:
            problems.append("ai/structured-output-schema.json is out of date (run with --fix)")

    # 3. registry
    reg_data = json.loads((ROOT / "registry/document-types.json").read_text(encoding="utf-8"))
    try:
        import jsonschema
        reg_schema = json.loads((ROOT / "schema/document-types.schema.json").read_text(encoding="utf-8"))
        for err in jsonschema.Draft202012Validator(reg_schema).iter_errors(reg_data):
            problems.append(f"registry: {err.message}")
    except ImportError:
        problems.append("jsonschema not installed: pip install -e 'python[validate]'")
    reg = daiocr.Registry(reg_data)
    ids = [t.type_id for t in reg]
    if len(ids) != len(set(ids)):
        problems.append("registry: duplicate type_id")
    readme = (ROOT / "registry/README.md").read_text(encoding="utf-8")
    for t in reg:
        lo, hi = reg.categories[t.category]["id_range"]
        if not lo <= t.type_id <= hi:
            problems.append(f"registry: {t.type_id} outside range of {t.category}")
        if t.replaced_by is not None and not reg.is_known(t.replaced_by):
            problems.append(f"registry: {t.type_id} replaced_by unknown {t.replaced_by}")
        if f"| {t.type_id} |" not in readme:
            problems.append(f"registry/README.md does not list type_id {t.type_id}")

    # 4. examples
    examples = sorted((ROOT / "examples").glob("*.daiocr"))
    if not examples:
        problems.append("no examples found")
    for f in examples:
        for issue in daiocr.validate_file(f, registry=reg):
            problems.append(f"{f.relative_to(ROOT)}: {issue}")
        # 5. privacy
        for m in EMAIL.finditer(f.read_text(encoding="utf-8")):
            if not m.group(0).endswith(".example"):
                problems.append(f"{f.relative_to(ROOT)}: e-mail address outside .example: {m.group(0)}")

    for f in examples:
        version = json.loads(f.read_text(encoding="utf-8")).get("daiocr_version")
        if version != daiocr.CURRENT_VERSION:
            problems.append(f"{f.relative_to(ROOT)}: examples must use the current version {daiocr.CURRENT_VERSION}, found {version}")
    fixtures = sorted(f for f in (ROOT / "tests" / "fixtures").glob("v*/*.daiocr")
                      if re.fullmatch(r"v\d+\.\d+", f.parent.name))  # vX.Y = legacy files; vX.Y-to-* = expected conversions
    for f in fixtures:
        raw = json.loads(f.read_text(encoding="utf-8"))
        for issue in daiocr.validate(raw, registry=reg):
            if issue.level == "error":
                problems.append(f"{f.relative_to(ROOT)} (as {raw.get('daiocr_version')}): {issue}")
        for issue in daiocr.validate(daiocr.migrate(raw), registry=reg):
            if issue.level == "error":
                problems.append(f"{f.relative_to(ROOT)} (migrated): {issue}")
        golden = ROOT / "tests" / "fixtures" / f"{f.parent.name}-to-{daiocr.CURRENT_VERSION}" / f.name
        if not golden.exists() or json.loads(golden.read_text(encoding="utf-8")) != daiocr.migrate(raw):
            problems.append(f"{f.relative_to(ROOT)}: migration differs from {golden.relative_to(ROOT)}")

    for p in problems:
        print("PROBLEM", p)
    print(f"{len(examples)} examples, {len(fixtures)} legacy fixtures, {len(reg)} registry types: {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
