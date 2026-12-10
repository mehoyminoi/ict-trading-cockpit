"""R001 exploratory inventory using the existing offline research artifact boundary.

No strategy, fills, statistical inference, database, or adopted Trade Plan effects.
Calendar and contract facts are attested inputs, never guessed from available bars.
"""
import csv
import io
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, localcontext
from hashlib import sha256
from pathlib import Path
import platform
import re

from ict_cockpit.analysis import research
from ict_cockpit.analysis.market_time import MARKET_TIMEZONE

REVISION = 'fvg-inventory-v1'
FIVE = timedelta(minutes=5)
TICK = Decimal('0.25')
FIELDS = ('id', 'revision', 'question', 'selection_rule', 'engine', 'partition',
          'sample_start', 'sample_end', 'horizon_bars', 'window_basis',
          'reference_basis', 'calendar', 'contract_expiry', 'roll_policy')


def local(day, clock):
    return datetime.combine(day, time.fromisoformat(clock), MARKET_TIMEZONE).astimezone(timezone.utc)


def validate_nq(bundle, interval=300):
    bars = research.verify_dataset(bundle)
    m = bundle['metadata']
    if (m['instrument'] != 'NQ' or not re.fullmatch(r'NQ[HMUZ]\d{1,4}', m['contract'])
            or m['adjustment'] != 'unadjusted' or m['price_unit'] != 'index_points'
            or m['timestamp_semantics'] != 'bar_open' or m['interval_seconds'] != interval):
        raise ValueError('Requires unadjusted individual NQ contract, index_points, bar_open and declared interval')
    # datetime truncates nanoseconds; reject sub-microsecond off-grid input before normalization.
    for row in csv.DictReader(io.StringIO(bytes.fromhex(bundle['source_hex']).decode('utf-8-sig'))):
        fraction = re.search(r'[.,](\d+)', row['timestamp'])
        if fraction and any(c != '0' for c in fraction.group(1)):
            raise ValueError('Subsecond bar-open timestamps are off grid')
    for b in bars:
        if b.start.second or b.start.microsecond or (b.start.minute * 60) % interval:
            raise ValueError('Bar start must be on the UTC interval grid')
        if b.volume != b.volume.to_integral_value():
            raise ValueError('Contract volume must be integral')
        if any(v % TICK for v in (b.open, b.high, b.low, b.close)):
            raise ValueError('NQ prices must be on the 0.25 point grid')
    return bars


def classify(a, c):
    if c.low - a.high >= TICK:
        return 1, a.high, c.low
    if a.low - c.high >= TICK:
        return -1, c.high, a.low
    return 0, None, None


