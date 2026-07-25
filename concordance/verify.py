"""Span verification and the policy layer — the part that isn't AI.

A verdict is only as good as the text it points at. Every quoted span is
checked against the source record: normalized exact match first, then a
fuzzy window (>= 0.90) so ordinary whitespace and casing differences don't
fail a real quote. Anything that still can't be found is not evidence.

Policy, enforced in code and never negotiable by the model:

  * a SUPPORTED verdict with no verified evidence is downgraded to
    INSUFFICIENT — support has to point at something
  * NOT_SUPPORTED and INSUFFICIENT always go to a human; those are the two
    outcomes with consequences
  * any unverified quote sends the case to a human regardless of verdict

Nothing here edits a record, a claim, or a submission. The output of this
module is a queue, not a correction.
"""

from __future__ import annotations

import difflib
import re

from .models import Reconciliation, Verdict

FUZZY = 0.90


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", re.sub(r"\s+", " ", t.lower())).strip()


def span_in_record(quote: str, record: str) -> bool:
    q, h = _norm(quote), _norm(record)
    if not q:
        return False
    if q in h:
        return True
    hw, qw = h.split(), q.split()
    win = len(qw)
    if win == 0 or win > len(hw):
        return False
    for i in range(len(hw) - win + 1):
        if difflib.SequenceMatcher(None, q, " ".join(hw[i:i + win])).ratio() >= FUZZY:
            return True
    return False


def apply(rec: Reconciliation, record: str) -> Reconciliation:
    for span in rec.evidence:
        span.verified = span_in_record(span.quote, record)

    verified = [s for s in rec.evidence if s.verified]
    unverified = [s for s in rec.evidence if not s.verified]

    if rec.verdict == Verdict.SUPPORTED and not verified:
        rec.policy_notes.append(
            "downgraded in code: supported -> insufficient (no verifiable span in "
            "the record supported the claim)")
        rec.verdict = Verdict.INSUFFICIENT

    if unverified:
        rec.policy_notes.append(
            f"{len(unverified)} quoted span(s) could not be located in the source "
            "record — treat this reconciliation as unreliable until a human checks it")

    if rec.verdict in (Verdict.NOT_SUPPORTED, Verdict.INSUFFICIENT) or unverified:
        rec.needs_human = True
        rec.human_reason = {
            Verdict.NOT_SUPPORTED: "The record does not support the submitted data. "
                                   "A human decides what happens next — correcting or "
                                   "deleting the submission, not the record.",
            Verdict.INSUFFICIENT: "The record does not settle this. A human reviews "
                                  "the full chart before anything is changed.",
        }.get(rec.verdict, "Unverifiable evidence — human review required.")
    return rec
