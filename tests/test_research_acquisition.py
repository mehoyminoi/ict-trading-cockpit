"""Acquisition behavior with a fake provider. No credentials or network."""
import copy,fcntl,io,json,subprocess,sys
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import pytest
from ict_cockpit.analysis import research_acquisition as a
from ict_cockpit.analysis.research_databento_http import DatabentoHTTP,NoRedirect

class Fake:
 def __init__(self):self.calls=[];self.price='0.01';self.sent={};self.fail_schema=None;self.fail_download=False;self.downloads=0;self.actual=None
 def ranges(self,dataset):
  self.calls.append('ranges');return {'schema':{k:dict(start='2010-01-01T00:00:00Z',end='2026-01-01T00:00:00Z') for k in a.SCHEMAS}}
 def cost(self,j):self.calls.append('cost');return self.price
 def submit(self,j):
  self.calls.append('submit');ident='GLBX-20261207-'+str(len(self.sent)+1);self.sent[ident]=dict(j,id=ident,state='done',cost_usd=self.actual,ts_received=a.now().isoformat())
  if j['schema']==self.fail_schema:raise TimeoutError('SECRET_TOKEN')
  return dict(id=ident,cost_usd=self.actual)
 def details(self,ident):self.calls.append('details');return copy.deepcopy(self.sent[ident])
 def bodies(self,ident):
  j=self.sent[ident];q={k:j[k] for k in ('dataset','schema','symbols','stype_in','stype_out')};q.update(start=int(a.r.instant(j['start']).timestamp())*10**9,end=int(a.r.instant(j['end']).timestamp())*10**9,limit=None)
  return {'metadata.json':json.dumps({'query':q,'customizations':a.OPTIONS}).encode(),'condition.json':b'[]','source.csv':b'synthetic only\n'}
 def files(self,ident):
  return [dict(filename=n,size=len(b),hash='sha256:'+sha256(b).hexdigest(),urls={'https':f'https://api.databento.com/v0/batch/download/team/{ident}/{n}'}) for n,b in self.bodies(ident).items()]
 def download(self,url,path,size):
  self.downloads+=1
  if self.fail_download:Path(path).write_bytes(b'partial');raise ValueError('Interrupted')
  ident,name=url.split('/')[-2:];Path(path).write_bytes(self.bodies(ident)[name])


def setup(tmp_path,cap='1'):
 p=a.plan('2024-03-03T23:00:00Z','2024-03-08T16:30:00Z','Synthetic test only');w=tmp_path/'workspace';a.initialize(w,p);f=Fake();q=a.record_quote(w,f);a.approve(w,q,cap,'synthetic tester',True);return w,p,f,q


def test_three_jobs_one_approval_repeat_safe_and_download(tmp_path):
 w,p,f,q=setup(tmp_path);s=a.submit(w,f);assert len(f.sent)==3
 assert a.submit(w,f)==s and f.calls.count('submit')==3
 s=a.acquire_files(w,f);assert all(j['phase']=='DOWNLOADED' for j in s['jobs'].values())
 assert f.downloads==9
 a.acquire_files(w,f);assert f.downloads==9
 assert all((w/j['job_id']/'acquisition-receipt.json').exists() for j in s['jobs'].values())
 assert 'https://' not in (w/'state.json').read_text()


def test_ambiguous_submission_never_retried_and_reconciles(tmp_path):
 w,p,f,q=setup(tmp_path);f.fail_schema='definition'
 with pytest.raises(ValueError,match='uncertain'):a.submit(w,f)
 assert len(f.sent)==2
 with pytest.raises(ValueError,match='Uncertain'):a.submit(w,f)
 assert len(f.sent)==2
 a.reconcile(w,f,'definition',list(f.sent)[-1]);f.fail_schema=None;a.submit(w,f);assert len(f.sent)==3


