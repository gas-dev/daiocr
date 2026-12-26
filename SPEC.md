# Duevio AI OCR — `.daiocr` File Format Specification

**Version:** 0.4
**Status:** **beta** — usable, but may still change. The first stable version will be explicitly marked as *stable* (see [VERSIONING.md](VERSIONING.md)).
**Date:** 2026-12-21
**Previous versions:** [0.1](spec/archive/SPEC-0.1.md), 0.2 (tag `v0.2-beta`), [0.3](spec/archive/SPEC-0.3.md) · changes and compatibility analysis: [docs/compatibility/0.1-to-0.2.md](docs/compatibility/0.1-to-0.2.md), [docs/compatibility/0.2-to-0.3.md](docs/compatibility/0.2-to-0.3.md), [docs/compatibility/0.3-to-0.4.md](docs/compatibility/0.3-to-0.4.md)
**Editor:** Duevio AI Department
**Schema:** [`schema/daiocr-0.4.schema.json`](schema/daiocr-0.4.schema.json) · **Registry:** [`registry/`](registry/) · **AI kit:** [`ai/`](ai/) · **Examples:** [`examples/`](examples/)

---

## 1. Purpose

A `.daiocr` file is a **JSON** file that always accompanies a scanned document (PDF or image).
It is created (or rewritten) by the OCR engine every time the document is read, and it contains:

1. a **short description** of the content (max 300 characters);
2. the **classification** of the document type;
3. the **key entities** (persons and organizations) mentioned in the document;
4. the extracted **structured data**, with a fixed structure that depends on the document type;
5. the **text of every page**, individually selectable.

The goal is that anyone (a program, a database, another AI) can understand what a document contains
**without running OCR again** and without opening the original file.

---

## 2. Principles

| # | Principle | In practice |
|---|---|---|
| P1 | **Lives next to the original** | Same folder, same name + `.daiocr`. |
| P2 | **Always the same structure** | Every defined field is always present, at every level (including `pages[]`, `warnings[]` and the data profiles). If the document does not contain the data, the value is `null` (or an empty list `[]`). Fields are never omitted, and producers never add keys the specification does not define (extra data goes into `additional_fields`, §8.4). The JSON Schema enforces both rules. |
| P3 | **Never invent** | Only what is read in the document is filled in. Data that is inferred rather than read must be flagged with a `warning` of code `INFERRED` (§5.7). |
| P4 | **European by design** | No field is specific to a single country. National identifiers (Italian codice fiscale, REA, SIREN, HRB…) are entries in a list with scheme + country. |
| P5 | **English for everything technical** | The whole protocol is in English: field names, enumerated values, codes, warning codes and messages, schema, documentation. Field names are never translated. Values **read** from the document stay in the document's language (names of persons and organizations are written in the plain form, with the printed name in `original_name`, §8.5); **generated** texts (descriptions) are in the language chosen by whoever runs the engine, declared in `generated_language` (§5.3). |
| P6 | **Evolvable** | Each version adds document types. A reader must ignore fields it does not know (a file written with a newer version stays readable). Document types live in a public registry with permanent IDs that only grows (§5.4.2). Versions and compatibility rules: §13 and [VERSIONING.md](VERSIONING.md). |
| P7 | **Explicit about what was done** | Every processing step records whether it was performed (`processing.steps`, §5.2.1). An empty result means "nothing found" only if its step is `completed`. |

---

## 3. File name and location

```
scans/
├── id_card_rossi.pdf
├── id_card_rossi.pdf.daiocr      ← sidecar
├── registry_extract_acme.jpg
└── registry_extract_acme.jpg.daiocr
```

- **Rule (mandatory):** `<full original file name including extension>.daiocr` — e.g. `doc.pdf` → `doc.pdf.daiocr`.
  The original extension is kept to avoid collisions (`doc.pdf` and `doc.jpg` in the same folder)
  and so that the original can be found by simply removing `.daiocr`.
- `source.file_name` must equal the `.daiocr` file name without the `.daiocr` suffix.
- If the original is renamed or moved, the `.daiocr` must be renamed or moved with it.
- Encoding: **UTF-8**, valid JSON, no BOM.
- Proposed MIME type: `application/vnd.duevio.daiocr+json`.
- The file contains the **SHA-256** hash of the original: if the original changes, the `.daiocr` can be detected as stale.

### 3.1 History of previous versions

When a document is processed again, the previous `.daiocr` is **kept** as history, but renamed so that it is
clearly not the valid one.

```
scans/
├── id_card_rossi.pdf
├── id_card_rossi.pdf.daiocr          ← the ONLY valid file (latest processing)
├── id_card_rossi.pdf.daiocr.old1     ← first processing (oldest)
├── id_card_rossi.pdf.daiocr.old2
└── id_card_rossi.pdf.daiocr.old3     ← processing just before the current one
```

- **Only the file named exactly `<original>.daiocr` is valid.** Any file with a `.oldN` suffix is history and must be
  ignored by readers, indexers and databases.
- On reprocessing, the producer renames the current `<original>.daiocr` to `<original>.daiocr.old<N>`, where `N` is the
  highest existing number + 1 (starting from `old1`), then writes the new `<original>.daiocr`.
  **Higher number = more recent.** Existing history files are never renamed or modified.
- The new file must be completely written (under a temporary name in the same folder) **before** the current one is
  touched, so that a failed write never leaves the document without its valid `.daiocr`.
- History files keep their content unchanged (including their own `processing.generated_at`).
- Cleanup is up to the user: all history can be removed with a single filter, e.g. `*.daiocr.old*`.
- The specification does not impose a maximum number of history files; a producer may offer a configurable limit
  (deleting the oldest first).
- If the original is renamed, moved or deleted, its history files follow the same rule as the `.daiocr` (§3, §10).

---

## 4. Overall structure

```jsonc
{
  "daiocr_version": "0.4",            // specification version
  "source":         { ... },          // the original file
  "processing":     { ... },          // when it was generated, which steps were run, with which engines
  "generated_language": "it",         // language of generated texts (ISO 639-1)
  "summary":        "...",            // max 300 characters
  "document_type":  { ... },          // classification
  "documents":      [ ... ],          // documents contained in the file; [] unless multiple_documents (§5.4.1)
  "key_entities":   { ... },          // key persons and organizations (ALWAYS present)
  "data":           { ... },          // structured data, depends on the type; null for multiple_documents
  "pages":          [ ... ],          // text page by page
  "unreadable_fields": { ... },       // fields that are null because unreadable (§9.1)
  "warnings":       [ ... ]           // reading problems, uncertain data
}
```

The block order is designed for reading: whoever opens the file immediately sees *what it is* and *who it is about*;
the long page text is at the end.

---

## 5. Common blocks

### 5.1 `source`

| Field | Type | Description |
|---|---|---|
| `file_name` | string | Name of the original file. |
| `mime_type` | string | E.g. `application/pdf`, `image/jpeg`. |
| `size_bytes` | integer | File size. |
| `sha256` | string | SHA-256 of the original file. Readers that act on the data (e.g. identity checks) should compare it with the original when they have it: a valid `.daiocr` next to a changed original describes another file. |
| `page_count` | integer | Number of pages (1 for an image). |

