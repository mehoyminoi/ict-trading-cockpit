# Reproducible acquisition workflow — 2026-12-06 America/Denver

Implements Aide-de-camp's recommendation to remove recurring manual acquisition overhead.
Baseline `4374b20528287ebba469646c86954a8d85f2eb01`; local branch
`feature/research-acquisition-workflow-v0`. No provider account, paid request, new dataset,
research outcome or holdout has been accessed in this implementation slice.

## Operator experience

One saved plan describes NQ parent OHLCV-1m plus Definition and Status. The workflow obtains
all three estimates and schema-level availability, accepts a named approval against that
exact plan/quote, submits separate provider jobs, and collects them with checksums. It preserves
job IDs and completed files across restarts. All files feed the existing ingestion/reference
QA owners; no alternate research engine or database. Source acquisition does not itself
register an experimental sample or authorize outcome inspection.

Only account access and spending review remain deliberate operator actions. Credentials stay
in the workstation process: hidden terminal prompt or locally set DATABENTO_API_KEY, never
chat, CLI arguments, saved plans, receipts or logs. No need to repeatedly use portal menus.
Use the same acquisition workspace on every resume; separate workspaces are not a global
provider idempotency system and can intentionally or accidentally describe duplicate orders.

### Later authorized use (not an instruction to purchase now)

From the recovered checkout or standalone kit, Python 3.10+ and local timezone data suffice.
The selected interval below is the prior larger-dataset quote, not an adopted experiment map.

```bash
acq_ws="$HOME/ict-research-acquisitions/nq-2020-2025"
python3 tools/research_acquire.py plan --workspace "$acq_ws" \
  --start 2019-12-31T23:00:00Z --end 2025-12-31T16:30:00Z \
  --purpose "Coverage and acquisition for frozen R001; sample map and exposure gates remain separate"
python3 tools/research_acquire.py quote --workspace "$acq_ws" --allow-account-access
```

Planning is offline and refuses an existing destination. Resume with `status`, `quote`,
`submit` or `collect`, not by recreating the workspace. Quote uses metadata endpoints only;
no paid job is submitted. Schema range is an availability screen, not proof of per-contract
coverage. Missing/partial Status history stops the operation; it is never silently truncated.
Metadata bounds are expanded to UTC midnights, while exact OHLCV bounds remain unchanged.
Read the returned total and the saved quote path. A quote expires after 24 hours.

After separate acquisition approval, use the exact quote file and reviewed estimate ceiling:

```bash
python3 tools/research_acquire.py approve --workspace "$acq_ws" \
  --quote /absolute/path/to/quote-HASH.json --max-estimated-usd APPROVED_AMOUNT \
  --approved-by Jesse --acknowledge-estimate-risk
python3 tools/research_acquire.py submit --workspace "$acq_ws" \
  --allow-account-access --execute-purchase
python3 tools/research_acquire.py collect --workspace "$acq_ws" --allow-account-access
```

`APPROVED_AMOUNT` is a placeholder, not spending authorization or a suggested amount.
Requote and renew approval if it expires before all jobs are submitted; old approval files
are retained. Collection of already submitted jobs needs no new purchase approval. `collect`
checks once and returns if jobs are queued; rerun later. Download failures retain completed
files, retry partial files without repurchasing, and refuse mismatching existing complete files.
The workflow supports current-job detail lookup, not obsolete full list_jobs response assumptions.

## Financial and retry semantics

Databento get_cost is an estimate, not a hard provider billing cap. The local ceiling blocks
submission when fresh estimates plus already reserved/known actual costs exceed approval;
it cannot guarantee final charges, taxes or account-level balances. Acknowledgment is explicit.
A fresh quote covers every schema before submission; known immediate cost overruns stop the
remaining jobs. No automatic top-up, source substitution or repurchase is implemented.

A durable ATTEMPTING receipt is fsynced before each paid POST. Network requests never retry
or follow redirects automatically. If a submission times out, its outcome is uncertain: the
workflow stops and will not submit it again. Check Download center and reconcile an actual
job ID using `reconcile --schema ... --job-id ... --allow-account-access`. Exact query and
formatting must match. If no matching job can be established, stop for reconciliation; do not
clear the journal or make a new workspace merely to retry. This intentionally favors avoiding
unintended purchases over blind unattended recovery. Advisory locking prevents concurrent
operations on the same workspace. Filesystem journals are recoverable records, not a security
boundary against someone deliberately editing local files.

## Source preservation and scope

Current request scope is GLBX.MDP3 / NQ.FUT / historical OHLCV-1m, Definition and Status,
2019-12-31 through 2025. Any holdout-era expansion needs separate methodological review.
CSV decimal prices, ISO UTC timestamps, symbol fields, per-symbol split, no compression.
Parent selection includes multiple outright contracts/spreads; never treat it as one continuous
contract. Actual raw-contract selection remains the existing ingest/day-map responsibility.

Downloads stream to private temporary files and check listed size/SHA256 before promotion.
Completed files remain unmodified. Sanitized receipts exclude API keys, account identifiers
and download URLs. Each job is also packaged as source-archive.zip for existing reference QA.
If the provider file listing contains no manifest.json, the package includes a clearly marked
checksum index reconstructed from authenticated list_files; it is not described as a provider
ZIP or original provider manifest. CSV/metadata bytes are preserved. Repackaging is deterministic.
The reconstructed index proves correspondence to the retrieved checksum listing, not authenticity
against an independent source. Downloaded metadata must match the approved request.

Limits: Linux/Unix file locking; <=10,000 files/job, <=2GB/file, <=10GB/job; temporary disk
space needed for files plus ZIP. Original reference QA is still bounded to a small metadata
archive/explicit single contract and declared sessions. This slice does not solve bulk ingestion,
roll selection, partial market calendars, new licensing, model adoption or sample sufficiency.
No raw source data is committed or included in code recovery. No GUI/manual smoke test requested.

## Provider interface evidence and validation

Checked public provider docs and official Python package 0.92.0 source without importing a
client or using credentials. HTTP requests mirror its metadata/batch endpoints and formatting;
standard library transport removes dependency/retry ambiguity. Actual authenticated behavior
is not yet verified; first authorized quote is the narrow integration check. Redirects or
changed schemas stop rather than relaxing authentication/validation safeguards.

- https://databento.com/docs/api-historical/batch/batch-submit-job
- https://databento.com/docs/api-historical/batch/batch-list-files
- https://databento.com/docs/api-historical/metadata/metadata-get-cost
- https://databento.com/docs/api-historical/metadata/metadata-get-dataset-range
- https://databento.com/docs/release-notes

Synthetic tests exercise quote/budget/expiry binding, unavailable schemas, mutation detection,
ambiguous submissions and exact reconciliation, immediate cost overruns, concurrent-operation
locks, interrupted downloads, corrupt files/metadata, immutable packaging, network flags,
credential redaction, forbidden hosts/redirects and no automatic transport retry. End-to-end
fake-provider tests cover all three jobs under one approval. Numerical research definitions
are unchanged; no new empirical claims. Validation: 210 focused tests PASS, including 35 acquisition tests; 1,542 full tests PASS
across 135 isolated modules in 104.51 seconds, four workers, offscreen Qt, no failures/errors/
skips. The recovery receipt records restored-tree/kit checks separately.
