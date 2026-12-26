# Changelog

All format versions `0.x` are **beta**; the first stable version will be explicitly marked *stable*
(see [VERSIONING.md](VERSIONING.md)). New implementations should write the latest version.

## 0.4 — 2026-12-21 (beta, current — draft)

- **`warnings[].reason`** (added 2026-12-24, SPEC §5.7): machine-readable reason of a warning, `snake_case`, from the
  list of its code; `null` when the code defines none. First list: `INCOMPLETE_DOCUMENT` → `missing_side`,
  `missing_page`, `missing_data`. Conversion from 0.3 writes `null` (the reason is never derived from the message).
- **Plain names and `original_name`** (added 2026-12-24, SPEC §8.5): names of persons and organizations hold only
  A–Z and spaces (organizations also 0–9), like the MRZ, so every European system and keyboard can type and compare
  them; the name as printed (accents, apostrophes, hyphens, dots, other scripts) goes in the new required, nullable
  `original_name` of key persons and organizations, the holder, `party_person`, the company, shareholders and the
  ownership chain. Conversion table: `registry/name-transliteration.json` (ICAO 9303 Part 3, ELOT 743), used by
  `daiocr.to_plain` and `DaiocrNames.ToPlain`. New reason `transliterated` for `INFERRED`. Conversion from 0.3 applies
  the table; names it cannot convert (e.g. Chinese) stop the conversion; plain names lose only their letter case.

Backward compatible: 0.3 files convert to 0.4 and the new fields are written as `null` or `[]`. Two limits, both from the
plain names: a name the table cannot convert (e.g. Chinese) stops the conversion, and an already plain name loses its
letter case (`Mario Rossi` → `MARIO ROSSI`).
Purpose: carry in the file the data that EU AML rules ask for (Regulation (EU) 2024/1624 — AMLR, applicable from
10 July 2027 — Art. 22(1) and 62(1)). Analysis: [docs/compatibility/0.3-to-0.4.md](docs/compatibility/0.3-to-0.4.md).

### Added
- `data.holder.protection_status` (identity): `stateless`, `refugee`, `subsidiary_protection` or `null` (SPEC §6.2).
- `data.company.country_of_incorporation` and `data.company.entity_kind` (company, partnership, foundation, trust,
  association, other).
- `nominee` on every officer and shareholder.
- `data.beneficial_owners`: persons the document names as beneficial owners, with nature and extent of the interest
  and the date from which it is held (SPEC §7.1).
- `data.ownership_structure`: the chain of ownership and control printed in the document (SPEC §7.2).
- Roles `secretary`, `judicial_representative`, `trustee`, `settlor`, `protector`, `beneficiary`.
- Schema `schema/daiocr-0.4.schema.json`; reference conversions `tests/fixtures/v0.1-to-0.4/`, `v0.2-to-0.4/`,
  `v0.3-to-0.4/`; legacy files `tests/fixtures/v0.3/`; SPEC 0.3 archived in `spec/archive/SPEC-0.3.md`.
- AI kit: `ai/structured-output-schema.json` and `daiocr.ai.portable_content_schema()` — the content schema for
  structured-output engines that reject the official one (verified with Mistral OCR 4.1 and OCR 3 document annotation);
  `include_pages=False` for engines that run OCR and extraction in one call. Guide: [docs/structured-output.md](docs/structured-output.md).
- `daiocr.ai.assemble(pages=…)`: the OCR output goes in the file unchanged, whatever the model returned (SPEC §5.6).
- `daiocr.verify_source` / `DaiocrFiles.VerifySource`: compares the original with `source.sha256` (match, mismatch,
  missing, unverified). CLI: `daiocr validate --source`.
- Strict validation, where a check that cannot run is an error: `validate(strict=True)`, `daiocr validate --strict`,
  `DaiocrValidator.ValidateFileStrict` (which takes the JSON Schema validator to use: the .NET library has none).

