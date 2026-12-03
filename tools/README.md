# Smoke Test Runner

Developer-only UI for completing `docs/SMOKE_TEST.md` without manually editing
status tokens.

Run from the repository root with the project virtual environment active:

```bash
python tools/smoke_test_runner.py
```

Or pass another Markdown checklist:

```bash
python tools/smoke_test_runner.py path/to/checklist.md
```

The runner edits only validation items already marked with one of:

- `[PASS]`
- `[FAIL]`
- `[QUESTION]`
- `[NOT TESTED]`

It preserves the validation wording and other Markdown. Comments entered in the UI
are saved as indented bullets beneath the validation item.

The summary reports `ACCEPTED` only when every parsed validation item is
`PASS`. Saving is still allowed while unresolved items remain so failures and
questions can be committed as evidence when appropriate.

## Offline reproducible research

`python tools/research.py --help` exposes strict CSV ingestion, a descriptive
forward-close experiment and artifact verification. See
[the research boundary](../docs/RESEARCH_REPRODUCIBILITY_V0.md) for the exact metadata,
synthetic example and limitations. It never opens or edits the Cockpit database.
Existing output files are refused; no strategy, broker or trading permission is added.

## R001 research integration (offline)

`research.py ingest-databento`, `fvg` and `verify-fvg` extend the existing source-preserving
CLI. See [R001 integration](../docs/RESEARCH_R001_INTEGRATION_V0.md) for synthetic commands,
calendar/contract requirements and methodological limits. No credentials, network, database
or trading effects. Retain both ingestion receipt and result; exclusive writes never replace files.