def test_bad_job_reconciliation_rejected(tmp_path):
 w,p,f,q=setup(tmp_path);f.fail_schema='definition'
 with pytest.raises(ValueError):a.submit(w,f)
 with pytest.raises(ValueError):a.reconcile(w,f,'definition',list(f.sent)[0])
 assert a.read_json((w/'state.json').read_bytes())['jobs']['definition']['phase']=='ATTEMPTING'


@pytest.mark.parametrize('mutation',['cost_rise','expired','tampered_quote','wrong_plan','no_approval','no_ack','under_cap','state_tamper'])
def test_authority_fail_closed(tmp_path,mutation,monkeypatch):
 w,p,f,q=setup(tmp_path)
 if mutation=='cost_rise':f.price='100'
 if mutation=='expired':monkeypatch.setattr(a,'now',lambda:a.r.instant(q['expires_at'])+timedelta(seconds=1))
 if mutation in ('tampered_quote','wrong_plan'):
  app=a.read_json((w/'approval.json').read_bytes());app['quote']['total_estimated_usd']='0';a.save(w/'approval.json',app)
 if mutation=='no_approval':(w/'approval.json').unlink()
 if mutation=='state_tamper':
  s=a.read_json((w/'state.json').read_bytes());s['jobs']['status']['phase']='SUBMITTED';(w/'state.json').write_text(json.dumps(s))
 if mutation in ('no_ack','under_cap'):
  with pytest.raises(ValueError):a.approve(w,q,'0' if mutation=='under_cap' else '1','operator',mutation!='no_ack')
 else:
  with pytest.raises((ValueError,FileNotFoundError)):a.submit(w,f)
 assert not f.sent


def test_approval_can_be_renewed_without_erasing_history(tmp_path):
 w,p,f,q=setup(tmp_path);old=list(w.glob('approval-*.json'));a.approve(w,q,'2','second deliberate approval',True)
 assert len(list(w.glob('approval-*.json')))==2 and old[0].exists()


def test_immediate_actual_overrun_stops_remaining_jobs(tmp_path):
 w,p,f,q=setup(tmp_path);f.actual='2'
 with pytest.raises(ValueError,match='Known costs'):a.submit(w,f)
 assert len(f.sent)==1


def test_lock_blocks_parallel_purchase(tmp_path):
 w,p,f,q=setup(tmp_path)
 with a.locked(w):
  with pytest.raises(ValueError,match='Another'):a.submit(w,f)
 assert not f.sent


def test_partial_download_resumes_without_purchase(tmp_path):
 w,p,f,q=setup(tmp_path);a.submit(w,f);f.fail_download=True
 with pytest.raises(ValueError):a.acquire_files(w,f)
 f.fail_download=False;a.acquire_files(w,f);assert len(f.sent)==3


@pytest.mark.parametrize('bad',['path','checksum','duplicate','expired','metadata','existing_corrupt'])
def test_download_fail_closed(tmp_path,bad):
 w,p,f,q=setup(tmp_path);s=a.submit(w,f);ident=s['jobs']['ohlcv-1m']['job_id']
 original=f.files
 if bad=='expired':f.sent[ident]['state']='expired'
 elif bad=='metadata':
  orig=f.bodies
  def bodies(i):
   d=orig(i);x=json.loads(d['metadata.json']);x['query']['symbols']=['ES.FUT'];d['metadata.json']=json.dumps(x).encode();return d
  f.bodies=bodies
 elif bad=='existing_corrupt':
  folder=w/ident;folder.mkdir();(folder/'metadata.json').write_text('corrupt')
 else:
  def files(i):
   out=original(i)
   if bad=='path':out[0]['filename']='../outside'
   if bad=='checksum':out[0]['hash']='sha256:'+'0'*64
   if bad=='duplicate':out.append(out[0])
   return out
  f.files=files
 with pytest.raises(ValueError):a.acquire_files(w,f)
 assert len(f.sent)==3


