# NQ historical data feasibility — Dispatch 004

Checked 2026-12-03. Public documentation only; no account/entitlement inspection, credentials,
purchase, market-data download or vendor contact. Dollar amounts USD before tax. Published
prices are not an account-specific quote. Technical fit does not establish legal permission.

## Practical recommendation and cost bounds

Prefer **Databento GLBX.MDP3, raw-symbol contract-specific OHLCV-1m**, aggregated locally to
5m with retained bytes. Begin with ONE ordinary session, then five contiguous sessions;
expand only after ingestion/calendar/contract QA. Example outcome-independent pilot:
NQH4 March 4–8, 2024, full sessions (confirm raw symbol mapping/expiry/calendar in vendor
metadata). Treat pilot dates and any inspected outcomes as development/QA, not untouched evaluation.
Add separately documented DST/holiday/roll boundary samples. This tiny sample
verifies mechanics, not effect size, statistical power or trading efficacy.

Larger candidate: 2020–2025, ~1,512 ordinary sessions, partitioned by raw quarterly contract
and a precommitted roll map. 2020–2023 development, 2024–2025 chronological evaluation are
R001 proposals, not untouched-data guarantees. Do not fetch a purported 2026 holdout before
freezing protocol and excluding previously studied dates (including 2026-09-01).

| Source | Small pilot | Useful larger dataset | Entitlement/licensing and limits |
|---|---|---|---|
| Databento usage-based | Exact quote pending symbol/date/schema request. Published $125 signup credit could make eligible pilot $0 cash; user eligibility/balance unknown. | Exact six-year quote pending; do not extrapolate generic advertised starting $/GB to CME OHLCV. | Historical service has no monthly license fees; dataset agreements and redistribution rights still apply. |
| Databento Standard | Published $199/month is a concrete fallback, excessive for a tiny pilot. | Published plan includes 16+ years L0 history; one $199 month is a practical acquisition-budget option for this bar-only scope, subject to account terms/tax. | Do not confuse included L0 with six years of tick/quote execution data. No subscription initiated. |
| Existing TradeStation access | Potential $0 incremental only if existing account, market-data entitlement and permitted export/API use suffice. Not verified. | Desktop docs advertise futures minute history 10+ years; actual expired NQ availability/export basis needs a small contract-specific retrieval. | Account/API key and applicable data rights needed; desktop retention does not prove API retrieval coverage. No account probed. |
| FirstRate Data | Advertises free downloadable sample; contract identity and terms must be checked before use. | NQ package lists individual contracts from NQZ08 and multiple bar intervals. Initial purchase price was not exposed in accessible page; exact quote unknown. | NQ page lists optional $99.95/year updates after initial included month; this is NOT the initial dataset price. Specific research/redistribution/AI terms need confirmation. |
| TradingView | Keep visual Replay validation. | Not recommended as an automated research archive. | Highest plan assumption does not establish extraction/non-display rights. Current terms restrict machine-driven/non-display use; no scraper or adapter built. |

**Concrete planning quantities, not vendor quotes:** one 23h session has at most 1,380 minute
slots; five sessions 6,900; 1,512 sessions 2,086,560. At 56 bytes/OHLCV DBN record these are
~77KB, 386KB and 116.85MB before metadata and overlapping contracts. Missing/no-trade minutes,
holidays and halts change counts. CSV/hex provenance artifacts are larger than wire data.
Databento bills historical usage on uncompressed binary bytes; exact cost must use its
specific batch estimate/API `metadata.get_cost`, not CSV file size. A quote-only request is
separate from downloading billable data. The public calculator's “<$0.01” with **zero
products selected** is not an NQ estimate. $199 is a verified subscription option, not a
claim that pay-as-you-go costs that much. No defensible exact usage quote is available here.

## Source-specific ingestion/QA

