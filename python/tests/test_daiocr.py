import copy
import json
from pathlib import Path

import pytest

import daiocr
from daiocr import ai

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
ALL = sorted(EXAMPLES.glob("*.daiocr"))


def errors(issues):
    return [i for i in issues if i.level == "error"]


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.name)
def test_examples_are_valid(path):
    assert errors(daiocr.validate_file(path)) == []


def test_load_from_original_path():
    doc = daiocr.load(EXAMPLES / "id_card_example.pdf")
    assert doc.type_id == 1002
    assert doc.document_type.name == "Identity card"
    assert doc.is_identity_document
    assert doc.primary_persons[0].full_name == "Mario Rossi"
    assert doc.primary_persons[0].identifier("TIN") == "RSSMRA00A00Z000X"
    assert doc.get("data.holder.address.city") == "Milano"
    assert doc.page_text(1).startswith("REPUBBLICA ITALIANA")


def test_status_of_fields():
    doc = daiocr.load(EXAMPLES / "driving_licence_example.pdf.daiocr")
    assert doc.status("data.holder.sex") == "probably_illegible"
    assert doc.status("data.holder.eye_color") == "absent"
    assert doc.status("data.holder.surname") == "present"
    assert doc.status("data.nope") == "missing_field"


def test_multiple_documents():
    doc = daiocr.load(EXAMPLES / "bundle_example.pdf.daiocr")
    assert doc.is_multiple_documents and doc.data is None
    assert [p.document_type.type_id for p in doc.documents] == [1002, 2001, 9004]
    assert {p.full_name for p in doc.persons} == {"Mario Rossi", "Giulia Bianchi"}


def test_records():
    rec = daiocr.load(EXAMPLES / "registry_extract_example.pdf.daiocr").to_record()
    assert rec["type_id"] == 2001 and rec["company_name"]
    rec = daiocr.load(EXAMPLES / "passport_example.jpg.daiocr").to_record()
    assert rec["document_number"] == "C00000000" and rec["holder_nationalities"] == "DE"


def test_export_csv(tmp_path):
    n = daiocr.export_csv(daiocr.load_folder(EXAMPLES), tmp_path / "out.csv")
    assert n == len(ALL)
    assert (tmp_path / "out.csv").read_text(encoding="utf-8-sig").startswith("sidecar,file_name")


def test_find_skips_history(tmp_path):
    (tmp_path / "a.pdf.daiocr").write_text("{}")
    (tmp_path / "a.pdf.daiocr.old1").write_text("{}")
    assert [p.name for p in daiocr.find_sidecars(tmp_path)] == ["a.pdf.daiocr"]
    assert daiocr.is_history_file(tmp_path / "a.pdf.daiocr.old1")


def test_save_keeps_history(tmp_path):
    original = tmp_path / "scan.pdf"
    original.write_bytes(b"%PDF-1.4 specimen")
    data = json.loads((EXAMPLES / "unknown_example.png.daiocr").read_text(encoding="utf-8"))
    data["source"] = daiocr.make_source(original, page_count=1)

    p1 = daiocr.save(data, original)
    p2 = daiocr.save(data, original)
    daiocr.save(data, original)
    assert p1 == p2 == tmp_path / "scan.pdf.daiocr"
    assert [h.name for h in daiocr.history_files(original)] == ["scan.pdf.daiocr.old1", "scan.pdf.daiocr.old2"]
    assert daiocr.load(original).revision == 3
    assert json.loads((tmp_path / "scan.pdf.daiocr.old1").read_text(encoding="utf-8"))["processing"]["revision"] == 1
    assert errors(daiocr.validate_file(original)) == []

    daiocr.save(data, original, max_history=1)
    assert [h.name for h in daiocr.history_files(original)] == ["scan.pdf.daiocr.old3"]


def test_validation_catches_semantic_errors():
    base = json.loads((EXAMPLES / "bundle_example.pdf.daiocr").read_text(encoding="utf-8"))

    d = copy.deepcopy(base)
    d["documents"][2]["pages"] = [5]  # page 5 twice, page 6 missing
    msgs = " ".join(str(i) for i in errors(daiocr.validate(d)))
    assert "already belongs" in msgs and "not assigned" in msgs

    d = copy.deepcopy(base)
    d["documents"][0]["document_type"]["type_id"] = 1001  # passport ID with identity_card subtype
    assert any("subtype" in i.path for i in errors(daiocr.validate(d)))

    d = copy.deepcopy(base)
    d["documents"][2]["document_type"]["type_id"] = 9000  # registered subtype must use its own ID
    assert errors(daiocr.validate(d))

    d = copy.deepcopy(base)
    d["unreadable_fields"] = {"summary": "illegible"}  # summary has a value
    assert errors(daiocr.validate(d))


def test_unknown_type_id_is_only_a_warning():
    d = json.loads((EXAMPLES / "contract_example.pdf.daiocr").read_text(encoding="utf-8"))
    d["document_type"]["type_id"] = 9500  # not (yet) in the registry, inside the 'other' range
    issues = daiocr.validate(d)
    assert errors(issues) == []
    assert any("not in registry" in i.message for i in issues)