### 5.2 `processing`

Describes **how and when** the file was produced and **which steps** were performed, each with its own engine.

| Field | Type | Value | Description |
|---|---|---|---|
| `generated_at` | string | **required** | Date and time this `.daiocr` was written, ISO 8601 with offset, e.g. `2026-12-08T10:15:00+01:00`. |
| `revision` | integer | **required** | Processing number for this original: `1` the first time, then +1 at each rewrite (§3.1). |
| `producer` | object \| null | nullable | The program that wrote the file: `{ "name", "version" }`, e.g. `duevio-ai-ocr` `0.2.0`. |
| `steps` | object | **required** | Status and engine of every processing step (§5.2.1). |
| `detected_languages` | string[] | `[]` if none | Languages detected in the document, ISO 639-1 (`it`, `en`, `de`…). |

The page count is not here but in `source.page_count` (§5.1), because it describes the document, not the processing.

> Changed in 0.2: `processing.ocr_engine` and `processing.ai_engine` were replaced by `processing.steps`
> (compatibility analysis: [docs/compatibility/0.1-to-0.2.md](docs/compatibility/0.1-to-0.2.md)).

#### 5.2.1 `processing.steps` — what was done, by which engine

A `.daiocr` can be written **in stages**: the page text and the summary are often ready before the structured
extraction, and a step can be redone with another engine after a failure. `steps` records, for each step, whether it
was performed and by whom, so that a reader can tell **"nothing found"** from **"not searched yet"**.

```jsonc
"steps": {
  "ocr":            { "status": "completed",      "engine": { "name": "example-ocr", "version": "1.0" },  "completed_at": "2026-12-09T10:00:05+01:00", "fallback_from": null, "message": null },
  "classification": { "status": "completed",      "engine": { "name": "model-a", "version": "2026-11" },  "completed_at": "2026-12-09T10:00:09+01:00", "fallback_from": null, "message": null },
  "summary":        { "status": "completed",      "engine": { "name": "model-a", "version": "2026-11" },  "completed_at": "2026-12-09T10:00:09+01:00", "fallback_from": null, "message": null },
  "key_entities":   { "status": "not_performed",  "engine": null, "completed_at": null, "fallback_from": null, "message": null },
  "data":           { "status": "completed",      "engine": { "name": "model-b", "version": "2026-10" },  "completed_at": "2026-12-09T10:01:30+01:00",
                      "fallback_from": { "name": "model-a", "version": "2026-11" }, "message": "model-a timed out; retried with model-b" }
}
```

**The five steps** — always all present:

| Step | Produces |
|---|---|
| `ocr` | `pages[].text`, `pages[].confidence`, `pages[].language`, `processing.detected_languages` |
| `classification` | `document_type`, `documents` |
| `summary` | `summary`, `documents[].description` |
| `key_entities` | `key_entities` |
| `data` | `data`, `unreadable_fields`, the data-related `warnings` |

**Fields of a step** — all always present:

| Field | Type | Description |
|---|---|---|
| `status` | enum | `completed` · `not_performed` · `failed` · `not_applicable` · `unknown` (meanings below). |
| `engine` | object \| null | `{ "name", "version" }` of the engine that performed the step (`version` = model / release); `null` if not performed or not declared. |
| `completed_at` | string \| null | When the step finished successfully (ISO 8601 with offset); `null` unless `completed`. |
| `fallback_from` | object \| null | If this result comes from a fallback, the engine that was tried first and failed; otherwise `null`. Lets results be compared across engines. |
| `message` | string \| null | Short English note, e.g. the reason of a failure or of a fallback. |

**Statuses and what they mean for the content**

| `status` | Meaning | Content of the step's blocks |
|---|---|---|
| `completed` | The step ran successfully. | The values are the result. **Empty lists and `null` mean "nothing found / absent".** |
| `not_performed` | The step has not been run (yet). | Neutral empty values (table below). Nothing can be concluded from them. |
| `failed` | The step was attempted and failed; `message` says why. | Neutral empty values, as for `not_performed`. |
| `not_applicable` | The step does not apply. Only valid for `data` when the category has no data profile (`other`, `unknown`, `multiple_documents`). | `data` = `null`. |
| `unknown` | The status was not recorded. **Only for files converted from version 0.1**, which had no steps. | The values are kept as they were; a reader should treat empty results as uncertain. Producers must not write `unknown` in new files. |

**Neutral empty values** when a step is `not_performed` or `failed`:

| Step | Neutral values |
|---|---|
| `ocr` | every `pages[].text` = `""`, `confidence` and `language` = `null`, `detected_languages` = `[]` (the `pages` entries are still present, one per page) |
| `classification` | `document_type` = `{ "type_id": 0, "category": "unknown", "subtype": null, "label": null, "country": null, "confidence": 0 }`, `documents` = `[]` |
| `summary` | `summary` = `""`, every `documents[].description` = `""` |
| `key_entities` | `persons` = `[]`, `organizations` = `[]` |
| `data` | `data` = `null` |

**Rules**
- If `classification` is not `completed`, `data` cannot be `completed`.
- When a step is completed in a later run, the file is rewritten with the step's results, its new status and engine,
  following the history rule (§3.1): the previous file becomes `.oldN`, `revision` grows by one.
- Steps not redone in a rewrite keep their previous status, engine and `completed_at`.

### 5.3 `generated_language` and `summary`

**`generated_language`** — 2-letter **ISO 639-1** language code (`it`, `en`, `de`, `fr`, `es`…) stating the language
of the texts **generated** by the engine:
- `summary` (document description);
- `data.company.activity_description` (company description);
- `key_entities.*.context` (note on each key entity);
- `documents[].description` (description of each document in a multi-document file);
- in the future, any other text the engine writes rather than copies from the document.

The language is **not set by the specification**: it is chosen by whoever runs the engine (configuration, user preference).
The specification only requires declaring it. A reader finding `"en"` knows the descriptions are in English,
even if the document is an Italian company registry extract.

It does not apply to: values read from the document (names, addresses, `label`…), which stay as written,
or to page text, whose language is in `pages[].language` and `processing.detected_languages`.

> Note: ISO 639-1 is **lowercase** (`it` = Italian, `en` = English), so it cannot be confused with the
> **uppercase** ISO 3166 country codes (`IT` = Italy) used elsewhere in the file.

**`summary`** — string of **at most 300 characters** (Unicode, spaces included) describing the content in a way that is
useful for search, written in the `generated_language`.
Example (`"en"`): *"Italian electronic identity card of Mario Rossi, born in Milan on 1980-03-12, issued by the Municipality of Milan, valid until 2031-03-12."*

### 5.4 `document_type`

