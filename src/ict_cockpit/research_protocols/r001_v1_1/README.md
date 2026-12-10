# R001 Statistical Reconciliation v1.1 — Dispatch 007

Package is a **pre-market-results inference amendment** to immutable experimental freeze `ict-r001-experiment-freeze@1.0.0`. It does not change the first-FVG event specification or introduce a trading strategy. Contains:

- `R001_STATISTICAL_DELTA_v1.1.json`: normative machine-oriented statistical delta.
- `IMPLEMENTATION_HANDOFF.md`: equations, gates, compatibility, implementation requirements.
- `RATIONALE.md`: human-readable reasoning and limitations.
- `STAT_ACCEPTANCE_CASES.json`: arithmetic/dependence/sufficiency fixtures.
- `stat_oracle.py` and `test_stat_oracle.py`: synthetic reference checks only.
- `DELTA_RELAY.md`: compact cross-project handoff.
- `SHA256SUMS.txt`: integrity fingerprints (generated at packaging).

Run `cd r001_stat_reconciliation_v1 && python -m unittest -v test_stat_oracle.py`. Do not treat this toy oracle as a production bootstrap implementation or as market efficacy evidence.
