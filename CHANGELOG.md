# Changelog

## 0.1 — 2026-12-08 (draft)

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
