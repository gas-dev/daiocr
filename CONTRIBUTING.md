# Contributing to DAIOCR

Thank you for helping make scanned documents understandable. Proposals, issues and pull requests are welcome.

## Ground rules

1. **Never real personal data.** Not in examples, tests, issues, screenshots or logs.
   - Use conventional placeholder names (*Mario Rossi*, *Erika Mustermann*, *Jean Dupont*, *John Doe*…) or invented ones.
   - Use **deliberately invalid** identifiers: zeros (`CA00000AA`, `IT00000000001`), impossible dates in tax codes
     (`RSSMRA00A00Z000X`), `.example` e-mail domains.
   - Never attach a real scan, not even "blurred".
2. **English** for everything technical: keys, enum values, codes, messages, documentation.
3. **The registry only grows.** Never delete, renumber or reuse a `type_id`, a `category` or a `subtype`.
   Retire a type with `"status": "deprecated"` and `replaced_by`.
4. **The specification leads.** A change to the format starts in [SPEC.md](SPEC.md); schema, registry, AI kit,
   connectors and examples follow in the same pull request.

## Typical contributions

### Add a document type
1. Open an issue describing the document, the countries where it exists and its local names.
2. Add an entry to [registry/document-types.json](registry/document-types.json) with the next free ID in its category
   range, `since` = the next spec version, and the row to [registry/README.md](registry/README.md).
3. If it needs structured data, propose the `data` profile in SPEC.md and the JSON Schema.
4. Add a fictitious example in [examples/](examples/) and list it in [examples/README.md](examples/README.md).

### Add a connector for another language
Create a top-level folder (`java/`, `node/`, `go/`…) with: reader, writer following the history rules (SPEC §3.1),
validator for the rules a JSON Schema cannot express, tests that load **every** file in `examples/`, a README.
Bundle copies of the schema and the registry and add them to `SOURCES` in [tools/check_repo.py](tools/check_repo.py).

## Before opening a pull request

```bash
pip install -e "python[validate,dev]"
python tools/check_repo.py --fix   # syncs bundled copies and ai/tool-definition.json
python tools/check_repo.py         # must print 0 problems
pytest python/tests
dotnet test dotnet/Duevio.Daiocr.sln
```

CI runs the same checks on Linux and Windows.

## Versioning

- Full policy: [VERSIONING.md](VERSIONING.md). Every `0.x` version is beta; the first stable will be explicitly marked.
- The specification uses `MAJOR.MINOR` (`daiocr_version`); until 1.0, minor versions may change the format.
- A format change needs: a new frozen schema, the archived previous spec, a migration in every connector with
  reference outputs, legacy fixtures, and a detailed compatibility analysis in [docs/compatibility/](docs/compatibility/).
- The registry has its own integer `registry_version`, increased on every change.
- Connectors use semantic versioning and declare the spec version they implement.
- Every change is recorded in [CHANGELOG.md](CHANGELOG.md).
