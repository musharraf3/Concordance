"""Typed schemas. Stdlib only — the offline replay needs no installs."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Optional


class AuditProgram(str, Enum):
    RADV = "radv"                    # risk adjustment data validation
    ECQM = "ecqm_validation"         # hospital eCQM / CDAC re-abstraction
    PRIOR_AUTH = "prior_auth_api"    # CMS-0057-F authorization data

    @property
    def label(self) -> str:
        return {
            "radv": "RADV — risk adjustment data validation",
            "ecqm_validation": "eCQM validation — CDAC re-abstraction",
            "prior_auth_api": "Prior authorization data (CMS-0057-F)",
        }[self.value]

    @property
    def plain(self) -> str:
        """What the auditor is actually asking, in one sentence."""
        return {
            "radv": "Does the chart back up the diagnosis you billed?",
            "ecqm_validation": "Does the chart back up the quality data you reported?",
            "prior_auth_api": "Does the chart match the authorization on file?",
        }[self.value]


class Verdict(str, Enum):
    SUPPORTED = "supported"          # the record supports the submitted data
    NOT_SUPPORTED = "not_supported"  # the record contradicts or fails to support it
    INSUFFICIENT = "insufficient"    # the record does not settle it either way

    @property
    def plain(self) -> str:
        """Said the way a person would say it."""
        return {
            "supported": "The chart backs this up",
            "not_supported": "The chart says otherwise",
            "insufficient": "The chart doesn't say",
        }[self.value]


@dataclass
class EvidenceSpan:
    """A quote the reviewer says decides the question. Verified in code."""

    quote: str
    why: str
    verified: Optional[bool] = None   # set by the span verifier, never by the model

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "EvidenceSpan":
        return cls(quote=d["quote"], why=d.get("why", ""), verified=d.get("verified"))


@dataclass
class Assertion:
    """One structured claim a provider or plan submitted, and its source."""

    assertion_id: str
    program: AuditProgram
    claim: str                  # the submitted data, in plain words
    detail: dict                # program-specific fields (code, measure, auth id...)
    source_record: str          # the clinical text the claim must agree with
    note: str = ""              # one-liner describing the case, for the demo

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Assertion":
        return cls(assertion_id=d["assertion_id"], program=AuditProgram(d["program"]),
                   claim=d["claim"], detail=d.get("detail", {}),
                   source_record=d["source_record"], note=d.get("note", ""))


@dataclass
class Reconciliation:
    assertion_id: str
    program: AuditProgram
    claim: str
    verdict: Verdict
    model_verdict: str                       # raw verdict before code policy
    rationale: str
    evidence: list[EvidenceSpan] = field(default_factory=list)
    needs_human: bool = False
    human_reason: Optional[str] = None
    policy_notes: list[str] = field(default_factory=list)
    model: str = ""
    mode: str = "live"
    usage: Optional[dict] = None

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Reconciliation":
        return cls(
            assertion_id=d["assertion_id"], program=AuditProgram(d["program"]),
            claim=d["claim"], verdict=Verdict(d["verdict"]),
            model_verdict=d.get("model_verdict", d["verdict"]),
            rationale=d["rationale"],
            evidence=[EvidenceSpan.from_dict(e) for e in d.get("evidence", [])],
            needs_human=d.get("needs_human", False),
            human_reason=d.get("human_reason"),
            policy_notes=list(d.get("policy_notes", [])),
            model=d.get("model", ""), mode=d.get("mode", "live"),
            usage=d.get("usage"))

    def to_json(self, indent: int = 2) -> str:
        def enc(o: Any) -> Any:
            if isinstance(o, Enum):
                return o.value
            raise TypeError(str(type(o)))
        return json.dumps(asdict(self), indent=indent, default=enc)
