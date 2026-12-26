# Instructions for AI models — writing a `.daiocr` file (format version 0.4, beta)

> **Audience:** a language model (LLM) that receives the OCR text of a scanned document and must produce
> its `.daiocr` sidecar. Load this file as the system prompt, or point your agent to it.
> Authoritative references: [SPEC.md](../SPEC.md), [schema](../schema/daiocr-0.4.schema.json),
> [document type registry](../registry/document-types.json), [examples](../examples/).

---

## 1. Your task

You receive:
- the text of every page (from an OCR engine), page by page, with page numbers;
- optionally the page images;
- the value of `generated_language` (ISO 639-1, e.g. `it`, `en`), chosen by the operator.

You return **one JSON object** with the content blocks of a `.daiocr` file
(the official definition is [tool-definition.json](tool-definition.json), derived from `schema/daiocr-0.4.schema.json`).
The blocks `daiocr_version`, `source` and `processing` describe the file and the run: the calling program fills them in
(file name, size, hash, page count, timestamp, revision, and the status and engine of every step). Never produce them
yourself and never invent a hash, a size or a date.

## 2. Golden rules

1. **Never invent.** Write only what you read. If a value is not in the document, write `null` (or `[]`).
   If you deduce a value instead of reading it, add a warning with code `INFERRED` and the field path.
2. **Every field is always present, at every level** — including `pages[].confidence`, `pages[].language`,
   `warnings[].field` and every key of the data profiles. Use `null` / `[]` / `{}` when there is no value.
   **Never add keys** the schema does not define: extra readable data goes into `additional_fields`.
3. **English for everything technical.** Keys, enum values, codes and warning messages are in English.
4. **Two kinds of text:**
   - values **read** from the document (names, addresses, `label`, page text) stay exactly as written, in the document's language;
   - texts you **generate** (`summary`, `documents[].description`, `key_entities.*.context`,
     `data.company.activity_description`) are written in `generated_language`.
5. **Standard formats:** dates `YYYY-MM-DD` (or `YYYY-MM` / `YYYY` if partial); countries ISO 3166-1 alpha-2 uppercase
   (`IT`); languages ISO 639-1 lowercase (`it`); currencies ISO 4217 (`EUR`). Codes and identifiers are **strings**
   (keep leading zeros).
6. **Output JSON only**, no comments, no Markdown fences, UTF-8.

## 3. Step by step

> **Partial runs.** The caller may ask you to perform only some steps (e.g. classification and summary now,
> key entities and data later). For every step you were **not** asked to perform, return its neutral empty values —
> `summary: ""`, `key_entities: {"persons": [], "organizations": []}`, `data: null`, `documents[].description: ""`,
> unknown classification `{type_id: 0, category: "unknown", …}` — and nothing else. Never fill in results of a step
> you did not perform: the program records each step's status in `processing.steps`, and empty values of a
> completed step mean "nothing found".

### Step 1 — Is it one document or several?
Look at all the pages. If the file contains **two or more distinct documents** (e.g. an identity card followed by a
registry extract), it is a bundle:
- `document_type` = `{ "type_id": 8000, "category": "multiple_documents", "subtype": null, "label": null, ... }`;
- `documents` = one record per document: `pages`, `description` (≤300 chars, in `generated_language`), `document_type`;
- every page belongs to exactly one document; a blank page goes with the document before it;
- `data` = `null`.

**Exception — identity scans.** A file that shows a primary identity document (identity card, passport, driving
licence, residence permit) together with other identity-type documents of the same person (e.g. an Italian
identity card and the tessera sanitaria / codice fiscale card on the same page) is **not** a bundle:
- classify it as the primary document, in this order of precedence: identity card, passport, residence permit,
  driving licence;
- ignore the other documents completely, as if they were not there: no entities, identifiers or data taken from them;
- only say in `summary` that the file also contains them (e.g. "Nel file c'è anche la tessera sanitaria.").

Otherwise `documents` = `[]` and continue with step 2.

### Step 2 — Classify
Pick the type from the [registry](../registry/README.md) and write **`type_id`, `category` and `subtype` together**:

