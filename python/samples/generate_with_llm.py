"""Produce a .daiocr file with an LLM — reference flow, provider-agnostic.

    python generate_with_llm.py scan.pdf page1.txt page2.txt ...

The OCR step is out of scope: pass the page texts produced by your OCR engine.
Replace `call_llm` with your provider's SDK (Anthropic, OpenAI, Azure, a local model…).
"""

import json
import sys
from pathlib import Path

import daiocr
from daiocr import ai


def call_llm(system: str, user: str, tool: dict) -> str:
    """Send the request to your model and return the JSON it produced.

    Example with the Anthropic SDK (pip install anthropic):

        import anthropic
        client = anthropic.Anthropic()
        response = client.messages.create(
            model="<model id>", max_tokens=16000, system=system,
            tools=[tool], tool_choice={"type": "tool", "name": tool["name"]},
            messages=[{"role": "user", "content": user}],
        )
        return json.dumps(next(b.input for b in response.content if b.type == "tool_use"))
    """
    raise NotImplementedError("plug in your LLM provider here")


def main() -> None:
    original, page_files = Path(sys.argv[1]), sys.argv[2:]
    pages = [Path(p).read_text(encoding="utf-8") for p in page_files]

    content = call_llm(
        system=ai.system_prompt(),
        user=ai.user_message(pages, generated_language="en", file_name=original.name),
        tool=ai.tool_definition(),
    )
    doc = ai.assemble(
        content,
        source=daiocr.make_source(original, page_count=len(pages)),
        pages=pages,  # the OCR text goes in the file unchanged, whatever the model returned
        producer={"name": "my-app", "version": "1.0.0"},
        ocr_engine={"name": "my-ocr", "version": "1.0"},
        ai_engine={"name": "my-llm", "version": "2026-11"},
    )

    issues = daiocr.validate(doc)
    for issue in issues:
        print(issue)
    if any(i.level == "error" for i in issues):
        sys.exit("the model output is not valid: fix the prompt or retry, nothing written")

    print("written", daiocr.save(doc, original))  # previous version kept as .daiocr.oldN


if __name__ == "__main__":
    main()
