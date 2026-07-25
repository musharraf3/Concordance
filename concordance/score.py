"""Agreement-rate math — deterministic, per program, with the real thresholds.

Each program measures the same thing and calls it something different:

  eCQM validation   "agreement rate" — CDAC re-abstraction vs the submitted
                    QRDA value. 75% is the published pass line.
  RADV              payment-error rate — unsupported diagnoses in the sample,
                    extrapolated across the contract.
  Prior auth        no published threshold; reconciliation exists so the
                    authorization record and the clinical record tell the
                    same story before anyone asks.

Only SUPPORTED counts as agreement. Insufficient is not a pass — it is an
open question, and open questions are what auditors find.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import AuditProgram, Reconciliation, Verdict

THRESHOLDS = {
    AuditProgram.ECQM: (0.75, "CMS pass line is 75%. Below it, a hospital fails "
                              "validation, loses its full annual payment update, and "
                              "gets sampled again next year."),
    AuditProgram.RADV: (None, "No pass line here. Every diagnosis the chart doesn't "
                              "back up is an overpayment — and what CMS finds in a "
                              "sample gets projected across the whole contract."),
    AuditProgram.PRIOR_AUTH: (None, "No published pass line. When the authorization "
                                    "and the chart disagree, it shows up later as a "
                                    "denied claim, an appeal, and rework."),
}


@dataclass
class ProgramScore:
    program: AuditProgram
    supported: int = 0
    not_supported: int = 0
    insufficient: int = 0
    needs_human: int = 0
    unverified_spans: int = 0

    @property
    def total(self) -> int:
        return self.supported + self.not_supported + self.insufficient

    @property
    def agreement(self) -> float:
        return self.supported / self.total if self.total else 0.0

    @property
    def passes(self) -> bool | None:
        threshold, _ = THRESHOLDS[self.program]
        if threshold is None:
            return None
        return self.agreement >= threshold


@dataclass
class Batch:
    scores: dict[AuditProgram, ProgramScore] = field(default_factory=dict)
    usage: dict = field(default_factory=lambda: {"input_tokens": 0, "output_tokens": 0})

    def add(self, rec: Reconciliation) -> None:
        s = self.scores.setdefault(rec.program, ProgramScore(rec.program))
        if rec.verdict == Verdict.SUPPORTED:
            s.supported += 1
        elif rec.verdict == Verdict.NOT_SUPPORTED:
            s.not_supported += 1
        else:
            s.insufficient += 1
        s.needs_human += bool(rec.needs_human)
        s.unverified_spans += sum(1 for e in rec.evidence if not e.verified)
        if rec.usage:
            self.usage["input_tokens"] += rec.usage.get("input_tokens", 0)
            self.usage["output_tokens"] += rec.usage.get("output_tokens", 0)

    @property
    def cost(self) -> float:
        # Claude Sonnet 5, introductory pricing in effect through 2026-08-31:
        # $2 / $10 per 1M tokens (standard list is $3 / $15).
        return (self.usage["input_tokens"] / 1e6 * 2.0
                + self.usage["output_tokens"] / 1e6 * 10.0)
