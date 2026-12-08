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
