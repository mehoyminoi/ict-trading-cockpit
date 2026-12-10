"""Bounded offline pilot QA using the existing adapter; no experiment execution."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import zipfile

from ict_cockpit.analysis import research as r, research_databento as db, research_fvg as f

PILOT = {
    'archive_sha256':'4c03f86da32c3b5dc9de342bcc6c87b4e2987f4623b3e6ae5d9d2d0b8eb8771e',
    'contract':'NQH4','instrument_id':'750','publisher_id':'1',
    'start':'2024-03-03T23:00:00+00:00','end':'2024-03-08T16:30:00+00:00',
}
MAX_BYTES=100_000_000  # bounded pilot utility, not a bulk ingestion path


def assess(archive_path, expected=None):
    expected=PILOT if expected is None else expected
    path=Path(archive_path)
    if path.stat().st_size>MAX_BYTES:raise ValueError('Pilot archive exceeds bounded size')
    raw=path.read_bytes();digest=sha256(raw).hexdigest()
    if digest!=expected['archive_sha256']:raise ValueError('Archive checksum differs from selected pilot')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or len(names)>100 or sum(i.file_size for i in z.infolist())>MAX_BYTES:
            raise ValueError('Duplicate members or oversized archive')
        if z.testzip() is not None:raise ValueError('ZIP CRC failure')
        # Never extract ZIP members and never log provider URLs or raw rows.
        manifest=json.loads(z.read('manifest.json'))
        if not isinstance(manifest.get('files'),list):raise ValueError('Unrecognized provider manifest')
        verified=set()
        for item in manifest['files']:
            name=item['filename']
            if name in verified:raise ValueError('Duplicate manifest member')
            body=z.read(name)
            h=re.fullmatch(r'(?:sha-?256\s*[:=]\s*)?([0-9a-fA-F]{64})',item['hash'],re.I)
            if not h or len(body)!=item['size'] or sha256(body).hexdigest()!=h[1].lower():
                raise ValueError('Provider manifest integrity failure')
            verified.add(name)
        required=set(names)-{'manifest.json'}
        if verified!=required:raise ValueError('Unmanifested or absent archive member')
        metadata=json.loads(z.read('metadata.json'));query=metadata['query']
        start,end=r.instant(expected['start']),r.instant(expected['end'])
        if (query['dataset']!='GLBX.MDP3' or query['schema']!='ohlcv-1m'
            or query['symbols']!=['NQ.FUT'] or query['stype_in']!='parent'
            or query['stype_out']!='instrument_id' or query.get('limit') is not None
            or query['start']!=int(start.timestamp())*1_000_000_000
            or query['end']!=int(end.timestamp())*1_000_000_000):
            raise ValueError('Source request differs from selected pilot')
        if any(metadata['customizations'].get(k) is not True for k in ('pretty_px','pretty_ts','map_symbols','split_symbols')):
            raise ValueError('Export customizations differ')
        selected=[n for n in names if n.endswith('.ohlcv-1m.'+expected['contract']+'.csv')]
        if len(selected)!=1:raise ValueError('Exactly one raw-contract CSV required')
        member=selected[0];source=z.read(member)
        conditions=json.loads(z.read('condition.json'))
        if not isinstance(conditions,list):raise ValueError('Unexpected condition record')
        condition_map={}
        for c in conditions:
            if c['date'] in condition_map:raise ValueError('Duplicate condition date')
            condition_map[c['date']]=c['condition']
    now=datetime.now(timezone.utc).isoformat()
    receipt=db.ingest(source,{
        'contract':expected['contract'],'instrument_id':expected['instrument_id'],'publisher_id':expected['publisher_id'],
        'retrieved_at':now,
        'source_reference':'Local QA read time, NOT acquisition time; archive SHA256 '+digest+'; member '+member,
        'license_basis':'Operator-acquired pilot; local processing only; hosted processing permission unresolved',
    })
    dataset=db.verify(receipt);bars=f.validate_nq(dataset)
    # Adapter validates every minute; check source bounds independently, not just aggregated bars.
    import csv
    timestamps=[r.instant(row['ts_event']) for row in csv.DictReader(io.StringIO(source.decode('utf-8-sig')))]
    if any(not start<=t<end for t in timestamps):raise ValueError('Row outside original request bounds')
    indexed={b.start for b in bars};days=[]
    d=start.astimezone(f.MARKET_TIMEZONE).date()+timedelta(days=1)
    last=end.astimezone(f.MARKET_TIMEZONE).date()
    while d<=last:
        if d.weekday()<5:
            a,b=f.local(d,'08:45'),f.local(d,'11:30')
            slots=[a+timedelta(minutes=5*i) for i in range(int((b-a).total_seconds()/300))]
            oa,ob=f.local(d-timedelta(days=1),'18:00'),f.local(d,'09:30')
            overnight=[oa+timedelta(minutes=5*i) for i in range(int((ob-oa).total_seconds()/300))]
            missing=[t.isoformat() for t in slots if t not in indexed]
            days.append({'ny_date':d.isoformat(),'R1_R3_required_buckets':len(slots),'R1_R3_missing_slots':missing,
                'R4_overnight_required_buckets':len(overnight),
                'R4_overnight_missing_slots':[t.isoformat() for t in overnight if t not in indexed],
                'vendor_condition':condition_map.get(d.isoformat(),'unknown'),
                'classification':'QA_DEVELOPMENT_EXPOSURE_NOT_UNTOUCHED_HOLDOUT',
                'calendar_eligibility':'NOT_CERTIFIED_BY_BAR_PRESENCE'})
        d+=timedelta(days=1)
    coverage=bool(days) and all(not d['R1_R3_missing_slots'] for d in days)
    conditions_ok=all(condition_map.get((start.date()+timedelta(days=i)).isoformat())=='available'
                      for i in range((end.date()-start.date()).days+1))
    # Explicit whitelist: this is the only shareable output. Receipt contains source prices.
    report={'format':'ict-local-pilot-qa-v1','scope':'SOURCE_QA_ONLY_NO_EVENTS_OR_OUTCOMES',
        'status':'SOURCE_QA_PASS_CALENDAR_REVIEW_REQUIRED' if coverage and conditions_ok else 'SOURCE_QA_REVIEW_REQUIRED',
        'processed_at':now,'archive_sha256':digest,'archive_bytes':len(raw),
        'provider_manifest_members_verified':len(verified),'selected_member':member,
        'selected_source_sha256':sha256(source).hexdigest(),'contract':expected['contract'],
        'instrument_id':expected['instrument_id'],'publisher_id':expected['publisher_id'],
        'request_start':start.isoformat(),'request_end_exclusive':end.isoformat(),
        'minute_rows':receipt['minute_rows'],'complete_5m_bars':len(bars),
        'partial_5m_buckets_omitted':len(receipt['omitted_partial_buckets']),
        'first_bar_open':timestamps[0].isoformat(),'last_bar_open':timestamps[-1].isoformat(),
        'daily_coverage':days,'vendor_conditions_all_available':conditions_ok,
        'engine_sources':{**receipt['engine_sources'],'research_pilot.py':sha256(Path(__file__).read_bytes()).hexdigest()},
        'limitations':['No FVG detection, outcome labels, inference or holdout inspection executed.',
            'Available vendor condition is not proof of exchange calendar or complete market coverage.',
            'Missing minutes are not forward filled; no-trade and data absence require source review.',
            'Licensed raw data and ingestion receipt remain local; hosted permission not presumed.',
            'Calendar/expiry/roll verification and frozen study sample registration remain separate gates.']}
    return receipt,report


def write_outputs(directory,receipt,report):
    """New private directory only; refuse existing destination and never overwrite."""
    directory=Path(directory)
    directory.mkdir(mode=0o700,parents=False,exist_ok=False)
    for name,obj in [('PRIVATE-ingestion-do-not-upload.json',receipt),('SHAREABLE-QA-report.json',report)]:
        path=directory/name
        with path.open('x') as stream:
            path.chmod(0o600);json.dump(obj,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