| Field | Type | Description |
|---|---|---|
| `type_id` | integer | **Required.** Stable ID of the type from the document type registry (§5.4.2), e.g. `1002` = identity card. |
| `category` | enum | Top-level category (see table below). Determines the shape of `data`. |
| `subtype` | string \| null | Specific type (see tables in §6 and §7). |
| `label` | string \| null | Document name as it appears, in the original language (e.g. "Carta d'identità", "Visura ordinaria società di capitale"). |
| `country` | string \| null | Issuing country, ISO 3166-1 alpha-2 (`IT`, `DE`, `FR`…). |
| `confidence` | number | Classification confidence, 0–1. |

**Categories**

| `category` | Description | Section |
|---|---|---|
| `identity_document` | A person's identity document | §6 |
| `company_registry_extract` | Company document from a register or filed with it: registry extract (e.g. Italian visura camerale), beneficial ownership extract, articles of association | §7 |
| `other` | The type is recognized but has no data profile yet (e.g. contract, newspaper article, invoice). `subtype` is a free English `snake_case` name (`contract`, `newspaper_article`, `invoice`…); `data` = `null` | — |
| `unknown` | The type cannot be recognized; `subtype` = `null`, `data` = `null` | — |
| `multiple_documents` | The file contains **two or more** documents (e.g. identity card + registry extract scanned together); `subtype` = `null`, `data` = `null`, the documents are listed in `documents` | §5.4.1 |

With `other`, `unknown` and `multiple_documents`, **all common blocks** are still filled in, including `key_entities`.
The distinction also helps training: the most frequent `subtype` values under `other` show which profiles to add in later versions.

#### 5.4.1 `documents` — files with several documents

`documents` is always present: `[]` for a single document, **one record per document** contained in the file when
`category` = `multiple_documents` — 2 records for an identity card + a registry extract, 10 records for 10 documents.

```jsonc
"documents": [
  {
    "pages": [1, 2],
    "description": "Italian identity card of Mario Rossi, born in Milan on 1980-03-12, issued by the Municipality of Milan.",
    "document_type": { "type_id": 1002, "category": "identity_document", "subtype": "identity_card", "label": "Carta di identità", "country": "IT", "confidence": 0.97 }
  },
  {
    "pages": [3, 4, 5],
    "description": "Registry extract of ACME S.r.l., Milan: sole director Mario Rossi, shareholders Mario Rossi and Giulia Bianchi.",
    "document_type": { "type_id": 2001, "category": "company_registry_extract", "subtype": "registry_extract", "label": "Visura ordinaria società di capitale", "country": "IT", "confidence": 0.95 }
  },
  {
    "pages": [6],
    "description": "Letter from ACME S.r.l., signed by Mario Rossi, asking a bank to open a current account.",
    "document_type": { "type_id": 9004, "category": "other", "subtype": "cover_letter", "label": null, "country": "IT", "confidence": 0.80 }
  }
]
```

| Field | Type | Description |
|---|---|---|
| `pages` | integer[] | Pages of the file that belong to this document, in reading order. |
| `description` | string | **Required.** Generated description of this document, max 300 characters, in `generated_language` (like `summary`, but for this document only). |
| `document_type` | object | Classification of this document, same fields as §5.4 (`category` cannot be `multiple_documents`). |

**Rules**
- The AI must identify **which documents** the file contains and **which pages** belong to each one.
- Every page of the file belongs to **exactly one** document; together the `pages` lists cover 1…`page_count`.
  A blank page (e.g. a separator) goes with the document it follows.
- Entries are ordered by their first page. Pages need not be contiguous (e.g. pages scanned out of order).
- The top-level `document_type` describes the bundle: `category` = `multiple_documents`, `subtype` and `label` = `null`,
  `country` = the common country or `null`, `confidence` = confidence that the split is correct.
- **No structured data:** `data` = `null`, because the file is not a single document and type-specific fields
  (document number, company name…) cannot be assigned to one profile. Split the file to get them.
- **All names are collected:** `key_entities` lists every key person and organization read in all the documents,
  with roles and `pages` merged; `pages` shows which document each entity comes from.
- `summary` describes the whole bundle and names the documents it contains.

#### 5.4.2 Document type registry and `type_id`

All document types are listed in a **public registry** published with the specification:
[`registry/document-types.json`](registry/document-types.json) (machine-readable) and
[`registry/README.md`](registry/README.md) (tables). Each type has a **permanent numeric ID**, written in the file as
`document_type.type_id` (and `documents[].document_type.type_id`), so a reader can recognize a document with one number,
without parsing names.

```jsonc
"document_type": { "type_id": 1003, "category": "identity_document", "subtype": "driving_licence", ... }
```

**ID ranges** — each category has a block of 1000 IDs:

| Range | `category` |
|---|---|
| 0 | `unknown` |
| 1000–1999 | `identity_document` (1001 passport, 1002 identity card, 1003 driving licence, 1004 residence permit, 1999 other) |
| 2000–2999 | `company_registry_extract` (2001 registry extract, 2002 beneficial ownership extract, 2003 articles of association, 2999 other) |
| 3000–7999 | reserved for future categories (invoices, financial statements…) |
| 8000 | `multiple_documents` |
| 9000–9999 | `other` (9000 = subtype not in the registry, 9001 contract, 9002 newspaper article…) |

**Rules**
- `type_id` is always present and never `null`: every combination of `category` / `subtype` has an ID
  (`0` for unknown, `8000` for multiple documents, `9000` for an `other` subtype that is not in the registry).
- `type_id`, `category` and `subtype` must match the registry. `category` and `subtype` are always written too,
  so the file stays readable without the registry.
- **Backward compatibility:** the registry only grows. IDs are never deleted, reused or changed in meaning;
  a retired type stays with `status: "deprecated"` and `replaced_by`. A reader that finds an unknown `type_id`
  (file written with a newer registry) must not fail and falls back on `category` / `subtype`.
- Every change increases `registry_version`; each type records the spec version that introduced it (`since`).

### 5.5 `key_entities` — always present

This block is designed for **archiving / databases**: it lists every *relevant* person and organization found in the document,
whatever the document type. It answers questions such as
*"which documents mention Mario Rossi?"* or *"which documents concern ACME S.r.l.?"*.

**The structure is always complete, but the data may be minimal.** An identity document gives name, birth date
and identifiers; a newspaper article or a contract often gives only a name and a role. The structure does not change:
**the only field that must have a value is the name** (`full_name` for persons, `name` for organizations); everything else
is `null` or `[]` when the document does not provide it. All fields are defined even if, for many documents,
they will stay empty.

