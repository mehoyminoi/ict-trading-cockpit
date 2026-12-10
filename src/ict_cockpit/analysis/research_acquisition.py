"""Acquisition orchestration only: immutable plans, reviewed quotes, durable job receipts.

No analysis, credentials in artifacts, automatic paid retries, or implicit permission.
Provider boundary is injectable for offline tests. Live invocation is an operator action.
"""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import fcntl
import json
import os
from pathlib import Path
import re
import tempfile
import zipfile
import shutil

from ict_cockpit.analysis import research as r
from ict_cockpit.analysis.research_metadata import read_json, require

SCHEMAS = ('ohlcv-1m','definition','status')
OPTIONS = dict(stype_out='instrument_id',encoding='csv',compression='none',pretty_px=True,
               pretty_ts=True,map_symbols=True,split_symbols=True,split_duration='none',delivery='download')


def now():return datetime.now(timezone.utc)
def money(x):
    require(not isinstance(x,bool), 'Invalid cost')
    d=Decimal(str(x));require(d.is_finite() and d>=0,'Invalid cost')
    return d


def seal(x, key):return {**x,key:r.digest(x)}
def verify(x,key):require(x.get(key)==r.digest({k:v for k,v in x.items() if k!=key}), 'Artifact checksum mismatch')


def plan(start,end,purpose):
    a,b=r.instant(start),r.instant(end)
    require(a<b and a>=r.instant('2019-12-31T00:00:00Z') and b<=r.instant('2026-01-01T00:00:00Z'),
            'Supported acquisition interval is 2019-12-31 through 2025 only; holdout expansion requires review')
    require(all(t.second==t.microsecond==0 and t.minute%10==0 for t in (a,b)), 'Use ten-minute UTC boundaries')
    require(isinstance(purpose,str) and purpose.strip(), 'Research purpose required')
    midnight=a.replace(hour=0,minute=0,second=0,microsecond=0)
    mend=b.replace(hour=0,minute=0,second=0,microsecond=0)
    if mend<b:mend+=timedelta(days=1)
    jobs=[]
    for schema in SCHEMAS:
        jobs.append(dict(dataset='GLBX.MDP3',schema=schema,symbols=['NQ.FUT'],stype_in='parent',
                         start=(a if schema=='ohlcv-1m' else midnight).isoformat(),
                         end=(b if schema=='ohlcv-1m' else mend).isoformat()))
    return seal(dict(format='ict-acquisition-plan-v1',purpose=purpose,jobs=jobs,export=OPTIONS,
                     boundary='Acquisition only; not sample registration, holdout unlock or analysis authorization'), 'plan_id')


def validate_plan(p):
    verify(p,'plan_id')
    rebuilt=plan(p['jobs'][0]['start'],p['jobs'][0]['end'],p['purpose'])
    require(p==rebuilt,'Unsupported or modified acquisition plan')


def save(path,x):
    """Atomic private write + file/directory fsync, for crash-sensitive submission state."""
    path=Path(path)
    if path.name=='state.json':x['state_id']=r.digest({k:v for k,v in x.items() if k!='state_id'})
    fd,temp=tempfile.mkstemp(prefix='.acquisition-',dir=path.parent)
    try:
        with os.fdopen(fd,'w') as f:
            json.dump(x,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
        d=os.open(path.parent,os.O_RDONLY)
        try:os.fsync(d)
        finally:os.close(d)
    finally:
        if os.path.exists(temp):os.unlink(temp)


def initialize(directory,p):
    validate_plan(p);directory=Path(directory);directory.mkdir(mode=0o700,parents=True,exist_ok=False)
    save(directory/'plan.json',p)
    save(directory/'state.json',dict(plan_id=p['plan_id'],jobs={j['schema']:{'phase':'NEW'} for j in p['jobs']}))


@contextmanager
def locked(directory):
    d=Path(directory)
    with (d/'lock').open('a') as lock:
        os.chmod(d/'lock',0o600)
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('Another acquisition operation owns this workspace') from None
        try:
            p=read_json((d/'plan.json').read_bytes());validate_plan(p)
            s=read_json((d/'state.json').read_bytes());verify(s,'state_id');require(s['plan_id']==p['plan_id'],'State belongs to another plan')
            require(set(s['jobs'])==set(SCHEMAS),'Invalid job ledger')
            yield d,p,s
        finally:fcntl.flock(lock,fcntl.LOCK_UN)


def coverage_instant_ns(value):
    """Exact provider coverage boundary, including nanoseconds on Python 3.10.

    Keep the original provider strings in receipts; do not truncate a boundary
    or change the research engine's bar/evidence timestamp semantics.
    """
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,9}))?(Z|[+-]\d{2}:\d{2})", value) if isinstance(value, str) else None
    require(match is not None, 'Invalid provider coverage timestamp')
    seconds, fraction, offset = match.groups()
    if offset != 'Z':
        require(int(offset[1:3]) < 24 and int(offset[4:6]) < 60, 'Invalid provider coverage offset')
    whole = r.instant(seconds + offset)
    delta = whole - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return (delta.days * 86400 + delta.seconds) * 10**9 + int((fraction or '').ljust(9, '0'))


