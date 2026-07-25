"""The reviewer — one model call per assertion, one prompt shape for all three
audit programs.

The prompt never names the expected answer, never sees other cases, and is
required to quote the exact span of the record that decides the question.
Those quotes are what code verifies afterward; a verdict whose evidence
cannot be found in the record is not a verdict, it is a guess.

Pure standard library (urllib). Haiku only — this task is reading
comprehension against a short document, not reasoning at the frontier.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

from . import MODEL
from .models import Assertion, AuditProgram

API_URL = "https://api.anthropic.com/v1/messages"

FRAMING = {
    AuditProgram.RADV: (
        "You are re-abstracting a medical record the way a RADV validation coder "
        "would. A diagnosis was submitted for risk adjustment. It is supported only "
        "if this record documents the condition as monitored, evaluated, assessed, "
        "or treated at this encounter by an acceptable provider — a diagnosis "
        "carried forward in a history list, or named only in passing, is not "
        "support."),
    AuditProgram.ECQM: (
        "You are re-abstracting a medical record the way a CDAC abstractor would "
        "during eCQM validation. A quality-measure data element was submitted "
        "electronically. It is supported only if a trained abstractor reading this "
        "record would reproduce that same value from the documentation, following "
        "the measure specification given."),
    AuditProgram.PRIOR_AUTH: (
        "You are reconciling authorization data against the clinical record. "
        "Authorization data is exchanged electronically and must reflect what the "
        "record shows was actually requested, decided, and delivered. It is "
        "supported only if the record agrees with the submitted authorization "
        "detail — including the service actually furnished and its timing."),
}

SYSTEM = """You reconcile a piece of submitted structured data against the source \
clinical record behind it. You are the second reader — a human reviews everything \
you flag.

Hard rules:
1. Judge ONLY from the record text provided. Never use outside knowledge of the \
patient, never assume a document exists that is not shown, and never infer that \
something happened because it usually happens.
2. Every verdict must rest on evidence you QUOTE VERBATIM from the record — copy the \
characters exactly, including punctuation. Quotes are machine-verified against the \
record; an unverifiable quote invalidates your verdict. Quote the shortest span that \
decides the question. If nothing in the record decides it, return no evidence and \
verdict "insufficient".
3. Three verdicts only:
   "supported"      — the record affirmatively supports the submitted data
   "not_supported"  — the record contradicts it, or documents something materially \
different from what was submitted
   "insufficient"   — the record neither supports nor contradicts it; the documentation \
does not settle the question
4. "Insufficient" is a real answer and often the correct one. Do not resolve ambiguity \
by guessing. A submitted value that is merely plausible is not supported.
5. You never recommend changing, adding to, or re-dating any clinical documentation. \
Your output describes what the record says, nothing else.

Respond with ONLY JSON:
{"verdict": "supported"|"not_supported"|"insufficient",
 "rationale": str,
 "evidence": [{"quote": str, "why": str}]}"""


def build_prompt(a: Assertion) -> str:
    detail = "\n".join(f"  {k}: {v}" for k, v in a.detail.items())
    return (f"{FRAMING[a.program]}\n\n"
            f"SUBMITTED DATA UNDER REVIEW:\n  {a.claim}\n{detail}\n\n"
            f"SOURCE RECORD (the only evidence you may use):\n"
            f'"""\n{a.source_record}\n"""\n\n'
            "Reconcile the submitted data against this record and return the JSON.")


def _post(payload: dict, retries: int = 3) -> dict:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY not set — use --offline to replay "
                           "the bundled results from a real run.")
    req = urllib.request.Request(
        API_URL, data=json.dumps(payload).encode("utf-8"),
        headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"}, method="POST")
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            if e.code in (429, 500, 502, 503, 529) and attempt < retries - 1:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError(f"API error {e.code}: {body}") from e
    raise RuntimeError("unreachable")


def _extract(text: str) -> dict:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        if start == -1:
            raise
        obj, _ = json.JSONDecoder().raw_decode(text[start:])
        return obj


def review(a: Assertion) -> tuple[dict, dict, str]:
    """Returns (parsed_json, usage, model_id)."""
    # Real records carry more evidence than a hand-written vignette, so the
    # model quotes more; too tight a cap truncates the JSON mid-string.
    data = _post({"model": MODEL, "max_tokens": 1600, "system": SYSTEM,
                  "messages": [{"role": "user", "content": build_prompt(a)}]})
    text = next(b["text"] for b in data["content"] if b.get("type") == "text")
    usage = {"input_tokens": data["usage"]["input_tokens"],
             "output_tokens": data["usage"]["output_tokens"]}
    return _extract(text), usage, MODEL
