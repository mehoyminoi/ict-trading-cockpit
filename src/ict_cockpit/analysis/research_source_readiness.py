"""Structural source readiness, reusing existing calendar QA. No price analysis or labels.

This report is not an R001 sample manifest and cannot authorize experiment execution.
"""
import csv, io, json, re, zipfile
from pathlib import Path, PurePosixPath
from collections import defaultdict, Counter
from datetime import datetime, timedelta, timezone, date
from decimal import Decimal
from zoneinfo import ZoneInfo
from hashlib import sha256
from ict_cockpit.analysis import research_metadata as m, research as r
NY = ZoneInfo('America/New_York')

def validate_map(body):
    rows = list(csv.DictReader(io.StringIO(body.decode('utf-8-sig'))))
    m.require(bool(rows), 'Empty candidate map')
    previous = None
    for x in rows:
        day = date.fromisoformat(x['ny_analysis_date'])
        m.require(2020 <= day.year <= 2025, 'Source readiness excludes holdout and dates outside 2020–2025')
        m.require(x['partition'] == ('development' if day.year <= 2023 else 'validation'), 'Frozen partition mismatch')
        m.require(previous is None or day == previous + timedelta(days=1), 'Candidate dates must be consecutive and unique')
        previous = day
        m.require(x['selection_status'] == 'PROPOSED_NOT_FROZEN', 'Expected explicitly provisional map')
        year = int(x['contract_year'])
        month = int(x['contract_month'])
        m.require(month in (3, 6, 9, 12) and day.year <= year <= day.year + 1, 'Invalid contract maturity')
        m.require(x['candidate_raw_symbol'] == 'NQ' + {3: 'H', 6: 'M', 9: 'U', 12: 'Z'}[month] + str(year)[-1], 'Symbol/maturity mismatch')
    return rows

def verify_package(path, schema):
    path = Path(path)
    h = sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        m.require(len(names) == len(set(names)) and len(names) <= 10000, 'Duplicate/oversized ZIP index')
        m.require(sum((x.file_size for x in z.infolist())) <= 2000000000, 'Oversized source package')
        m.require(all((not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts for n in names)), 'Unsafe source path')
        manifest = m.read_json(z.read('manifest.json'))
        seen = set()
        for entry in manifest['files']:
            name = entry['filename']
            m.require(name not in seen, 'Duplicate manifest entry')
            seen.add(name)
            digest = sha256()
            size = 0
            with z.open(name) as f:
                for block in iter(lambda: f.read(1024 * 1024), b''):
                    digest.update(block)
                    size += len(block)
            m.require(size == entry['size'] and entry['hash'] == 'sha256:' + digest.hexdigest(), 'Source checksum mismatch')
        m.require(seen == set(names) - {'manifest.json'}, 'Incomplete source manifest')
        meta = m.read_json(z.read('metadata.json'))
        q = meta['query']
        m.require(q['dataset'] == 'GLBX.MDP3' and q['schema'] == schema and (q['symbols'] == ['NQ.FUT']) and (q['stype_in'] == 'parent') and (q['stype_out'] == 'instrument_id') and (q.get('limit') is None), 'Source query mismatch')
        m.require(all((meta['customizations'].get(k) is True for k in ('pretty_px', 'pretty_ts', 'map_symbols', 'split_symbols'))), 'Unsupported source formatting')
        m.require(type(q['start']) is int and type(q['end']) is int and (q['start'] < q['end']), 'Invalid source bounds')
        conditions = m.read_json(z.read('condition.json'))
        m.require(len({x['date'] for x in conditions}) == len(conditions), 'Duplicate source condition date')
        return {'archive_sha256': h.hexdigest(), 'verified_members': len(seen), 'query': q}

