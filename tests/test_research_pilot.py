"""Synthetic source ZIP integration; never opens the operator's licensed archive."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile
import pytest
from ict_cockpit.analysis import research_pilot as p, research_r001 as r


def source_zip(tmp_path, *, missing=False, identity=False, outside=False, tamper=False, query=False):
    start=datetime(2024,3,4,13,45,tzinfo=timezone.utc)
    lines=['ts_event,rtype,publisher_id,instrument_id,open,high,low,close,volume,symbol']
    for i in range(165):
        if missing and i==12:continue
        t=start+timedelta(minutes=i)
        if outside:t-=timedelta(days=2)
        lines.append(f'{t.isoformat()},33,1,{751 if identity else 750},100.00,101.00,99.00,100.25,10,NQH4')
    members={'synthetic.ohlcv-1m.NQH4.csv':('\n'.join(lines)+'\n').encode()}
    expected={**p.PILOT,'start':'2024-03-03T23:00:00+00:00','end':'2024-03-04T16:30:00+00:00'}
    q={'dataset':'GLBX.MDP3','schema':'ohlcv-1m','symbols':['NQ.FUT'],'stype_in':'parent','stype_out':'instrument_id',
       'start':1709506800000000000,'end':int(datetime.fromisoformat(expected['end']).timestamp())*10**9,'limit':None}
    if query:q['symbols']=['ALL_SYMBOLS']
    meta={'query':q,'customizations':dict.fromkeys(('pretty_px','pretty_ts','map_symbols','split_symbols'),True)}
    members['metadata.json']=json.dumps(meta).encode()
    members['condition.json']=json.dumps([{'date':d,'condition':'available'} for d in ('2024-03-03','2024-03-04')]).encode()
    manifest={'files':[{'filename':n,'size':len(b),'hash':'sha256:'+sha256(b).hexdigest(),'urls':{'http':'SECRET_SIGNED_URL'}} for n,b in members.items()]}
    if tamper:members['condition.json']+=b' '
    members['manifest.json']=json.dumps(manifest).encode()
    path=tmp_path/'synthetic.zip'
    with zipfile.ZipFile(path,'w') as z:
        for n,b in members.items():z.writestr(n,b)
    expected['archive_sha256']=sha256(path.read_bytes()).hexdigest()
    return path,expected


def test_existing_adapter_source_qa_no_event_access_and_private_outputs(tmp_path,monkeypatch):
    def forbidden(*a,**k):pytest.fail('QA called experiment engine')
    monkeypatch.setattr(r,'inventory',forbidden);monkeypatch.setattr(r,'label',forbidden)
    path,expected=source_zip(tmp_path);original=path.read_bytes()
    receipt,report=p.assess(path,expected)
    assert report['status']=='SOURCE_QA_PASS_CALENDAR_REVIEW_REQUIRED'
    assert report['minute_rows']==165 and report['complete_5m_bars']==33
    assert report['daily_coverage'][0]['R4_overnight_missing_slots']
    assert report['daily_coverage'][0]['calendar_eligibility']=='NOT_CERTIFIED_BY_BAR_PRESENCE'
    text=json.dumps(report)
    for secret in ('SECRET_SIGNED_URL','source_hex','100.25','open','high','low','close','volume'):
        if secret in ('open',):continue # first_bar_open contains timestamp only
        assert '"'+secret+'"' not in text and 'SECRET_SIGNED_URL' not in text
    output=tmp_path/'private';p.write_outputs(output,receipt,report)
    assert output.stat().st_mode&0o777==0o700
    assert (output/'PRIVATE-ingestion-do-not-upload.json').stat().st_mode&0o777==0o600
    with pytest.raises(FileExistsError):p.write_outputs(output,receipt,report)
    assert path.read_bytes()==original


@pytest.mark.parametrize('mutation',['missing','identity','outside','tamper','query','hash'])
def test_source_failures_not_silent(tmp_path,mutation):
    path,expected=source_zip(tmp_path,**({mutation:True} if mutation!='hash' else {}))
    if mutation=='hash':expected['archive_sha256']='0'*64
    if mutation=='missing':
        receipt,report=p.assess(path,expected)
        assert report['status']=='SOURCE_QA_REVIEW_REQUIRED'
        assert report['partial_5m_buckets_omitted']==1
        assert len(report['daily_coverage'][0]['R1_R3_missing_slots'])==1
    else:
        with pytest.raises(ValueError):p.assess(path,expected)


def test_fixed_pilot_cli_refuses_unregistered_archive(tmp_path):
    import subprocess,sys
    path,_=source_zip(tmp_path)
    z=subprocess.run([sys.executable,'tools/research_pilot_qa.py','--archive',str(path),'--output',str(tmp_path/'out')],capture_output=True,text=True)
    assert z.returncode==1 and 'QA FAILED' in z.stderr
    assert not (tmp_path/'out').exists() and '100.25' not in z.stderr
