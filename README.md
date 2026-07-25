# Concordance — one reconciliation engine for the 2027 Medicare audit era

**RADV asks whether the chart backs up the diagnosis you billed. eCQM validation asks whether it backs up the quality data you reported. The new prior-auth APIs ask whether it matches the authorization on file. Three programs, three contractors, three deadlines — one question. Concordance answers it, quotes the exact line of the record that decided it, verifies that quote in code, and sends every disagreement to a human.**

Built with Claude Sonnet 5 · 100% Python standard library · MIT

---

![Three Medicare audits asking the same question, and one case: the authorization says left shoulder, the operative report says right — caught, quoted, and routed to a human](docs/the_gap.png)

## Why one engine

Read the 2027 changes together and they stop looking like separate programs:

| Program | What it asks | What changed |
|---|---|---|
| **RADV** | Does the chart back up the **diagnosis** you billed? | CMS now audits every eligible MA contract annually — roughly 550, up from about 60 — with ~2,000 coders, 35–200 charts sampled per contract, and findings extrapolated across the contract. |
| **eCQM validation** | Does the chart back up the **quality data** you reported? | CDAC abstractors re-abstract 8 charts a quarter and compare them to your QRDA submission. **75% agreement is the pass line**; below it a hospital fails validation, loses its full annual payment update, and gets targeted again next year. |
| **Prior auth (CMS-0057-F)** | Does the chart match the **authorization** on file? | Impacted payers must run Patient Access, Provider Access, Payer-to-Payer, and Prior Authorization FHIR APIs by **January 1, 2027** — authorization data becomes structured, exchanged, and checkable. |

Every one is the same reconciliation: a structured assertion on one side, unstructured clinical text on the other, and a human deciding whether they agree. That is a reading-comprehension problem with a verification requirement — which is exactly the shape of task worth pointing a language model at, and exactly the shape where you must not take its word for it.

## How it works

```bash
git clone https://github.com/musharraf3/Concordance.git
cd Concordance

python -m concordance list                  # the 9 synthetic cases
python -m concordance run --offline         # replay the real run — no key needed
python -m concordance run --offline --html report.html
```

Each case is a structured assertion plus the record behind it. The model reads that record the way *that program's* abstractor would — RADV's monitored/evaluated/assessed/treated standard, CDAC's "would a trained abstractor reproduce this value," or "does the record show the service the authorization describes" — and returns one of three answers, with **verbatim quotes** from the record:

- **The chart backs this up** — the record affirmatively supports the submission
- **The chart says otherwise** — the record documents something materially different
- **The chart doesn't say** — the documentation doesn't settle it either way

Then code takes over, and this is the part that matters:

**Every quote is verified against the source text.** A verdict that can't point at real text isn't a verdict, it's a guess — so a "supported" answer with no verifiable quote is **downgraded to "doesn't say" in code**, not trusted. Every disagreement and every unverifiable span is routed to a human. Agreement rates are scored per program against the published thresholds, with eCQM's 75% line called out explicitly.

Concordance edits nothing, submits nothing, and generates no clinical documentation. Its entire output is a queue: what a person needs to look at, and the line that made it say so.

![The reconciliation report: per-program agreement rates against CMS thresholds, and each case with its verdict, its quoted evidence, and its human-review routing](docs/report.png)

## The nine cases

Three per program, and deliberately not binary — the interesting answers are the ambiguous ones. A diabetes HCC genuinely worked up at the encounter (backed up). A CHF code appearing only in a dermatologist's history list, never addressed (the classic RADV failure). CKD with an abnormal lab reviewed but no assessment or plan — honestly *unclear*, and saying so is the right answer. VTE prophylaxis given two days late. A measure exclusion claimed with no documented reason. An authorization for a left shoulder against an operative report for the right.

**One result I didn't expect:** on the case where the authorization and the surgery genuinely match, the model still returned "the chart doesn't say" — because the operative report never mentions an authorization at all, so nothing in it can confirm the approval window or the auth ID. It was stricter than my own answer key, and on reflection it was right: a record that is *consistent with* a claim is not a record that *supports* it. I left the case as-is rather than rewriting it, because that distinction is the entire point of the tool.

Nine cases, three programs, one live run: **6 cents**.

## Honest limits

Reading comprehension against a short, clean note is the easy version of this problem. Real charts are hundreds of pages of scanned faxes, templated boilerplate, and copy-forward text where the same phrase appears in six places with different dates — retrieval and de-duplication become the hard part long before judgment does. The measure logic here is simplified for demonstration; real eCQM specifications are far more intricate, and RADV has procedural detail this ignores entirely. Nine cases prove the pattern, not the performance. And the fuzzy quote-verification threshold is a knob I picked, not a validated parameter.

What I'd defend: the architecture. Make the model quote the record, verify the quote in code, treat unverifiable output as unreliable by default, and put a human on every disagreement.

## Responsible use

Every record, claim, measure, and authorization in this repository is synthetic. Threshold and program descriptions are simplified summaries of public program documentation for demonstration only — not coding, compliance, or legal advice. Concordance generates no clinical documentation, changes no submission, and transmits nothing.

## Author

**Musharraf Shaikh** — healthcare data professional writing about transparent AI for US healthcare. [LinkedIn](https://www.linkedin.com/in/musharraf-shaikh/)

Weekend Builds in Healthcare AI · #7 (see [#1 FirstPass](https://github.com/musharraf3/firstpass-prior-auth) · [#2 ClearAnswer](https://github.com/musharraf3/clearanswer) · [#3 RightCall](https://github.com/musharraf3/rightcall) · [#4 StayCovered](https://github.com/musharraf3/StayCovered) · [#5 AuditReady](https://github.com/musharraf3/AuditReady) · [#6 AuditAlly](https://github.com/musharraf3/AuditAlly)). Built with Claude in Claude Cowork.

*Personal project. Views and code are my own — not affiliated with, endorsed by, or based on any employer's data, processes, or systems.*

MIT License — see [LICENSE](LICENSE).
