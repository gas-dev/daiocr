"""Everything an AI model needs to produce a .daiocr file, provider-agnostic.

Typical flow::

    from daiocr import ai, save, make_source

    system = ai.system_prompt()                       # the official instructions
    tool = ai.tool_definition()                       # name / description / input_schema
    user = ai.user_message(page_texts, generated_language="en", file_name="scan.pdf")

    # ... call your LLM with `system`, `user` and `tool` (or JSON output mode) ...

    doc = ai.assemble(model_json,
                      source=make_source("scan.pdf", page_count=len(page_texts)),
                      producer={"name": "my-app", "version": "1.0"},
                      ai_engine={"name": "my-model", "version": "2026-11"})
    save(doc, "scan.pdf")                             # writes scan.pdf.daiocr, keeps history

The model only has to produce the content blocks; ``source`` and ``processing`` describe the file
and the run and are filled in by your program, so the model never invents a hash, size or date.
"""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

from .registry import _resource_text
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
    s["title"] = "Content of a .daiocr file (producer blocks excluded)"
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


def assemble(content: Any, source: Dict[str, Any], producer: Optional[Dict[str, Any]] = None,
             ocr_engine: Optional[Dict[str, Any]] = None, ai_engine: Optional[Dict[str, Any]] = None,
             detected_languages: Optional[List[str]] = None, generated_at: Optional[str] = None,
             revision: int = 1) -> Dict[str, Any]:
    """Merge the model output with the producer blocks into a complete document, in canonical key order.

    ``content`` may be a dict or a JSON string. ``detected_languages`` defaults to the distinct
    ``pages[].language`` values.
    """
    body = json.loads(content) if isinstance(content, str) else copy.deepcopy(content)
    for block in PRODUCER_BLOCKS:
        body.pop(block, None)
    if detected_languages is None:
        detected_languages = sorted({p.get("language") for p in body.get("pages", [])
                                     if isinstance(p, dict) and p.get("language")})
    doc: Dict[str, Any] = {
        "daiocr_version": "0.1",
        "source": source,
        "processing": {
            "generated_at": generated_at or datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
            "revision": revision,
            "producer": producer,
            "ocr_engine": ocr_engine,
            "ai_engine": ai_engine,
            "detected_languages": detected_languages,
        },
    }
    order = list(schema()["properties"])
    for key in order:
        if key in body:
            doc[key] = body.pop(key)
    doc.update(body)  # keys unknown to this version are kept at the end
    return doc