```jsonc
"key_entities": {
  "persons": [
    {
      "full_name": "MARIO ROSSI",        // REQUIRED: the name in plain form (A-Z and spaces, §8.5), in the printed order
      "given_names": "MARIO",            // null if it cannot be split
      "surname": "ROSSI",
      "original_name": null,             // added in 0.4: the name as printed when it is not plain (§8.5)
      "birth_date": "1980-03-12",        // helps tell homonyms apart; null if absent
      "roles": ["holder"],               // roles in the document; [] if uncertain
      "affiliations": [                  // on whose behalf the person acts / which organization they are linked to
        { "organization": "ACME S R L", "role": "legal_representative" }   // plain form of the organization's name
      ],
      "identifiers": [ { "scheme": "TIN", "country": "IT", "value": "RSSMRA00A00Z000X", "local_name": "Codice fiscale" } ],
      "context": null,                   // short generated note: why the entity is relevant (max 200 chars, language = generated_language)
      "is_primary": true,                // main subject of the document
      "pages": [1]                       // pages where it appears
    }
  ],
  "organizations": [
    {
      "name": "ACME S R L",              // REQUIRED: plain form (A-Z, 0-9 and spaces, §8.5)
      "original_name": { "name": "ACME S.r.l.", "script": "Latn" },   // added in 0.4: as printed (§8.5)
      "roles": ["subject"],
      "identifiers": [ { "scheme": "VAT", "country": "IT", "value": "IT00000000001", "local_name": "Partita IVA" } ],
      "context": null,
      "is_primary": true,
      "pages": [1, 2]
    }
  ]
}
```

**Usage with different documents**

| Document | Persons | Organizations |
|---|---|---|
| Identity card | the holder (`holder`, `is_primary`), with full data | — |
| Company registry extract | directors, auditors, shareholders, attorneys, with their roles | the company (`subject`, `is_primary`), corporate shareholders (`shareholder`) |
| Contract between A and B | the signatories (`signatory`), with `affiliations` to the organization they represent | A and B (`party`); both `is_primary` if the contract is between equals |
| Newspaper article | persons mentioned (`mentioned`), the one the article is about with `is_primary`; often only the name and `context` | organizations mentioned (`mentioned`) |

**Rules**
- The same person or organization appears **only once**, with all roles and pages merged,
  when the document shows it is the same entity.
- **Homonyms**: two entities with the same name stay **separate** if the document allows telling them apart
  (birth dates, identifiers, incompatible roles). When in doubt, keep them separate and add a `warning`.
- **Uncertain roles**: `roles: []` rather than an invented role.
- `is_primary` may be `true` for **none, one or several** entities (e.g. an article without a main subject: none).
- Only *key* entities are included. **Excluded** are the persons and bodies that only *issue, certify or record*
  the document: notaries, issuing authorities (municipality, police, ministry…), chambers of commerce and business
  registers, the clerk who signed a stamp. When useful, they are kept in the type data instead
  (e.g. `data.document.issuing_authority`, `data.registry`), not in `key_entities`.
  Exception: they are included, with the normal roles, when they are themselves a subject of the content
  (e.g. a newspaper article about a notary, a contract signed by a chamber of commerce as a party).

**Role vocabulary** (extensible):
- *Identity:* `holder`
- *Companies and registries:* `subject`, `director`, `chairman`, `ceo`, `managing_director`, `sole_director`, `board_member`,
  `statutory_auditor`, `auditor`, `shareholder`, `partner`, `beneficial_owner`, `legal_representative`,
  `attorney`, `liquidator`, `founder`, `secretary`, `judicial_representative` *(added in 0.4)*
- *Trusts and similar legal arrangements (added in 0.4):* `trustee`, `settlor`, `protector`, `beneficiary`
- *Contracts and deeds:* `party`, `signatory`, `guarantor`, `witness`
- *General texts (articles, letters…):* `author`, `recipient`, `mentioned`
- `other`

### 5.6 `pages`

```jsonc
"pages": [
  { "number": 1, "text": "REPUBBLICA ITALIANA\nCARTA DI IDENTITÀ\n...", "confidence": 0.98, "language": "it" },
  { "number": 2, "text": "...", "confidence": 0.95, "language": "it" }
]
```

- One entry per page, in order, numbered from 1. A single image counts as one page.
- The number of entries always equals `source.page_count`: a page with no recognized text (blank, photo only,
  unreadable) **keeps its number** with `"text": ""`.
- `text` is the raw OCR text, with `\n` for line breaks. When a separate OCR engine read the document, the producer
  writes its output here itself: never the copy returned by a language model, which may silently change a digit or a word.
- Every entry has all four fields: `number`, `text`, `confidence` (0–1 or `null`), `language` (ISO 639-1 or `null`).
- A single page can be extracted simply with `pages[n-1]`.

### 5.7 `warnings`

List of objects reporting unreadable pages, expired documents, uncertain data, MRZ inconsistent with the visual zone, etc.
Every entry has **all three fields**:

```json
{ "code": "DOCUMENT_EXPIRED", "message": "The document expired on 2025-06-30.", "field": "data.document.expiry_date", "reason": null }
```

| Field | Type | Description |
|---|---|---|
| `code` | string | `UPPER_SNAKE_CASE` code (list below). |
| `message` | string | Explanation in English. |
| `field` | string \| null | Path of the field concerned (same notation as `unreadable_fields`), `null` if the warning is about the whole document. |
| `reason` | string \| null | Machine-readable reason, `snake_case`, from the list given for the code below; `null` when the code defines no reasons. The human explanation stays in `message`. *(added in 0.4)* |

**Warning codes** (extensible): `LOW_CONFIDENCE`, `ILLEGIBLE`, `PROBABLY_ILLEGIBLE`, `INFERRED`, `NO_TEXT`,
`POSSIBLE_HOMONYM`, `DOCUMENT_EXPIRED`, `MRZ_MISMATCH`, `INCOMPLETE_DOCUMENT`, `NOTE` (generic note; also used for
plain-text warnings converted from 0.1).

**`INCOMPLETE_DOCUMENT`** (added 2026-12-24) — the document lacks a part, or a piece of data, that its type normally has.
The file is still processed and its data written; the warning tells the reader that the document is not complete and
that a complete one should be requested. The `message` says **what** is missing; `field` is the path of the missing data
when there is one, `null` when a whole side or page is missing. Examples:

```json
{ "code": "INCOMPLETE_DOCUMENT", "message": "Only the front of the identity card is present: the back is missing.", "field": null, "reason": "missing_side" }
{ "code": "INCOMPLETE_DOCUMENT", "message": "No registry number is printed for the company: the deed may precede its registration.", "field": "data.company.identifiers", "reason": "missing_data" }
```

Reasons of `INCOMPLETE_DOCUMENT` (extensible):

| `reason` | Meaning | `field` |
|---|---|---|
| `missing_side` | One side of a two-sided document is not in the file (the back of an identity card). | `null` |
| `missing_page` | A page is announced (page numbering, a missing `_pag2` photo) but not in the file. | `null` |
| `missing_data` | A data item that the document type always prints is not printed (the registry number of a deed filed before registration). | path of the missing data |

Reasons of `INFERRED` (extensible; added in 0.4):

| `reason` | Meaning | `field` |
|---|---|---|
| `transliterated` | A name was converted to the plain form by the producer, because the document prints it neither in Latin letters nor in an MRZ (§8.5). | path of the name |

Rules:
- It states a **verifiable fact** about the file (a side, a page or a data item that is not there), never a guess about
  the legal state of the document (draft, pending registration…). The reason belongs in `message`.
