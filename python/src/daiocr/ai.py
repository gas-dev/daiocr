"""Everything an AI model needs to produce a .daiocr file, provider-agnostic.

Typical flow::

    from daiocr import ai, save, make_source

    system = ai.system_prompt()                       # the official instructions
    tool = ai.tool_definition()                       # name / description / input_schema
    user = ai.user_message(page_texts, generated_language="en", file_name="scan.pdf")

    # ... call your LLM with `system`, `user` and `tool` (or JSON output mode) ...

    doc = ai.assemble(model_json,
                      source=make_source("scan.pdf", page_count=len(page_texts)),
                      pages=page_texts,                   # the OCR text, never the model's copy
                      producer={"name": "my-app", "version": "1.0"},
                      ocr_engine={"name": "my-ocr", "version": "1.0"},
                      ai_engine={"name": "my-model", "version": "2026-11"},
                      performed=("ocr", "classification", "summary"))   # the rest: not_performed
    save(doc, "scan.pdf")                             # writes scan.pdf.daiocr, keeps history

The model only has to produce the content blocks; ``source`` and ``processing`` describe the file
and the run and are filled in by your program, so the model never invents a hash, size or date.
"""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Union

from .registry import _resource_text
from .migrate import CURRENT_VERSION, NO_PROFILE_CATEGORIES
from .validation import schema

TOOL_NAME = "write_daiocr"
PRODUCER_BLOCKS = ("daiocr_version", "source", "processing")


def system_prompt() -> str:
    """The official instructions for models (``ai/INSTRUCTIONS.md``)."""
    return _resource_text("INSTRUCTIONS.md")


def content_schema() -> Dict[str, Any]:
    """JSON Schema of what the *model* must return: the full schema minus the producer blocks."""
    s = copy.deepcopy(schema())
    for key in ("$schema", "$id"):
        s.pop(key, None)
    for block in PRODUCER_BLOCKS:
        s["properties"].pop(block, None)
        if block in s["required"]:
            s["required"].remove(block)
    # Conditional rules on producer blocks (e.g. "if processing.steps.summary is not_performed then summary = ''")
    # cannot be evaluated without those blocks: an `if` on a missing property is vacuously true, so the `then`
    # would always apply and force empty results. They stay in the full schema and are checked by validate().
    if "allOf" in s:
        s["allOf"] = [r for r in s["allOf"]
                      if not any(b in ((r.get("if") or {}).get("properties") or {}) for b in PRODUCER_BLOCKS)]
        if not s["allOf"]:
            del s["allOf"]
    s["title"] = "Content of a .daiocr file (producer blocks excluded)"
    return s


# JSON Schema keywords that structured-output engines reject. Verified on 2026-12-14 with Mistral OCR
# document annotation (mistral-ocr-4-1, mistral-ocr-2512); see docs/structured-output.md.
# - "uniqueItems": rejected on its own.
# - "propertyNames" together with a schema in "additionalProperties": rejected (each one alone is accepted).
# Everything else the official schema uses ($ref/$defs, allOf/oneOf, if/then/else, const, enum, pattern,
# minimum/maximum, minLength/maxLength, minItems/maxItems, type lists with "null") is accepted.
PORTABLE_DROPPED = ("uniqueItems",)


def _portable(node: Any) -> Any:
    if isinstance(node, list):
        return [_portable(v) for v in node]
    if not isinstance(node, dict):
        return node
    out = {k: _portable(v) for k, v in node.items() if k not in PORTABLE_DROPPED}
    if "propertyNames" in out and isinstance(out.get("additionalProperties"), dict):
        del out["propertyNames"]
    return out


def portable_content_schema(include_pages: bool = True) -> Dict[str, Any]:
    """:func:`content_schema` without the few keywords that structured-output engines reject.

    Use it as the response / annotation schema when the provider refuses the official one; the output must
    still be validated with :func:`daiocr.validate`, which enforces the dropped rules
    (unique page numbers in ``documents[].pages``, field-path syntax of ``unreadable_fields`` keys).

    ``include_pages=False`` removes ``pages`` for engines that run OCR and extraction in one call
    (e.g. Mistral OCR with document annotation): the program writes ``pages`` from the OCR output
    and the model only fills the other blocks. The validator then checks the merged document.
    """
    s = _portable(content_schema())
    s["title"] = "Content of a .daiocr file, portable structured-output variant"
    if not include_pages:
        s["properties"].pop("pages", None)
        s["required"] = [r for r in s.get("required", []) if r != "pages"]
    return s


def tool_definition() -> Dict[str, Any]:
    """Tool / function definition in the common ``{name, description, input_schema}`` shape.

    For OpenAI-style APIs use ``{"type": "function", "function": {"name", "description",
    "parameters": input_schema}}``.
    """
    return {
        "name": TOOL_NAME,
        "description": (
            "Write the .daiocr sidecar content for the scanned document whose page texts were provided: "
            "classification with type_id from the registry, summary (max 300 characters), documents "
            "(only for multiple documents), key_entities, data, pages, unreadable_fields and warnings. "
            "Follow the instructions exactly; never invent values."
        ),
        "input_schema": content_schema(),
    }