Databento adapter is implemented and synthetic-tested: pretty ISO timestamps/decimal prices,
`symbol` present, unadjusted raw contract, rtype=33, fixed numeric instrument/publisher IDs.
Provider documents ts_event as interval START based on trade receive timestamps, not a
proof of exchange-event-time availability. No-trade intervals emit no row. Consequently
missing minutes are conservatively omitted from 5m aggregation and reported; never padded.
Validate instrument definition/mapping, source conditions, CME schedule, tick grid, raw
checksum, coverage/duplicates/order and each aggregation boundary before a genuine pilot.
Archive source request/terms reference, definitions/calendar and raw response together.
Provider corrections create a new immutable dataset; they never mutate existing results.

For TradeStation, a later adapter needs verified timestamp meaning, session-template,
contract symbol/adjustment flags, complete-bar flags, pagination and request bounds from a
real permitted sample. API documented caps: 57,600 intraday bars/request; 500,000 minutes for
bars-back; three calendar years/date-range request; additional rate/history credits. Split
requests with explicit overlap deduplication only after checking equal raw rows, never by
silently dropping conflicts. No assumption that an @NQ continuous series is raw-contract data.

FirstRate individual contracts are preferable to its adjusted/unadjusted continuous chains.
Do not infer missing intraday timezone/DST convention or raw-symbol mapping from filenames.
No source-specific adapter until a sample and permission basis are available.

Calendar: archive CME product-specific schedules in original timezone (CME says Central
unless otherwise stated), convert through named zones, enumerate every study date including
closures/unknowns, retain source/version. Use the exact last trading time on expiry dates.
A generic Monday–Friday or 18:00 boundary is not an exchange schedule. Current implementation
accepts audited/attested calendar input; it does not download or certify calendars. There is
no cross-roll event/outcome. A longer dataset requires a reviewed day→contract map and
cross-job date coverage check, not back-adjusted concatenation.

## Material actions and dependencies

1. Choose either an authorized Databento quote/download path, or provide a permitted
   contract-specific export already accessible through TradeStation. Do not paste secrets.
   Only account existence, export/API entitlement and use permission are needed initially.
2. Before spending: obtain exact dataset quote and licensing terms; user approval of the
   actual amount/scope. A new $199 subscription is not recommended before the usage quote.
3. Methodology freezes boundary/control/partition choices listed in the integration note.
   Current inventory is ready for synthetic and descriptive pilot QA, not incremental-edge claims.
4. No new operator UI testing, Trade Plan adoption, broker integration or broad Rev A completion
   is required to proceed with the permitted research pilot.

## Primary sources checked

- Databento pricing/credits/L0 plan and metering: https://databento.com/pricing
- Historical vs live service/license fees: https://databento.com/docs/quickstart/choose-service
- OHLCV semantics/record structure/resampling: https://databento.com/docs/schemas/ohlcv
- Dataset: https://databento.com/docs/datasets/glbx-mdp3
- Cost API implementation: https://github.com/databento/databento-python/blob/main/databento/historical/api/metadata.py
- TradeStation API access: https://api.tradestation.com/docs/faq/
- API limits: https://api.tradestation.com/docs/fundamentals/rate-limiting/historical-bar/
- Desktop coverage: https://help.tradestation.com/10_00/eng/tradestationhelp/data_network/extended_historical_data.htm
- FirstRate NQ: https://firstratedata.com/i/futures/NQ ; https://firstratedata.com/about/FAQ
- TradingView terms section 3: https://www.tradingview.com/policies/
- CME hours: https://www.cmegroup.com/trading-hours
- CME customary rolls: https://www.cmegroup.com/trading/equity-index/rolldates.html

Source statements are vendor documentation, not an independently audited data-quality claim.
Public FirstRate HTML fetch returned 403; indexed official product/FAQ text was available,
but no initial purchase price. Exact Databento quote access needs account-specific request;
no fake estimate substituted. No account entitlement or redistribution right was inferred.
