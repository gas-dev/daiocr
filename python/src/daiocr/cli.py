"""Command line: ``daiocr validate | show | export | migrate | types | history | prompt | tool``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Iterable, List, Optional

from . import ai
from .export import export_csv, to_record
from .files import find_sidecars, history_files, is_sidecar, load, sidecar_path
from .migrate import CURRENT_VERSION, migrate_file
from .registry import registry
from .validation import ERROR, validate_file


def _targets(paths: Iterable[str]) -> List[Path]:
    out: List[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            out.extend(find_sidecars(p))
        else:
            out.append(p if is_sidecar(p) else sidecar_path(p))
    return out


def cmd_validate(args) -> int:
    files = _targets(args.paths)
    if not files:
        print("no .daiocr files found", file=sys.stderr)
        return 2
    failed = 0
    for f in files:
        issues = validate_file(f, strict=args.strict, check_source=args.source)
        errors = [i for i in issues if i.level == ERROR]
        shown = issues if args.verbose else errors
        print(f"{'FAIL' if errors else 'OK  '} {f}")
        for i in shown:
            print(f"     {i}")
        failed += bool(errors)
    print(f"\n{len(files) - failed}/{len(files)} valid")
    return 1 if failed else 0


def cmd_show(args) -> int:
    doc = load(args.path)
    dt = doc.document_type
    print(f"File        {doc.file_name}  ({doc.page_count} pages, revision {doc.revision}, {doc.generated_at})")
    if doc.was_migrated:
        print(f"Version     {doc.original_version} on disk, shown as {doc.version} (run 'daiocr migrate' to convert)")
    for st in doc.steps.values():
        engine = f"{st.engine_name}" if st.engine else "-"
        extra = f"  (fallback from {st.fallback_from.get('name')})" if st.fallback_from else ""
        print(f"Step        {st.name:<15}{st.status:<15}{engine}{extra}")
    print(f"Type        {dt.type_id} {dt.name or ''} — {dt.category}/{dt.subtype}  confidence {dt.confidence}")
    print(f"Summary     {doc.summary}")
    for part in doc.documents:
        print(f"  part      pages {part.pages}: {part.document_type.type_id} {part.description}")
    for p in doc.persons:
        star = "*" if p.is_primary else " "
        print(f"Person    {star} {p.full_name}  {', '.join(p.roles)}")
    for o in doc.organizations:
        star = "*" if o.is_primary else " "
        print(f"Org       {star} {o.name}  {', '.join(o.roles)}")
    for path, why in doc.unreadable_fields.items():
        print(f"Unreadable  {path}: {why}")
    for w in doc.warnings:
        print(f"Warning     [{w.code}] {w.message}")
    if args.text:
        for page in doc.pages:
            print(f"\n----- page {page.number} -----\n{page.text}")
    return 0


def cmd_export(args) -> int:
    docs = [load(f) for f in _targets(args.paths)]
    if args.json:
        json.dump([to_record(d) for d in docs], sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        n = export_csv(docs, args.csv, delimiter=args.delimiter)
        print(f"{n} rows written to {args.csv}")
    return 0


def cmd_migrate(args) -> int:
    files = _targets(args.paths)
    changed = 0
    for f in files:
        with open(f, encoding="utf-8-sig") as fh:
            version = json.load(fh).get("daiocr_version")
        if version == CURRENT_VERSION:
            print(f"current   {f}")
            continue
        migrate_file(f, dry_run=args.dry_run)
        changed += 1
        print(f"{'would migrate' if args.dry_run else 'migrated'}  {f}  {version} -> {CURRENT_VERSION}"
              + ("" if args.dry_run else "  (previous version kept as .daiocr.oldN)"))
    print(f"\n{changed}/{len(files)} {'to convert' if args.dry_run else 'converted'}")
    return 0


def cmd_types(args) -> int:
    reg = registry()
    print(f"Document type registry v{reg.version} (spec {reg.spec_version})")
    for t in reg:
        flag = "" if t.status == "active" else f"  [{t.status} -> {t.replaced_by}]"
        print(f"{t.type_id:>5}  {t.category:<26} {str(t.subtype):<30} {t.name}{flag}")
    return 0


def cmd_history(args) -> int:
    for p in map(Path, args.paths):
        sc = sidecar_path(p)
        print(f"{sc}  {'(valid)' if sc.exists() else '(missing)'}")
        for h in history_files(sc):
            print(f"  {h.name}")
    return 0


def cmd_prompt(args) -> int:
    print(ai.system_prompt())
    return 0


def cmd_tool(args) -> int:
    print(json.dumps(ai.tool_definition(), ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="daiocr", description="Tools for .daiocr files (Duevio AI OCR).")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("validate", help="validate files or folders")
    s.add_argument("paths", nargs="+")
    s.add_argument("-v", "--verbose", action="store_true", help="also show warnings")
    s.add_argument("--strict", action="store_true", help="fail also when a check cannot be performed")
    s.add_argument("--source", action="store_true", help="also compare the original document with its SHA-256")
    s.set_defaults(func=cmd_validate)

    s = sub.add_parser("show", help="print a readable summary of one file")
    s.add_argument("path")
    s.add_argument("--text", action="store_true", help="also print the page text")
    s.set_defaults(func=cmd_show)

    s = sub.add_parser("export", help="export files or folders to CSV (or JSON records)")
    s.add_argument("paths", nargs="+")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--csv", help="destination CSV file")
    g.add_argument("--json", action="store_true", help="print JSON records to stdout")
    s.add_argument("--delimiter", default=",", help="CSV delimiter (default ',', use ';' for Excel in some locales)")
    s.set_defaults(func=cmd_export)

    s = sub.add_parser("migrate", help=f"convert older files to version {CURRENT_VERSION} (previous kept as .oldN)")
    s.add_argument("paths", nargs="+")
    s.add_argument("--dry-run", action="store_true", help="only list what would be converted")
    s.set_defaults(func=cmd_migrate)

    s = sub.add_parser("types", help="list the document type registry")
    s.set_defaults(func=cmd_types)

    s = sub.add_parser("history", help="list the history files of documents")
    s.add_argument("paths", nargs="+")
    s.set_defaults(func=cmd_history)

    s = sub.add_parser("prompt", help="print the system prompt for AI models")
    s.set_defaults(func=cmd_prompt)

    s = sub.add_parser("tool", help="print the tool definition (JSON) for AI models")
    s.set_defaults(func=cmd_tool)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
