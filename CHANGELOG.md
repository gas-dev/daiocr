# Changelog

All format versions `0.x` are **beta**; the first stable version will be explicitly marked *stable*
(see [VERSIONING.md](VERSIONING.md)). New implementations should write the latest version.

## 0.3 — 2026-12-14 (beta, current)

Backward compatible: every 0.2 file is a valid 0.3 file once `daiocr_version` is updated. Analysis: [docs/compatibility/0.2-to-0.3.md](docs/compatibility/0.2-to-0.3.md).

### Added
- Document type **2003 `articles_of_association`** (category `company_registry_extract`): deed of incorporation and/or
  articles of association (atto costitutivo / statuto, Gesellschaftsvertrag / Satzung, statuts, Memorandum and Articles
  of Association…). In AML checks it is often used like a registry extract, but it is a different document: its data
  are those at the date of the deed.
- Local names of registry extracts (2001) for the European countries; local names of 2003.
- Registry `registry_version` 3, `spec_version` 0.3. Schema `schema/daiocr-0.3.schema.json`.
- Reference conversions `tests/fixtures/v0.1-to-0.3/`, `tests/fixtures/v0.2-to-0.3/`; legacy files `tests/fixtures/v0.2/`.

- AI kit: `ai/structured-output-schema.json` and `daiocr.ai.portable_content_schema()` — the content schema for
  structured-output engines that reject the official one (verified with Mistral OCR 4.1 and OCR 3 document annotation);
  `include_pages=False` for engines that run OCR and extraction in one call. Guide: [docs/structured-output.md](docs/structured-output.md).

### Fixed
- AI kit: `content_schema()` / `ai/tool-definition.json` no longer contain the conditional rules on `processing.steps`.
  Without `processing` in the model's answer those `if` were always true and forced empty results (`summary: ""`,
  no key entities, `data: null`) on engines that enforce `if` / `then`. The rules are still checked by the validator
  on the merged file.

### Changed
- Connectors: Python and .NET 0.3.0 write 0.3 and convert 0.1 and 0.2 files.
- Roadmap: the content planned for 0.3 moves to 0.4, the content planned for 0.4 moves to 0.5.

## 0.2 — 2026-12-09 (beta)

Breaking release (allowed in beta). Full analysis: [docs/compatibility/0.1-to-0.2.md](docs/compatibility/0.1-to-0.2.md).

### Added
- `processing.steps`: status (`completed`, `not_performed`, `failed`, `not_applicable`, `unknown`), engine,
  completion time, fallback engine and message for each of `ocr`, `classification`, `summary`, `key_entities`, `data`.
- Principle P7 *explicit about what was done*: empty results mean "nothing found" only when their step is completed;
  neutral empty values for steps not performed.
- Warning code `NOTE`.
- [VERSIONING.md](VERSIONING.md): release channels (beta / stable), rules for producers and readers,
  compatibility matrix, mandatory contents of every release.
- `docs/compatibility/`: field-by-field backward-compatibility analysis per release.
- `spec/archive/SPEC-0.1.md`: frozen 0.1 text. `tests/fixtures/v0.1/`: legacy files kept forever;
  `tests/fixtures/v0.1-to-0.2/`: reference conversions.
- Example `partial_analysis_example.pdf.daiocr` (key entities not performed, data failed);
  the driving licence example records a fallback engine.

### Changed
- Strict P2: every key defined by the schema is required at every level (`pages[].confidence`, `pages[].language`,
  data profile keys…) and undefined keys are rejected (`additionalProperties: false`); extra data goes in
  `additional_fields`.
- Warnings are objects only `{code, message, field}`; `field` is required (nullable).
- `documents[].description` and `data` may be empty / null while their step is not completed.
- Registry: `spec_version` 0.2, `registry_version` 2 (no type changed).

### Removed
- `processing.ocr_engine`, `processing.ai_engine` (replaced by `processing.steps.*.engine`).

### Migration
- Automatic and deterministic: `daiocr migrate <paths> [--dry-run]` (keeps `.daiocr.oldN`), `daiocr.migrate()`,
  `DaiocrMigration.Migrate()`. Connectors 0.2 convert 0.1 files in memory on load.
- Not recoverable from 0.1: real step statuses (become `unknown`), per-step engines, completion times.

### Connectors
- Python `daiocr` 0.2.0 and .NET `Duevio.Daiocr` 0.2.0: read 0.1 and 0.2, write 0.2. Step API (`steps`,
  `is_completed`, `incomplete_steps`), migration API, version-aware validation, export columns `daiocr_version`
  and `incomplete_steps`. .NET: `Processing.OcrEngine` / `AiEngine` removed.

## 0.1 — 2026-12-08 (beta, superseded)

First public release of the `.daiocr` format.

### Specification
- Sidecar naming `<original>.daiocr`, UTF-8 JSON; history as `.daiocr.oldN` with `processing.revision`.
- Common blocks: `source`, `processing`, `generated_language`, `summary` (≤300 characters), `document_type`,
  `documents`, `key_entities`, `data`, `pages`, `unreadable_fields`, `warnings`.
- Categories: `identity_document`, `company_registry_extract`, `other`, `unknown`, `multiple_documents`.
- Three states for missing values: absent, illegible, probably illegible.
- Key entities: only the name is mandatory; issuing bodies, notaries and registries are excluded unless they are a
  subject of the content.

### Registry
- Document type registry v1 with permanent numeric IDs (16 types) and backward-compatibility rules.

### Tooling
- JSON Schemas for `.daiocr` files and for the registry.
- AI integration kit: `ai/INSTRUCTIONS.md`, `ai/tool-definition.json`, `AGENTS.md`, `llms.txt`.
- Python connector `daiocr` 0.1.0: model, load/save with history, validation, CSV export, LLM helpers, CLI.
- .NET connector `Duevio.Daiocr` 0.1.0 (.NET Standard 2.0): typed model, load/save with history, validator, CSV export,
  VB.NET and C# samples.
- Eight fictitious examples covering every category.