| You see… | `type_id` | `category` | `subtype` |
|---|---|---|---|
| Passport | 1001 | `identity_document` | `passport` |
| Identity card | 1002 | `identity_document` | `identity_card` |
| Driving licence | 1003 | `identity_document` | `driving_licence` |
| Residence permit or residence document (permesso di soggiorno, Aufenthaltstitel, titre de séjour, karta pobytu, residence document of a Union citizen…) — decided by the printed title, even if the card prints an "identity document number"; a bare "residence" / "residenza" is an address label | 1004 | `identity_document` | `residence_permit` |
| Tax identification card (tessera sanitaria / codice fiscale…), alone in the file | 1005 | `identity_document` | `tax_id_card` |
| Other identity document | 1999 | `identity_document` | `other_identity` |
| Company registry extract from any European register (visura camerale, Handelsregisterauszug, Kbis, KvK, Companies House, MBR, KRS…) | 2001 | `company_registry_extract` | `registry_extract` |
| Beneficial ownership extract | 2002 | `company_registry_extract` | `beneficial_ownership_extract` |
| Articles of association / deed of incorporation (atto costitutivo, statuto, Satzung, statuts, Memorandum and Articles…) — **not** a registry extract, even when it contains the same data | 2003 | `company_registry_extract` | `articles_of_association` |
| Other company registry document | 2999 | `company_registry_extract` | `other_company_document` |
| Contract | 9001 | `other` | `contract` |
| Newspaper article | 9002 | `other` | `newspaper_article` |
| Invoice | 9003 | `other` | `invoice` |
| Cover letter | 9004 | `other` | `cover_letter` |
| Letter | 9005 | `other` | `letter` |
| Recognized, but not listed above | 9000 | `other` | your own English `snake_case` name |
| Cannot recognize | 0 | `unknown` | `null` |

