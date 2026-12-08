# JSON Schemas

| File | Validates |
|---|---|
| [daiocr-0.1.schema.json](daiocr-0.1.schema.json) | A `.daiocr` file, version 0.1 (JSON Schema draft 2020-12) |
| [document-types.schema.json](document-types.schema.json) | The [document type registry](../registry/document-types.json) |

Stable URLs (`$id`):

```
https://raw.githubusercontent.com/gas-dev/daiocr/main/schema/daiocr-0.1.schema.json
https://raw.githubusercontent.com/gas-dev/daiocr/main/schema/document-types.schema.json
```

The schema checks structure, types, formats and per-category rules. Rules that a schema cannot express
(pages vs `page_count`, `type_id` vs the registry, page coverage of multiple documents, `unreadable_fields` paths,
file name) are checked by the connectors' validators: `daiocr validate` (Python) and `DaiocrValidator` (.NET).