def assess(paths, map_bytes):
    validate_map(map_bytes)
    m.require(set(paths) == {'definition', 'status', 'ohlcv-1m'}, 'Three exact schemas required')
    receipts = {s: verify_package(p, s) for s, p in paths.items()}
    candidates = validate_map(map_bytes)
    allowed = [x for x in candidates if x['partition'] != 'holdout']
    allowed_dates = {x['ny_analysis_date'] for x in allowed}
    contracts = sorted({x['candidate_raw_symbol'] for x in allowed})
    refs = {}
    definition_rows={}
    statuses = {}
    minute_stamps = defaultdict(set)
    condition = {}
    for schema, file in [('definition', 'source-archive.zip'), ('status', 'source-archive(1).zip'), ('ohlcv-1m', 'source-archive(2).zip')]:
        with zipfile.ZipFile(paths[schema]) as z:
            query=receipts[schema]['query']
            query_start=datetime.fromtimestamp(query['start']//10**9,timezone.utc)
            query_end=datetime.fromtimestamp(query['end']//10**9,timezone.utc)
            condition[schema] = {x['date']: x['condition'] for x in json.loads(z.read('condition.json'))}
            for symbol in contracts:
                names = [n for n in z.namelist() if n.endswith('.' + schema + '.' + symbol + '.csv')]
                if len(names) != 1:
                    continue
                if schema == 'definition':
                    year = next((x['contract_year'] for x in allowed if x['candidate_raw_symbol'] == symbol))
                    rows = [x for x in csv.DictReader(io.TextIOWrapper(z.open(names[0]))) if x['expiration'].startswith(year + '-')]
                    m.require(all(query_start<=r.instant(x['ts_recv'])<query_end for x in rows),'Definition outside source bounds')
                    ids = {(x['instrument_id'], x['publisher_id'], x['expiration'], x['min_price_increment']) for x in rows}
                    m.require(len(ids) == 1, 'Ambiguous definition identity: ' + symbol)
                    m.require(all((x['rtype'] == '19' and x['symbol'] == symbol and (x['raw_symbol'] == symbol) and (x['instrument_class'] == 'F') and (x['security_type'] == 'FUT') and (x['security_update_action'] in ('A','M')) for x in rows)), 'Unsupported definition record')
                    definition_rows[symbol]=sorted(rows,key=lambda x:r.instant(x['ts_recv']))
                    ident, pub, expiry, tick = next(iter(ids))
                    m.require(Decimal(tick) == Decimal('.25'), 'Unexpected tick size')
                    refs[symbol] = dict(contract=symbol, instrument_id=ident, publisher_id=pub, expiry=expiry, first_recv=min((x['ts_recv'] for x in rows)),modification_records=[{k:x.get(k) for k in ('ts_recv','ts_event','activation')} for x in rows if x['security_update_action']=='M'])
                elif schema == 'status':
                    if symbol not in refs:continue
                    ref = refs[symbol]
                    previous_recv=None
                    buckets = defaultdict(list)
                    for x in csv.DictReader(io.TextIOWrapper(z.open(names[0]))):
                        if x['instrument_id'] != ref['instrument_id']:
                            continue
                        m.require(x['publisher_id'] == ref['publisher_id'] and x['symbol'] == symbol and (x['rtype'] == '18'), 'Status identity/type mismatch')
                        recv=r.instant(x['ts_recv'])
                        m.require(query_start<=recv<query_end and (previous_recv is None or recv>=previous_recv),'Status receive order/bounds invalid')
                        previous_recv=recv
                        event = r.instant(x['ts_event']).astimezone(NY)
                        day = (event + timedelta(days=1)).date() if event.hour >= 18 else event.date()
                        receive_local=recv.astimezone(NY)
                        receive_day=(receive_local+timedelta(days=1)).date() if receive_local.hour>=18 else receive_local.date()
                        for owned in {str(day),str(receive_day)}:
                            if owned in allowed_dates:buckets[owned].append(x)
                    statuses[symbol] = buckets
                else:
                    if symbol not in refs:continue
                    ref = refs[symbol]
                    previous_stamp = None
                    for x in csv.DictReader(io.TextIOWrapper(z.open(names[0]))):
                        stamp = r.instant(x['ts_event'])
                        local = stamp.astimezone(NY)
                        m.require(query_start<=stamp<query_end,'Minute outside source request')
                        m.require(x['rtype'] == '33' and x['symbol'] == symbol and (stamp.second == stamp.microsecond == 0), 'Unexpected minute record')
                        m.require(previous_stamp is None or stamp > previous_stamp, 'Duplicate/unordered minute record')
                        previous_stamp = stamp
                        day = (local + timedelta(days=1)).date() if local.hour >= 18 else local.date()
                        if str(day) not in allowed_dates:
                            continue
                        m.require(x['instrument_id'] == ref['instrument_id'] and x['publisher_id'] == ref['publisher_id'], 'Bar identity mismatch')
                        minute_stamps[symbol, str(day)].add(stamp)
    rows = []
    for c in allowed:
        day = c['ny_analysis_date']
        symbol = c['candidate_raw_symbol']
        d = datetime.fromisoformat(day).replace(tzinfo=NY)
        op = (d - timedelta(days=1)).replace(hour=18).astimezone(timezone.utc)
        cl = d.replace(hour=17).astimezone(timezone.utc)
        evidence=statuses.get(symbol,{}).get(day,[])
        closes={r.instant(x['ts_event']) for x in evidence if x['action']=='12' and x['reason']=='1' and x['is_trading']=='N' and x['trading_event']=='0' and r.instant(x['ts_recv'])>=r.instant(x['ts_event']) and r.instant(x['ts_recv']).date()==r.instant(x['ts_event']).date() and d.replace(hour=11,minute=30).astimezone(timezone.utc)<=r.instant(x['ts_event'])<=cl}
        if len(closes)==1:cl=next(iter(closes))
        item = dict(date=day, partition=c['partition'], symbol=symbol, mapping_status='PROPOSED_NOT_FROZEN', session_status='UNKNOWN', notes=[])
        ref = refs.get(symbol)
        if ref is None:
            item['notes'].append('No identity resolved')
            item['candidate_readiness'] = 'IDENTITY_UNRESOLVED'
            rows.append(item)
            continue
        item['instrument_id'] = ref['instrument_id']
        try:
            m.require(all(datetime.fromtimestamp(receipts[s]['query']['start']//10**9,timezone.utc)<=op and cl<datetime.fromtimestamp(receipts[s]['query']['end']//10**9,timezone.utc) for s in ('definition','status')),'Reference request does not cover session')
            known=[x for x in definition_rows[symbol] if r.instant(x['ts_recv'])<=op]
            m.require(bool(known) and cl<=r.instant(ref['expiry']),'Definition availability/expiry failed')
            if known[-1].get('activation'):
                m.require(r.instant(known[-1]['activation'])<=op,'Contract not yet activated at session open')
            session_receipt = m.session(evidence, op, cl, historical_nq_break=(cl.astimezone(NY).hour==17))
            item['scheduled_breaks'] = session_receipt['scheduled_breaks']
            item['verified_open']=op.isoformat();item['verified_close']=cl.isoformat()
            item['observed_early_close']=cl.astimezone(NY).hour<17
            item['session_status'] = 'REGULAR_ENDPOINTS_AND_INTERIOR_PASS'
        except ValueError as e:
            item['notes'].append(str(e) or 'Definition availability/expiry failed')
        dates = []
        cursor = op.date()
        while cursor <= cl.date():
            dates.append(str(cursor))
            cursor += timedelta(days=1)
        item['vendor_conditions'] = {s: {dt: condition[s].get(dt, 'UNKNOWN') for dt in dates} for s in condition}
        present = minute_stamps.get((symbol, day), set())
        breaks = [(r.instant(b['start']), r.instant(b['end'])) for b in item.get('scheduled_breaks', [])]
        expected = int((cl - op).total_seconds() / 60) - sum((int((b - a).total_seconds() / 60) for a, b in breaks))
        item['expected_regular_session_minutes'] = expected
        item['present_regular_session_minutes'] = sum((op <= t < cl and (not any((a <= t < b for a, b in breaks))) for t in present))
        item['missing_regular_session_minutes'] = expected - item['present_regular_session_minutes']
        start = d.replace(hour=8, minute=45).astimezone(timezone.utc)
        required = {start + timedelta(minutes=i) for i in range(165)}
        item['r001_missing_minute_starts'] = [t.isoformat() for t in sorted(required - present)]
        item['r001_status_window']='UNRESOLVED'
        try:
            window_end=start+timedelta(minutes=165)
            m.require(all(datetime.fromtimestamp(receipts[s]['query']['start']//10**9,timezone.utc)<=start and window_end<datetime.fromtimestamp(receipts[s]['query']['end']//10**9,timezone.utc) for s in ('definition','status')),'Reference coverage misses required window')
            known_at_start=[x for x in definition_rows[symbol] if r.instant(x['ts_recv'])<=start]
            m.require(bool(known_at_start) and window_end<=r.instant(ref['expiry']),'Definition unavailable or contract expired in window')
            if known_at_start[-1].get('activation'):m.require(r.instant(known_at_start[-1]['activation'])<=start,'Contract not activated by required window')
            item['r001_window_evidence']=m.window_status(evidence,start,window_end)
            item['r001_status_window']='PASS'
        except ValueError as exc:item['r001_window_reason']=str(exc)
        conditions_ok = all((v == 'available' for schema_values in item['vendor_conditions'].values() for v in schema_values.values()))
        item['candidate_readiness'] = 'CALENDAR_UNRESOLVED' if item['session_status'] == 'UNKNOWN' else 'SOURCE_CONDITION_UNRESOLVED' if not conditions_ok else 'R001_WINDOW_COVERAGE_GAP' if item['r001_missing_minute_starts'] else 'STRUCTURAL_CANDIDATE'
        item['r001_scope_candidate']=(item['r001_status_window']=='PASS' and conditions_ok and not item['r001_missing_minute_starts'])
        rows.append(item)
    summary = dict(candidate_days=len(rows), holdout_days_skipped=len(candidates) - len(rows), session_status_counts=dict(Counter((x['session_status'] for x in rows))), regular_sessions_with_all_minutes=sum((x['session_status'] == 'REGULAR_ENDPOINTS_AND_INTERIOR_PASS' and x['missing_regular_session_minutes'] == 0 for x in rows)), contracts=refs, limits=['Proposed mapping, not adopted experiment sample', 'No closed-day inference; unknown includes weekends, holidays, early closes and incomplete metadata', 'Missing bars do not establish feed loss; zero-trade intervals possible', 'No holdout calendar evaluation, price field analysis, event/outcome calculation or statistical inference'])
    summary['r001_scope_candidates']=sum(x.get('r001_scope_candidate',False) for x in rows)
    summary['candidate_readiness_counts'] = dict(Counter((x['candidate_readiness'] for x in rows)))
    return {'format': 'ict-source-readiness-v1', 'source_receipts': receipts, 'map_sha256': sha256(map_bytes).hexdigest(), 'implementation_sha256': sha256(Path(__file__).read_bytes()).hexdigest(), 'research_execution_allowed': False, 'price_validation': 'NOT_RUN', 'outcomes': 'NOT_RUN', 'summary': summary, 'days': rows}


def validate_candidate_prices(path, report, *, scope="full_session"):
    """Only already structural candidate windows; existing adapter, no labels."""
    from ict_cockpit.analysis import research_databento as db
    m.require(scope in ('full_session','r001_window'),'Unknown price QA scope')
    m.require(verify_package(path,'ohlcv-1m')==report['source_receipts']['ohlcv-1m'],'Price source changed after structural QA')
    report.setdefault('price_qa_materialized_at',datetime.now(timezone.utc).isoformat())
    wanted={(x['symbol'],x['date']):x for x in report['days'] if (x.get('r001_scope_candidate',False) if scope=='r001_window' else x['candidate_readiness']=='STRUCTURAL_CANDIDATE')}
    grouped=defaultdict(list)
    with zipfile.ZipFile(path) as z:
        for symbol in sorted({key[0] for key in wanted}):
            names=[n for n in z.namelist() if n.endswith('.ohlcv-1m.'+symbol+'.csv')]
            m.require(len(names)==1,'Missing candidate source member')
            with io.TextIOWrapper(z.open(names[0]),encoding='utf-8-sig',newline='') as stream:
                header=stream.readline()
                m.require(tuple(next(csv.reader([header])))==db.CSV_FIELDS,'Unexpected OHLCV header')
                for line in stream:
                    # Gate by timestamp before numerical price parsing/validation.
                    stamp=next(csv.reader([line]))[0];t=r.instant(stamp).astimezone(NY)
                    key=(symbol,t.date().isoformat())
                    if key not in wanted or not ((8,45)<=(t.hour,t.minute)<(11,30)):continue
                    grouped[key].append(line)
            for key in sorted(k for k in wanted if k[0]==symbol):
                day=wanted[key];raw=(header+''.join(grouped.pop(key,[]))).encode()
                metadata=report['summary']['contracts'][symbol]
                manifest=dict(contract=symbol,instrument_id=day['instrument_id'],publisher_id=metadata['publisher_id'],
                    retrieved_at=report['price_qa_materialized_at'],
                    source_reference='Derived QA window; retrieved_at is QA materialization time, not original download time; archive SHA256 '+report['source_receipts']['ohlcv-1m']['archive_sha256']+'; member '+names[0]+'; date '+key[1],
                    license_basis='Operator-supplied personal internal research data; source acquisition receipt retained')
                try:
                    artifact=db.ingest(raw,manifest)
                    m.require(artifact['minute_rows']==165 and artifact['dataset']['audit']['rows']==33 and not artifact['omitted_partial_buckets'],'Incomplete candidate aggregation')
                    day['price_qa']={'status':'PASS','minute_rows':165,'five_minute_bars':33,'ingestion_id':artifact['ingestion_id'],'dataset_id':artifact['dataset']['dataset_id'],'derived_source_sha256':artifact['source_sha256']}
                except ValueError as exc:
                    day['price_qa']={'status':'FAIL','reason':str(exc)}
    report['price_validation']='CANDIDATE_WINDOWS_ONLY'
    report['price_qa_scope']=scope
    report['price_qa_counts']=dict(Counter(x['price_qa']['status'] for x in wanted.values()))
    report['price_qa_exposure_dates']=sorted({x['date'] for x in wanted.values()})
    return report


def exception_evidence(status_path, report):
    """Source-only exception dossier; never upgrades eligibility or infers closures."""
    m.require(verify_package(status_path, 'status') == report['source_receipts']['status'],
              'Status source changed after structural QA')
    selected = [x for x in report['days'] if not x.get('r001_scope_candidate', False)
                and date.fromisoformat(x['date']).weekday() < 5]
    by_symbol = defaultdict(list)
    for x in selected: by_symbol[x['symbol']].append(x)
    result = []
    fields = ('ts_event','ts_recv','instrument_id','publisher_id','action','reason',
              'trading_event','is_trading','is_quoting')
    with zipfile.ZipFile(status_path) as z:
        for symbol, days in sorted(by_symbol.items()):
            names = [n for n in z.namelist() if n.endswith('.status.' + symbol + '.csv')]
            m.require(len(names) == 1, 'Missing exception status member')
            records = list(csv.DictReader(io.TextIOWrapper(z.open(names[0]))))
            for day in days:
                start = datetime.fromisoformat(day['date']).replace(hour=8,minute=45,tzinfo=NY)
                end = start + timedelta(minutes=165)
                lo, hi = m._status_ns(start.isoformat()), m._status_ns(end.isoformat())
                identity = [x for x in records if x['instrument_id'] == day.get('instrument_id')]
                before = [x for x in identity if max(m._status_ns(x['ts_event']),m._status_ns(x['ts_recv'])) <= lo]
                initial = max(before,key=lambda x:m._status_ns(x['ts_recv']),default=None)
                touched = [x for x in identity if lo <= m._status_ns(x['ts_event']) < hi
                           or lo <= m._status_ns(x['ts_recv']) < hi]
                nontrading = [x for x in touched if x['is_trading'] != 'Y']
                result.append(dict(date=day['date'],symbol=symbol,instrument_id=day.get('instrument_id'),
                    window_status=day.get('r001_status_window'),reason=day.get('r001_window_reason'),
                    initial_state={k:initial.get(k) for k in fields} if initial else None,
                    window_records=[{k:x.get(k) for k in fields} for x in touched],
                    nontrading_record_count=len(nontrading),
                    missing_minute_count=len(day.get('r001_missing_minute_starts',[])),
                    vendor_conditions=day.get('vendor_conditions',{}),
                    research_execution_allowed=False))
    return dict(format='ict-window-exception-evidence-v1',days=sorted(result,key=lambda x:x['date']),
                source_receipt=report['source_receipts']['status'],
                input_report_sha256=sha256(json.dumps(report,sort_keys=True).encode()).hexdigest(),
                limitations=['No closure inference','No eligibility changes','No prices or outcomes inspected',
                            'Initial state may be stale; retained for inspection only'],research_execution_allowed=False)


def condition_scope(day, conditions):
    """Distinguish window-date warnings from surrounding-session warnings, not clearance."""
    start = datetime.fromisoformat(day).replace(hour=8, minute=45, tzinfo=NY).astimezone(timezone.utc)
    end = start + timedelta(minutes=165)
    required_dates = set()
    cursor = start.date()
    while cursor <= (end - timedelta(microseconds=1)).date():
        required_dates.add(cursor.isoformat()); cursor += timedelta(days=1)
    required = {schema: {d: conditions.get(schema, {}).get(d, 'UNKNOWN') for d in sorted(required_dates)}
                for schema in ('definition', 'status', 'ohlcv-1m')}
    outside = {schema: {d: value for d, value in dates.items() if d not in required_dates and value != 'available'}
               for schema, dates in conditions.items()}
    return {'required_window_utc_dates': sorted(required_dates), 'required_window_conditions': required,
            'required_window_flags': any(v != 'available' for dates in required.values() for v in dates.values()),
            'outside_window_date_flags': {s: d for s, d in outside.items() if d},
            'eligibility_effect': 'NONE; diagnostic only; prior-date reference state may still matter'}


ADMISSION_DIR = Path(__file__).resolve().parents[1] / 'research_protocols/r001_v1_2'
ADMISSION_HASH = 'ccff0d9bc3627a5a745f649e8c9f2a5ab49aae22e999faa1ad7cd45f7c43a635'


def admission_policy():
    body = (ADMISSION_DIR / 'R001_SAMPLE_ADMISSION_v1.2.json').read_bytes()
    m.require(sha256(body).hexdigest() == ADMISSION_HASH, 'Admission protocol checksum mismatch')
    return json.loads(body)


def admission_classify(gates):
    """Pure gate reducer; evidence verification belongs to manifest construction."""
    calendar = gates.get('calendar', 'unknown')
    status = gates.get('status', 'unknown')
    vendor = gates.get('vendor', 'unknown')
    m.require(calendar in ('out_of_coverage','weekend','short_window','closed','unknown','full','special_full_window'), 'Unknown calendar code')
    m.require(status in ('Y','N','unknown'), 'Unknown status code')
    m.require(vendor in ('available','degraded','degraded_cleared','missing','pending','unknown'), 'Unknown vendor code')
    for name in ('contract_defined','bars_complete','interruption_overlap','inherited_verified','source_corrupt'):
        m.require(name not in gates or type(gates[name]) is bool, 'Gate must be boolean: ' + name)
    faults = {
        'OUT_OF_COVERAGE': calendar == 'out_of_coverage',
        'WEEKEND': calendar == 'weekend',
        'SCHEDULED_INELIGIBLE': calendar in ('short_window','closed'),
        'UNRESOLVED_CALENDAR': calendar == 'unknown',
        'UNRESOLVED_CONTRACT': gates.get('contract_defined') is not True,
        'EXCLUDED_BAR_QA': gates.get('bars_complete') is not True,
        'EXCLUDED_INTERRUPTED': gates.get('interruption_overlap') is True or status == 'N',
        'UNRESOLVED_STATUS': status == 'unknown',
        'EXCLUDED_SOURCE': gates.get('source_corrupt') is True or vendor == 'missing',
        'UNRESOLVED_VENDOR': vendor in ('degraded','unknown','pending'),
        'UNRESOLVED_INHERITED_STATE': gates.get('inherited_verified') is not True,
    }
    flags = [code for code in admission_policy()['admission']['primary_status_precedence'] if faults.get(code)]
    return {'primary_status': flags[0] if flags else 'ADMITTED', 'reason_flags': flags}


def admission_contract(day):
    """Canonical two-digit-year identity; vendor raw symbol resolved separately."""
    d = date.fromisoformat(day)
    for year in (d.year, d.year + 1):
        for month, code in ((3,'H'),(6,'M'),(9,'U'),(12,'Z')):
            fifteenth = date(year,month,15)
            friday = fifteenth + timedelta(days=(4-fifteenth.weekday()) % 7)
            if d < friday - timedelta(days=4):
                return 'NQ' + code + str(year % 100).zfill(2)
    raise ValueError('Unresolvable quarterly contract')


def admission_status_intervals(rows, start, end, *, instrument_id, publisher_id,
                               initial_verified=False, stream_verified=False):
    """Event-time half-open intervals; verification must come from source QA, not bars.

    Missing chain verification or contradictory/ambiguous clocks fail closed. Receipt
    times remain in records; late reports do not shift event-time interval boundaries.
    """
    left,right = m._status_ns(start),m._status_ns(end)
    m.require(left < right, 'Invalid status interval extent')
    groups = defaultdict(list)
    for row in rows:
        m.require(row['instrument_id']==str(instrument_id) and row['publisher_id']==str(publisher_id), 'Status identity mismatch')
        event,recv = m._status_ns(row['ts_event']),m._status_ns(row['ts_recv'])
        groups[event].append((recv,dict(row)))
    times = sorted(groups)
    prior = [t for t in times if t<=left]
    initial = prior[-1] if prior else None
    starts = ([initial] if initial is not None else [left]) + [t for t in times if left<t<right]
    intervals=[]; uncertain=not(initial_verified and stream_verified) or initial is None
    for i,t in enumerate(starts):
        records=groups.get(t,[])
        states={x['is_trading'] for _,x in records}
        clock_bad=any(recv<t for recv,_ in records)
        # Vendor action codes are not inferred when unsupported. Snapshot repeats
        # of identical event/state are preserved, including later receive stamps.
        codes={x.get('action') for _,x in records}
        supported=codes <= {str(n) for n in range(16)}
        contradictory=any((x.get('action') in {'3','8','9','10','12','13','15'} and x['is_trading']=='Y') or (x.get('action')=='7' and x['is_trading']=='N') for _,x in records)
        state=next(iter(states)) if len(states)==1 and states <= {'Y','N'} and not clock_bad and supported and not contradictory else 'unknown'
        if state=='unknown':uncertain=True
        intervals.append({'start_ns':max(left,t),'end_ns':starts[i+1] if i+1<len(starts) else right,
                          'state':state,'records':[x for _,x in records], 'clock_conflict':clock_bad})
    interrupted=any(x['state']=='N' and x['start_ns']<x['end_ns'] for x in intervals)
    return {'status':'unknown' if uncertain else 'N' if interrupted else 'Y',
            'interruption_overlap':interrupted and not uncertain,
            'intervals':intervals,'initial_verified':initial_verified,'stream_verified':stream_verified}


def admission_manifest(rows, source_hashes):
    """Hash a complete date ledger. External evidence remains explicit and auditable."""
    m.require(bool(rows) and bool(source_hashes), 'Admission rows and source hashes required')
    m.require(all(re.fullmatch('[0-9a-f]{64}',v) for v in source_hashes.values()), 'Invalid source hash')
    days=[]; previous=None
    for supplied in rows:
        x=json.loads(json.dumps(supplied)); d=date.fromisoformat(x['date'])
        m.require(2020<=d.year<=2025,'Admission builder excludes holdout')
        m.require(previous is None or d==previous+timedelta(days=1),'Admission dates must be consecutive')
        previous=d
        m.require(x['contract']==admission_contract(x['date']),'Frozen contract mapping mismatch')
        gates=x['gates']; refs=x.get('evidence',{})
        # A true gate assertion requires recorded provenance; booleans alone cannot
        # manufacture a ready sample. These references bind reviewed evidence, not
        # a claim that hashing alone verifies vendor truth.
        requirements=[]
        if gates.get('calendar') in ('full','special_full_window','closed','short_window'):requirements.append('calendar')
        if gates.get('contract_defined'):requirements.append('definition')
        if gates.get('bars_complete'):requirements.append('price_qa')
        if gates.get('status') in ('Y','N') or gates.get('interruption_overlap'):requirements.append('status')
        if gates.get('inherited_verified'):requirements.append('inheritance')
        if gates.get('vendor')=='degraded_cleared':requirements.append('independent_clearance')
        for key in requirements:m.require(bool(refs.get(key)),'Missing admission evidence: '+key)
        x.update(admission_classify(gates));days.append(x)
    counts=dict(Counter(x['primary_status'] for x in days))
    payload={'format':'ict-r001-admission-v1.2','protocol_sha256':ADMISSION_HASH,
             'source_hashes':source_hashes,'days':days,'counts':counts,'total_dates':len(days),
             'admitted_dates':sum(x['primary_status']=='ADMITTED' for x in days),
             'outcomes':'NOT_RUN'}
    m.require(sum(counts.values())==len(days),'Admission conservation failed')
    return {**payload,'manifest_sha256':r.digest(payload)}


def verify_admission(manifest):
    rebuilt=admission_manifest(manifest['days'],manifest['source_hashes'])
    m.require(rebuilt==manifest,'Admission manifest changed or invalid')
    return rebuilt


CALENDAR_PROTOCOL_DIR = Path(__file__).resolve().parents[1] / 'research_protocols/r001_v1_2_1'
CALENDAR_PROTOCOL_SHA256 = '2dab177afcc9093771dde88529479fb556c25f9b89e701c839a4498594833f69'


def calendar_policy():
    body = (CALENDAR_PROTOCOL_DIR / 'R001_CALENDAR_EVIDENCE_v1.2.1.json').read_bytes()
    m.require(sha256(body).hexdigest() == CALENDAR_PROTOCOL_SHA256, 'Calendar policy hash mismatch')
    return json.loads(body)


def calendar_source_receipt(receipt, day):
    """Validate a reviewed, artifact-bound receipt, not the truth of vendor assertions.

    Independent review supplies documentary evidence for each normative field class.
    No automatic vendor certification, schedule inference or outcome inspection.
    Malformed/incomplete receipts return UNKNOWN; documented conflicts return FAIL.
    """
    policy = calendar_policy()
    if not isinstance(receipt,dict):
        return dict(protocol=policy['protocol_id'],protocol_sha256=CALENDAR_PROTOCOL_SHA256,decision='UNKNOWN',problems=['receipt_object'],out_of_coverage=False,receipt_sha256=r.digest(receipt),conflict=False)
    problems = []
    def check(ok, field):
        if not ok: problems.append(field)
    def text_field(name):
        check(isinstance(receipt.get(name), str) and bool(receipt[name].strip()), name)
    for name in ('provider','product_name','artifact_id','artifact_version_asof',
                 'license_terms_or_permission','source_url_or_correspondence',
                 'root_mapping_evidence','contract_applicability','collection_method',
                 'primary_exchange_source_class','correction_policy','unscheduled_change_handling',
                 'completeness_statement','interval_semantics','trade_date_alignment'):
        text_field(name)
    check(receipt.get('source_class') in policy['primary_policy']['evidence_carriers'], 'source_class')
    check((receipt.get('exchange'),receipt.get('platform'),receipt.get('root')) == ('CME','Globex','NQ'), 'product_identity')
    for name in ('retrieved_at_utc','last_update'):
        try:
            stamp = datetime.fromisoformat(receipt[name].replace('Z','+00:00'))
            check(stamp.utcoffset() == timedelta(0), name)
        except (KeyError,ValueError,TypeError,AttributeError):check(False,name)
    for name in ('known_limitations','documented_exceptions','scope_gaps'):
        check(isinstance(receipt.get(name),list),name)
    digest = receipt.get('sha256','')
    check(isinstance(digest,str) and re.fullmatch('[0-9a-f]{64}',digest) is not None,'sha256')
    try: ZoneInfo(receipt['iana_zone'])
    except (KeyError,ValueError,TypeError):check(False,'iana_zone')
    resolution=receipt.get('resolution_seconds')
    check(type(resolution) in (int,float) and 0 < resolution <= 60,'resolution_seconds')
    normalized=receipt.get('normalized_entries_sha256','')
    check(isinstance(normalized,str) and re.fullmatch('[0-9a-f]{64}',normalized) is not None,'normalized_entries_sha256')
    review=receipt.get('independent_review',{})
    if not isinstance(review,dict):review={}
    check(bool(review.get('reviewer')) and bool(review.get('reviewed_at')),'independent_review_identity')
    # Binding all receipt content prevents reusing review after scope/version edits.
    payload={k:v for k,v in receipt.items() if k!='independent_review'}
    check(review.get('receipt_sha256')==r.digest(payload),'review_receipt_binding')
    check(review.get('normalization_verified') is True,'normalization_verification')
    check(review.get('artifact_sha256')==digest and review.get('artifact_hash_verified') is True,'artifact_verification')
    checks=review.get('checks',{})
    if not isinstance(checks,dict):checks={}
    for field in policy['primary_policy']['archival_vendor_requirements']:
        result=checks.get(field,{})
        check(isinstance(result,dict) and result.get('verified') is True and
              isinstance(result.get('evidence'),str) and bool(result['evidence'].strip()),field)
    audit=review.get('audit',{})
    if not isinstance(audit,dict):audit={}
    check(audit.get('selected_before_outcomes') is True,'audit_predeclared')
    dates=audit.get('preselected_dates',[]); results=audit.get('results',{})
    check(isinstance(dates,list) and bool(dates) and all(isinstance(d,str) for d in dates) and len(set(dates))==len(dates),'audit_dates')
    if not isinstance(dates,list) or not all(isinstance(d,str) for d in dates):dates=[]
    if not isinstance(results,dict):results={}
    # Include every disclosed exception, not merely convenient regular dates.
    exceptions=receipt.get('documented_exceptions',[])
    if not isinstance(exceptions,list) or not all(isinstance(d,str) for d in exceptions):
        check(False,'documented_exception_dates');exceptions=[]
    required=set(dates)|set(exceptions)
    for d in required:
        result=results.get(d,{})
        check(isinstance(result,dict) and result.get('match') is True and
              bool(result.get('primary_CME_reference')), 'audit:'+str(d))
    conflicts=review.get('conflict_dates',[])
    check(isinstance(conflicts,list),'conflict_dates')
    outside=False
    try:
        first,last=date.fromisoformat(receipt['coverage_start']),date.fromisoformat(receipt['coverage_end'])
        check(first<=last and (last-first).days<=10000,'coverage_bounds')
        expected=[(first+timedelta(days=i)).isoformat() for i in range(max(0,min((last-first).days+1,10001)))]
        check(receipt.get('calendar_dates')==expected,'complete_date_inventory')
        gaps=receipt.get('scope_gaps',[])
        check(isinstance(gaps,list) and all(d in expected for d in gaps),'scope_gaps')
        check(all(d in expected for d in required),'audit_date_scope')
        outside=not first<=date.fromisoformat(day)<=last
        if day in gaps:check(False,'date_source_gap')
    except (KeyError,ValueError,TypeError):check(False,'coverage')
    verdict='FAIL' if isinstance(conflicts,list) and day in conflicts else 'UNKNOWN' if problems else 'PASS'
    return dict(protocol=policy['protocol_id'],protocol_sha256=CALENDAR_PROTOCOL_SHA256,
                decision=verdict,problems=problems,out_of_coverage=outside,
                receipt_sha256=r.digest(receipt),conflict=verdict=='FAIL')


def calendar_evidence(registry, day):
    """Apply explicit reviewed CME/NQ schedule facts, never calendar-name heuristics.

    A nontrading interval proves only unavailability where it overlaps. A complete
    session statement may establish coverage. Missing dates remain unknown.
    """
    m.require(registry.get('format') == 'ict-reviewed-calendar-v1', 'Unsupported calendar registry')
    m.require(bool(registry.get('revision')), 'Calendar revision required')
    sources=registry.get('sources',{})
    entries=registry.get('entries',[])
    m.require(isinstance(entries,list),'Calendar entries must be a list')
    keys=[(x['date'],x['product'],x['venue']) for x in entries]
    m.require(len(set(keys))==len(keys),'Duplicate or conflicting calendar entries')
    for x in entries:
        date.fromisoformat(x['date'])
        m.require(x['product']=='NQ' and x['venue']=='CME_GLOBEX','Wrong calendar product/venue')
        source=sources.get(x.get('source_id'),{})
        m.require(source.get('receipt') is not None or (source.get('authority')=='CME' and source.get('url','').startswith('https://') and
                  bool(source.get('document_revision')) and bool(source.get('review_basis'))), 'Calendar provenance required')
        m.require(x['kind'] in ('nontrading_interval','complete_session'), 'Unsupported schedule fact')
        m.require(r.instant(x['start'])<r.instant(x['end']),'Invalid schedule interval')
    selected=[x for x in entries if x['date']==day]
    if not selected:return {'calendar':'unknown','evidence':None}
    x=selected[0];source=sources[x['source_id']]
    receipt=source.get('receipt')
    if receipt is None and x['kind']=='complete_session':
        return {'calendar':'unknown','evidence':{'registry_sha256':r.digest(registry),'entry':x,'source':source,'missing':'reviewed_complete_coverage_receipt'}}
    if receipt is not None:
        result=calendar_source_receipt(receipt,day)
        evidence={'registry_sha256':r.digest(registry),'entry':x,'source':source,'source_validation':result}
        normalized=[row for row in entries if row.get('source_id')==x['source_id']]
        if isinstance(receipt,dict) and receipt.get('normalized_entries_sha256')!=r.digest(normalized):
            result['decision']='UNKNOWN';result['problems'].append('normalized_entries_binding')
        if result['decision']!='PASS':return {'calendar':'unknown','evidence':evidence}
        if result['out_of_coverage']:return {'calendar':'out_of_coverage','evidence':evidence}
        zone=ZoneInfo(receipt['iana_zone'])
        for key in ('start','end'):
            local=datetime.fromisoformat(x[key].replace('Z','+00:00'))
            if local.utcoffset()!=timedelta(0) and local.astimezone(zone).utcoffset()!=local.utcoffset():
                result['decision']='UNKNOWN';result['problems'].append('interval_timezone:'+key)
                return {'calendar':'unknown','evidence':evidence}
    ny=datetime.fromisoformat(day).replace(tzinfo=NY)
    start,end=ny.replace(hour=8,minute=45),ny.replace(hour=11,minute=30)
    a,b=r.instant(x['start']),r.instant(x['end'])
    if x['kind']=='nontrading_interval':
        state='short_window' if a<end and start<b else 'unknown'
    else:
        state='full' if a<=start and end<=b else 'short_window'
    return {'calendar':state,'evidence':evidence if receipt is not None else {'registry_sha256':r.digest(registry),'entry':x,'source':source}}


def verify_daily_reference_state(definitions, statuses, day, identity, conditions, coverage):
    """Validate vendor midnight snapshots and the supplied complete daily chain.

    Caller must verify archive/member identity and supply all records for this instrument.
    This establishes vendor evidence, not independent exchange-feed completeness.
    """
    ny=datetime.fromisoformat(day).replace(tzinfo=NY)
    start=ny.replace(hour=8,minute=45).astimezone(timezone.utc)
    end=ny.replace(hour=11,minute=30).astimezone(timezone.utc)
    midnight=start.replace(hour=0,minute=0,second=0,microsecond=0)
    lo,hi,mid=m._status_ns(start.isoformat()),m._status_ns(end.isoformat()),m._status_ns(midnight.isoformat())
    failures=[]
    healthy=all(conditions.get(s,{}).get(midnight.date().isoformat())=='available' for s in ('definition','status'))
    if not healthy:failures.append('Required-date reference conditions not available')
    covered=all(coverage[s]['start']<=mid and hi<=coverage[s]['end'] for s in ('definition','status'))
    if not covered:failures.append('Reference request lacks daily snapshot/window coverage')
    selected={}
    for name,rows in (('definition',definitions),('status',statuses)):
        for x in rows:
            m.require(x['instrument_id']==identity['instrument_id'] and x['publisher_id']==identity['publisher_id'],'Reference identity mismatch')
        snaps=[x for x in rows if m._status_ns(x['ts_recv'])==mid]
        if not snaps:failures.append('Missing '+name+' midnight snapshot')
        selected[name]=snaps
    known=[x for x in definitions if mid<=m._status_ns(x['ts_recv'])<=lo]
    definition_ok=bool(known and selected['definition'])
    for x in known:
        definition_ok=definition_ok and (x.get('raw_symbol')==identity['symbol'] and x.get('security_update_action') in ('A','M') and
            x.get('instrument_class')=='F' and x.get('security_type')=='FUT' and Decimal(x['min_price_increment'])==Decimal('.25') and
            m._status_ns(x['ts_event'])<=m._status_ns(x['ts_recv']) and m._status_ns(x['expiration'])>=hi and
            m._status_ns(x['activation'])<=lo)
    # Conflicting simultaneous Definition snapshots cannot establish lineage.
    signatures={(x.get('raw_symbol'),x.get('activation'),x.get('expiration'),x.get('min_price_increment')) for x in selected['definition']}
    definition_ok=definition_ok and len(signatures)==1
    if not definition_ok:failures.append('Definition lineage/availability unresolved')
    chain=[x for x in statuses if mid<=m._status_ns(x['ts_recv'])<mid+86400*10**9 or lo<=m._status_ns(x['ts_event'])<hi]
    bounded=any(m._status_ns(x['ts_event'])>=hi and m._status_ns(x['ts_recv'])>=hi for x in chain)
    if not bounded:failures.append('Status chain lacks later bounding evidence')
    initial_ok=bool(selected['status']) and all(m._status_ns(x['ts_event'])<=mid for x in selected['status'])
    if not initial_ok:failures.append('Initial Status snapshot unresolved')
    status=admission_status_intervals(chain,start.isoformat(),end.isoformat(),instrument_id=identity['instrument_id'],
         publisher_id=identity['publisher_id'],initial_verified=initial_ok and healthy and covered,
         stream_verified=healthy and covered and bounded)
    inheritance=definition_ok and initial_ok and healthy and covered and status['status']!='unknown'
    return {'date':day,'identity':identity,'status':status,'definition_verified':bool(definition_ok and healthy and covered),
            'inherited_verified':bool(inheritance),'failure_reasons':failures,
            'definition_snapshots':selected['definition'],'status_snapshots':selected['status'],
            'basis':'Validated vendor snapshots and supplied daily transition chain; not independent feed-continuity certification'}


def reference_state_audit(paths, readiness):
    m.require(set(paths)=={'definition','status'},'Exactly two reference schemas required')
    for schema,path in paths.items():
        m.require(verify_package(path,schema)==readiness['source_receipts'][schema],'Reference source differs from readiness receipt')
    rows={}
    for schema,path in paths.items():
        with zipfile.ZipFile(path) as z:
            for symbol,ref in readiness['summary']['contracts'].items():
                names=[n for n in z.namelist() if n.endswith('.'+schema+'.'+symbol+'.csv')]
                m.require(len(names)==1,'Missing reference member')
                rows[schema,symbol]=[x for x in csv.DictReader(io.TextIOWrapper(z.open(names[0]))) if x['instrument_id']==ref['instrument_id']]
    result=[]
    for day in readiness['days']:
        ref=readiness['summary']['contracts'].get(day['symbol'])
        if not ref:continue
        identity={'symbol':day['symbol'],'instrument_id':ref['instrument_id'],'publisher_id':ref['publisher_id']}
        result.append(verify_daily_reference_state(rows['definition',day['symbol']],rows['status',day['symbol']],day['date'],identity,
              day.get('vendor_conditions',{}),{s:readiness['source_receipts'][s]['query'] for s in paths}))
    payload={'format':'ict-reference-state-audit-v1','readiness_sha256':r.digest(readiness),
             'source_receipts':{s:readiness['source_receipts'][s] for s in paths},'days':result,
             'status_counts':dict(Counter(x['status']['status'] for x in result)),
             'outcomes':'NOT_RUN'}
    return {**payload,'audit_sha256':r.digest(payload)}


def admission_audit(manifest, baseline=None):
    """Deterministic outcome-blind reporting of existing validated admission receipts.

    Never opens price files, computes events, admits dates or grants execution authority.
    Strata are descriptive accounting, not new selection rules or sufficiency gates.
    """
    current=verify_admission(manifest)
    before=verify_admission(baseline) if baseline is not None else None
    policy=calendar_policy()
    strata={name:{} for name in ('year','month','weekday','roll_adjacency','calendar_source',
                                 'calendar_unknown','vendor_quality_warning','status_gap','shortened_session')}
    rows=[];secondary=Counter();streaks=[]
    for item in current['days']:
        day=date.fromisoformat(item['date']);g=item['gates'];cal=g.get('calendar','unknown')
        calendar=item.get('evidence',{}).get('calendar')
        source_id='UNRECORDED'
        if isinstance(calendar,dict):
            source=calendar.get('source',{})
            entry=calendar.get('entry',{})
            source_id=entry.get('source_id') or (source.get('receipt') or {}).get('artifact_id') or 'REVIEWED_UNNAMED'
        elif calendar:source_id='LEGACY_REFERENCE'
        # Stable diagnostic bins: calendar dates within +/-5 days of frozen roll Monday.
        # This never changes the selected contract or analysis sample.
        offsets=[n for n in range(-5,6) if admission_contract(str(day+timedelta(days=n)))!=
                 admission_contract(str(day+timedelta(days=n-1)))]
        roll='ROLL_DAY' if 0 in offsets else 'WITHIN_5_CALENDAR_DAYS' if offsets else 'OTHER'
        scope=item.get('condition_scope') or {}
        warnings='REQUIRED_DATE' if scope.get('required_window_flags') is True else (
            'PRIOR_DATE_ONLY' if scope.get('outside_window_date_flags') else
            'NONE_REPORTED' if scope else 'UNRECORDED')
        # A window-boundary record cannot establish whether the entire session was shortened.
        shortened='RECORDED' if cal=='special_full_window' else 'WINDOW_INSUFFICIENT' if cal in ('short_window','closed') else 'NOT_ESTABLISHED'
        labels={'year':str(day.year),'month':day.strftime('%Y-%m'),'weekday':str(day.weekday()),
                'roll_adjacency':roll,'calendar_source':source_id,
                'calendar_unknown':'UNKNOWN' if cal=='unknown' else 'OTHER',
                'vendor_quality_warning':warnings,'status_gap':'UNKNOWN' if g.get('status','unknown')=='unknown' else 'RESOLVED_VENDOR_STATE',
                'shortened_session':shortened}
        status=item['primary_status'];secondary.update(item['reason_flags'])
        for dimension,label in labels.items():
            bucket=strata[dimension].setdefault(label,{'total_dates':0,'admitted_dates':0,'primary_counts':{}})
            bucket['total_dates']+=1;bucket['admitted_dates']+=status=='ADMITTED'
            counts=bucket['primary_counts'];counts[status]=counts.get(status,0)+1
        row={'date':item['date'],'contract':item['contract'],'primary_status':status,
             'reason_flags':item['reason_flags'],'evidence_sha256':r.digest(item.get('evidence',{})),
             'row_sha256':r.digest(item),'strata':labels}
        rows.append(row)
        if streaks and streaks[-1]['primary_status']==status:
            streaks[-1]['end_date']=item['date'];streaks[-1]['date_count']+=1
        else:streaks.append({'start_date':item['date'],'end_date':item['date'],'date_count':1,'primary_status':status})
    for buckets in strata.values():
        m.require(sum(v['total_dates'] for v in buckets.values())==current['total_dates'],'Audit stratum conservation failed')
        m.require(sum(v['admitted_dates'] for v in buckets.values())==current['admitted_dates'],'Audit admitted conservation failed')
    comparison=None
    if before is not None:
        old={x['date']:x for x in before['days']};new={x['date']:x for x in current['days']}
        added=sorted(new.keys()-old.keys());removed=sorted(old.keys()-new.keys());changes=[];transitions=Counter()
        for day in sorted(old.keys() & new.keys()):
            a,b=old[day],new[day]
            transitions[(a['primary_status'],b['primary_status'])]+=1
            if a!=b:
                changes.append({'date':day,'before_status':a['primary_status'],'after_status':b['primary_status'],
                    'changed_fields':sorted(k for k in a.keys()|b.keys() if k not in a or k not in b or a[k]!=b[k]),
                    'before_row_sha256':r.digest(a),'after_row_sha256':r.digest(b),
                    'added_reasons':sorted(set(b['reason_flags'])-set(a['reason_flags'])),
                    'removed_reasons':sorted(set(a['reason_flags'])-set(b['reason_flags']))})
        comparison={'baseline_manifest_sha256':before['manifest_sha256'],
                    'scope_equal':not added and not removed,'added_dates':added,'removed_dates':removed,
                    'common_dates':len(old.keys() & new.keys()),'changed_common_dates':changes,
                    'transitions':[{'before':a,'after':b,'dates':n} for (a,b),n in sorted(transitions.items())],
                    'source_receipts_changed':before['source_hashes']!=current['source_hashes'],
                    'previous_counts':before['counts'],'current_counts':current['counts']}
        m.require(len(old)+len(added)-len(removed)==len(new),'Comparison conservation failed')
    payload={'format':'ict-r001-admission-audit-v1','purpose':'OUTCOME_BLIND_RECEIPT_RECONCILIATION',
             'admission_manifest_sha256':current['manifest_sha256'],'protocol_sha256':current['protocol_sha256'],
             'calendar_policy':policy['protocol_id'],'calendar_policy_sha256':CALENDAR_PROTOCOL_SHA256,
             'source_hashes':current['source_hashes'],'total_dates':current['total_dates'],
             'admitted_dates':current['admitted_dates'],'primary_counts':current['counts'],
             'secondary_counts':dict(sorted(secondary.items())),'strata':strata,'days':rows,
             'chronological_status_spans':streaks,'comparison':comparison,
             'limits':['No event scan or outcome computation; no zero-event count is inferred.',
                       'Secondary reasons overlap and must not be summed as a denominator.',
                       'Weekday 0=Monday; roll proximity is a descriptive +/-5 calendar-day bin only.',
                       'Window insufficiency does not identify holiday, halt or shortened-session cause.',
                       'Status spans are not statistical bootstrap chunks or sufficiency evidence.',
                       'Source receipts are verified for integrity, not recertified as truthful or complete.',
                       'No experiment, holdout, purchase or trading authorization.'],
             'execution_authorized':False,'outcomes':'NOT_RUN'}
    return {**payload,'audit_sha256':r.digest(payload)}


def verify_admission_audit(report, manifest, baseline=None):
    m.require(report==admission_audit(manifest,baseline),'Admission audit changed or inputs differ')
    return report