def test_registry():
    reg = daiocr.registry()
    assert reg.get(1003).subtype == "driving_licence"
    assert reg.type_id_for("other", "some_new_thing") == 9000
    assert reg.type_id_for("identity_document", "passport") == 1001


def test_ai_kit_roundtrip():
    tool = ai.tool_definition()
    assert tool["name"] == "write_daiocr"
    assert "source" not in tool["input_schema"]["properties"]
    assert "Never invent" in ai.system_prompt()

    full = json.loads((EXAMPLES / "passport_example.jpg.daiocr").read_text(encoding="utf-8"))
    content = {k: v for k, v in full.items() if k not in ai.PRODUCER_BLOCKS}
    doc = ai.assemble(json.dumps(content), source=full["source"],
                      producer={"name": "test", "version": "1"}, generated_at="2026-12-08T10:00:00+01:00")
    assert list(doc)[:4] == ["daiocr_version", "source", "processing", "generated_language"]
    assert doc["processing"]["detected_languages"] == ["de"]
    assert errors(daiocr.validate(doc)) == []

    msg = ai.user_message(["page one", "page two"], "it", file_name="x.pdf")
    assert "===== PAGE 2 =====" in msg and "generated_language: it" in msg


def test_cli(capsys):
    from daiocr.cli import main
    assert main(["validate", str(EXAMPLES)]) == 0
    assert main(["types"]) == 0
    assert "1003" in capsys.readouterr().out


# ---------------------------------------------------------------------- 0.2: steps, conformance, migration
FIXTURES_01 = sorted((EXAMPLES.parent / "tests" / "fixtures" / "v0.1").glob("*.daiocr"))


def test_examples_use_current_version():
    for path in ALL:
        assert json.loads(path.read_text(encoding="utf-8"))["daiocr_version"] == daiocr.CURRENT_VERSION


def test_steps_and_partial_analysis():
    doc = daiocr.load(EXAMPLES / "partial_analysis_example.pdf.daiocr")
    assert doc.is_completed("summary") and doc.summary
    assert not doc.is_completed("key_entities") and doc.persons == []      # not searched, not "none found"
    assert doc.step("data").status == "failed" and doc.step("data").message
    assert doc.incomplete_steps == ["key_entities", "data"]
    assert doc.to_record()["incomplete_steps"] == "key_entities; data"


def test_fallback_is_recorded():
    data = daiocr.load(EXAMPLES / "driving_licence_example.pdf.daiocr").step("data")
    assert data.engine_name == "example-llm-b" and data.fallback_from["name"] == "example-llm"