- A producer writes it only when the missing part is checked against the text or the pages, not from the model's opinion
  alone. Fields that would be on the missing part follow §9.1 (`probably_illegible`, "on a missing page"); no other
  `ILLEGIBLE` / `PROBABLY_ILLEGIBLE` warning is needed for them.
- A passport, or any one-sided document, is not incomplete because it has one side.

> Changed in 0.2: plain-string warnings are no longer allowed, and `field` is always present.
> Changed in 0.4: `reason` is always present (`null` for every code that defines no reasons).

---

## 6. Category `identity_document`

**Subtypes (`document_type.subtype`)** — IDs from the registry (§5.4.2)

| `type_id` | `subtype` | Examples |
|---|---|---|
| 1001 | `passport` | Passport (ICAO TD3 MRZ) |
| 1002 | `identity_card` | Identity card (paper or electronic), Italian carta d'identità, German Personalausweis, French CNI… |
| 1003 | `driving_licence` | Driving licence (EU model) |
| 1004 | `residence_permit` | Residence permit or residence document: permits of third-country nationals (EU uniform format), registration certificates, residence cards and permanent residence documents of Union citizens and their family members (Directive 2004/38/EC), Withdrawal Agreement residence documents. Permesso di soggiorno (IT), Aufenthaltstitel (DE), Titre de séjour (FR), Dokument ta' residenza (MT)… — full list in the registry |
| 1005 | `tax_id_card` | Tax identification card (Italian tessera sanitaria / codice fiscale). When it shares a file with a primary identity document, the file is classified as the primary document |
| 1999 | `other_identity` | Other identity document |

**Classification by the printed title.** The subtype is decided by the title printed on the document, in any of its
languages (local names in the registry), not by single words of the field labels:
- a card titled as a residence permit or residence document is `residence_permit` (1004), also when it prints an
  "identity document number" or when the producer first read it as an identity card;
- a bare "residence", "residenza", "domicile", "Wohnort", "prebivališče"… is the label of the holder's address on many
  identity cards and decides nothing;
- when the file prints both the title of a national identity card and that of a residence document, the identity card
  prevails (rule for identity scans, 1005);
- for documents of states without a registry entry, the producer relies on the printed title and the MRZ alone.

**`data` structure** — **identical for all subtypes**; fields a given document does not show stay `null`.

```jsonc
"data": {
  "document": {
    "type": "identity_card",            // = document_type.subtype
    "number": "CA12345AB",
    "issuing_country": "IT",
    "issuing_authority": "Comune di Milano",
    "place_of_issue": "Milano",
    "issue_date": "2021-03-15",
    "expiry_date": "2031-03-12",
    "is_expired": false,                // computed at processing date
    "mrz": "C<ITACA12345AB...",         // raw MRZ line(s), if present (also when its check digits fail)
    "mrz_check": {                       // null when mrz is null; required when an MRZ is present (§6.1)
      "format": "TD1",                   // TD1 | TD2 | TD3 | other
      "check_digits": "valid",           // valid | invalid: every ICAO 9303 check digit recomputed
      "failed_checks": [],               // document_number | birth_date | expiry_date | optional_data | composite
      "visual_zone": "match",            // match | mismatch | not_compared: MRZ values vs the printed (visual) data
      "mismatched_fields": []            // number | birth_date | expiry_date | surname | sex
    },
    "driving_categories": []            // driving licence only: [{ "category": "B", "issue_date": "..." | null, "expiry_date": "..." | null }]
  },
  "holder": {
    "surname": "ROSSI",                  // names in plain form (§8.5)
    "given_names": "MARIO",
    "full_name": "MARIO ROSSI",
    "original_name": null,               // added in 0.4: the name as printed when it is not plain (§8.5)
    "sex": "M",                          // M | F | X | null
    "birth_date": "1980-03-12",
    "birth_place": "Milano",
    "birth_country": "IT",
    "nationalities": ["IT"],             // citizenships (one or more), ISO 3166-1 alpha-2
    "address": { /* see §8.1 */ },
    "identifiers": [                     // tax code, TIN, personal number…
      { "scheme": "TIN", "country": "IT", "value": "RSSMRA00A00Z000X", "local_name": "Codice fiscale" }
    ],
    "height_cm": 178,
    "eye_color": null,
    "marital_status": null,
    "protection_status": null           // added in 0.4: stateless | refugee | subsidiary_protection | null (§6.2)
  },
  "additional_fields": {}                // other readable data not covered by the profile (see §8.4)
}
```


### 6.1 Machine-readable zone (`mrz`, `mrz_check`)

When the document shows a machine-readable zone (passports, identity cards, residence permits; ICAO Doc 9303),
`data.document.mrz` holds its lines as read, one per row, **also when its check digits fail**, and
`data.document.mrz_check` holds the result of the check. Without an MRZ both are `null`.

- `format`: `TD1` (3 × 30 characters, ID cards), `TD2` (2 × 36), `TD3` (2 × 44, passports), `other` when the
  lines do not have one of these shapes. Trailing `<` fillers missing from a name row (which has no check digit) are restored
  before checking.
- `check_digits`: `valid` when every check digit (document number, birth date, expiry date, optional data when
  present, composite) is correct; otherwise `invalid`, and `failed_checks` lists the failing ones.
- `visual_zone`: comparison of the MRZ values with the values in `data.document` / `data.holder`, which come from
  the printed (visual) zone of the scan: `match` when every compared field agrees, `mismatch` when at least one
  differs (listed in `mismatched_fields`), `not_compared` when the check digits fail or there is nothing to compare.
  Compared fields: `number`, `birth_date`, `expiry_date` (two-digit year in the MRZ), `surname` (the MRZ may
  truncate it: the printed surname must start with it), `sex`.

`check_digits: valid` with `visual_zone: match` means the identity data of the file are confirmed by two
independent readings of the same document; any other combination tells the reader to check the scan.
The check is deterministic: a reader can recompute it from `mrz` and `data` alone (reference implementation:
`daiocr.mrz.check` in the Python connector). Producers that compare with the printed text of the scan rather than
with `data` may report `mismatch` for a value they then corrected in `data`; they add an `MRZ_MISMATCH` warning.

*Recommendation (not a conformance rule).* A field whose value equals the MRZ, when `check_digits` is `valid`, is
confirmed by the check digits: producers should not add a `NOTE` warning asking to check it (document number, names,
birth date, expiry date, sex, and identifiers equal to the MRZ optional data). Other warnings on the field stay.

---

**`holder.address` is the address printed on the document** (*changed in 0.4: clarified*). It is often, but not
always, the holder's usual residence required by AML rules: a reader must not treat it as a verified residence.

### 6.2 Statelessness and international protection (`protection_status`, added in 0.4)

ISO 3166-1 codes cannot express that a person has no nationality or holds a refugee travel document, yet AML customer
due diligence (Regulation (EU) 2024/1624, Art. 22(1)(a)(iii)) asks for it. `holder.protection_status` records it
**only when the document states it**:

