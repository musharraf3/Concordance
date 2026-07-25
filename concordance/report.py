"""The reconciliation report — three audits, one page, every quote checked."""

from __future__ import annotations

import html
from pathlib import Path

from .models import Reconciliation, Verdict
from .score import THRESHOLDS, Batch

CSS = """
:root{--ink:#1a202c;--sub:#5a6472;--line:#e2e8f0;--brand:#0f5c8c;--brand-lt:#e8f1f8;
--ok:#1a7f37;--ok-bg:#e8f5ec;--warn:#9a6700;--warn-bg:#fff8e5;--err:#b42318;--err-bg:#fdecea;
--chip:#eef2f7}
*{box-sizing:border-box;margin:0}
body{font-family:'Segoe UI',system-ui,Arial,sans-serif;color:var(--ink);background:#f5f7fa;
padding:26px;line-height:1.5}
.wrap{max-width:940px;margin:0 auto}
header h1{font-size:25px;color:var(--brand)}
header .tag{color:var(--sub);font-size:13px}
.programs{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:14px 0}
.pcard{background:#fff;border:1px solid var(--line);border-radius:11px;padding:13px 15px}
.pcard h3{font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:var(--sub)}
.pcard .ask{font-size:13px;font-weight:600;color:var(--ink);margin-top:5px;line-height:1.35}
.pcard .rate{font-size:26px;font-weight:800;margin-top:6px}
.pcard .rate.pass{color:var(--ok)}
.pcard .rate.fail{color:var(--err)}
.pcard .mix{font-size:12px;color:var(--sub);margin-top:3px;font-family:Consolas,monospace}
.pcard .thr{font-size:11.5px;color:var(--sub);margin-top:6px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:15px 18px;margin:11px 0;
box-shadow:0 1px 2px rgba(16,24,40,.04)}
.head{display:flex;justify-content:space-between;gap:10px;align-items:baseline;flex-wrap:wrap}
.aid{font-family:Consolas,monospace;font-weight:700;color:var(--brand)}
.badge{display:inline-block;font-size:10.5px;font-weight:700;letter-spacing:.04em;padding:2px 9px;
border-radius:999px;text-transform:uppercase}
.badge.supported{background:var(--ok-bg);color:var(--ok)}
.badge.not_supported{background:var(--err-bg);color:var(--err)}
.badge.insufficient{background:var(--warn-bg);color:var(--warn)}
.badge.code{background:#102a43;color:#fff}
.badge.ok{background:var(--ok-bg);color:var(--ok)}
.badge.bad{background:var(--err-bg);color:var(--err)}
.claim{font-size:13.5px;margin-top:5px}
.rat{font-size:13px;color:var(--sub);margin-top:6px}
.span{background:#fafbfc;border:1px solid var(--line);border-left:3px solid var(--brand);
border-radius:7px;padding:7px 11px;margin-top:7px;font-size:13px}
.span.bad{border-left-color:var(--err);background:#fffafa}
.span .q{font-style:italic}
.span .why{color:var(--sub);font-size:12px;margin-top:3px}
.human{background:var(--warn-bg);border:1.5px solid var(--warn);color:var(--warn);border-radius:8px;
padding:8px 12px;font-size:12.5px;font-weight:600;margin-top:8px}
.policy{background:var(--err-bg);border-left:3px solid var(--err);border-radius:6px;padding:6px 10px;
font-size:12px;margin-top:7px}
.hitl{background:var(--brand-lt);border:1.5px solid var(--brand);color:var(--brand);border-radius:10px;
padding:11px 15px;font-weight:600;font-size:13px;margin:12px 0}
footer{color:var(--sub);font-size:11.5px;margin-top:16px;border-top:1px solid var(--line);padding-top:10px}
"""


def _e(t) -> str:
    return html.escape(str(t))


def render(results: list[Reconciliation], batch: Batch) -> str:
    cards = []
    for p, s in batch.scores.items():
        threshold, why = THRESHOLDS[p]
        cls = "" if s.passes is None else ("pass" if s.passes else "fail")
        cards.append(
            f'<div class="pcard"><h3>{_e(p.label)}</h3>'
            f'<div class="ask">{_e(p.plain)}</div>'
            f'<div class="rate {cls}">{s.agreement:.0%}</div>'
            f'<div class="mix">{s.supported} backed up · {s.not_supported} contradicted '
            f'· {s.insufficient} unclear</div>'
            f'<div class="thr">{_e(why)}</div></div>')

    rows = []
    for r in results:
        spans = ""
        for e in r.evidence:
            ok = ('<span class="badge ok">found in the record</span>' if e.verified
                  else '<span class="badge bad">NOT found in the record</span>')
            spans += (f'<div class="span{"" if e.verified else " bad"}">{ok}'
                      f'<div class="q">“{_e(e.quote)}”</div>'
                      f'<div class="why">{_e(e.why)}</div></div>')
        if not r.evidence:
            spans = ('<div class="span bad">no evidence span offered — nothing in the '
                     'record was quoted as deciding this</div>')
        policy = "".join(f'<div class="policy">{_e(n)}</div>' for n in r.policy_notes)
        human = (f'<div class="human">⚠ Human review: {_e(r.human_reason)}</div>'
                 if r.needs_human else "")
        rows.append(
            f'<div class="card"><div class="head">'
            f'<span class="aid">{_e(r.assertion_id)} · {_e(r.program.plain)}</span>'
            f'<span class="badge {r.verdict.value}">{_e(r.verdict.plain)}</span>'
            f'</div><div class="claim"><b>What was submitted:</b> {_e(r.claim)}</div>'
            f'<div class="rat"><b>What the record shows:</b> {_e(r.rationale)}</div>'
            f'{spans}{policy}{human}</div>')

    total = sum(s.total for s in batch.scores.values())
    humans = sum(s.needs_human for s in batch.scores.values())
    mode = results[0].mode if results else "n/a"
    model = results[0].model if results else "n/a"

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Concordance — reconciliation report</title><style>{CSS}</style></head>
<body><div class="wrap">
<header><h1>Concordance</h1><span class="tag">one reconciliation engine · three audit programs ·
{total} assertions · {model} · {mode} · ${batch.cost:.4f}</span></header>

<div class="programs">{''.join(cards)}</div>

<div class="hitl">{humans} of {total} assertions routed to a human. Concordance never edits a
record, a code, or a submission — it decides what a person needs to look at, and quotes the
line that made it say so.</div>

<div class="card"><h2 style="font-size:12.5px;text-transform:uppercase;letter-spacing:.06em;
color:var(--sub)">Reconciliations <span class="badge code">every quote verified in code</span></h2></div>
{''.join(rows)}

<footer>All records, claims, measures, and authorizations on this page are synthetic. Thresholds
reflect published program descriptions and are simplified for demonstration. Concordance is not
coding, compliance, or legal advice, submits nothing, and generates no clinical documentation.
github.com/musharraf3/concordance</footer>
</div></body></html>"""


def write_report(results: list[Reconciliation], batch: Batch, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(results, batch), encoding="utf-8")
    return out
