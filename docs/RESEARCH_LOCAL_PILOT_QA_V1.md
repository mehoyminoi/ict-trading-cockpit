> **2026-12-06 update:** Uploaded pilot and reference archives have now been independently
> verified and processed privately under the operator-supplied provider clarification.
> The local-only/pending statements below describe the original kit checkpoint.
> Do not repeat the operator procedure. See [current reference QA](RESEARCH_METADATA_QA_V1.md)
> for the verified five-day calendar, first descriptive run and remaining wider-sample work.

# Local NQ pilot QA — Dispatch 009

One isolated deployment contains the current research engine, additive statistical protocol
and a source-only QA command. No Cockpit branch switch, PySide install, API key, broker
connection or database access is needed. Python 3.10+ and the workstation's timezone database
are required. Preserve the acquired ZIP and existing Cockpit/Study workspace.

## Operator procedure

Download `ICT-Dispatch009-local-kit.zip` to Downloads. Run this single block:

```bash
pilot_dir=$(mktemp -d "$HOME/ict-research-pilot.XXXXXX") &&
python3 -m zipfile -e "$HOME/Downloads/ICT-Dispatch009-local-kit.zip" "$pilot_dir" &&
(cd "$pilot_dir" && sha256sum -c SHA256SUMS) &&
python3 "$pilot_dir/tools/research_pilot_qa.py" \
  --archive "$HOME/Downloads/GLBX-20261204-H58XDHWCQ5.zip" \
  --output "$pilot_dir/results"
```

Return only `results/SHAREABLE-QA-report.json` or its contents. It contains source hashes,
identity, timestamps, counts and missing-slot diagnostics, with no prices or signed URLs.
Keep `PRIVATE-ingestion-do-not-upload.json` and the original provider ZIP local while
hosted-processing permission remains unresolved. The private receipt contains source bytes.
Output directories are new/private; rerunning the block creates a separate run.

`SOURCE_QA_PASS_CALENDAR_REVIEW_REQUIRED` means the selected contract's required R1/R3
08:45–11:30 New York five-minute buckets exist and vendor conditions say available.
It does **not** certify exchange-calendar eligibility, expiry/roll mapping, usable R4
coverage, statistical sample sufficiency, a research finding or an edge. Missing R4 overnight
slots are reported separately. `SOURCE_QA_REVIEW_REQUIRED` retains exact missing timestamps.
Failure exits do not print source rows. Do not change checksums or loosen checks to bypass failure.

## Bound source and verified evidence

Operator reported archive size 1,485,399 bytes; SHA256
`4c03f86da32c3b5dc9de342bcc6c87b4e2987f4623b3e6ae5d9d2d0b8eb8771e`.
Provider job `GLBX-20261204-H58XDHWCQ5`, `GLBX.MDP3`, `ohlcv-1m`, `NQ.FUT` parent;
2024-03-03T23:00Z inclusive to 2024-03-08T16:30Z exclusive. Select only raw `NQH4`,
instrument 750, publisher 1; ignore other contracts/spreads without merging them.
CSV pretty decimal prices, ISO UTC bar-open timestamps, mapped symbols, split by instrument.
Operator reports ZIP CRC and all nine provider-manifest file sizes/SHA256 PASS, NQH4 6,570 rows.
These are supplied local observations, not independent inspection of licensed source here.
The command rechecks these structures and invokes the existing Databento adapter and verifier.

The QA report records processing time, not a fabricated acquisition timestamp. Inspected
pilot dates are QA/development exposure, never untouched holdout. No FVG detection,
forward labels, strategy experiments or holdout unlock occurs. This small acquisition is
an ingestion feasibility sample, not the larger frozen research sample.

## Remaining prerequisites

Actual local command execution/report; sourced exchange schedule, contract expiry and a
prospectively fixed multi-contract roll/day map for subsequent research; permission before
hosted processing; larger sample and its exposure register before inference. Methodology
v1.1 withholds R1 confirmation unconditionally. No publication/purchase/trading permission
follows from this kit. No repeated graphical acceptance is requested.
