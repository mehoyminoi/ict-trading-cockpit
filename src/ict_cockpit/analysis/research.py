"""Offline research artifacts. No application DB, strategy or authorization writes.

Strict provider-neutral CSV boundary; callers declare timestamp/contract semantics.
Forward outcomes are retrospective labels, never observations available at origin.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, localcontext
from hashlib import sha256
import io
import json
import os
import re
from pathlib import Path
import tempfile

from ict_cockpit.analysis.market_time import MARKET_TIMEZONE, futures_trading_day_for

ENGINE_REVISION = "close-change-v1"
FORMAT = "ict-research-v1"


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def digest(value) -> str:
    return sha256(canonical(value)).hexdigest()


def instant(value: str) -> datetime:
    try:
        # Python 3.10 only accepts 3/6 fractional digits; pad short fractions
        # without changing their value or weakening the offset requirement.
        normalized = re.sub(r"(T\d{2}:\d{2}:\d{2}\.)(\d{1,5})(?=[+-]|$)",
                            lambda match: match[1] + match[2].ljust(6, "0"),
                            value.replace("Z", "+00:00"))
        result = datetime.fromisoformat(normalized)
        if result.utcoffset() is None:
            raise ValueError("explicit UTC offset required")
        return result.astimezone(timezone.utc)
    except (ValueError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError(f"Invalid offset-aware timestamp: {value!r}") from exc


def positive_integer(value, name):
    if type(value) is not int or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def exact_fields(value, fields, name):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise ValueError(f"{name} requires exactly: {', '.join(fields)}")


def text_fields(value, fields):
    for key in fields:
        if not isinstance(value[key], str) or not value[key].strip():
            raise ValueError(f"{key} must be nonempty text")


@dataclass(frozen=True)
class Bar:
    start: datetime
    end: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal

    def as_dict(self):
        return {"start": self.start.isoformat(), "end": self.end.isoformat(),
                **{key: str(getattr(self, key)) for key in ("open", "high", "low", "close", "volume")}}


METADATA_FIELDS = ("instrument", "contract", "adjustment", "source", "retrieved_at",
                   "timestamp_semantics", "interval_seconds", "price_unit", "coverage_note")


def parse_bars(raw: str, metadata: dict) -> tuple[Bar, ...]:
    exact_fields(metadata, METADATA_FIELDS, "dataset metadata")
    text_fields(metadata, tuple(k for k in METADATA_FIELDS if k != "interval_seconds"))
    instant(metadata["retrieved_at"])
    interval = timedelta(seconds=positive_integer(metadata["interval_seconds"], "interval_seconds"))
    if metadata["timestamp_semantics"] not in ("bar_open", "bar_close"):
        raise ValueError("timestamp_semantics must be bar_open or bar_close")
    reader = csv.DictReader(io.StringIO(raw))
    fields = ["timestamp", "open", "high", "low", "close", "volume"]
    if reader.fieldnames != fields:
        raise ValueError("CSV header must be timestamp,open,high,low,close,volume in that order")
    bars = []
    for row_number, row in enumerate(reader, 2):
        try:
            if set(row) != set(fields) or any(v is None or not v.strip() for v in row.values()):
                raise ValueError("missing or extra columns")
            stamp = instant(row["timestamp"])
            start = stamp if metadata["timestamp_semantics"] == "bar_open" else stamp - interval
            values = [Decimal(row[key]) for key in fields[1:]]
            if not all(v.is_finite() for v in values):
                raise ValueError("non-finite OHLCV")
            if any(v.copy_abs() > Decimal("1e15") or v.as_tuple().exponent < -12 for v in values):
                raise ValueError("OHLCV exceeds supported magnitude 1e15 or 12 decimal places")
            o, h, low, c, volume = values
            if not low <= min(o, c) <= max(o, c) <= h or volume < 0:
                raise ValueError("invalid OHLC bounds or negative volume")
            bar = Bar(start, start + interval, *values)
            if bars and bar.start < bars[-1].end:
                raise ValueError("duplicate, overlapping or out-of-order bar; input is never silently sorted")
            bars.append(bar)
        except (ValueError, InvalidOperation, OverflowError) as exc:
            raise ValueError(f"CSV row {row_number}: {exc}") from exc
    if not bars:
        raise ValueError("CSV contains no bars")
    return tuple(bars)


def data_audit(bars):
    gaps = [{"after": a.end.isoformat(), "before": b.start.isoformat(),
             "seconds": int((b.start - a.end).total_seconds())}
            for a, b in zip(bars, bars[1:]) if b.start != a.end]
    return {"rows": len(bars), "first_start": bars[0].start.isoformat(),
            "last_end": bars[-1].end.isoformat(), "gaps": gaps,
            "coverage": "Unknown outside supplied bars; gaps may be closures or missing data. No exchange calendar validation.",
            "provenance": "Source and contract metadata are operator-attested, not independently verified."}


def make_dataset(raw: bytes, metadata: dict):
    source = raw.decode("utf-8-sig")
    bars = parse_bars(source, metadata)
    # Preserve exact source bytes, including any BOM/newline convention, as hex.
    payload = {"format": FORMAT, "metadata": metadata, "source_hex": raw.hex(),
               "source_sha256": sha256(raw).hexdigest(), "bars_sha256": digest([b.as_dict() for b in bars]),
               "audit": data_audit(bars)}
    return {"dataset_id": digest(payload), **payload}


def verify_dataset(bundle):
    exact_fields(bundle, ("dataset_id", "format", "metadata", "source_hex", "source_sha256",
                          "bars_sha256", "audit"), "dataset bundle")
    try:
        reconstructed = make_dataset(bytes.fromhex(bundle["source_hex"]), bundle["metadata"])
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ValueError("Invalid dataset source or metadata") from exc
    if canonical(reconstructed) != canonical(bundle):
        raise ValueError("Dataset integrity mismatch")
    return parse_bars(bytes.fromhex(bundle["source_hex"]).decode("utf-8-sig"), bundle["metadata"])


def closed_bars_as_of(bars, reference):
    """Completed historical bars only; does not assert historical vendor availability."""
    cutoff = instant(reference)
    return tuple(bar for bar in bars if bar.end <= cutoff)


DEFINITION_FIELDS = ("id", "revision", "question", "selection_rule", "engine", "horizon_bars",
                     "sample_start", "sample_end", "partition", "availability_basis")


def evaluate(bundle, definition):
    """Fixed forward close changes, not signals, fills, P&L or competency evidence."""
    bars = verify_dataset(bundle)
    exact_fields(definition, DEFINITION_FIELDS, "experiment definition")
    text_fields(definition, tuple(k for k in DEFINITION_FIELDS if k != "horizon_bars"))
    if definition["engine"] != ENGINE_REVISION:
        raise ValueError("Unsupported experiment engine")
    if definition["partition"] not in ("development", "validation", "holdout", "exploratory"):
        raise ValueError("Explicit research partition required")
    if definition["availability_basis"] != "bar_close_only_not_vendor_asof_verified":
        raise ValueError("This engine only supports declared bar-close availability, not vendor as-of proof")
    horizon = positive_integer(definition["horizon_bars"], "horizon_bars")
    start, end = instant(definition["sample_start"]), instant(definition["sample_end"])
    if start >= end:
        raise ValueError("sample_start must precede sample_end")
    # Both origin and outcome must remain inside the selected [start, end) partition.
    selected = [bar for bar in bars if start <= bar.end < end]
    rows = []
    gap_prefix = [0]
    for a, b in zip(selected, selected[1:]):
        gap_prefix.append(gap_prefix[-1] + int(b.start != a.end))
    interval = timedelta(seconds=bundle["metadata"]["interval_seconds"])
    with localcontext() as ctx:
        ctx.prec = 34
        for i, origin in enumerate(selected):
            record = {"origin_time": origin.end.isoformat(), "origin_close": str(origin.close),
                      "new_york_time": origin.end.astimezone(MARKET_TIMEZONE).isoformat(),
                      "futures_trading_day": futures_trading_day_for(origin.end).isoformat(),
                      "outcome_time": None, "forward_change": None, "status": "censored_partition_end"}
            if i + horizon < len(selected):
                target = selected[i + horizon]
                if gap_prefix[i + horizon] != gap_prefix[i]:
                    record["status"] = "excluded_gap"
                elif target.end != origin.end + horizon * interval:
                    raise ValueError("Unexpected bar spacing")
                else:
                    record.update(outcome_time=target.end.isoformat(),
                                  forward_change=str(target.close - origin.close), status="observed_retrospectively")
            rows.append(record)
        changes = [Decimal(r["forward_change"]) for r in rows if r["forward_change"] is not None]
        counts = {state: sum(r["status"] == state for r in rows)
                  for state in ("observed_retrospectively", "excluded_gap", "censored_partition_end")}
        summary = {"origins": len(rows), **counts,
                   "mean_forward_change": str(sum(changes) / len(changes)) if changes else None,
                   "positive": sum(x > 0 for x in changes), "zero": sum(x == 0 for x in changes),
                   "negative": sum(x < 0 for x in changes)}
    return {"dataset_id": bundle["dataset_id"], "definition_id": digest(definition),
            "definition": definition, "summary": summary, "rows": rows,
            "limits": ["Retrospective descriptive labels; outcomes were not available at origin.",
                       "Overlapping horizons are dependent samples; no significance or strategy performance claim.",
                       "No fees, slippage, fills, positions, signal qualification or trading authorization.",
                       "No source completeness, revision history, selection independence or untouched holdout proof.",
                       "Futures day labels reuse Cockpit's coarse New York 18:00 boundary, not an exchange calendar."]}


def atomic_new_json(path: Path, value):
    """Publish complete bytes without replacing any existing path, including symlinks."""
    path = Path(path)
    data = canonical(value) + b"\n"
    fd, temporary = tempfile.mkstemp(prefix=".ict-research-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)  # atomic exclusive publication on same filesystem
    finally:
        os.unlink(temporary)


def engine_fingerprint():
    # Include the reused time owner, not just the descriptive calculation.
    from ict_cockpit.analysis import market_time
    return {"research.py": sha256(Path(__file__).read_bytes()).hexdigest(),
            "market_time.py": sha256(Path(market_time.__file__).read_bytes()).hexdigest()}


def make_result(bundle, definition):
    import platform
    result = evaluate(bundle, definition)
    payload = {"format": FORMAT, "engine_sources": engine_fingerprint(),
               "python": platform.python_version(), "result": result,
               "recorded_at": datetime.now(timezone.utc).isoformat()}
    return {"artifact_id": digest(payload), **payload}


def verify_result(bundle, artifact):
    exact_fields(artifact, ("artifact_id", "recorded_at", "format", "engine_sources", "python", "result"), "result artifact")
    instant(artifact["recorded_at"])
    payload = {k: v for k, v in artifact.items() if k != "artifact_id"}
    if artifact["format"] != FORMAT or digest(payload) != artifact["artifact_id"]:
        raise ValueError("Result integrity mismatch")
    if artifact["engine_sources"] != engine_fingerprint():
        raise ValueError("Engine source differs; use the recorded engine revision for reproduction")
    if canonical(evaluate(bundle, artifact["result"]["definition"])) != canonical(artifact["result"]):
        raise ValueError("Recomputed result differs")