| Value | When |
|---|---|
| `stateless` | MRZ nationality `XXA`, or the document says "stateless person" / "apatride" / "apolide"… |
| `refugee` | MRZ nationality `XXB` or `XXC`, a 1951 Convention travel document, or a residence document stating refugee status |
| `subsidiary_protection` | a residence document stating subsidiary protection |
| `null` | anything else, including when the status is unknown |

`holder.nationalities` stays empty for `stateless`; for refugees it lists the nationality only if the document prints it.

## 7. Category `company_registry_extract`

**Subtypes** — IDs from the registry (§5.4.2)

| `type_id` | `subtype` | Examples |
|---|---|---|
| 2001 | `registry_extract` | Extract from the business register of any European country: Visura camerale (IT), Handelsregisterauszug (DE, CH), Firmenbuchauszug (AT), Extrait Kbis (FR), Uittreksel KvK (NL), Nota simple mercantil (ES), Certidão permanente (PT), Companies House (GB), CRO (IE), MBR company details (MT), Odpis z KRS (PL)… — full list in the registry |
| 2002 | `beneficial_ownership_extract` | Beneficial ownership register extract |
| 2003 | `articles_of_association` | Deed of incorporation and/or articles: Atto costitutivo / Statuto (IT), Gesellschaftsvertrag / Satzung (DE), Statuts (FR), Escritura de constitución / Estatutos (ES), Memorandum and Articles of Association (GB, IE, MT, CY)… Used like a registry extract in AML checks, but it is the company's constitutional document: its data (name, registered office, capital, shareholders, directors) are those **at the date of the deed** and may no longer be current |
| 2999 | `other_company_document` | Other company registry document |

**`data` structure**

```jsonc
"data": {
  "company": {
    "name": "ACME S R L",                // plain form (§8.5)
    "original_name": { "name": "ACME S.r.l.", "script": "Latn" },
    "legal_form": "Società a responsabilità limitata",
    "legal_form_code": "SRL",            // local abbreviation
    "status": "active",                  // active | inactive | in_liquidation | dissolved | bankrupt | unknown
    "incorporation_date": "2015-06-01",
    "registered_office": { /* registered office, address §8.1 */ },
    "headquarters": null,                // principal / administrative office if different; null if the same or absent
    "other_offices": [ { "type": "branch", "address": { } } ],   // local units, branches
    "activity_description": "...",       // description of the business, max 300 words
    "activity_codes": [ { "system": "ATECO", "code": "62.01", "description": "Produzione di software" },
                        { "system": "NACE",  "code": "62.01", "description": null } ],
    "identifiers": [
      { "scheme": "VAT",                    "country": "IT", "value": "IT00000000001", "local_name": "Partita IVA" },
      { "scheme": "TIN",                    "country": "IT", "value": "00000000001",   "local_name": "Codice fiscale" },
      { "scheme": "COMPANY_REGISTRY_NUMBER","country": "IT", "value": "MI-1234567",    "local_name": "Numero REA" },
      { "scheme": "EUID",                   "country": "IT", "value": "ITMI.00000000001", "local_name": null }
    ],
    "share_capital": { "amount": 10000.00, "paid_in": 10000.00, "currency": "EUR" },
    "contacts": { "email": null, "certified_email": "acme@pec.example", "phone": null, "website": null },
    "country_of_incorporation": "IT",    // added in 0.4: country under whose law the entity was created
    "entity_kind": "company"             // added in 0.4: company | partnership | foundation | trust | association | other | null
  },
  "registry": {
    "name": "Registro delle Imprese di Milano Monza Brianza Lodi",
    "country": "IT",
    "extract_date": "2026-11-30",
    "document_number": "T 123456789"     // extract reference number
  },
  "officers": [                           // offices held: directors, auditors, secretaries, attorneys…
    { "person": {                         // party_person (changed in 0.4: more details, all nullable)
        "full_name": "MARIO ROSSI", "given_names": "MARIO", "surname": "ROSSI", "original_name": null,
        "birth_date": "1980-03-12", "birth_place": "Milano", "birth_country": "IT",
        "nationalities": ["IT"], "residence": null, "identifiers": [ ] },
      "roles": ["sole_director", "legal_representative"],
      "appointment_date": "2015-06-01", "term_end": null,
      "nominee": null }                   // added in 0.4: true when the document says the office is held as nominee
  ],
  "shareholders": [                       // shareholders: persons or organizations
    { "type": "person", "name": "MARIO ROSSI", "original_name": null, "identifiers": [ ], "share_percentage": 60.0, "share_value": 6000.00, "nominee": null },
    { "type": "organization", "name": "BETA HOLDING S P A", "original_name": { "name": "Beta Holding S.p.A.", "script": "Latn" },
      "identifiers": [ ], "share_percentage": 40.0, "share_value": 4000.00, "nominee": null }
  ],
  "beneficial_owners": [                  // added in 0.4 (§7.1)
    { "person": { /* party_person */ },
      "interest": { "kind": "ownership", "percentage": 60.0, "description": null },
      "since": "2015-06-01" }
  ],
  "ownership_structure": [                // added in 0.4 (§7.2)
    { "owner": { "type": "organization", "name": "BETA HOLDING S P A", "original_name": { "name": "Beta Holding S.p.A.", "script": "Latn" }, "identifiers": [ ] },
      "owned": { "type": "organization", "name": "ACME S R L", "original_name": { "name": "ACME S.r.l.", "script": "Latn" }, "identifiers": [ ] },
      "share_percentage": 40.0, "relationship": null }
  ],
  "additional_fields": {}                // other readable data not covered by the profile (see §8.4)
}
```

All `officers` and `shareholders` must **also** be listed in `key_entities` (§5.5).

Every key shown above is always present (P2): `activity_codes[].description`, all fields of `share_capital` and
`contacts`, and `officers[].person.birth_date` / `identifiers` are `null` / `[]` when the document does not give them.
`share_capital` itself may be `null` when the document states no capital.

**`activity_description` — at most 300 words.** Describes what the company does, based on the corporate purpose
and the business activity stated in the document. Unlike `summary` (300 *characters*, about the document), this limit is
in **words** because corporate purpose clauses are often long: beyond 300 words it must be summarized, without adding
activities the document does not state. Written in the `generated_language` (§5.3).

**Persons in company documents (`party_person`, changed in 0.4).** Officers and beneficial owners use the same object:
`full_name` (required) plus `given_names`, `surname`, `birth_date`, `birth_place`, `birth_country`, `nationalities`,
`residence` (address §8.1, the residential address as printed) and `identifiers`. These are the details that AML
rules ask for (Regulation (EU) 2024/1624, Art. 62(1)(a)); write only what the document prints.

**Nominees (`nominee`, added in 0.4).** `true` only when the document says that an office or a holding is held as a
nominee (nominee director, nominee shareholder, fiduciary, società fiduciaria, Treuhänder…); `false` when it says it is
not; `null` otherwise. Required by Art. 22(1)(b)(iv) of the same Regulation.

