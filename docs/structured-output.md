# Using the `.daiocr` schema with structured-output engines

Many AI services can force their answer to follow a JSON Schema ("structured output", "JSON mode", "tools",
"document annotation"). Each engine supports a different subset of JSON Schema, and an engine that meets an
unsupported keyword usually rejects the **whole** request. This page says which schema to give them.

## Which file to use

| File | Use it when |
|---|---|
| [`ai/tool-definition.json`](../ai/tool-definition.json) (`daiocr.ai.tool_definition()`) | The engine accepts full JSON Schema 2020-12 in tools / function calling (e.g. Anthropic Messages API tools). |
| [`ai/structured-output-schema.json`](../ai/structured-output-schema.json) (`daiocr.ai.portable_content_schema()`) | The engine rejects the official schema (e.g. Mistral OCR document annotation). Same content, minus the keywords listed below. |
| `daiocr.ai.portable_content_schema(include_pages=False)` | OCR and extraction run in **one call** (e.g. Mistral OCR + document annotation): your program writes `pages` from the OCR output, the model fills everything else. |

Both are generated from `schema/daiocr-<version>.schema.json` by `python tools/check_repo.py --fix`; never edit them by hand.

**Always validate the merged file** with `daiocr validate` / `daiocr.validate()`: structured output only constrains
the shape of the answer. The validator also enforces the rules the portable variant leaves out.

## What the portable variant changes

| Keyword in the official schema | Where | Portable variant | Still enforced by |
|---|---|---|---|
| `uniqueItems` | `documents[].pages` | removed | `daiocr.validate()` |
| `propertyNames` **together with** a schema in `additionalProperties` | `unreadable_fields` (path syntax of the keys) | `propertyNames` removed; the map of `path → "illegible" \| "probably_illegible"` stays | `daiocr.validate()` (unknown paths are reported) |

Nothing else changes: every block, every required key, enum, `$ref`, `allOf` / `if` / `then` profile rule, pattern
and range stays as in the official schema.

## Rules that never belong in the model's schema

`content_schema()` (and therefore both files above) leaves out every conditional rule that depends on the producer
blocks `daiocr_version`, `source`, `processing`. Example: *if `processing.steps.summary.status` is `not_performed`
then `summary` must be `""`*. Without `processing` in the model's answer, such an `if` is **vacuously true** in JSON
Schema, so the `then` would always apply and force empty results (`summary: ""`, no key entities, `data: null`).
These rules stay in the full schema and are checked on the merged file. (Fixed in 0.4; the `tool-definition.json`
published with 0.2 and 0.3 still contains them: engines that enforce `if` / `then` should use the 0.4 kit.)

## Compatibility verified

Tested keyword by keyword with a one-page request per keyword, `strict` false and true.

| Engine | Date | Official content schema | Portable variant | Rejected keywords |
|---|---|---|---|---|
| Mistral OCR 4.1 document annotation (`mistral-ocr-4-1`) | 2026-12-14 | rejected (`Invalid structured output syntax`) | **accepted** (with and without `pages`, strict false and true) | `uniqueItems`; `propertyNames` + schema in `additionalProperties` |
| Mistral OCR 3 document annotation (`mistral-ocr-2512`) | 2026-12-14 | rejected | **accepted** | same |

Accepted by Mistral OCR (alone and inside the full schema): `$defs` / `definitions` + `$ref`, `allOf`, `anyOf`, `oneOf`,
`if` / `then` / `else`, `not`, `const`, `enum` (with or without `type`, with `null`), type lists such as
`["string", "null"]`, `pattern`, `format`, `minLength` / `maxLength`, `minimum` / `maximum`, `minItems` / `maxItems`,
`additionalProperties: false`, `additionalProperties` with a schema, `propertyNames` alone, `$schema` / `$id` / `title`,
`description`, `examples`, `default`.

Note: accepting a keyword is not the same as enforcing it. Validate the result.

To add an engine to this table, send one minimal request per keyword and record what is rejected; if the portable
variant needs a further change, add the keyword to `PORTABLE_DROPPED` in `python/src/daiocr/ai.py`, regenerate with
`python tools/check_repo.py --fix`, and extend this page.
