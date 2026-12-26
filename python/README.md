# daiocr — Python connector

Read, validate, write and export [`.daiocr`](../SPEC.md) files. Pure Python, no required dependencies
(`jsonschema` is optional, for full schema validation). Python 3.9+.

```bash
pip install "daiocr[validate] @ git+https://github.com/gas-dev/daiocr.git#subdirectory=python"
# or, from a clone:
pip install -e "python[validate]"
```

## Read

```python
import daiocr

doc = daiocr.load("scans/id_card.pdf")       # the original or the .daiocr path

doc.type_id                    # 1002
doc.document_type.name         # "Identity card"   (from the registry)
doc.summary                    # max 300 characters
doc.persons[0].full_name       # key persons and organizations, always present
doc.persons[0].identifier("TIN")
doc.get("data.document.expiry_date")      # any field by path
doc.status("data.holder.birth_place")     # present | absent | illegible | probably_illegible
doc.page_text(1), doc.full_text
doc.to_record()                # flat dict for a database row
```

Whole folders (history files `*.daiocr.old*` are skipped automatically):

```python
for doc in daiocr.load_folder("scans"):
    print(doc.file_name, doc.type_id, [p.full_name for p in doc.primary_persons])

daiocr.export_csv(daiocr.load_folder("scans"), "scans.csv")
```

Processing steps (format 0.2) — an empty result means "nothing found" only if its step is completed:

```python
if not doc.is_completed("key_entities"):
    print("key entities not extracted yet:", doc.step("key_entities").status)
print(doc.incomplete_steps)                    # e.g. ['key_entities', 'data']
```

Older files (0.1) are converted in memory by `load()` (`doc.original_version == "0.1"`); to convert them on disk,
keeping the previous content as history, use `daiocr.migrate_file(path)` or `daiocr migrate <folder>`.

## Validate

```python
issues = daiocr.validate_file("scans/id_card.pdf.daiocr")
errors = [i for i in issues if i.level == "error"]

daiocr.validate_file(path, strict=True)        # a check that cannot run (e.g. jsonschema missing) is an error
daiocr.verify_source("scans/id_card.pdf")      # "match" | "mismatch" | "missing" | "unverified" (SHA-256 of the original)
```

Beyond the JSON Schema it checks: pages vs `page_count`, `type_id` vs the registry, page coverage of
multiple documents, `unreadable_fields` paths, entity page numbers and the file-name rule.

## Write (with history)

```python
path = daiocr.save(document_dict, "scans/id_card.pdf", max_history=10)
```

The existing sidecar becomes `id_card.pdf.daiocr.oldN`, `processing.revision` is incremented, the new file is
written completely before it replaces the current one. `daiocr.make_source(original, page_count)` builds the `source` block (name, MIME type, size, SHA-256).

## Produce with an AI model

```python
from daiocr import ai

system = ai.system_prompt()        # official instructions (ai/INSTRUCTIONS.md)
tool = ai.tool_definition()        # {name, description, input_schema}
user = ai.user_message(page_texts, generated_language="en", file_name="scan.pdf")
# ... call your model ...
doc = ai.assemble(model_json, source=daiocr.make_source("scan.pdf", len(page_texts)),
                  pages=page_texts)   # the OCR text goes in the file unchanged, not the model's copy
```

Complete flow: [samples/generate_with_llm.py](samples/generate_with_llm.py).

## Command line

```
daiocr validate scans/            # validate files or folders (exit code 1 on errors)
daiocr validate --strict --source scans/   # every check must run, and the originals must match their SHA-256
daiocr show scan.pdf.daiocr       # readable summary (--text for page text)
daiocr export scans/ --csv out.csv
daiocr types                      # document type registry
daiocr history scan.pdf           # history files of a document
daiocr migrate scans/ --dry-run   # convert older files to the current version (keeps .daiocr.oldN)
daiocr prompt | daiocr tool       # AI instructions / tool definition
```
