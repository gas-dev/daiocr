"""Raw OCR text, source verification, safe writes and malformed files."""

import builtins
import copy
import json
import os
from pathlib import Path

import pytest

import daiocr
from daiocr import ai, files

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def example(name="passport_example.jpg.daiocr"):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def errors(issues):
    return [i for i in issues if i.level == "error"]


@pytest.fixture
def saved(tmp_path):
    """A valid sidecar next to its original."""
    original = tmp_path / "scan.png"
    original.write_bytes(b"specimen")
    data = example("unknown_example.png.daiocr")
    data["source"] = daiocr.make_source(original, page_count=1)
    daiocr.save(data, original)
    return original, data


# ---------------------------------------------------------------------- OCR text
def test_assemble_keeps_the_ocr_text():
    full = example("bundle_example.pdf.daiocr")
    n = full["source"]["page_count"]
    texts = ["  VAT: IT00123456789\r\n", "", "caffe\u0301 \U0001d538 \ufeff"] + ["x"] * (n - 3)
    content = {k: v for k, v in full.items() if k not in ai.PRODUCER_BLOCKS}
    content["pages"] = [{"number": 9, "text": "ALTERED", "confidence": 1, "language": "xx"}]
    doc = ai.assemble(content, source=full["source"], pages=texts)
    assert [p["text"] for p in doc["pages"]] == texts
    assert all(p["confidence"] is None and p["language"] is None for p in doc["pages"])
    assert errors(daiocr.validate(doc)) == []

    del content["pages"]   # model called without pages (portable_content_schema(include_pages=False))
    doc = ai.assemble(content, source=full["source"],
                      pages=[{"text": t, "confidence": 0.9, "language": "it"} for t in texts])
    assert doc["pages"][0] == {"number": 1, "text": texts[0], "confidence": 0.9, "language": "it"}
    assert doc["processing"]["detected_languages"] == ["it"]


def test_assemble_refuses_wrong_pages():
    full = example()
    content = {k: v for k, v in full.items() if k not in ai.PRODUCER_BLOCKS}
    with pytest.raises(ValueError):
        ai.assemble(content, source=full["source"], pages=["a"] * (full["source"]["page_count"] + 1))
    with pytest.raises(ValueError):
        ai.ocr_pages([{"number": 2, "text": "a"}])
    for bad in ("one string", [None], [{"text": None}]):
        with pytest.raises(TypeError):
            ai.ocr_pages(bad)


# ---------------------------------------------------------------------- source
def test_verify_source(saved):
    from daiocr.cli import main
    original, data = saved
    sidecar = daiocr.sidecar_path(original)
    assert daiocr.verify_source(original) == daiocr.verify_source(sidecar) == "match"
    assert errors(daiocr.validate_file(original, strict=True, check_source=True)) == []
    assert main(["validate", "--strict", "--source", str(sidecar)]) == 0

    original.write_bytes(b"SPECIMEN")   # same size, different content
    assert daiocr.verify_source(original) == "mismatch"
    assert errors(daiocr.validate_file(original)) == []
    assert errors(daiocr.validate_file(original, check_source=True))
    assert main(["validate", "--source", str(sidecar)]) == 1

    original.unlink()
    assert daiocr.verify_source(sidecar) == "missing"
    assert errors(daiocr.validate_file(sidecar, check_source=True)) == []
    assert errors(daiocr.validate_file(sidecar, check_source=True, strict=True))

    original.write_bytes(b"specimen")
    for source in (None, {}, {"sha256": "abc"}, {"sha256": 1}):
        sidecar.write_text(json.dumps({**data, "source": source}), encoding="utf-8")
        assert daiocr.verify_source(sidecar) == "unverified"


