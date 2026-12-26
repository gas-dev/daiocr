# AGENTS.md — guide for AI agents

This repository defines **`.daiocr`**, an open JSON sidecar format that describes a scanned document
(classification, summary, key persons and organizations, structured data, page text).
If you are an AI agent, this is where you start.

> Format version **0.4 (beta)**. New implementations must write the **latest version** and should read all
> published versions; see [VERSIONING.md](VERSIONING.md).

## If you must WRITE a `.daiocr` file

1. Read [ai/INSTRUCTIONS.md](ai/INSTRUCTIONS.md) — the complete, step-by-step procedure. Follow it literally.
2. Use [ai/tool-definition.json](ai/tool-definition.json) as the tool / structured-output definition
   (its `input_schema` is the official JSON Schema). If your engine rejects it, use
   [ai/structured-output-schema.json](ai/structured-output-schema.json) ([docs/structured-output.md](docs/structured-output.md)).
3. Take `type_id`, `category` and `subtype` from [registry/document-types.json](registry/document-types.json).
4. Imitate the closest file in [examples/](examples/).
5. Validate before saving: `daiocr validate <file>` ([python/](python/)) or `DaiocrValidator` ([dotnet/](dotnet/)).

File name: `<original file name with extension>.daiocr` in the same folder as the original
(`scan.pdf` → `scan.pdf.daiocr`). When rewriting, rename the existing file to `.daiocr.old1`, `.old2`… (SPEC §3.1);
the Python and .NET writers do this for you.

## If you must READ `.daiocr` files

- Only `<original>.daiocr` is valid; ignore `*.daiocr.old*` (history).
- Check `daiocr_version` and validate against `schema/daiocr-<version>.schema.json`; older files can be converted
  (`daiocr migrate`, or automatically in memory by the connectors).
- Check `processing.steps`: an empty result means "nothing found" **only** if its step is `completed`.
- `document_type.type_id` tells you the type in one number; an unknown ID is not an error — use `category` / `subtype`.
- `key_entities` is always present, for every type: use it to find who and what a document is about.
- `data` is `null` for `other`, `unknown` and `multiple_documents`.
- A `null` value listed in `unreadable_fields` means *could not be read*, not *does not exist*.

## If you must CHANGE this repository

- The specification is [SPEC.md](SPEC.md); schema, registry, AI kit, connectors and examples must stay consistent with it.
- Everything is in **English**.
- **Never add real personal data.** Examples use placeholder names and deliberately invalid identifiers
  (see [examples/README.md](examples/README.md)).
- The registry only grows: never delete, reuse or renumber a `type_id` (see [registry/README.md](registry/README.md)).
- Published schemas (`schema/daiocr-X.Y.schema.json`) are frozen; a format change means a new version with a
  compatibility analysis in [docs/compatibility/](docs/compatibility/) and a migration (see [VERSIONING.md](VERSIONING.md)).
- Run the checks before proposing a change:
  ```
  pip install -e "python[validate,dev]"
  python tools/check_repo.py
  pytest python/tests
  dotnet test dotnet/Duevio.Daiocr.sln
  ```