@pytest.mark.parametrize('start,end',[('2026-01-01T00:00:00Z','2026-01-02T00:00:00Z'),('2024-03-03T23:01:00Z','2024-03-08T16:30:00Z'),('2024-03-03T23:00:00','2024-03-08T16:30:00Z')])
def test_unreviewed_ranges_rejected(start,end):
 with pytest.raises(ValueError):a.plan(start,end,'test')


def test_plan_padding_and_identity():
 p=a.plan('2024-03-03T23:00:00Z','2024-03-08T16:30:00Z','test')
 assert p['jobs'][1]['start']=='2024-03-03T00:00:00+00:00' and p['jobs'][1]['end']=='2024-03-09T00:00:00+00:00'
 assert p['jobs'][0]['end']=='2024-03-08T16:30:00+00:00'
 p['jobs'][1]['symbols']=['ES.FUT']
 with pytest.raises(ValueError):a.validate_plan(p)


def test_cli_network_and_purchase_flags_precede_credentials(tmp_path):
 tool=Path(__file__).resolve().parents[1]/'tools/research_acquire.py'
 for cmd,extras in [('quote',[]),('submit',['--allow-account-access'])]:
  run=subprocess.run([sys.executable,str(tool),cmd,'--workspace',str(tmp_path),*extras],capture_output=True,text=True,input='')
  assert run.returncode==2 and 'Explicit --' in run.stderr and 'API key' not in run.stderr


def test_transport_shape_and_secrets_not_logged():
 c=DatabentoHTTP('PRIVATE_KEY');calls=[]
 class Response(io.BytesIO):pass
 class Opener:
  def open(self,request,timeout):calls.append(request);return Response(b'0.01')
 c._opener=Opener();j=a.plan('2024-03-03T23:00:00Z','2024-03-08T16:30:00Z','test')['jobs'][0]
 assert c.cost(j)==.01
 assert calls[0].full_url=='https://hist.databento.com/v0/metadata.get_cost'
 assert calls[0].get_method()=='POST' and b'symbols=NQ.FUT' in calls[0].data
 assert 'PRIVATE_KEY' not in str(calls[0].data)
 with pytest.raises(ValueError):c._request('https://evil.example/secret')
 with pytest.raises(ValueError):NoRedirect().redirect_request(None,None,None,None,None,None)


def test_partial_schema_availability_cannot_be_silently_trimmed(tmp_path):
 w,p,f,q=setup(tmp_path)
 original=f.ranges
 def ranges(dataset):
  result=original(dataset);result['schema']['status']['start']='2025-01-01T00:00:00Z';return result
 f.ranges=ranges
 with pytest.raises(ValueError,match='does not cover'):a.record_quote(w,f)
 assert not f.sent


def test_source_package_preserves_exact_files_and_is_repeatable(tmp_path):
 import zipfile
 w,p,f,q=setup(tmp_path);s=a.submit(w,f);a.acquire_files(w,f)
 ident=s['jobs']['ohlcv-1m']['job_id'];archive=w/ident/'source-archive.zip';original=archive.read_bytes()
 with zipfile.ZipFile(archive) as z:
  for name,body in f.bodies(ident).items():assert z.read(name)==body
  manifest=json.loads(z.read('manifest.json'));assert manifest['origin'].startswith('Locally reconstructed')
  for item in manifest['files']:assert 'sha256:'+sha256(z.read(item['filename'])).hexdigest()==item['hash']
 a.acquire_files(w,f);assert archive.read_bytes()==original


def test_transport_submission_timeout_has_no_retry_and_no_secret_leak():
 from urllib.error import URLError
 c=DatabentoHTTP('SECRET_KEY');calls=[]
 class Broken:
  def open(self,request,timeout):calls.append(request);raise URLError('SECRET_KEY')
 c._opener=Broken()
 with pytest.raises(ValueError) as e:c.submit({'schema':'ohlcv-1m'})
 assert len(calls)==1 and 'SECRET_KEY' not in str(e.value)