def user_message(pages: Sequence[str], generated_language: str, file_name: Optional[str] = None,
                 extra: Optional[str] = None) -> str:
    """Build the user message: language to use plus the OCR text of every page, clearly delimited."""
    lines = [
        f"generated_language: {generated_language}",
        f"page_count: {len(pages)}",
    ]
    if file_name:
        lines.append(f"file_name: {file_name}")
    if extra:
        lines.append(extra)
    lines.append("")
    for i, text in enumerate(pages, start=1):
        lines.append(f"===== PAGE {i} =====")
        lines.append(text)
    lines.append("===== END =====")
    lines.append(f"Produce the .daiocr content with the {TOOL_NAME} tool (or as a single JSON object).")
    return "\n".join(lines)


def step(status: str, engine: Optional[Dict[str, Any]] = None, completed_at: Optional[str] = None,
         fallback_from: Optional[Dict[str, Any]] = None, message: Optional[str] = None) -> Dict[str, Any]:
    """Build one ``processing.steps`` entry (SPEC §5.2.1)."""
    return {"status": status, "engine": engine,
            "completed_at": completed_at if status == "completed" else None,
            "fallback_from": fallback_from, "message": message}


AI_STEPS = ("classification", "summary", "key_entities", "data")


def ocr_pages(pages: Sequence[Union[str, Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Build the ``pages`` block (SPEC §5.6) from the OCR output, text unchanged.

    Each item is the page text, or ``{"text", "confidence", "language"}`` when the engine gives more;
    what the engine does not give is ``null``.
    """
    if isinstance(pages, (str, bytes, dict)):
        raise TypeError("pages must be a list with one item per page")
    out = []
    for number, page in enumerate(pages, start=1):
        item = {"text": page} if isinstance(page, str) else page
        if not isinstance(item, dict) or not isinstance(item.get("text"), str):
            raise TypeError(f"page {number}: expected the OCR text or a dict with a 'text' string")
        if item.get("number", number) != number:
            raise ValueError(f"page {number}: found number {item['number']!r}, pages must be 1, 2, 3… in order")
        out.append({"number": number, "text": item["text"],
                    "confidence": item.get("confidence"), "language": item.get("language")})
    return out


def assemble(content: Any, source: Dict[str, Any], producer: Optional[Dict[str, Any]] = None,
             ocr_engine: Optional[Dict[str, Any]] = None, ai_engine: Optional[Dict[str, Any]] = None,
             performed: Sequence[str] = ("ocr",) + AI_STEPS,
             steps: Optional[Dict[str, Dict[str, Any]]] = None,
             detected_languages: Optional[List[str]] = None, generated_at: Optional[str] = None,
             revision: int = 1,
             pages: Optional[Sequence[Union[str, Dict[str, Any]]]] = None) -> Dict[str, Any]:
    """Merge the model output with the producer blocks into a complete document, in canonical key order.

    - ``content``: the model output, dict or JSON string.
    - ``performed``: the steps actually run in this pass; the others are written as ``not_performed``.
      The ``data`` step becomes ``not_applicable`` for categories without a data profile.
    - ``ocr_engine`` / ``ai_engine``: engines recorded on the performed steps (``ocr`` / the AI steps).
    - ``pages``: the OCR output, one item per page (see :func:`ocr_pages`). It replaces whatever the model
      returned in ``pages``, so a model can never alter the raw text. **Always pass it** when a separate OCR
      engine read the document; without it the model's own ``pages`` are kept.
    - ``steps``: explicit entries that override the computed ones, e.g. for a fallback::

          steps={"data": ai.step("completed", engine=model_b, completed_at=now,
                                 fallback_from=model_a, message="model_a timed out")}

    ``detected_languages`` defaults to the distinct ``pages[].language`` values.
    """
    body = json.loads(content) if isinstance(content, str) else copy.deepcopy(content)
    for block in PRODUCER_BLOCKS:
        body.pop(block, None)
    if pages is not None:
        body["pages"] = ocr_pages(pages)
        expected = source.get("page_count")
        if expected != len(body["pages"]):
            raise ValueError(f"{len(body['pages'])} OCR pages, source.page_count is {expected}")
    if detected_languages is None:
        detected_languages = sorted({p.get("language") for p in body.get("pages", [])
                                     if isinstance(p, dict) and p.get("language")})
    now = generated_at or datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    category = (body.get("document_type") or {}).get("category")

    computed: Dict[str, Dict[str, Any]] = {}
    for name in ("ocr",) + AI_STEPS:
        engine = ocr_engine if name == "ocr" else ai_engine
        if name == "data" and category in NO_PROFILE_CATEGORIES and "classification" in performed:
            computed[name] = step("not_applicable")
        elif name in performed:
            computed[name] = step("completed", engine=engine, completed_at=now)
        else:
            computed[name] = step("not_performed")
    computed.update(steps or {})

    doc: Dict[str, Any] = {
        "daiocr_version": CURRENT_VERSION,
        "source": source,
        "processing": {
            "generated_at": now,
            "revision": revision,
            "producer": producer,
            "steps": computed,
            "detected_languages": detected_languages,
        },
    }
    order = list(schema()["properties"])
    for key in order:
        if key in body:
            doc[key] = body.pop(key)
    doc.update(body)  # keys unknown to this version are kept at the end
    return doc