**Trusts and similar legal arrangements (added in 0.4).** A register extract or deed concerning a trust or a similar
arrangement uses the same profile with `company.entity_kind` = `trust`; trustees, settlors, protectors and beneficiaries
are `officers` with the roles of §5.5; the place of administration, when different from the registered office, goes in
`other_offices` with `type` = `administration`.

### 7.1 Beneficial owners (`beneficial_owners`, added in 0.4)

Natural persons the document **itself** names as beneficial owners (beneficial ownership register extracts 2002,
registry extracts that print a beneficial owner section, declarations). Never computed from `shareholders`: a 60 %
shareholder is not written here unless the document says so.

| Field | Description |
|---|---|
| `person` | `party_person` (above) |
| `interest.kind` | `ownership`, `control`, `ownership_and_control`, `senior_managing_official` (no beneficial owner identified, AMLR Art. 22(2)), `other`, or `null` |
| `interest.percentage` | percentage of ownership or voting rights, if printed |
| `interest.description` | the nature of the interest as written (e.g. "control via shareholders' agreement") |
| `since` | date from which the interest is held, if printed (partial date §8.3) |

Every beneficial owner must also be listed in `key_entities` with the role `beneficial_owner`.

### 7.2 Ownership and control structure (`ownership_structure`, added in 0.4)

When the document shows a chain of ownership or control through other entities (AMLR Art. 62(1)(d)), every printed
link is one item: `owner` and `owned` (`type` person | organization, `name`, `identifiers`), `share_percentage` and
`relationship` (as written, e.g. "trustee of", "controls through voting agreement"). Links not printed in the
document are not inferred. `[]` when the document shows no chain.

---

## 8. Shared types and conventions

### 8.1 Address (`address`)

```jsonc
{
  "full": "Via Roma 1, 20121 Milano (MI), Italia",   // as written in the document
  "street": "Via Roma",
  "house_number": "1",
  "postal_code": "20121",
  "city": "Milano",
  "region": "MI",                                    // province / Land / département
  "country": "IT"
}
```

`full` is always filled in when there is an address; the split parts are best effort.

### 8.2 Identifier (`identifier`)

A single structure for **all** person and company identifiers in Europe:

| Field | Description |
|---|---|
| `scheme` | Normalized type (list below). |
| `country` | Country that issued the identifier (ISO 3166-1 alpha-2). |
| `value` | Value as read, without superfluous spaces. |
| `local_name` | Local name, as written in the document: "Codice fiscale", "REA", "SIREN", "HRB", "Steuer-ID", "NIF", "Company number"… |

**Schemes:**
`TIN` (tax identification number, e.g. Italian codice fiscale), `VAT`, `COMPANY_REGISTRY_NUMBER` (REA, HRB, SIREN, Companies House…),
`EUID` (European Unique Identifier, BRIS system), `LEI`, `NATIONAL_ID` (national personal number), `SOCIAL_SECURITY`, `OTHER`.

### 8.3 Formats

- **Dates**: `YYYY-MM-DD` (ISO 8601). If the document shows only the year or month/year, use `YYYY` or `YYYY-MM`.
- **Countries**: ISO 3166-1 alpha-2. **Languages**: ISO 639-1. **Currencies**: ISO 4217.
- **Amounts**: numbers, not strings (`10000.00`, not `"10.000,00 €"`).
- **Codes and identifying numbers** (document number, tax code, VAT number, REA, postal code, house number…):
  **always strings**, never numbers, so leading zeros are kept (`"00123456789"`, not `123456789`).
- **Missing values**: `null`; if the data is illegible or probably illegible, say so in `unreadable_fields` (§9.1). **Empty lists**: `[]`.
- **Technical values** (field names, enums, codes, warning messages): always English.

### 8.4 `additional_fields`

Each data profile (§6, §7) has an `additional_fields` object holding data that is **readable in the document but not
covered by the profile**, so nothing is lost while waiting for a later version.

```json
"additional_fields": {
  "organ_donor": "yes",
  "restrictions": "01 - lenti correttive"
}
```

- Keys in English, `snake_case`; values as read.
- When a key becomes frequent, the next version promotes it to an official profile field.
- `{}` if there is nothing to add.

### 8.5 Names: plain form and `original_name` (added in 0.4)

Names are what other systems type, search and compare: bank transfers, registers, forms, keyboards of another country.
So every name of a person or organization is written in the **plain form**, like the MRZ of a passport:

| Kind | Allowed characters | Fields |
|---|---|---|
| person | capital letters `A`–`Z` and single spaces | `surname`, `given_names`, `full_name` of `key_entities.persons`, `data.holder`, `party_person` (officers, beneficial owners) |
| organization | capital letters `A`–`Z`, digits `0`–`9` and single spaces | `name` of `key_entities.organizations`, `data.company`, `shareholders`, `ownership_structure` owner and owned; `affiliations[].organization` |

No accents, special letters, apostrophes, hyphens, dots or other scripts. The order of the words stays the printed one.
Not covered (they keep the document's language): authorities and registries (`issuing_authority`, `data.registry.name`),
places, addresses and every other read value.

**`original_name`** keeps the name **as printed** whenever it has any character outside the plain set (case aside);
it is `null` when the printed name has only plain letters (and digits) and spaces, such as `Mario Rossi`.

```jsonc
"holder": {
  "surname": "MUELLER", "given_names": "ANNA MARIA", "full_name": "ANNA MARIA MUELLER",
  "original_name": { "full_name": "Anna Maria Müller", "given_names": "Anna Maria", "surname": "Müller", "script": "Latn" },
  ...
}
"organizations": [
  { "name": "ACME S R L", "original_name": { "name": "ACME S.r.l.", "script": "Latn" }, ... }
]
```

- Persons: `{ full_name, given_names, surname, script }`; the three names are those printed, each `null` when it is
  `null` in the plain form. Organizations and the single `name` of shareholders and owners: `{ name, script }`.
- `script`: ISO 15924 code of the printed name, the most frequent script other than Latin among its letters, else `Latn`
  (`Grek`, `Cyrl`, `Hani`, `Arab`, `Geor`…).

**How the plain form is obtained**, in this order:

1. **Identity document with an MRZ** (§6.1): the holder's names as in the MRZ (primary identifier = `surname`,
   secondary = `given_names`, `<` = space). It is the form chosen by the issuing State and the one read at borders
   and banks. When the MRZ cuts the name (the name field is full), rule 2 applies instead.
2. **Latin form printed on the document** (passports and EU identity cards print it next to the national script),
   converted with the DAIOCR table [`registry/name-transliteration.json`](registry/name-transliteration.json):
   ICAO Doc 9303 Part 3 for Latin letters (`Ä`→`AE`, `Ö`→`OE`, `Ü`→`UE`, `Å`→`AA`, `Æ`→`AE`, `Ø`→`OE`, `ß`→`SS`,
   `Ł`→`L`; other letters lose their accent: `É`→`E`, `Ñ`→`N`) and for Cyrillic, ELOT 743 for Greek; every other
   ASCII character becomes a space, then spaces are collapsed. `D'Amico` → `D AMICO`, `Anne-Marie` → `ANNE MARIE`.
