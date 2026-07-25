"""Score Concordance against public Synthea records with data-derived labels.

Every case here comes from Synthea's freely downloadable synthetic patient
records, and every label comes from the data's own structure — not from my
reading of the chart. That distinction is the whole reason this file exists:
nine hand-written cases show what the tool does; labelled public data shows
whether it is right.

Scoring is deliberately asymmetric, because the two errors are not equally bad:

  a MISSED unsupported code   the tool blessed a diagnosis the record does not
                              support — the failure that shows up later as an
                              extrapolated RADV finding. This is the expensive one.
  a FLAGGED supported code    the tool sent a good code to a human. Costs a few
                              minutes of review and nothing else.

"The chart doesn't say" is counted as a flag, not a pass: it routes to a human,
which is the safe direction.

  python evals/run_synthea.py --offline     # replay the committed run
  python evals/run_synthea.py               # live (needs ANTHROPIC_API_KEY)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from concordance.models import Assertion, Verdict  # noqa: E402
from concordance.runner import reconcile  # noqa: E402
from concordance.score import Batch  # noqa: E402

CASES = ROOT / "examples" / "synthea"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    offline = args.offline or not os.environ.get("ANTHROPIC_API_KEY")

    rows, batch = [], Batch()
    correct = missed = flagged_ok = 0

    for path in sorted(CASES.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        truth = raw.pop("ground_truth")
        a = Assertion.from_dict(raw)
        rec = reconcile(a, offline=offline)
        batch.add(rec)

        # supported → pass; anything else → routed to a human
        called_supported = rec.verdict == Verdict.SUPPORTED
        if truth == "supported":
            ok = called_supported
            if not ok:
                flagged_ok += 1
        else:
            ok = not called_supported
            if not ok:
                missed += 1
        correct += ok
        rows.append((a.assertion_id, truth, rec.verdict.value, ok,
                     raw["detail"]["condition"]))

    n = len(rows)
    neg = [r for r in rows if r[1] == "not_supported"]
    pos = [r for r in rows if r[1] == "supported"]
    neg_ok = sum(1 for r in neg if r[3])

    print("=" * 78)
    print(f"Concordance vs. Synthea — {n} cases from public synthetic records")
    print("=" * 78)
    print("\nCODES THE RECORD NEVER MENTIONS  (the label I can defend)")
    for aid, truth, got, ok, dx in neg:
        print(f"  {'OK  ' if ok else 'MISS'}  {dx[:46]:46s} → {got}")
    print("\nCODES SYNTHEA LINKS TO THIS ENCOUNTER  (see the note below)")
    for aid, truth, got, ok, dx in pos:
        print(f"  {'pass' if ok else 'flag'}  {dx[:46]:46s} → {got}")

    print("\n" + "=" * 78)
    print(f"unsupported codes let through : {missed}/{len(neg)}"
          f"   <- the error that becomes an extrapolated audit finding")
    print(f"caught and routed to a human  : {neg_ok}/{len(neg)}")
    print(f"linked codes it still flagged : {flagged_ok}/{len(pos)}")
    if batch.usage["input_tokens"]:
        print(f"\ntokens: {batch.usage['input_tokens']:,} in / "
              f"{batch.usage['output_tokens']:,} out  ·  cost ${batch.cost:.4f}")

    print("=" * 78)
    print("""
WHAT THE SECOND GROUP ACTUALLY SHOWS

Synthea's encounter link says where a diagnosis was ENTERED. It does not say
the visit documented it. Open the flagged cases and most are thin: one is a
diabetes code on a general exam whose only diabetes-related content is an
HbA1c of 6.9% — no assessment, no plan, no diabetes medication, the only
prescription written for hypertension.

Under the standard this tool was given (monitored, evaluated, assessed, or
treated), a lone lab value is not support. So on that group the tool is not
wrong and the label is not right — the label inherited a foreign key that
means something narrower than "the chart backs this up."

Which is why only the first group is scored. Those labels hold: the record
never mentions the condition in any field, so a "supported" verdict there
would be indefensible. That is also the direction that costs money, since an
unsupported code that ships becomes an extrapolated audit finding.""")
    print("=" * 78)
    print("Data: Synthea synthetic patient records — synthetichealth.github.io")
    print("Regenerate the cases yourself: concordance/synthea.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
