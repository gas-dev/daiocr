# AI integration kit

Everything a language model needs to write correct `.daiocr` files, with any provider.

| File | Use it as |
|---|---|
| [INSTRUCTIONS.md](INSTRUCTIONS.md) | **System prompt**: the step-by-step procedure (classify, summarize, key entities, data, pages, missing values, warnings) and a final checklist |
| [tool-definition.json](tool-definition.json) | **Tool / function / structured-output definition** `{name, description, input_schema}`. The schema is the official one minus `daiocr_version`, `source` and `processing`, which your program fills in |
| [structured-output-schema.json](structured-output-schema.json) | **Portable response schema** for engines that reject the official one (e.g. Mistral OCR document annotation): same content, minus `uniqueItems` and one `propertyNames`. See [docs/structured-output.md](../docs/structured-output.md) |
| [../registry/document-types.json](../registry/document-types.json) | Source of `type_id` / `category` / `subtype` |
| [../examples/](../examples/) | Few-shot examples (all fictitious) |

## Flow

1. Run OCR on the scan → one text per page.
2. Call the model with `INSTRUCTIONS.md` as system prompt, the page texts as user message
   (`daiocr.ai.user_message()` formats them) and `tool-definition.json` as the forced tool / JSON output schema.
3. Merge the model output with the producer blocks and the OCR text (`daiocr.ai.assemble(..., pages=page_texts)`; the
   model's copy of the pages is discarded): file name, size, SHA-256, page count,
   timestamp, revision and engines come from your program, never from the model.
4. Validate (`daiocr.validate()`), and on errors retry or send the issues back to the model.
5. Save next to the original (`daiocr.save()`), which keeps the previous version as `.daiocr.oldN`.

A complete script: [python/samples/generate_with_llm.py](../python/samples/generate_with_llm.py).

## Provider notes

- **Anthropic Messages API:** pass the definition as is in `tools` and force it with
  `tool_choice: {"type": "tool", "name": "write_daiocr"}`.
- **OpenAI-style APIs:** wrap it as `{"type": "function", "function": {"name", "description", "parameters": input_schema}}`.
  If the strict structured-output mode rejects the schema, use [structured-output-schema.json](structured-output-schema.json)
  as `parameters` / `response_format` schema.
- **Mistral OCR (document annotation):** OCR and extraction in one call. Pass
  `daiocr.ai.portable_content_schema(include_pages=False)` as `document_annotation_format`
  (`{"type": "json_schema", "json_schema": {"name": "daiocr", "schema": ...}}`) and `INSTRUCTIONS.md` as
  `document_annotation_prompt`; build `pages` from the OCR response, then `assemble()` and `validate()`.
  The official schema is rejected (`uniqueItems`, `propertyNames`); the portable one is accepted by `mistral-ocr-4-1`
  and `mistral-ocr-2512`. Details and the tested keyword list: [docs/structured-output.md](../docs/structured-output.md).
- **Agents with web access:** point them to [AGENTS.md](../AGENTS.md) or [llms.txt](../llms.txt).

`tool-definition.json` and `structured-output-schema.json` are generated from the schema by
`python tools/check_repo.py --fix`; do not edit them by hand.
