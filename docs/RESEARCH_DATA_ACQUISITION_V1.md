> Current path: [reproducible acquisition workflow](RESEARCH_ACQUISITION_WORKFLOW_V1.md).
> Databento pilot and reference QA have completed; avoid repeating the original provider
> exploration below. Historical prices/options are not current quotes. Account/spending
> authorization remains explicit; automated workflow has not accessed an account.

# Data acquisition — Dispatch 006 (2026-12-03)

Check existing TradeStation access first for a tiny pilot. Prefer Databento usage-based
raw-contract OHLCV for larger reproducible acquisition: its existing offline adapter
preserves source bytes, mapped identity and aggregation receipts. No account entitlement,
purchase, credential access or paid download has occurred. Do not send API keys in chat.

| Route | Public capability / cost | Uncertainty |
|---|---|---|
| TradeStation desktop | Data Window → Show All → Save ASCII; potentially $0 incremental export if already entitled | Actual account, CME coverage, retention/research rights and export semantics unverified |
| Databento usage | No historical subscription required; advertised $125 new-team credit, six-month expiry | Exact NQ quote, credit eligibility/balance and agreements require account confirmation |
| Databento Standard | Published $199/month, including 16+ years L0 history | Fallback, not necessary merely to obtain usage quote; confirm applicable terms |
| FirstRate | Public NQ QA sample; $99.95/year updates advertised | Initial purchase price unverified; update price is not dataset price |

Suggested feasibility pilot: raw NQH4, NY dates March 4–8, 2024. Verify the provider's
actual symbol/expiry; mark inspected dates QA. Request previous 18:00–11:30 NY for R4
as well as R1/R3. Approximately 5 × 1,050 = 5,250 minute records before calendar
adjustments; contract overlap increases this. Larger 2020–2025 planning size: about
1,500 dates × 1,050 = 1.575m minute records, plus overlaps. These are sizing estimates,
not sufficient-sample claims or fee quotes. Usage cost requires quoted rate and billable
bytes; net cost deducts eligible remaining credit plus applicable fees/taxes. Neither
exact pilot nor larger usage price is verified. The pricing page's zero-product <$0.01
placeholder is NOT an NQ quote.

## Minimal procedure

1. Operator: confirm whether existing TradeStation desktop displays entitled individual
   NQ history. If so export one pilot contract's loaded 5m bars with Data → Data Window
   → Show All → Save ASCII. Supply symbol, timezone, session template and timestamp
   meaning with the untouched file. Do not use an adjusted continuous symbol.
2. Engineering: inspect actual columns, reconcile open/close timestamps against provider
   definitions, preserve bytes/settings and add a narrow adapter if needed. Canonical CSV
   support does not establish TradeStation-specific verification. Confirm usage rights.
3. If unavailable/cumbersome, operator: access the chosen Databento account and confirm
   credits/agreements. Obtain a GLBX.MDP3 OHLCV-1m individual raw-contract pilot batch
   quote. Export decimal-price/ISO-UTC/mapped-symbol CSV plus definitions/symbology
   provenance only under explicit acquisition authorization. No purchase is authorized here.
4. Engineering: existing `ingest-databento --help` describes the offline receipt path;
   validate full 5-minute groups, ticks/volume, identities, calendar and expiry. Freeze
   sourced day-contract map and exposure before labels. Then quote/acquire 2020–2025
   with roll overlap only after approval. Never publish raw data or include it in recovery.

Only account confirmation/authorized export or quote requires user action. No API key
request is necessary just for the desktop feasibility export. TradingView screenshots or
continuous Replay are not a reproducible raw-contract OHLCV substitute.

## Completed public QA

FirstRate ZIP SHA-256:
`6e8a5c41e75aa1f5812cdc2db5da477795193e313bcd82bbd92043f5338913ed`.
2,667 five-minute bars; zero quarter-tick violations; nine gaps reported without filling.
Present NY dates November 15–27, 2026 are individually recorded in the QA registry.
Strict Eastern-to-UTC DST validation used. Contract/adjustment unspecified: frozen
research rejected it. No FVG counts, outcomes or estimates computed. Raw ZIP excluded
from repository/recovery. Provider license permits private evaluation/derived reports
and prohibits raw redistribution; this does not establish rights for another source.

Primary sources checked:

- https://help.tradestation.com/10_00/eng/tradestationhelp/chart_analysis/data_window.htm
- https://api.tradestation.com/docs/faq/
- https://databento.com/pricing
- https://firstratedata.com/i/futures/NQ
- https://firstratedata.com/about/license
- https://x01.frd-data.com/frd_sample_futures_NQ.zip

Prices/terms may change. Source acquisition and engineering readiness do not establish
market edge or authorize trading. R5 executable strategies remain outside this batch.