def quote_plan(p,provider,clock=None):
    validate_plan(p);clock=now() if clock is None else clock
    ranges=provider.ranges('GLBX.MDP3');rows=[]
    for j in p['jobs']:
        coverage=ranges['schema'][j['schema']]
        require(coverage_instant_ns(coverage['start'])<=coverage_instant_ns(j['start']) and coverage_instant_ns(coverage['end'])>=coverage_instant_ns(j['end']),
                'Provider schema range does not cover '+j['schema'])
        rows.append(dict(schema=j['schema'],estimated_usd=str(money(provider.cost(j))),coverage=coverage))
    return seal(dict(plan_id=p['plan_id'],created_at=clock.isoformat(),expires_at=(clock+timedelta(hours=24)).isoformat(),
                     jobs=rows,total_estimated_usd=str(sum(money(x['estimated_usd']) for x in rows)),
                     limits='Estimate only, not a hard billing cap; dataset range is not per-contract completeness'), 'quote_id')


def record_quote(directory,provider):
    with locked(directory) as (d,p,s):
        q=quote_plan(p,provider);save(d/('quote-'+q['quote_id']+'.json'),q);return q


def validate_quote(p,q,clock):
    verify(q,'quote_id');require(q['plan_id']==p['plan_id'],'Quote belongs to another plan')
    require(r.instant(q['created_at'])<=clock<r.instant(q['expires_at'])<=r.instant(q['created_at'])+timedelta(hours=24),'Quote expired/invalid')
    require([x['schema'] for x in q['jobs']]==list(SCHEMAS),'Invalid quote jobs')
    require(money(q['total_estimated_usd'])==sum(money(x['estimated_usd']) for x in q['jobs']),'Quote total mismatch')


def approve(directory,q,cap,who,acknowledge_estimate=False):
    """Explicit local operator approval, not invoked by planning or quote commands."""
    with locked(directory) as (d,p,s):
        validate_quote(p,q,now());cap=money(cap)
        require(acknowledge_estimate and cap>=money(q['total_estimated_usd']) and isinstance(who,str) and who.strip(),
                'Named operator approval and estimate-risk acknowledgment required; cap must cover quote')
        a=seal(dict(plan_id=p['plan_id'],quote_id=q['quote_id'],quote=q,approved_by=who,approved_at=now().isoformat(),
                    expires_at=q['expires_at'],maximum_estimated_usd=str(cap),estimate_not_hard_cap_acknowledged=True),'approval_id')
        save(d/('approval-'+a['approval_id']+'.json'),a)
        save(d/'approval.json',a);return a


def approval(d,p,clock):
    a=read_json((d/'approval.json').read_bytes());verify(a,'approval_id')
    require(a['plan_id']==p['plan_id'] and a['quote_id']==a['quote']['quote_id'] and
            a['estimate_not_hard_cap_acknowledged'] is True and a['approved_by'].strip(),'Invalid approval')
    validate_quote(p,a['quote'],clock)
    require(a['expires_at']==a['quote']['expires_at'] and r.instant(a['approved_at'])<=clock,'Invalid approval time')
    return a


def job_id(value):
    require(isinstance(value,str) and re.fullmatch(r'[A-Z0-9-]{5,80}',value),'Invalid provider job ID');return value


