<div align="center">

# DAIOCR

### The open standard that makes every scanned document understandable — by people, programs and AI.

**`.daiocr`** · Duevio AI OCR sidecar format · by the **Duevio AI Department**

[![CI](https://github.com/gas-dev/daiocr/actions/workflows/ci.yml/badge.svg)](https://github.com/gas-dev/daiocr/actions/workflows/ci.yml)
[![Spec](https://img.shields.io/badge/spec-v0.4%20beta-orange)](SPEC.md)
[![Registry](https://img.shields.io/badge/document%20types-registry%20v2-purple)](registry/)
[![License](https://img.shields.io/badge/license-Apache%202.0-green)](LICENSE)
[![Python](https://img.shields.io/badge/connector-Python%203.9%2B-3776AB)](python/)
[![.NET](https://img.shields.io/badge/connector-.NET%20%7C%20C%23%20%7C%20VB-512BD4)](dotnet/)

[Specification](SPEC.md) · [Versioning](VERSIONING.md) · [AI instructions](ai/INSTRUCTIONS.md) · [Document types](registry/) · [Examples](examples/) · [Python](python/) · [.NET](dotnet/) · [Italiano](README.it.md)

</div>

## Why DAIOCR exists

Every bank, payment institution, e-money issuer and financial company subject to anti-money-laundering (AML) rules
holds the same treasure, locked away: thousands — often millions — of scanned documents. Identity cards, passports,
company registry extracts, beneficial-ownership records, contracts. They must be kept, yet today they are almost
useless: pixels that every system, every analyst and every AI model has to read again, from scratch, every time.

DAIOCR was born from years of hands-on AML work, around one simple idea: **read every document once — use it forever.**

- **Originals become the audit trail.** Scans stay where the law wants them, untouched, for inspections and disputes.
  Everyday work moves to the `.daiocr` file.
- **About 100× lighter.** 5,000 documents (≈75,000 pages) shrink from ~16 GB of scans to ~180 MB of `.daiocr` files,
  ~36 MB compressed (estimate). A whole archive fits in memory, on a laptop, in a single backup.
- **OCR and AI paid once, not forever.** Dozens of hours of OCR and tens of millions of tokens are spent a single
  time; every later search, check or AI question reads text and structured data, not images.
- **Made for document RAG.** Clean text, document type, summary, key persons and companies, identifiers:
  exactly what retrieval-augmented AI needs, ready to index.
- **Real risk analysis, at full depth.** With every customer document in the same shape, people, companies,
  officers and owners can be cross-referenced across the entire archive — the wide, deep analysis AML has always
  needed and rarely had.
- **Small systems, big results.** The heavy lifting is already done, so modest servers and small models can run
  millions of checks and automations that used to require expensive infrastructure.

There was no open standard for this. **Now there is.**

*Conceived by [Germano Arnò](https://germanoarno.com/) · designed and built with the Duevio AI Department.*

> **Status: beta (format 0.4).** The format is usable and every change comes with an automatic migration, but it may
> still evolve; the first stable version will be explicitly marked *stable*.
> **New implementations should always write the latest version** — see [VERSIONING.md](VERSIONING.md).

---

Every organization holds thousands of scanned PDFs and photos: identity cards, passports, company registry extracts,
contracts, letters. To a computer they are only pixels. Every system that needs them runs OCR again, guesses the type again,
extracts the same names again — and stores the result in its own private way.

**DAIOCR ends this.** Next to every scan lives one small, open JSON file — the *sidecar* — that says, once and for all,
**what the document is, who it is about, what it contains and what every page says**:

```
scans/
├── id_card_rossi.pdf
└── id_card_rossi.pdf.daiocr     ← type · summary · key people & companies · structured data · page text
```

Any program, database or AI agent can read it **without running OCR again and without opening the original**.
We designed it at Duevio for our own document analysis pipeline, we use it every day, and we publish it as an
**open standard** in the hope that others will adopt it too.

## At a glance

```jsonc
{
  "daiocr_version": "0.4",
  "source":      { "file_name": "id_card_rossi.pdf", "sha256": "3f2a…", "page_count": 2, … },
  "processing":  { "generated_at": "2026-12-08T10:15:00+01:00", "revision": 1,
                 "steps": { "ocr": { "status": "completed", "engine": { … }, … }, "summary": { "status": "completed", … }, … }, … },
  "generated_language": "en",
  "summary": "Italian identity card of Mario Rossi, born in Milan on 1980-03-12, valid until 2031-03-12.",
  "document_type": { "type_id": 1002, "category": "identity_document", "subtype": "identity_card", "country": "IT", "confidence": 0.97 },
  "documents": [],
  "key_entities": {
    "persons":       [ { "full_name": "MARIO ROSSI", "original_name": null, "roles": ["holder"], "identifiers": [ { "scheme": "TIN", … } ], "is_primary": true, … } ],
    "organizations": []
  },
  "data":  { "document": { "number": "CA00000AA", "expiry_date": "2031-03-12", … }, "holder": { … } },
  "pages": [ { "number": 1, "text": "REPUBBLICA ITALIANA\nCARTA DI IDENTITÀ …" }, … ],
  "unreadable_fields": {},
  "warnings": []
}
```

*(fictitious data — see a complete file in [examples/](examples/id_card_example.pdf.daiocr))*

## Why DAIOCR

| | |
|---|---|
| 🔢 **One number says what it is** | Every document type has a permanent ID in a public [registry](registry/): `1001` passport, `1002` identity card, `1003` driving licence, `2001` company registry extract, `8000` multiple documents… The registry only grows: files written today stay valid forever. |
| 👥 **Who it is about — always** | `key_entities` lists the relevant persons and organizations of **every** document — an ID card, a contract, a newspaper article — with roles, identifiers and pages. *"Which documents mention this person / this company?"* becomes a simple query. |
| 🧱 **Structured data, same shape everywhere** | Identity documents and European company registry extracts (Italian *visura camerale*, German *Handelsregisterauszug*, French *Kbis*, Spanish *nota simple*…) share one profile per category, whatever the country. |
| 🔍 **Honest about what it could not read** | A missing value is `null`, and `unreadable_fields` says why: *absent*, *illegible* or *probably illegible*. Inferred values are flagged. The format never invents. |
| 📚 **Bundles handled** | A PDF that contains an ID card, a registry extract and a letter is described as `multiple_documents`, with one record per document and its pages. |
| 🕓 **History built in** | Reprocessing keeps the previous versions as `.daiocr.old1`, `.old2`… with a revision counter. Only the `.daiocr` file is valid. |
| 🌍 **European by design, English by rule** | National identifiers are typed entries (scheme + country). Keys and codes are English; descriptions are generated in the language you choose (`generated_language`). |
| 🤖 **Built for AI** | Ready-made [instructions](ai/INSTRUCTIONS.md) and a [tool definition](ai/tool-definition.json) let any LLM produce valid files; [AGENTS.md](AGENTS.md) and [llms.txt](llms.txt) let agents discover the format by themselves. |

## How it works

```mermaid
flowchart LR
    A[Scan<br/>PDF / image] --> B[OCR engine<br/>page text]
    B --> C[AI model<br/>+ ai/INSTRUCTIONS.md<br/>+ tool-definition.json]
    C --> D[scan.pdf.daiocr]
    D --> E[Validator<br/>schema + registry]
    D --> F[Python / .NET connectors]
    F --> G[(Database · search ·<br/>KYC · archive · BI)]
```

## What's in this repository

| Path | Content |
|---|---|
| [SPEC.md](SPEC.md) | **The specification** — every field, rule and decision |
| [schema/](schema/) | Official **JSON Schema** (draft 2020-12) for `.daiocr` files and for the registry |
| [registry/](registry/) | **Document type registry** with permanent IDs, local names per country, compatibility rules |
| [ai/](ai/) | **AI integration kit**: step-by-step instructions for models, tool / structured-output definition |
| [python/](python/) | **Python connector**: read, validate, write with history, CSV export, CLI, LLM helpers |
| [dotnet/](dotnet/) | **.NET connector** for C# and **Visual Basic**: typed model, reader, writer, validator, CSV export, samples |
| [examples/](examples/) | One **fully fictitious** example per case: ID card, passport, driving licence, registry extract, contract, article, bundle, unreadable scan |
| [AGENTS.md](AGENTS.md) · [llms.txt](llms.txt) | Entry points for AI agents |
| [tools/](tools/) | Repository consistency checks run by CI |

## Quick start

### Let an AI model write the files

Give your model the instructions as system prompt and the tool definition as its output contract:

```python
from daiocr import ai, make_source, save, validate

system = ai.system_prompt()                                     # ai/INSTRUCTIONS.md
tool   = ai.tool_definition()                                   # name, description, input_schema
user   = ai.user_message(page_texts, generated_language="en", file_name="scan.pdf")

content = my_llm(system, user, tool)                            # any provider
doc = ai.assemble(content, source=make_source("scan.pdf", page_count=len(page_texts)))
assert not [i for i in validate(doc) if i.level == "error"]
save(doc, "scan.pdf")                                           # → scan.pdf.daiocr (+ history)
```

Agents that can browse only need one link: **`https://github.com/gas-dev/daiocr/blob/main/AGENTS.md`**.

### Read them in Python

```bash
pip install "daiocr[validate] @ git+https://github.com/gas-dev/daiocr.git#subdirectory=python"
```

```python
import daiocr

for doc in daiocr.load_folder("scans"):
    print(doc.type_id, doc.document_type.name, doc.summary)
    print([p.full_name for p in doc.primary_persons], doc.get("data.document.expiry_date"))

daiocr.export_csv(daiocr.load_folder("scans"), "scans.csv")     # one row per document
```

```bash
daiocr validate scans/        daiocr show scan.pdf.daiocr        daiocr export scans/ --csv index.csv
```

### Read them in .NET (C# / VB.NET)

```vb
Dim doc = DaiocrFiles.Load("C:\scans\id_card.pdf")
Console.WriteLine($"{doc.TypeId} {doc.DocumentType.Name} – expires {doc.Identity.Document.ExpiryDate}")
```

Open [`dotnet/Duevio.Daiocr.sln`](dotnet/) in Visual Studio for the library, tests and the VB.NET / C# samples.

## Document types (registry v3)

| ID | Type | ID | Type |
|---|---|---|---|
| 1001 | Passport | 2001 | Company registry extract |
| 1002 | Identity card | 2002 | Beneficial ownership extract |
| 1003 | Driving licence | 2003 | Articles of association |
| 1004 | Residence permit | 2999 | Other company registry document |
| 8000 | Multiple documents | | |
| 1999 | Other identity document | 9001–9005 | Contract, newspaper article, invoice, cover letter, letter |
| 0 | Unknown | 9000 | Other (free subtype) |

Full table with local names and rules: [registry/README.md](registry/README.md).

## Privacy first

A `.daiocr` of an identity document contains personal data, exactly like the original scan — but already structured.
The specification requires the sidecar to share the original's permissions and lifecycle (SPEC §10).
**This repository contains no real personal data**: every example uses placeholder names and deliberately invalid
identifiers, and CI checks it on every change.

## Roadmap

| Version | Channel | Content |
|---|---|---|
| 0.1 | beta, superseded | Common structure, identity documents, company registry extracts, multiple documents, registry, AI kit, Python and .NET connectors |
| 0.2 | beta, superseded | Per-step processing status and engines (partial analysis, fallbacks), strict conformance, structured warnings, automatic migration from 0.1 |
| 0.3 | beta, superseded | New company document type `articles_of_association` (2003); European local names for registry extracts; MRZ check |
| **0.4** | **beta, current** | AML data (Regulation (EU) 2024/1624): beneficial owners, ownership structure, nominees, protection status, trusts |
| 0.5 | beta | Invoices, financial statements, per-field confidence |
| 0.6 | beta | Contracts, notarial deeds, powers of attorney |
| 1.0 | **stable** | First stable specification and schema — will be explicitly announced |

Every release ships a frozen schema, an automatic migration and a detailed backward-compatibility analysis
([docs/compatibility/](docs/compatibility/)). Policy: [VERSIONING.md](VERSIONING.md).

## Contributing

New document types, country profiles, connectors in other languages, real-world feedback: all welcome.
Read [CONTRIBUTING.md](CONTRIBUTING.md) — and remember: **never real personal data**.

## About

DAIOCR was conceived by **[Germano Arnò](https://germanoarno.com/)** and is designed and maintained by the **Duevio AI Department**
(see [AUTHORS.md](AUTHORS.md)), where it is the backbone of our document
analysis: every scan we process gets its `.daiocr`. We believe documents deserve an open, honest, AI-ready description,
and we invite everyone — software vendors, public administrations, banks, archives, AI developers — to use it.

Licensed under the [Apache License 2.0](LICENSE).