3. **Only another script, no MRZ**: the producer transliterates the printed name, with the same table when it covers the
   script, otherwise with the national romanization (Hanyu Pinyin without tones for Chinese, Hepburn for Japanese,
   Revised Romanization for Korean, ICAO Doc 9303 for Arabic), and adds an `INFERRED` warning on the name with
   `reason` `transliterated` (§5.7).

The libraries implement the table (`daiocr.to_plain`, `DaiocrNames.ToPlain`). Converting a 0.3 file applies rule 2 to
every name; a name with characters the table does not cover (for example Chinese) stops the conversion: analyse the
original again.

---

## 9. Data reliability

### 9.1 Absent, illegible, probably illegible

A field without a value is always `null`, but the reason can differ. There are **three states**:

| State | Meaning | How it is written |
|---|---|---|
| **Absent** | The document does not contain the data (e.g. the identity card does not show eye colour). | `null`, no entry in `unreadable_fields` |
| **Illegible** (`illegible`) | The data is there — the label or the written area is visible — but cannot be read (stain, blur, fold, stamp on top). | `null` + `"illegible"` entry |
| **Probably illegible** (`probably_illegible`) | The data cannot be found, but for that document type it should be there (e.g. a passport's expiry date): it is probably illegible, cropped out of the scan or on a missing page. | `null` + `"probably_illegible"` entry |

```json
"unreadable_fields": {
  "data.holder.birth_place": "illegible",
  "data.document.expiry_date": "probably_illegible"
}
```

- `unreadable_fields` is a top-level block, always present; `{}` if everything missing is simply absent.
- The key is the field path (same notation as `warnings[].field`).
- The field value stays `null` rather than a word such as "illegible", so date fields stay dates and numbers stay numbers,
  and readers do not have to handle exceptions.
- An explanatory `warning` may be added (e.g. "stamp covering the birth date").

### 9.2 Confidence

Confidence is given at classification level (`document_type.confidence`) and at page level (`pages[].confidence`).
Doubts about single fields go into `warnings` with the field path, e.g.:

```json
{ "code": "LOW_CONFIDENCE", "field": "data.holder.birth_place", "message": "Text partially illegible" }
```

Per-field confidence is **not** part of 0.4; it is planned for a later version (see §11, §12).

---

## 10. Privacy and security

A `.daiocr` for an identity document contains **personal data** (GDPR) exactly like the original, but already
structured and therefore easier to copy and index. Consequently:
- the `.daiocr` must have **the same permissions** as the original file;
- if the original is deleted, the `.daiocr` must be deleted too;
- public examples in the repository must use **fictitious data only**.

---

## 11. Open questions

1. ~~**Length of `activity_description`**~~ — **Decided (2026-12-08):** at most 300 words (see §7).
2. ~~**File name**~~ — **Decided (2026-12-08):** `document.pdf.daiocr`, i.e. full original name + `.daiocr` (see §3).
3. ~~**Language of `summary`**~~ — **Decided (2026-12-08):** chosen by whoever runs the engine; the file declares it in `generated_language` (ISO 639-1) (see P5, §5.3).
4. ~~**Reprocessing**~~ — **Decided (2026-12-08):** history is kept as `<original>.daiocr.old1`, `.old2`… (higher = more recent); only `<original>.daiocr` is valid (see §3.1).
5. ~~**Notaries, issuing authorities, chambers of commerce as key entities**~~ — **Decided (2026-12-08):** excluded, unless they are a subject of the content; role `notary` removed (see §5.5).
6. ~~**Multiple documents in one PDF**~~ — **Decided (2026-12-08):** category `multiple_documents`, with one record per document (pages, description, classification) in `documents`; `data` = `null`; all names collected in `key_entities` (see §5.4.1).
7. ~~**Per-field confidence**~~ — **Decided (2026-12-08):** postponed. v0.1 keeps confidence on classification and pages, plus `LOW_CONFIDENCE` warnings for doubtful fields (see §9.2).
8. ~~**Absent vs illegible**~~ — **Decided (2026-12-08):** three states — absent, illegible, probably illegible — value always `null`, state in `unreadable_fields` (see §9.1).
9. ~~**Ideas from another draft**~~ — **Decided (2026-12-08):** adopted empty pages with `text: ""`, codes always strings, `nationalities` as a list, `additional_fields`, separate registered office / headquarters, `other` / `unknown` categories, homonym rule; key entities with minimal data (only the name required).
10. ~~**Protocol language**~~ — **Decided (2026-12-08):** the whole protocol and all technical data are in English (see P5).
11. ~~**Document type registry**~~ — **Decided (2026-12-08):** public registry of document types with permanent numeric IDs, written in the file as `type_id`; it only grows, for backward compatibility (see §5.4.2).
12. ~~**Partial analysis**~~ — **Decided (2026-12-09, v0.2):** `processing.steps` records the status of each step; empty results mean "nothing found" only when the step is `completed` (see §5.2.1).
13. ~~**Engine per step**~~ — **Decided (2026-12-09, v0.2):** each step records its own engine and an optional `fallback_from`; `ocr_engine` / `ai_engine` removed (see §5.2.1).
14. ~~**Conformance of optional fields**~~ — **Decided (2026-12-09, v0.2):** every defined key is required at every level (nullable where needed), warnings are always objects, producers add no undefined keys; the schema enforces it (see P2, §5.6, §5.7).

---

## 12. Indicative roadmap

| Version | Status | Content |
|---|---|---|
| 0.1 | beta, superseded | Common structure, `identity_document`, `company_registry_extract`, multiple documents, registry |
| 0.2 | beta, superseded | Processing steps with per-step engines, strict conformance (every key always present), warnings as objects |
| 0.3 | beta, superseded | Company subtype `articles_of_association` (2003); European local names for registry extracts; MRZ check |
| **0.4** | **beta, current** | AML data (Regulation (EU) 2024/1624): beneficial owners, ownership structure, nominees, protection status, more person details, trusts |
| 0.5 | planned | Invoices, financial statements; per-field confidence |
| 0.6 | planned | Contracts, notarial deeds, powers of attorney |
| 1.0 | planned — **first stable** | Stable specification and schema; from then on only backward-compatible changes within 1.x |

---

## 13. Versions and compatibility

- `daiocr_version` is `MAJOR.MINOR`. All `0.x` versions are **beta**; the first stable version will be explicitly
  declared *stable* (in this header, the README, the CHANGELOG and a Git tag). Full policy: [VERSIONING.md](VERSIONING.md).
- **New implementations should always write the latest version** (currently 0.4) and read every published version.
- Readers identify the version from `daiocr_version` and validate a file against **the schema of its own version**
  (`schema/daiocr-<version>.schema.json`); published schemas are never modified.
- Files of an older version can be converted to the current one with a documented, deterministic migration;
  the official connectors do it automatically when reading (`daiocr migrate` rewrites files on disk).
- Every version comes with a compatibility analysis in [`docs/compatibility/`](docs/compatibility/).
