"""Orchestration: load an assertion, reconcile it, verify the spans, score it.

Live mode calls the model once per assertion. Offline mode replays a real
run from examples/outputs/ — the span verifier and the policy layer still
execute live on your machine, so the offline demo proves the same thing the
live one does.
"""

from __future__ import annotations

import json
from pathlib import Path

from .safe_paths import scoped_file

from .models import Assertion, AuditProgram, EvidenceSpan, Reconciliation, Verdict
from .score import Batch
from .verify import apply

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "examples" / "cases"
OUTPUTS = ROOT / "examples" / "outputs"


def load_case(path: Path) -> Assertion:
    return Assertion.from_dict(json.loads(path.read_text(encoding="utf-8")))


def all_cases(program: AuditProgram | None = None) -> list[Assertion]:
    cases = [load_case(p) for p in sorted(CASES.glob("*.json"))]
    return [c for c in cases if program is None or c.program == program]


def reconcile(a: Assertion, offline: bool = False, cache: bool = True) -> Reconciliation:
    out = scoped_file(OUTPUTS, f"{a.assertion_id}.json")
    if offline:
        if not out.exists():
            raise FileNotFoundError(
                f"No cached result for {a.assertion_id}. Set ANTHROPIC_API_KEY and "
                "drop --offline to run it live.")
        rec = Reconciliation.from_dict(json.loads(out.read_text(encoding="utf-8")))
        rec.mode = "offline-replay"
        rec.policy_notes = []
        rec.needs_human = False
        rec.human_reason = None
        return apply(rec, a.source_record)

    from .reviewer import review
    raw, usage, model = review(a)

    raw_verdict = str(raw.get("verdict", ""))
    try:
        verdict = Verdict(raw_verdict)
        bad_label = None
    except ValueError:
        verdict = Verdict.INSUFFICIENT
        bad_label = (f"model returned an off-contract verdict {raw_verdict!r} — "
                     "treated as insufficient and routed to a human")

    rec = Reconciliation(
        assertion_id=a.assertion_id, program=a.program, claim=a.claim,
        verdict=verdict, model_verdict=raw_verdict,
        rationale=raw.get("rationale", ""),
        evidence=[EvidenceSpan(quote=e.get("quote", ""), why=e.get("why", ""))
                  for e in raw.get("evidence", [])],
        model=model, mode="live", usage=usage)
    if bad_label:
        rec.policy_notes.append(bad_label)

    rec = apply(rec, a.source_record)
    if cache:
        OUTPUTS.mkdir(parents=True, exist_ok=True)
        out.write_text(rec.to_json(), encoding="utf-8")
    return rec


def run_batch(assertions: list[Assertion], offline: bool = False
              ) -> tuple[list[Reconciliation], Batch]:
    results, batch = [], Batch()
    for a in assertions:
        rec = reconcile(a, offline=offline)
        results.append(rec)
        batch.add(rec)
    return results, batch
