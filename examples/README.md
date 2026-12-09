# Examples

Reference `.daiocr` files, one for each situation the format has to handle.
All examples use the **current format version (0.2, beta)**.
Every file validates against [`schema/daiocr-0.2.schema.json`](../schema/daiocr-0.2.schema.json)
and against the [document type registry](../registry/); CI checks this on every change.

| File | `type_id` | What it shows |
|---|---|---|
| [id_card_example.pdf.daiocr](id_card_example.pdf.daiocr) | 1002 | Italian identity card: full `identity_document` profile, tax code as identifier |
| [passport_example.jpg.daiocr](passport_example.jpg.daiocr) | 1001 | German passport from a photo (image = 1 page), MRZ, summary generated in English |
| [driving_licence_example.pdf.daiocr](driving_licence_example.pdf.daiocr) | 1003 | French driving licence: driving categories, **expired** document, a `probably_illegible` field, summary in French |
| [registry_extract_example.pdf.daiocr](registry_extract_example.pdf.daiocr) | 2001 | Italian company registry extract: company, officers, shareholders, activity description |
| [contract_example.pdf.daiocr](contract_example.pdf.daiocr) | 9001 | Contract between two companies (`other`): parties, signatories with affiliations, a page with no text |
| [newspaper_article_example.pdf.daiocr](newspaper_article_example.pdf.daiocr) | 9002 | Newspaper article (`other`): mentioned persons and organizations with only a name and a context |
| [bundle_example.pdf.daiocr](bundle_example.pdf.daiocr) | 8000 | **Multiple documents** in one PDF: identity card + registry extract + cover letter |
| [unknown_example.png.daiocr](unknown_example.png.daiocr) | 0 | Unreadable photo: `unknown` type, empty page text, warnings |
| [partial_analysis_example.pdf.daiocr](partial_analysis_example.pdf.daiocr) | 1002 | **Partial analysis**: OCR, classification and summary completed; key entities `not_performed`, data `failed` (so empty lists and `null` mean *not done*, not *nothing found*) |

The driving licence example also shows a **fallback**: its `data` step was produced by a second engine
(`processing.steps.data.fallback_from`). The 0.1 versions of the examples are kept in
[tests/fixtures/v0.1/](../tests/fixtures/v0.1/) to test reading and migration of older files.

The original scans are **not** included: a `.daiocr` describes its original and can be used on its own.

## All data is fictitious

These files contain **no real personal data**.

- Names are the conventional placeholder names of each country (*Mario Rossi*, *Erika Mustermann*, *Jean Dupont*…)
  or invented ones; companies are invented (*ACME S.r.l.*, *Esempio Software S.r.l.*…).
- Identifiers are **deliberately invalid specimen values**: document numbers made of zeros, tax codes with
  impossible dates (`RSSMRA00A00Z000X`), VAT numbers such as `IT00000000001`.
- Hashes (`sha256`) are computed from a placeholder string, not from a real file.
- Any resemblance to real persons or companies is coincidental.

Contributions of new examples must follow the same rules: see [CONTRIBUTING.md](../CONTRIBUTING.md).