def validate_definition(d, contract):
    research.exact_fields(d, FIELDS, 'FVG definition')
    research.text_fields(d, tuple(k for k in FIELDS if k not in ('calendar', 'horizon_bars')))
    if d['engine'] != REVISION or d['window_basis'] != 'third_close_[10:00,11:00)_NY':
        raise ValueError('Explicit completion-time NYAM window required')
    if d['reference_basis'] != 'third_close_descriptive_not_fill':
        raise ValueError('Unsupported reference basis')
    if d['roll_policy'] != 'single_contract_no_splice':
        raise ValueError('No automatic roll or continuous splice supported')
    if d['partition'] not in ('development', 'validation', 'holdout', 'exploratory'):
        raise ValueError('Unknown partition')
    h = research.positive_integer(d['horizon_bars'], 'horizon_bars')
    if h > 288:
        raise ValueError('Horizon limited to 288 bars')
    start, end = map(research.instant, (d['sample_start'], d['sample_end']))
    if start >= end:
        raise ValueError('Empty partition')
    expiry = date.fromisoformat(d['contract_expiry'])
    cal = d['calendar']
    research.exact_fields(cal, ('source', 'retrieved_at', 'status', 'days'), 'calendar')
    research.text_fields(cal, ('source', 'retrieved_at', 'status'))
    research.instant(cal['retrieved_at'])
    if cal['status'] not in ('synthetic', 'operator_attested'):
        raise ValueError('Calendar status must be synthetic or operator_attested')
    if not isinstance(cal['days'], list):
        raise ValueError('Calendar days must be a list')
    first = start.astimezone(MARKET_TIMEZONE).date()
    last = (end - timedelta(microseconds=1)).astimezone(MARKET_TIMEZONE).date()
    expected = (last-first).days+1
    if len(cal['days']) != expected:
        raise ValueError('Calendar must enumerate every NY date, including closures and unknowns')
    for offset, entry in enumerate(cal['days']):
        research.exact_fields(entry, ('date', 'status', 'open', 'close', 'contract'), 'calendar day')
        day = date.fromisoformat(entry['date'])
        if day != first+timedelta(days=offset) or entry['contract'] != contract:
            raise ValueError('Calendar date sequence or contract mismatch')
        if entry['status'] not in ('open', 'closed', 'unknown'):
            raise ValueError('Invalid calendar status')
        if entry['status'] == 'open':
            op, cl = map(research.instant, (entry['open'], entry['close']))
            if not op < cl or cl.astimezone(MARKET_TIMEZONE).date() != day or day > expiry:
                raise ValueError('Invalid session bounds or expired contract')
            if op < local(day-timedelta(days=1), '18:00') or cl > local(day, '18:00'):
                raise ValueError('Session outside bounded futures trading day')
        elif entry['open'] is not None or entry['close'] is not None:
            raise ValueError('Closed/unknown calendar bounds must be null')
    return start, end, h


