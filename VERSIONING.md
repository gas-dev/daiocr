# Versioning and compatibility policy

> **TL;DR**
> - Current format version: **0.4 — beta**. Every `0.x` version is beta. The first stable version will be
>   **explicitly declared "stable"**; until then, the format may still change.
> - **New implementations must write the latest version** and should be able to read every published version.
> - Every version ships with a frozen JSON Schema, a migration from the previous version and a written
>   **backward-compatibility analysis** in [docs/compatibility/](docs/compatibility/).

---

## 1. What is versioned

| Artifact | Version | Where | Changes when |
|---|---|---|---|
| **File format** | `MAJOR.MINOR` (e.g. `0.2`) | `daiocr_version` in every file · [SPEC.md](SPEC.md) | the structure or the meaning of a file changes |
| **JSON Schema** | same as the format | `schema/daiocr-<MAJOR.MINOR>.schema.json` | never after publication (frozen) — a change is a new version |
| **Document type registry** | integer (`registry_version`) | [registry/document-types.json](registry/document-types.json) | a type is added or deprecated (append-only) |
| **Connectors** | semantic versioning `MAJOR.MINOR.PATCH` | `python/pyproject.toml`, `dotnet/.../Duevio.Daiocr.csproj` | code changes; each release states which format versions it reads and writes |
| **Repository releases** | Git tags | `v<format>-beta`, later `v<format>` | at every format release |

## 2. Release channels: beta and stable

| Channel | Versions | Promise |
|---|---|---|
| **beta** | all `0.x` | Usable in production with care. A new minor version **may break** compatibility, but never silently: every break is documented, analysed and comes with an automatic migration. Older files stay readable by the official connectors. |
| **stable** | from `1.0` | Within the same major version, changes are **backward compatible only** (new optional document types, new fields that readers can ignore, new registry entries). Breaking changes require a new major version (`2.0`) and a deprecation period. |

**How "stable" will be announced.** The first stable version will be marked at the same time in:
the header of [SPEC.md](SPEC.md) (`Status: stable`), the [README](README.md) badge, the [CHANGELOG](CHANGELOG.md),
a Git tag without the `-beta` suffix (e.g. `v1.0`) and a GitHub release titled *stable*.
Until all of these say *stable*, the version in use is beta.

## 3. Rules for implementers

**Producers (programs that write `.daiocr` files)**
1. **New implementations write the latest version.** Writing an older version is only acceptable for
   compatibility with an existing reader, and should be temporary.
2. Validate every file against the schema of the version written, plus the semantic rules (the official connectors do both).
3. Never write keys the specification does not define (P2): extra data goes into `additional_fields`.

**Readers (programs that consume `.daiocr` files)**
1. Read `daiocr_version` first and validate against **that** version's schema.
2. Support every published version. The simplest way: convert older files to the current version in memory with the
   official migration (the Python and .NET connectors do this automatically in `load`).
3. A file with a **newer** version than you know: do not fail. Read it leniently (ignore unknown keys, P6) and warn.
4. An unknown `type_id` is not an error: fall back on `category` / `subtype` (SPEC §5.4.2).

**Stores and archives**
- Converting files on disk is optional: `daiocr migrate <folder>` rewrites them to the current version and keeps the
  previous content as `.daiocr.oldN` (SPEC §3.1), so nothing is lost.

## 4. Compatibility matrix

| | Reads 0.1 files | Reads 0.2 files | Reads 0.3 files | Reads 0.4 files | Writes |
|---|---|---|---|---|---|
| Spec 0.1 readers (connectors 0.1.x) | ✔ | ✘ | ✘ | ✘ | 0.1 |
| Spec 0.2 readers (connectors 0.2.x) | ✔ (converted in memory) | ✔ | ✘ | ✘ | 0.2 |
| Spec 0.3 readers (connectors 0.3.x) | ✔ (converted) | ✔ (converted) | ✔ | ✘ (lenient reading: unknown keys ignored) | 0.3 |
| **Spec 0.4 readers (connectors 0.4.x)** | ✔ (converted) | ✔ (converted) | ✔ (converted) | ✔ | **0.4** |

| Registry | Valid for format |
|---|---|
| v1 | 0.1 |
| v2 | 0.2 |
| v3 | 0.3, 0.4 |

## 5. What every new version must provide

A format version is published only together with:

1. **SPEC.md** updated, with *"Changed in X.Y"* notes next to every changed rule, and the previous text archived
   unchanged in [spec/archive/](spec/archive/).
2. **A new frozen schema** `schema/daiocr-X.Y.schema.json`; older schemas stay untouched.
3. **A compatibility analysis** `docs/compatibility/<previous>-to-<new>.md` containing:
   - a summary of the change and why it was made;
   - a **field-by-field table**: field, before, after, type of change (added / removed / renamed / now required /
     meaning changed), impact on producers, impact on readers;
   - which old files stay valid, which need conversion, and **what information cannot be recovered**;
   - the **migration algorithm**, step by step, deterministic and without invented data;
   - the impact on connectors' public APIs;
   - a checklist for integrators.
4. **A migration** in every official connector, producing **byte-identical results** across connectors
   (checked against reference conversions in `tests/fixtures/vX.Y-to-<new>/`).
5. **Legacy fixtures** `tests/fixtures/vX.Y/` — the examples of the previous version, kept forever, tested on every
   change (valid for their own schema, and converted correctly).
6. **Examples** in [examples/](examples/) updated to the new version.
7. A detailed **CHANGELOG** entry (Added / Changed / Removed / Deprecated / Migration / Connectors).
8. A **Git tag** `vX.Y-beta` (or `vX.Y` once stable).

CI enforces points 2, 4, 5 and 6 on every change ([tools/check_repo.py](tools/check_repo.py)).

## 6. History

| Version | Date | Channel | Breaking | Analysis |
|---|---|---|---|---|
| 0.1 | 2026-12-08 | beta | — (first version) | — |
| **0.2** | 2026-12-09 | **beta (current)** | yes | [0.1 → 0.2](docs/compatibility/0.1-to-0.2.md) |
