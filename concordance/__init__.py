"""Concordance — one reconciliation engine for the 2027 audit era.

By 2027, Medicare's major audits all ask the same question in different
clothes: does the structured data you submitted agree with the source
record behind it?

  RADV                 does the DIAGNOSIS you submitted match the chart?
  eCQM validation      does the QUALITY DATA you submitted match the chart?
  Prior auth (0057-F)  does the AUTHORIZATION data you exchanged match
                       what the record shows actually happened?

Three programs, three contractors, three deadlines — one capability.
Concordance reconciles a structured assertion against its source record,
quotes the exact span that decides it, verifies that quote in code, and
routes every disagreement to a human. It changes nothing and submits
nothing.
"""

MODEL = "claude-sonnet-5"

__version__ = "0.1.0"
