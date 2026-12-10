# R001 Dispatch 010 — Sample Admission / Contract Mapping v1.2.0

Additive, outcome-blind methodological freeze. Apply to the existing implementation research engine. Does not revise R001 experimental v1.0 or statistical v1.1.

- `R001_SAMPLE_ADMISSION_v1.2.json`: machine-oriented normative rules.
- `RATIONALE.md`: rationale, rule distinctions, evidence limits and vendor/CME citations.
- `IMPLEMENTATION_HANDOFF.md`: exact data owners, gates, accounting and acceptance instructions.
- `SYNTHETIC_ACCEPTANCE_CASES.json`: 24 synthetic gate outcomes; not actual market cases.
- `ROLL_CALENDAR_2020_2025.json`: deterministic calendar-derived quarterly dates and contract transitions; verify dates against exchange historical schedules before production use.
- `reference_oracle.py`: small independent acceptance oracle; illustrative, **not** production status parser or research engine.
- `DELTA_RELAY.md`: stand-alone Aide-de-camp relay.
- `SHA256SUMS.txt`: hashes for artifacts above.

Check tests using `python -m unittest -v reference_oracle.py` from this directory. The test matrix validates artificial gate vectors and calendar mapping. It does not certify vendor Status reconstruction, CME historical session schedules, or any empirical inference.