def evaluate(bundle, definition):
    bars = validate_nq(bundle)
    start, end, horizon = validate_definition(definition, bundle['metadata']['contract'])
    by_start = {b.start: b for b in bars}
    days, rows = [], []
    for entry in definition['calendar']['days']:
        day = date.fromisoformat(entry['date'])
        audit = {'date': entry['date'], 'contract': entry['contract'], 'status': entry['status'],
                 'missing_detection_bars': [], 'event_count': None}
        days.append(audit)
        if entry['status'] != 'open':
            continue
        op, cl = research.instant(entry['open']), research.instant(entry['close'])
        # Twelve completion times 10:00..10:55 need fourteen starts 09:45..10:50.
        window_start, window_end = local(day, '10:00'), local(day, '11:00')
        required = [window_start-3*FIVE+i*FIVE for i in range(14)]
        if required[0] < max(op, start) or window_end > min(cl, end):
            audit['status'] = 'excluded_session_or_partition'
            continue
        missing = [t.isoformat() for t in required if t not in by_start]
        audit['missing_detection_bars'] = missing
        audit['status'] = 'excluded_missing_detection' if missing else 'eligible'
        first_all, first_sides, event_count = True, set(), 0
        for i in range(12):
            stamp = window_start+i*FIVE
            triple = [by_start.get(stamp-(3-j)*FIVE) for j in range(3)]
            if any(b is None for b in triple):
                continue
            a, b, c = triple
            direction, lower, upper = classify(a, c)
            momentum = (c.close > a.close)-(c.close < a.close)
            # Controls are an inventory, not matched causal contrasts or executable exposure.
            kinds = [('grid_momentum', momentum, None, None)]
            if stamp in (local(day, '10:15'), local(day, '10:30')):
                kinds.append(('fixed_momentum', momentum, None, None))
            if direction:
                kinds.append(('fvg', direction, lower, upper))
                event_count += 1
            future_times = [stamp+j*FIVE for j in range(horizon)]
            future = [by_start.get(t) for t in future_times]
            status = ('censored_partition' if stamp+horizon*FIVE >= end else
                      'censored_session' if stamp+horizon*FIVE > cl else
                      'missing_outcome' if any(x is None for x in future) else 'observed_retrospectively')
            for kind, side, lo, hi in kinds:
                with localcontext() as ctx:
                    ctx.prec = 34
                    scale = sum(x.high-x.low for x in triple)/3
                    change = side*(future[-1].close-c.close) if status == 'observed_retrospectively' else None
                    row = {'date': entry['date'], 'kind': kind, 'direction': side,
                           'event_time_utc': stamp.isoformat(), 'earliest_action_time_utc': stamp.isoformat(),
                           'reference_price': str(c.close), 'reference_is_fill': False,
                           'gap_lower': str(lo) if lo is not None else None,
                           'gap_upper': str(hi) if hi is not None else None,
                           'gap_points': str(hi-lo) if lo is not None else None,
                           'known_three_bar_mean_range': str(scale),
                           'first_overall': kind == 'fvg' and first_all,
                           'first_direction': kind == 'fvg' and side not in first_sides,
                           'day_eligibility': audit['status'], 'outcome_status': status,
                           'outcome_time_utc': (stamp+horizon*FIVE).isoformat() if change is not None else None,
                           'signed_displacement_points': str(change) if change is not None else None,
                           'normalized_displacement': str(change/scale) if change is not None and scale else None}
                rows.append(row)
                if kind == 'fvg':
                    first_all = False
                    first_sides.add(side)
        audit['event_count'] = event_count if not missing else None
        audit['observed_candidates'] = event_count
        if not missing and not event_count:
            audit['status'] = 'eligible_no_event'
    return {'dataset_id': bundle['dataset_id'], 'definition': definition,
            'definition_id': research.digest(definition), 'days': days, 'rows': rows,
            'summary': {'calendar_days': len(days),
                        'eligible_days': sum(d['status'] in ('eligible','eligible_no_event') for d in days),
                        'eligible_no_event_days': sum(d['status'] == 'eligible_no_event' for d in days),
                        'excluded_or_unknown_days': sum(d['status'] not in ('eligible','eligible_no_event','closed') for d in days),
                        'eligible_fvg_events': sum(r['kind']=='fvg' and r['day_eligibility']=='eligible' for r in rows)},
            'limits': ['Synthetic tests are not market evidence. Calendar/contract/source facts are attested.',
                       'Descriptive close displacement, not fills, P&L, matched inference or strategy authorization.',
                       'No-event days retained; missing, closed, censored and unknown are distinct.',
                       'First selection never skips an event because its future outcome is missing.',
                       'Grid/fixed momentum controls are unmatched; R1/R3 incremental value is not estimated.',
                       'No vendor point-in-time guarantee, untouched holdout proof or statistical significance.']}


def fingerprint():
    return {**research.engine_fingerprint(), 'research_fvg.py': sha256(Path(__file__).read_bytes()).hexdigest()}


def make_result(bundle, definition):
    result = evaluate(bundle, definition)
    payload = {'format': REVISION, 'engine_sources': fingerprint(), 'python': platform.python_version(),
               'recorded_at': datetime.now(timezone.utc).isoformat(), 'result': result,
               'calculation_id': research.digest(result)}
    return {'artifact_id': research.digest(payload), **payload}


def verify_result(bundle, artifact):
    research.exact_fields(artifact, ('artifact_id','format','engine_sources','python','recorded_at','result','calculation_id'), 'FVG artifact')
    research.instant(artifact['recorded_at'])
    if artifact['format'] != REVISION or artifact['engine_sources'] != fingerprint():
        raise ValueError('Use recorded FVG engine revision')
    if artifact['artifact_id'] != research.digest({k:v for k,v in artifact.items() if k!='artifact_id'}):
        raise ValueError('FVG artifact integrity mismatch')
    result = evaluate(bundle, artifact['result']['definition'])
    if research.canonical(result) != research.canonical(artifact['result']) or research.digest(result) != artifact['calculation_id']:
        raise ValueError('FVG result reproduction mismatch')