def test_submission_receipt_written_before_provider_call(tmp_path):
 w,p,f,q=setup(tmp_path);original=f.submit
 def submit(j):
  s=a.read_json((w/'state.json').read_bytes());a.verify(s,'state_id')
  assert s['jobs'][j['schema']]['phase']=='ATTEMPTING'
  return original(j)
 f.submit=submit;a.submit(w,f)


@pytest.mark.parametrize('cost',['NaN','Infinity','-0.01',True])
def test_invalid_quotes_rejected(tmp_path,cost):
 w,p,f,q=setup(tmp_path);f.price=cost
 with pytest.raises(ValueError):a.record_quote(w,f)
 assert not f.sent


def test_provider_nanosecond_quote_preserves_receipt(tmp_path, monkeypatch):
    original = a.r.instant
    # Emulate Python 3.10's narrower fromisoformat fractional support.
    def legacy(value):
        import re
        if re.search(r"\.\d{7,}", value):
            raise ValueError('Python 3.10 cannot parse this fraction')
        return original(value)
    monkeypatch.setattr(a.r, 'instant', legacy)
    f = Fake()
    coverage = dict(start='2010-06-06T00:00:00.000000000Z', end='2026-01-01T00:00:00.123456789Z')
    f.ranges = lambda dataset: {'schema': {s: coverage for s in a.SCHEMAS}}
    p = a.plan('2019-12-31T23:00:00Z', '2025-12-31T16:30:00Z', 'Synthetic quote')
    w = tmp_path/'workspace'; a.initialize(w,p)
    q = a.record_quote(w,f)
    assert q['total_estimated_usd'] == '0.03'
    assert all(j['coverage'] == coverage for j in q['jobs'])
    assert all(j['phase'] == 'NEW' for j in a.read_json((w/'state.json').read_bytes())['jobs'].values())


def test_coverage_nanosecond_precision_and_timezone():
    base = a.coverage_instant_ns('2024-03-04T00:00:00Z')
    assert a.coverage_instant_ns('2024-03-04T00:00:00.000000001Z') == base+1
    assert a.coverage_instant_ns('2024-03-03T19:00:00.123456789-05:00') == base+123456789
    assert a.coverage_instant_ns('1969-12-31T23:59:59.999999999Z') == -1


@pytest.mark.parametrize('boundary', ['start', 'end'])
def test_coverage_one_nanosecond_short_rejected(boundary):
    f = Fake()
    p = a.plan('2024-03-03T23:00:00Z','2024-03-08T16:30:00Z','Synthetic')
    coverage = dict(start='2024-03-01T00:00:00Z', end='2024-03-10T00:00:00Z')
    coverage[boundary] = ('2024-03-03T23:00:00.000000001Z' if boundary == 'start' else '2024-03-08T16:29:59.999999999Z')
    f.ranges = lambda dataset: {'schema': {s: coverage for s in a.SCHEMAS}}
    with pytest.raises(ValueError,match='does not cover'): a.quote_plan(p,f)
    assert not f.calls


@pytest.mark.parametrize('value', [None, '', '2024-03-04T00:00:00', '2024-03-04T00:00:00.1234567890Z', '2024-03-04T00:00:00+00:60', '2024-02-30T00:00:00Z'])
def test_invalid_provider_coverage_rejected(value):
    with pytest.raises(ValueError): a.coverage_instant_ns(value)


def test_job_details_nanoseconds_exact():
    j = a.plan('2024-03-03T23:00:00Z','2024-03-08T16:30:00Z','Synthetic')['jobs'][0]
    detail = {**j, **a.OPTIONS}
    detail['start'] = j['start'].replace('+00:00', '.000000000Z')
    detail['end'] = j['end'].replace('+00:00', '.000000000Z')
    a.matches(detail,j)
    detail['end'] = j['end'].replace('+00:00', '.000000001Z')
    with pytest.raises(ValueError,match='interval mismatch'):a.matches(detail,j)