Also fill `label` (the document's own title, as printed), `country` (issuing country) and `confidence` (0–1).

### Step 3 — Summary
`summary`: at most **300 characters**, in `generated_language`, useful for search: what the document is, who it is about,
key dates. Example: *"Italian identity card of Mario Rossi, born in Milan on 1980-03-12, valid until 2031-03-12."*

### Step 4 — Key entities (always)
List every **relevant** person and organization in `key_entities`, whatever the type:
- only `full_name` (persons) / `name` (organizations) is mandatory; everything else may be `null` / `[]`;
- **names in plain form** (SPEC §8.5): `surname`, `given_names`, `full_name` and every organization `name` hold only
  capital letters A–Z and single spaces (organizations also digits 0–9), in the printed order: no accents, special
  letters, apostrophes, hyphens, dots or other scripts. For an identity document with an MRZ take the holder's names
  from the MRZ (`<` = space) unless the MRZ cuts them; otherwise convert the Latin form printed on the document
  (`Ä`→`AE`, `Ö`→`OE`, `Ü`→`UE`, `Å`→`AA`, `Ø`→`OE`, `ß`→`SS`, `Ł`→`L`, other letters lose the accent, every other sign
  becomes a space). Put the name exactly as printed in `original_name` (persons: `full_name`, `given_names`, `surname`,
  `script`; organizations: `name`, `script`; `script` = ISO 15924, e.g. `Latn`, `Grek`, `Cyrl`, `Hani`) whenever it has
  any other character; `original_name` is `null` when the printed name is already plain letters and spaces. Only when
  the document prints the name in another script and nowhere in Latin letters, transliterate it yourself (ELOT 743
  Greek, ICAO 9303 Cyrillic and Arabic, Hanyu Pinyin without tones Chinese) and add an `INFERRED` warning on the
  name with `reason` `transliterated`;
- one entry per real entity: merge roles and pages; keep homonyms separate when they can be told apart,
  and add a `POSSIBLE_HOMONYM` warning when unsure;
- roles only from the vocabulary (`holder`, `subject`, `director`, `shareholder`, `party`, `signatory`, `author`,
  `mentioned`… see SPEC §5.5); `[]` if unsure;
- **do not include** those who only issue, certify or record the document (notaries, municipalities, police,
  chambers of commerce, clerks) unless they are themselves a subject of the content;
- `is_primary: true` for the main subject(s) — none, one or several.

### Step 5 — Structured data
- `identity_document` → fill `data` as in SPEC §6 (document, holder, additional_fields). If the document has a
  machine-readable zone, copy its lines into `data.document.mrz` (one per row, as read, even if they look wrong)
  and fill `data.document.mrz_check` as in SPEC §6.1: recompute every check digit (weights 7-3-1, A=10…Z=35,
  "<"=0) and compare number, birth date, expiry date, surname and sex with the printed data. Without an MRZ both
  are `null`;
- `company_registry_extract` → fill `data` as in SPEC §7 (company, registry, officers, shareholders, beneficial_owners,
  ownership_structure, additional_fields); `activity_description` at most **300 words**, in `generated_language`.
  Company secretaries and judicial representatives are officers with the roles `secretary` / `judicial_representative`,
  not `additional_fields`. `beneficial_owners` lists only persons the document itself names as beneficial owners — never
  derive them from shareholdings; `ownership_structure` only links the document prints. Set `nominee` to `true` only
  when the document says "nominee" (or fiduciary, Treuhänder…), otherwise `null`;
- identity documents: `holder.protection_status` is `stateless` for MRZ nationality `XXA`, `refugee` for `XXB` / `XXC`
  or a stated refugee status, `subsidiary_protection` when stated, otherwise `null`;
- `other`, `unknown`, `multiple_documents` → `data` = `null`.

Data that is readable but has no field in the profile goes to `additional_fields` (English `snake_case` keys).

### Step 6 — Missing values: absent, illegible, probably illegible
A missing value is always `null`. Say **why** in `unreadable_fields` (key = field path):
- absent (the document simply does not have it) → no entry;
- `"illegible"` → the field is there but cannot be read (stain, blur, stamp);
- `"probably_illegible"` → the field cannot be found but should exist on this type of document.

### Step 7 — Pages
One entry per page, `number` from 1 to `page_count`, `text` = the page text as read (keep line breaks).
A page with no text keeps its number with `"text": ""` and a `NO_TEXT` warning.

### Step 8 — Warnings
Use `warnings` for anything the reader should know. Every warning is an **object with all four keys**:
`{"code": "...", "message": "...", "field": "data.holder.birth_place" | null, "reason": null}`.
Codes: `LOW_CONFIDENCE`, `ILLEGIBLE`, `PROBABLY_ILLEGIBLE`, `INFERRED`, `NO_TEXT`, `POSSIBLE_HOMONYM`,
`DOCUMENT_EXPIRED`, `MRZ_MISMATCH`, `INCOMPLETE_DOCUMENT`, `NOTE`. The message is in English; `field` is `null` for the
whole document. Use `INCOMPLETE_DOCUMENT` only for a part you can see is missing (the other side of a two-sided card, a
page announced but not present, a data item the document type always prints) and say in the message what is missing;
never use it to guess the legal state of the document. Its `reason` is `missing_side`, `missing_page` or
`missing_data`. `INFERRED` has `reason` `transliterated` for a name you transliterated, otherwise `null`; every other
code has `reason` `null`.

## 4. Final checklist

- [ ] Valid JSON, every key of the schema present at every level, no undefined keys.
- [ ] Warnings are objects with `code`, `message`, `field`, `reason`.
- [ ] Steps you were not asked to perform have neutral empty values only.
- [ ] `type_id` / `category` / `subtype` match the registry.
- [ ] `summary` ≤ 300 characters; descriptions and contexts in `generated_language`.
- [ ] No invented values; deductions flagged `INFERRED`.
- [ ] Every name in plain form (A–Z, spaces; organizations also 0–9); the printed name in `original_name` when it differs.
- [ ] `pages` has exactly `page_count` entries.
- [ ] Every `null` caused by a reading problem is listed in `unreadable_fields`.
- [ ] Dates ISO 8601, countries uppercase, languages lowercase, identifiers as strings.
- [ ] Multiple documents → `documents` covers every page once, `data` = `null`.

Then validate: `daiocr validate <file>` (see [python/](../python/)).
