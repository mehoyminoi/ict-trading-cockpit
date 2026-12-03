"""Offline adapter for Databento pretty-price/ISO-time OHLCV-1m CSV exports.

No network/client credentials. Raw bytes retained; missing minutes are not filled.
"""
import csv
from datetime import timedelta
from decimal import Decimal, localcontext
from hashlib import sha256
import io
from pathlib import Path

from ict_cockpit.analysis import research
from ict_cockpit.analysis.research_fvg import validate_nq, fingerprint

REVISION = 'databento-pretty-ohlcv-1m-v1'
FIELDS = ('contract','instrument_id','publisher_id','retrieved_at','source_reference','license_basis')
CSV_FIELDS = ('ts_event','rtype','publisher_id','instrument_id','open','high','low','close','volume','symbol')


def ingest(raw, manifest):
    research.exact_fields(manifest, FIELDS, 'Databento manifest')
    research.text_fields(manifest, FIELDS)
    research.instant(manifest['retrieved_at'])
    for key in ('instrument_id','publisher_id'):
        if not manifest[key].isascii() or not manifest[key].isdecimal():
            raise ValueError('Numeric instrument/publisher identifiers required')
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if not reader.fieldnames or len(reader.fieldnames)!=len(CSV_FIELDS) or set(reader.fieldnames)!=set(CSV_FIELDS):
        raise ValueError('Expected Databento CSV with ISO ts_event, pretty prices, and mapped symbol')
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(('timestamp','open','high','low','close','volume'))
    for row in reader:
        if set(row)!=set(CSV_FIELDS) or any(v is None or not v.strip() for v in row.values()):
            raise ValueError('Invalid provider row')
        if (row['symbol']!=manifest['contract'] or row['instrument_id']!=manifest['instrument_id']
                or row['publisher_id']!=manifest['publisher_id'] or row['rtype']!='33'):
            raise ValueError('Mixed contract, publisher, instrument or non-minute schema')
        # Explicitly reject raw fixed-point integer encoding; pretty_prices must be enabled.
        if any('.' not in row[k] for k in ('open','high','low','close')):
            raise ValueError('Pretty decimal price encoding required; raw nanounits not accepted')
        writer.writerow([row['ts_event']]+[row[k] for k in ('open','high','low','close','volume')])
    metadata = {'instrument':'NQ','contract':manifest['contract'],'adjustment':'unadjusted',
                'source':'Databento GLBX.MDP3 OHLCV-1m; '+manifest['source_reference'],
                'retrieved_at':manifest['retrieved_at'],'timestamp_semantics':'bar_open',
                'interval_seconds':60,'price_unit':'index_points',
                'coverage_note':'Vendor no-trade minutes and missing data indistinguishable without source audit; never filled.'}
    minute_dataset = research.make_dataset(stream.getvalue().encode(), metadata)
    bars = validate_nq(minute_dataset, 60)
    groups = {}
    for b in bars:
        bucket = b.start.replace(minute=b.start.minute//5*5)
        groups.setdefault(bucket, []).append(b)
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(('timestamp','open','high','low','close','volume'))
    omitted = []
    for t, group in groups.items():
        if [b.start for b in group] != [t+timedelta(minutes=i) for i in range(5)]:
            omitted.append({'start':t.isoformat(),'present_minutes':len(group)})
            continue
        with localcontext() as ctx:
            ctx.prec = 34
            writer.writerow([t.isoformat(),group[0].open,max(b.high for b in group),
                             min(b.low for b in group),group[-1].close,sum(b.volume for b in group)])
    # Empty/entirely incomplete sources reject rather than fabricate a research dataset.
    dataset = research.make_dataset(stream.getvalue().encode(), dict(metadata, interval_seconds=300))
    payload = {'format':REVISION,'source_hex':raw.hex(),'source_sha256':sha256(raw).hexdigest(),
               'manifest':manifest,'dataset':dataset,'omitted_partial_buckets':omitted,
               'minute_rows':len(bars),'engine_sources':{**fingerprint(), 'research_databento.py':sha256(Path(__file__).read_bytes()).hexdigest()}}
    return {'ingestion_id':research.digest(payload),**payload}


def verify(artifact):
    research.exact_fields(artifact, ('ingestion_id','format','source_hex','source_sha256','manifest',
        'dataset','omitted_partial_buckets','minute_rows','engine_sources'), 'Databento ingestion')
    rebuilt = ingest(bytes.fromhex(artifact['source_hex']), artifact['manifest'])
    if research.canonical(rebuilt) != research.canonical(artifact):
        raise ValueError('Ingestion integrity/reproduction mismatch; use recorded adapter revision')
    return artifact['dataset']
