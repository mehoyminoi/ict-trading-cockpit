"""Offline Databento NQ reference QA, feeding the existing R001 manifest boundary.

No network, order logic, inferred holiday calendar, or outcome calculation. Verifies
specified open sessions only; unknown/closed dates are never guessed from silence.
"""
import copy
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path, PurePosixPath
import re
import zipfile
from ict_cockpit.analysis import research as r, research_databento as db, research_r001 as engine

MAX_BYTES = 100_000_000
REVISION = 'databento-reference-qa-v1'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(body):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            require(key not in out, 'Duplicate JSON key')
            out[key] = value
        return out
    return json.loads(body, object_pairs_hook=unique)


def archive(path, schema, identity):
    """Bounded ZIP inspection without extraction; no signed URLs in returned receipt."""
    path = Path(path)
    require(path.stat().st_size <= MAX_BYTES, 'Reference archive too large')
    raw = path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and len(names) <= 10000 and
                sum(i.file_size for i in z.infolist()) <= MAX_BYTES, 'Unsafe archive size/duplicates')
        require(all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts for n in names), 'Unsafe archive member')
        require(z.testzip() is None, 'ZIP CRC failure')
        manifest = read_json(z.read('manifest.json'))
        verified = set()
        for item in manifest['files']:
            name = item['filename']
            require(name not in verified, 'Duplicate manifest member')
            body = z.read(name)
            require(len(body) == item['size'] and item['hash'] == 'sha256:' + sha256(body).hexdigest(), 'Manifest hash/size mismatch')
            verified.add(name)
        require(verified == set(names) - {'manifest.json'}, 'Unmanifested member')
        meta = read_json(z.read('metadata.json')); q = meta['query']
        require(q['dataset'] == 'GLBX.MDP3' and q['schema'] == schema and
                q['symbols'] == ['NQ.FUT'] and q['stype_in'] == 'parent' and
                q['stype_out'] == 'instrument_id' and q.get('limit') is None, 'Unsupported source request')
        require(all(meta['customizations'].get(k) is True for k in ('pretty_px','pretty_ts','map_symbols','split_symbols')), 'Unsupported export formatting')
        require(type(q['start']) is int and type(q['end']) is int and q['start'] < q['end'], 'Invalid request bounds')
        start = datetime.fromtimestamp(q['start']//10**9, timezone.utc)
        end = datetime.fromtimestamp(q['end']//10**9, timezone.utc)
        require(q['start'] % 10**9 == q['end'] % 10**9 == 0, 'Whole-second bounds required')
        selected = [n for n in names if n.endswith('.'+schema+'.'+identity['contract']+'.csv')]
        require(len(selected) == 1, 'Exactly one selected raw-contract member required')
        body = z.read(selected[0]); reader = csv.DictReader(io.StringIO(body.decode('utf-8-sig')))
        require(reader.fieldnames and len(reader.fieldnames) == len(set(reader.fieldnames)), 'Duplicate/absent CSV columns')
        rows = list(reader); require(bool(rows), 'Empty reference member')
        last_recv = None
        for row in rows:
            require(None not in row and all(v is not None for v in row.values()), 'Malformed CSV row')
            require(row['symbol'] == identity['contract'] and row['instrument_id'] == identity['instrument_id'] and
                    row['publisher_id'] == identity['publisher_id'] and row['rtype'] == ('19' if schema == 'definition' else '18'), 'Reference identity mismatch')
            recv, event = r.instant(row['ts_recv']), r.instant(row['ts_event'])
            require(start <= recv < end and event <= recv, 'Reference timestamp outside request or future event')
            require(last_recv is None or recv >= last_recv, 'Unordered receive timestamps')
            last_recv = recv
        conditions = read_json(z.read('condition.json')); cm = {}
        for c in conditions:
            require(c['date'] not in cm, 'Duplicate condition date'); cm[c['date']] = c['condition']
        return rows, {'archive_sha256':sha256(raw).hexdigest(), 'member':selected[0],
                     'member_sha256':sha256(body).hexdigest(), 'verified_members':len(verified),
                     'rows':len(rows), 'request_start':start.isoformat(), 'request_end':end.isoformat(),
                     'conditions':cm}


def session(rows, op, cl):
    """Validate scheduled endpoints and reject any interior N/unknown, including snapshots."""
    require(op < cl, 'Invalid session endpoints')
    active = [x for x in rows if op <= r.instant(x['ts_event']) <= cl]
    # A snapshot repeats an earlier event: it cannot alone establish a live transition.
    transitions = [x for x in active if not (r.instant(x['ts_recv']).time().isoformat() == '00:00:00' and
                                           r.instant(x['ts_recv']) > r.instant(x['ts_event']))]
    for stamp, action, state in ((op,'7','Y'),(cl,'12','N')):
        require(any(r.instant(x['ts_event']) == stamp and x['action'] == action and x['reason'] == '1' and
                    x['trading_event'] == '0' and x['is_trading'] == state for x in transitions), 'Missing scheduled session endpoint')
    require(all(x['is_trading'] == 'Y' for x in active if r.instant(x['ts_event']) < cl), 'Nontrading/unknown state inside session')
    require(all(x['is_trading'] == 'N' for x in active if r.instant(x['ts_event']) == cl), 'Contradictory close state')
    return {'open':op.isoformat(),'close':cl.isoformat(),'status_records':len(active), 'transition_records':len(transitions)}


def assess(definition_zip, status_zip, ingestion, manifest):
    """Return a NEW manifest and auditable receipt. Original manifest/ingestion unchanged.

    Scope deliberately restricted to declared open-day candidates in one NQ contract.
    All reviewed dates are marked QA; this command cannot unlock holdout or certify
    an entire multi-year calendar from one metadata slice.
    """
    dataset = db.verify(ingestion)
    key = dataset['dataset_id']; identity = ingestion['manifest']
    require(re.fullmatch(r'NQ[HMUZ]\d{1,4}', identity['contract']) is not None, 'NQ outright required')
    require(set(manifest['contracts']) == {key} and all(d['dataset_id'] == key for d in manifest['days']), 'Single mapped dataset required')
    require(manifest.get('unlock') is None and all(d['partition'] != 'holdout' for d in manifest['days']), 'Holdout reference QA forbidden')
    require(all(d['calendar_status'] in ('unknown','verified_open') for d in manifest['days']), 'Closed-day inference unsupported')
    definitions, dr = archive(definition_zip,'definition',identity)
    statuses, sr = archive(status_zip,'status',identity)
    expirations = set()
    for x in definitions:
        require(x['raw_symbol'] == identity['contract'] and x['instrument_class'] == 'F' and
                x['security_type'] == 'FUT' and x['security_update_action'] == 'A' and
                Decimal(x['min_price_increment']) == Decimal('.25'), 'Unsupported/changed contract definition')
        expirations.add(r.instant(x['expiration']).isoformat())
    require(len(expirations) == 1, 'Conflicting expirations')
    expiry = next(iter(expirations)); updated = copy.deepcopy(manifest); evidence = []
    for d in updated['days']:
        op, cl = r.instant(d['open']), r.instant(d['close'])
        require(cl <= r.instant(expiry), 'Session beyond contract expiry')
        for source in (dr,sr):
            require(r.instant(source['request_start']) <= op and cl < r.instant(source['request_end']), 'Metadata does not cover session endpoints')
            day = op.date()
            while day <= cl.date():
                require(source['conditions'].get(day.isoformat()) == 'available', 'Incomplete vendor conditions')
                day += timedelta(days=1)
        require(any(r.instant(x['ts_recv']) <= op for x in definitions), 'No definition available at session open')
        evidence.append({'date':d['date'], **session(statuses,op,cl)})
        d['calendar_status'] = 'verified_open'
        d['calendar_source'] = 'Databento vendor status (best-efforts), scheduled endpoints and interior-state audit; SHA256 '+sr['archive_sha256']+' / '+sr['member_sha256']
    updated['contracts'][key]['last_trade'] = expiry
    updated['contracts'][key]['source'] = 'Databento definition expiration field; SHA256 '+dr['archive_sha256']+' / '+dr['member_sha256']
    updated['revision'] += '+reference-qa-v1'
    updated['source_basis'] += ' All dates inspected as QA/development; not untouched validation. Retrospective reference audit is not a predictive feature.'
    exposed = {x['date'] for x in updated['exposure']}
    for d in updated['days']:
        if d['date'] not in exposed:
            updated['exposure'].append({'date':d['date'],'classification':'qa','reason':'Reference and source QA; not untouched validation'})
    qa = engine.qa([ingestion],updated)
    payload = {'format':REVISION, 'definition':dr,'status':sr,'sessions':evidence,
               'input_manifest_sha256':r.digest(manifest),'output_manifest_sha256':r.digest(updated),
               'ingestion_id':ingestion['ingestion_id'], 'engine_qa':qa,
               'implementation_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
               'limits':['Vendor best-efforts reference evidence, not independent feed-completeness proof.',
                         'No event/outcome calculation; no inferred closures or automated multi-contract selection.',
                         'QA exposure retained; no untouched validation or holdout claim.']}
    return updated, {'receipt_id':r.digest(payload),**payload}