def matches(details,j):
    for k in ('dataset','schema','stype_in','stype_out','encoding','delivery'):
        require(details.get(k)=={**j,**OPTIONS}[k],'Provider job query mismatch: '+k)
    symbols=details.get('symbols')
    if isinstance(symbols,str):symbols=symbols.split(',')
    require(symbols==j['symbols'],'Provider job symbol mismatch')
    require(all(coverage_instant_ns(details[k])==coverage_instant_ns(j[k]) for k in ('start','end')),'Provider job interval mismatch')
    require(details.get('limit') is None and details.get('compression') in (None,'none') and
            details.get('split_duration') in (None,'none') and details.get('split_size') is None,'Provider job formatting/limit mismatch')
    require(all(details.get(k) is True for k in ('pretty_px','pretty_ts','map_symbols','split_symbols')),'Provider export options mismatch')


def submit(directory,provider):
    """At most one attempt per job; ambiguity is durable and requires explicit reconciliation."""
    with locked(directory) as (d,p,s):
        if all(x['phase'] in ('SUBMITTED','DOWNLOADED') for x in s['jobs'].values()):return s
        require(all(x['phase']!='ATTEMPTING' for x in s['jobs'].values()),'Uncertain prior submission: reconcile its job ID; do not retry')
        a=approval(d,p,now());fresh=quote_plan(p,provider)
        save(d/('quote-'+fresh['quote_id']+'.json'),fresh)
        costs={x['schema']:money(x['estimated_usd']) for x in fresh['jobs']}
        for j in p['jobs']:
            x=s['jobs'][j['schema']]
            if x['phase'] in ('SUBMITTED','DOWNLOADED'):
                details=provider.details(job_id(x['job_id']));matches(details,j)
                if details.get('cost_usd') is not None:x['actual_usd']=str(money(details['cost_usd']))
            else:require(x['phase']=='NEW','Invalid submission state')
        total=sum(money(x.get('actual_usd',x.get('reserved_usd',costs[k]))) for k,x in s['jobs'].items())
        require(total<=money(a['maximum_estimated_usd']),'Fresh costs exceed approved estimate ceiling')
        for j in p['jobs']:
            x=s['jobs'][j['schema']]
            if x['phase']!='NEW':continue
            approval(d,p,now())
            require(sum(money(v.get('actual_usd',v.get('reserved_usd',costs[k]))) for k,v in s['jobs'].items())<=money(a['maximum_estimated_usd']),'Known costs exceed approval; remaining jobs not submitted')
            x.update(phase='ATTEMPTING',reserved_usd=str(costs[j['schema']]),attempted_at=now().isoformat(),approval_id=a['approval_id'])
            save(d/'state.json',s)  # Written BEFORE the single paid network call.
            try:
                response=provider.submit({**j,**OPTIONS});ident=job_id(response['id'])
            except Exception:
                raise ValueError('Submission outcome uncertain; state retained. Reconcile in Download center before continuing.') from None
            x.update(phase='SUBMITTED',job_id=ident)
            if response.get('cost_usd') is not None:x['actual_usd']=str(money(response['cost_usd']))
            save(d/'state.json',s)
        return s


def reconcile(directory,provider,schema,ident):
    """Operator supplies a discovered ID; validate exact query rather than guessing from list_jobs."""
    with locked(directory) as (d,p,s):
        require(schema in SCHEMAS and s['jobs'][schema]['phase']=='ATTEMPTING','No uncertain attempt for schema')
        j=next(j for j in p['jobs'] if j['schema']==schema);details=provider.details(job_id(ident));matches(details,j)
        require(coverage_instant_ns(details['ts_received'])>=coverage_instant_ns(s['jobs'][schema]['attempted_at'])-300*10**9,'Job predates attempt')
        require(ident not in [x.get('job_id') for k,x in s['jobs'].items() if k!=schema],'Job already assigned')
        s['jobs'][schema].update(phase='SUBMITTED',job_id=ident,reconciled_at=now().isoformat());save(d/'state.json',s);return s


