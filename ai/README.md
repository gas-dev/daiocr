# AI integration kit

Everything a language model needs to write correct `.daiocr` files, with any provider.

| File | Use it as |
|---|---|
| [INSTRUCTIONS.md](INSTRUCTIONS.md) | **System prompt**: the step-by-step procedure (classify, summarize, key entities, data, pages, missing values, warnings) and a final checklist |
| [tool-definition.json](tool-definition.json) | **Tool / function / structured-output definition** `{name, description, input_schema}`. The schema is the official one minus `daiocr_version`, `source` and `processing`, which your program fills in |
| [../registry/document-types.json](../registry/document-types.json) | Source of `type_id` / `category` / `subtype` |
| [../examples/](../examples/) | Few-shot examples (all fictitious) |

## Flow

1. Run OCR on the scan → one text per page.
2. Call the model with `INSTRUCTIONS.md` as system prompt, the page texts as user message
   (`daiocr.ai.user_message()` formats them) and `tool-definition.json` as the forced tool / JSON output schema.
3. Merge the model output with the producer blocks (`daiocr.ai.assemble()`): file name, size, SHA-256, page count,
   timestamp, revision and engines come from your program, never from the model.
4. Validate (`daiocr.validate()`), and on errors retry or send the issues back to the model.
5. Save next to the original (`daiocr.save()`), which keeps the previous version as `.daiocr.oldN`.

A complete script: [python/samples/generate_with_llm.py](../python/samples/generate_with_llm.py).

## Provider notes

- **Anthropic Messages API:** pass the definition as is in `tools` and force it with
  `tool_choice: {"type": "tool", "name": "write_daiocr"}`.
- **OpenAI-style APIs:** wrap it as `{"type": "function", "function": {"name", "description", "parameters": input_schema}}`.
  Strict structured-output modes that do not support `allOf` / `if` / `then` can drop those keywords: the validator
  still enforces them afterwards.
- **Agents with web access:** point them to [AGENTS.md](../AGENTS.md) or [llms.txt](../llms.txt).

`tool-definition.json` is generated from the schema by `python tools/check_repo.py --fix`; do not edit it by hand.
