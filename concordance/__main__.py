"""CLI.

  python -m concordance run                          # all 9 cases (live)
  python -m concordance run --offline                # replay the bundled real run
  python -m concordance run --program radv           # one audit program
  python -m concordance run --offline --html report.html
  python -m concordance list
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .models import AuditProgram, Verdict
from .runner import all_cases, run_batch
from .score import THRESHOLDS

MARK = {Verdict.SUPPORTED: "[OK ]", Verdict.NOT_SUPPORTED: "[BAD]",
        Verdict.INSUFFICIENT: "[ ? ]"}


def cmd_run(args: argparse.Namespace) -> int:
    program = AuditProgram(args.program) if args.program else None
    cases = all_cases(program)
    offline = args.offline or not os.environ.get("ANTHROPIC_API_KEY")
    if offline and not args.offline:
        print("(no ANTHROPIC_API_KEY — replaying the bundled results from a real run)\n")

    results, batch = run_batch(cases, offline=offline)

    bar = "=" * 74
    print(bar)
    print(f"Concordance — {len(results)} assertions across "
          f"{len(batch.scores)} audit program(s)")
    print(bar)
    for r in results:
        print(f"\n{MARK[r.verdict]} {r.assertion_id} — {r.verdict.plain}")
        print(f"      submitted: {r.claim}")
        print(f"      record:    {r.rationale}")
        for e in r.evidence:
            tag = "found in record" if e.verified else "NOT FOUND IN RECORD"
            print(f"      [{tag}] “{e.quote}”")
        for n in r.policy_notes:
            print(f"      * {n}")
        if r.needs_human:
            print(f"      >> human review: {r.human_reason}")

    print(f"\n{bar}")
    for p, s in batch.scores.items():
        threshold, _ = THRESHOLDS[p]
        verdict = ("" if s.passes is None
                   else ("  PASSES" if s.passes else "  BELOW PASS LINE"))
        thr = f" (CMS pass line {threshold:.0%})" if threshold is not None else ""
        print(f"\n{p.label}")
        print(f"    {p.plain}")
        print(f"    agreement {s.agreement:.0%}{thr}{verdict}")
        print(f"    {s.supported} backed up · {s.not_supported} contradicted · "
              f"{s.insufficient} unclear · {s.needs_human} sent to a human")
    if batch.usage["input_tokens"]:
        print(f"\ntokens: {batch.usage['input_tokens']:,} in / "
              f"{batch.usage['output_tokens']:,} out  ·  cost ${batch.cost:.4f}")
    print(bar)
    print("Concordance changes nothing and submits nothing. Every disagreement is a")
    print("question for a person, and every answer quotes the record it came from.")

    if args.html:
        from .report import write_report
        print(f"wrote {write_report(results, batch, Path(args.html))}")
    return 0


def cmd_list(_: argparse.Namespace) -> int:
    for a in all_cases():
        print(f"{a.assertion_id} [{a.program.value}]: {a.note}")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="concordance", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="Reconcile assertions against their source records")
    r.add_argument("--program", choices=[p.value for p in AuditProgram], default=None)
    r.add_argument("--offline", action="store_true")
    r.add_argument("--html", default=None)
    r.set_defaults(func=cmd_run)
    l = sub.add_parser("list", help="List the bundled synthetic cases")
    l.set_defaults(func=cmd_list)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