# ---------------------------------------------------------------------- writing
@pytest.mark.parametrize("step", ["write", "history", "replace"])
@pytest.mark.parametrize("keep_history", [True, False])
def test_failed_save_leaves_everything_as_it_was(saved, monkeypatch, step, keep_history):
    original, data = saved
    daiocr.save(data, original)
    before = {p.name: p.read_bytes() for p in original.parent.iterdir()}

    def fail(*args, **kwargs):
        raise OSError("disk full")
    if step == "history" and not keep_history:
        pytest.skip("no history copy")
    target = {"write": (files.json, "dump"), "history": (files.shutil, "copy2"), "replace": (files.os, "replace")}[step]
    monkeypatch.setattr(*target, fail)
    with pytest.raises(OSError):
        daiocr.save(data, original, keep_history=keep_history, max_history=0)
    monkeypatch.undo()
    assert {p.name: p.read_bytes() for p in original.parent.iterdir()} == before


def test_current_sidecar_exists_until_replaced(saved, monkeypatch):
    original, data = saved
    sidecar, real = daiocr.sidecar_path(original), os.replace
    seen = []

    def replace(src, dst):
        seen.append(sidecar.exists() and json.loads(Path(src).read_text(encoding="utf-8"))["processing"]["revision"])
        real(src, dst)
    monkeypatch.setattr(files.os, "replace", replace)
    daiocr.save(data, original)
    assert seen == [2]


# ---------------------------------------------------------------------- malformed files
MALFORMED = {
    "root list": lambda d: [1],
    "root null": lambda d: None,
    "processing": lambda d: {**d, "processing": "x"},
    "steps": lambda d: {**d, "processing": {**d["processing"], "steps": []}},
    "step": lambda d: {**d, "processing": {**d["processing"], "steps": {"ocr": "x"}}},
    "document_type": lambda d: {**d, "document_type": "x"},
    "unreadable_fields": lambda d: {**d, "unreadable_fields": ["a"]},
    "key_entities": lambda d: {**d, "key_entities": [1]},
    "person": lambda d: {**d, "key_entities": {"persons": [1], "organizations": [None]}},
    "source": lambda d: {**d, "source": None},
    "documents": lambda d: {**d, "documents": [{"pages": [["a"]]}, 1]},
    "pages": lambda d: {**d, "pages": [1, None]},
    "version": lambda d: {**d, "daiocr_version": ["0.4"]},
    "legacy": lambda d: {**d, "daiocr_version": "0.1", "processing": "x", "data": [1]},
}


@pytest.mark.parametrize("name", MALFORMED)
@pytest.mark.parametrize("with_schema", [True, False])
def test_malformed_files_are_errors_not_exceptions(name, with_schema, monkeypatch):
    if not with_schema:
        _without_jsonschema(monkeypatch)
    issues = daiocr.validate(MALFORMED[name](copy.deepcopy(example())), strict=True)
    assert errors(issues)


def _without_jsonschema(monkeypatch):
    real = builtins.__import__

    def fake(name, *args, **kwargs):
        if name == "jsonschema":
            raise ImportError(name)
        return real(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", fake)


def test_deeply_nested_file(tmp_path):
    f = tmp_path / "a.pdf.daiocr"
    f.write_text("[" * 200000, encoding="utf-8")
    assert errors(daiocr.validate_file(f))


def test_strict_fails_when_a_check_is_skipped(monkeypatch):
    newer = {**example(), "daiocr_version": "9.9"}
    assert errors(daiocr.validate(newer)) == [] and errors(daiocr.validate(newer, strict=True))

    legacy = json.loads((EXAMPLES.parent / "tests/fixtures/v0.3/passport_example.jpg.daiocr").read_text(encoding="utf-8"))
    assert errors(daiocr.validate(legacy, strict=True)) == []
    legacy["key_entities"]["persons"][0]["full_name"] = "\u738b\u5c0f\u660e"   # valid 0.3, no conversion to 0.4
    assert errors(daiocr.validate(legacy)) == [] and errors(daiocr.validate(legacy, strict=True))

    _without_jsonschema(monkeypatch)
    assert errors(daiocr.validate(example())) == [] and errors(daiocr.validate(example(), strict=True))