### Fixed
- `save` / `DaiocrFiles.Save` write the new file completely before replacing the current one: a failed write no longer
  leaves the document without its `.daiocr` (SPEC §3.1).
- Validators report malformed files as errors instead of raising exceptions; a valid 0.3 file whose names cannot be
  converted gives a warning.
- AI kit: `content_schema()` / `ai/tool-definition.json` no longer contain the conditional rules on `processing.steps`.
  Without `processing` in the model's answer those `if` were always true and forced empty results (`summary: ""`,
  no key entities, `data: null`) on engines that enforce `if` / `then`. The rules are still checked by the validator
  on the merged file.

### Changed
- Officers' `person` becomes `party_person`: adds `given_names`, `surname`, `birth_place`, `birth_country`,
  `nationalities`, `residence` (all nullable).
- SPEC §6: `holder.address` is the printed address, not necessarily the verified usual residence.
- Connectors: Python and .NET 0.4.0 write 0.4 and convert 0.1, 0.2 and 0.3 files; the .NET model gains
  `BeneficialOwners`, `OwnershipStructure`, `Nominee`, `ProtectionStatus`, `CountryOfIncorporation`, `EntityKind`.
- Roadmap: invoices and financial statements move to 0.5, contracts and deeds to 0.6.

## 0.3 — 2026-12-14 (beta)

Backward compatible: every 0.2 file converts to 0.3 without losing data; the conversion updates `daiocr_version`
and, for identity documents, adds `data.document.mrz_check` computed from `mrz`. Analysis: [docs/compatibility/0.2-to-0.3.md](docs/compatibility/0.2-to-0.3.md).

### Added
- Warning code **`INCOMPLETE_DOCUMENT`** (2026-12-24, SPEC §5.7): the document lacks a part or a piece of data that its
  type normally has (the back of an identity card, a page, the company registry number of a deed filed before
  registration). The message says what is missing; `field` points to the missing data or is `null`. A verifiable fact,
  never a guess about the legal state of the document. Additive: codes are extensible, the schema does not change.
- Document type **2003 `articles_of_association`** (category `company_registry_extract`): deed of incorporation and/or
  articles of association (atto costitutivo / statuto, Gesellschaftsvertrag / Satzung, statuts, Memorandum and Articles
  of Association…). In AML checks it is often used like a registry extract, but it is a different document: its data
  are those at the date of the deed.
- Document type **1005 `tax_id_card`** (category `identity_document`): card carrying the holder's personal tax
  number (Italian tessera sanitaria / tessera del codice fiscale). Rule for identity scans: a primary identity
  document together with other identity-type documents of the same person is not a bundle (8000); the file is
  classified as the primary document (identity card first), the others are ignored and only mentioned in the summary.
- Field **`data.document.mrz_check`** (SPEC §6.1): result of the MRZ check — format, check digits valid or
  invalid with the failing ones, and comparison of the MRZ with the printed data (`match` / `mismatch` /
  `not_compared`). `mrz` is now written also when its check digits fail. Lets a reader judge the reliability of
  the identity data from the .daiocr file alone. Reference implementation: `daiocr.mrz` (Python).
- Local names of registry extracts (2001) for the European countries; local names of 2003.
- Local names of passports (1001), identity cards (1002) and residence documents (1004) for the EU, EEA and
  Switzerland. 1004 now explicitly covers the residence documents of Union citizens and their family members
  (Directive 2004/38/EC) and those of the Withdrawal Agreement, not only permits of third-country nationals.
- SPEC §6: identity documents are classified by the printed title (a bare "residence" / "domicile" is an address
  label); identity card prevails over a residence document in the same file. SPEC §6.1: recommendation not to add
  `NOTE` warnings on fields confirmed by a valid MRZ.
- Registry `registry_version` 3, `spec_version` 0.3. Schema `schema/daiocr-0.3.schema.json`.
- Reference conversions `tests/fixtures/v0.1-to-0.3/`, `tests/fixtures/v0.2-to-0.3/`; legacy files `tests/fixtures/v0.2/`.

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