def acquire_files(directory,provider):
    """One nonblocking pass; rerun to collect queued jobs. Never submits or computes outcomes."""
    with locked(directory) as (d,p,s):
        for j in p['jobs']:
            x=s['jobs'][j['schema']]
            require(x['phase'] in ('SUBMITTED','DOWNLOADED'),'Submit/reconcile all jobs before collection')
            ident=job_id(x['job_id']);details=provider.details(ident);matches(details,j)
            if details.get('cost_usd') is not None:x['actual_usd']=str(money(details['cost_usd']))
            if details['state']!='done':
                require(details['state']!='expired','Job expired; never automatically repurchase');continue
            files=provider.files(ident);names=set();clean=[]
            require(isinstance(files,list) and 0<len(files)<=10000,'Invalid file listing')
            for item in files:
                n=item['filename'];require(isinstance(n,str) and re.fullmatch(r'[A-Za-z0-9_.-]+',n) and n not in ('.','..','acquisition-receipt.json') and not n.endswith('.part') and n not in names,'Unsafe/duplicate filename')
                names.add(n);require(type(item['size']) is int and 0<=item['size']<=2_000_000_000,'Invalid/oversized file')
                h=item['hash'].removeprefix('sha256:');require(re.fullmatch('[0-9a-f]{64}',h),'Invalid checksum')
                clean.append(dict(filename=n,size=item['size'],sha256=h))
            require(sum(x['size'] for x in clean)<=10_000_000_000,'Job exceeds bounded download size')
            require({'metadata.json','condition.json'}<=names,'Missing provider metadata')
            folder=d/ident;require(not folder.is_symlink(),'Symlink job directory forbidden');folder.mkdir(mode=0o700,exist_ok=True)
            for item,c in zip(files,clean):
                target=folder/c['filename']
                require(not target.is_symlink(),'Symlink output forbidden')
                if target.exists():
                    require(target.stat().st_size==c['size'] and file_hash(target)==c['sha256'],'Existing download differs; do not overwrite');continue
                temporary=folder/(c['filename']+'.part')
                require(not temporary.is_symlink(),'Symlink partial forbidden')
                # Partial bytes are disposable; complete files are immutable.
                provider.download(item['urls']['https'],temporary,c['size'])
                require(temporary.stat().st_size==c['size'] and file_hash(temporary)==c['sha256'],'Downloaded file integrity failure')
                os.replace(temporary,target)
            metadata=read_json((folder/'metadata.json').read_bytes());q=metadata['query']
            for key in ('dataset','schema','symbols','stype_in'):
                require(q[key]==j[key],'Downloaded metadata differs from approved query')
            require(q['stype_out']=='instrument_id' and q.get('limit') is None,'Downloaded metadata limit/symbology mismatch')
            for key in ('start','end'):
                require(type(q[key]) is int and q[key]==int(r.instant(j[key]).timestamp())*10**9,'Downloaded metadata interval mismatch')
            require(all(metadata['customizations'].get(k) is True for k in ('pretty_px','pretty_ts','map_symbols','split_symbols')),'Downloaded metadata format mismatch')
            # Package unmodified source files for existing ZIP-based QA. If the API did
            # not include manifest.json, record an explicitly reconstructed checksum index.
            source_zip=package_job(folder,clean)
            receipt=dict(plan_id=p['plan_id'],job_id=ident,schema=j['schema'],files=clean,
                         source_zip=source_zip.name,source_zip_sha256=file_hash(source_zip),
                         actual_usd=x.get('actual_usd'),research_access='NOT_RUN; ingestion/calendar/sample gates still required')
            save(folder/'acquisition-receipt.json',seal(receipt,'receipt_id'))
            x.update(phase='DOWNLOADED',files_verified=len(clean));save(d/'state.json',s)
        save(d/'state.json',s);return s


def file_hash(path):
    h=sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()


def package_job(folder,files):
    target=folder/'source-archive.zip'
    require(not target.is_symlink(),'Symlink archive forbidden')
    fd,temp=tempfile.mkstemp(prefix='.source-archive-',dir=folder);os.close(fd)
    try:
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_STORED) as z:
            for item in sorted(files,key=lambda x:x['filename']):
                require(item['filename']!='source-archive.zip','Reserved archive filename')
                info=zipfile.ZipInfo(item['filename'],date_time=(2020,1,1,0,0,0))
                with (folder/item['filename']).open('rb') as src,z.open(info,'w',force_zip64=True) as dst:shutil.copyfileobj(src,dst,1024*1024)
            if not any(x['filename']=='manifest.json' for x in files):
                manifest={'origin':'Locally reconstructed from authenticated Databento batch.list_files checksums; not a provider ZIP',
                          'files':[dict(filename=x['filename'],size=x['size'],hash='sha256:'+x['sha256']) for x in files]}
                z.writestr(zipfile.ZipInfo('manifest.json',date_time=(2020,1,1,0,0,0)),json.dumps(manifest,sort_keys=True))
        with open(temp,'rb') as f:os.fsync(f.fileno())
        if target.exists():require(file_hash(target)==file_hash(temp),'Existing source archive differs; not overwritten')
        else:os.replace(temp,target)
        return target
    finally:
        if os.path.exists(temp):os.unlink(temp)