@pytest.mark.parametrize("path", FIXTURES_01, ids=lambda p: p.name)
def test_legacy_01_files_are_read_and_migrated(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["daiocr_version"] == "0.1"
    assert errors(daiocr.validate(raw)) == []                     # valid against the 0.1 schema
    doc = daiocr.load(path)                                       # converted in memory
    assert doc.version == daiocr.CURRENT_VERSION and doc.original_version == "0.1"
    migrated = daiocr.migrate(raw)
    assert errors(daiocr.validate(migrated)) == []                # valid against the current schema
    for name, step in migrated["processing"]["steps"].items():
        assert step["status"] in ("unknown", "not_applicable")    # never invented
    assert raw["summary"] == migrated["summary"] and raw["pages"][0]["text"] == migrated["pages"][0]["text"]
    assert daiocr.migrate(migrated) == migrated                   # idempotent


def test_migrate_file_keeps_history(tmp_path):
    legacy = FIXTURES_01[0]
    target = tmp_path / legacy.name
    target.write_text(legacy.read_text(encoding="utf-8"), encoding="utf-8")
    out = daiocr.migrate_file(target)
    assert out == target
    assert json.loads(target.read_text(encoding="utf-8"))["daiocr_version"] == daiocr.CURRENT_VERSION
    old = daiocr.history_files(target)
    assert [h.name for h in old] == [legacy.name + ".old1"]
    assert json.loads(old[0].read_text(encoding="utf-8"))["daiocr_version"] == "0.1"
    assert daiocr.load(target).revision == 2
    assert daiocr.migrate_file(target) is None                    # already current


def test_strict_conformance():
    base = json.loads((EXAMPLES / "id_card_example.pdf.daiocr").read_text(encoding="utf-8"))
    for mutate in (
        lambda d: d["pages"][0].pop("language"),                  # every page key required
        lambda d: d["warnings"].append("plain text"),             # warnings are objects
        lambda d: d["warnings"].append({"code": "NOTE", "message": "x"}),   # field required
        lambda d: d.__setitem__("extra_key", 1),                  # no undefined keys
        lambda d: d["processing"].__setitem__("ai_engine", None), # 0.1 key no longer allowed
        lambda d: d["processing"]["steps"].pop("ocr"),            # every step required
    ):
        d = copy.deepcopy(base)
        mutate(d)
        assert errors(daiocr.validate(d)), mutate


def test_step_rules():
    base = json.loads((EXAMPLES / "partial_analysis_example.pdf.daiocr").read_text(encoding="utf-8"))

    d = copy.deepcopy(base)
    d["key_entities"]["persons"].append({"full_name": "X", "given_names": None, "surname": None, "birth_date": None,
                                         "roles": [], "affiliations": [], "identifiers": [], "context": None,
                                         "is_primary": False, "pages": [1]})
    assert errors(daiocr.validate(d))                             # results while step not performed

    d = copy.deepcopy(base)
    d["processing"]["steps"]["data"]["status"] = "not_applicable" # identity card has a data profile
    d["processing"]["steps"]["data"]["engine"] = None
    assert errors(daiocr.validate(d))

    d = copy.deepcopy(base)
    d["processing"]["steps"]["classification"].update(status="unknown", completed_at=None)
    issues = daiocr.validate(d)
    assert not errors(issues) and any("reserved" in i.message for i in issues)


def test_assemble_partial_run():
    full = json.loads((EXAMPLES / "id_card_example.pdf.daiocr").read_text(encoding="utf-8"))
    content = {k: v for k, v in full.items() if k not in ai.PRODUCER_BLOCKS}
    content["key_entities"] = {"persons": [], "organizations": []}
    content["data"] = None
    doc = ai.assemble(content, source=full["source"], generated_at="2026-12-09T10:00:00+01:00",
                      ocr_engine={"name": "o", "version": "1"}, ai_engine={"name": "m", "version": "1"},
                      performed=("ocr", "classification", "summary"))
    steps = doc["processing"]["steps"]
    assert steps["summary"]["status"] == "completed" and steps["summary"]["engine"]["name"] == "m"
    assert steps["key_entities"]["status"] == "not_performed" and steps["data"]["status"] == "not_performed"
    assert errors(daiocr.validate(doc)) == []


# ---------------------------------------------------------------------- 0.3: articles of association
FIXTURES_02 = sorted((EXAMPLES.parent / "tests" / "fixtures" / "v0.2").glob("*.daiocr"))


@pytest.mark.parametrize("path", FIXTURES_02, ids=lambda p: p.name)
def test_legacy_02_files_migrate_by_version_only(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["daiocr_version"] == "0.2" and errors(daiocr.validate(raw)) == []
    migrated = daiocr.migrate(raw)
    assert migrated["daiocr_version"] == "0.3" and errors(daiocr.validate(migrated)) == []
    assert {k: v for k, v in migrated.items() if k != "daiocr_version"} == {k: v for k, v in raw.items() if k != "daiocr_version"}


def test_articles_of_association_type():
    reg = daiocr.registry()
    assert reg.type_id_for("company_registry_extract", "articles_of_association") == 2003
    doc = json.loads((EXAMPLES / "registry_extract_example.pdf.daiocr").read_text(encoding="utf-8"))
    doc["document_type"].update({"type_id": 2003, "subtype": "articles_of_association", "label": "Atto costitutivo"})
    assert errors(daiocr.validate(doc)) == []
    old = copy.deepcopy(doc); old["daiocr_version"] = "0.2"
    assert errors(daiocr.validate(old)) != []                      # the frozen 0.2 schema does not know the subtype


def test_portable_content_schema():
    """Structured-output variant: same content, minus keywords that engines such as Mistral OCR reject."""
    portable = ai.portable_content_schema()
    text = json.dumps(portable)
    assert '"uniqueItems"' not in text
    def walk(node):
        if isinstance(node, dict):
            assert not ("propertyNames" in node and isinstance(node.get("additionalProperties"), dict))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(portable)
    # same blocks as the official content schema; the generated file is in sync
    assert list(portable["properties"]) == list(ai.content_schema()["properties"])
    assert json.loads((EXAMPLES.parent / "ai" / "structured-output-schema.json").read_text(encoding="utf-8")) == portable
    # without pages, for engines that run OCR and extraction in one call
    no_pages = ai.portable_content_schema(include_pages=False)
    assert "pages" not in no_pages["properties"] and "pages" not in no_pages["required"]
    # the official content is valid against the looser portable schema
    try:
        import jsonschema
    except ImportError:
        return
    for f in sorted(EXAMPLES.glob("*.daiocr")):
        full = json.loads(f.read_text(encoding="utf-8"))
        content = {k: v for k, v in full.items() if k not in ai.PRODUCER_BLOCKS}
        assert list(jsonschema.Draft202012Validator(portable).iter_errors(content)) == [], f.name


def test_content_schema_accepts_official_examples():
    """The schema given to models must accept real content: no rule may depend on the producer blocks."""
    jsonschema = pytest.importorskip("jsonschema")
    schema = ai.content_schema()
    assert "processing" not in json.dumps(schema.get("allOf", []))
    for f in sorted(EXAMPLES.glob("*.daiocr")):
        full = json.loads(f.read_text(encoding="utf-8"))
        content = {k: v for k, v in full.items() if k not in ai.PRODUCER_BLOCKS}
        assert list(jsonschema.Draft202012Validator(schema).iter_errors(content)) == [], f.name
