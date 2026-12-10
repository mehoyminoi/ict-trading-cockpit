import copy,json,subprocess,sys
from datetime import date,timedelta
from pathlib import Path
import pytest
from ict_cockpit.analysis import research_source_readiness as q, research as r
ROOT=Path(__file__).resolve().parents[1]


def manifest(first='2024-03-08',last='2024-03-12'):
    rows=[];day=date.fromisoformat(first)
    while str(day)<=last:
        gates=dict(calendar='weekend' if day.weekday()>=5 else 'unknown',contract_defined=True,
                   bars_complete=True,status='Y',interruption_overlap=False,vendor='available',inherited_verified=True,source_corrupt=False)
        rows.append(dict(date=str(day),contract=q.admission_contract(str(day)),gates=gates,
                         evidence={k:'synthetic' for k in ('definition','status','price_qa','inheritance')}))
        day+=timedelta(days=1)
    return q.admission_manifest(rows,{'fixture':'a'*64})


def test_conservation_all_strata_and_no_execution(monkeypatch):
    from ict_cockpit.analysis import research_r001
    def forbidden(*a,**k):raise AssertionError('Outcome owner called')
    for name in ('inventory','evaluate','label','make_result','prepare'):monkeypatch.setattr(research_r001,name,forbidden)
    m=manifest();original=copy.deepcopy(m);report=q.admission_audit(m)
    assert m==original and report==q.admission_audit(m)
    assert report['total_dates']==5 and report['admitted_dates']==0
    assert report['primary_counts']=={'UNRESOLVED_CALENDAR':3,'WEEKEND':2}
    assert report['outcomes']=='NOT_RUN' and report['execution_authorized'] is False
    for strata in report['strata'].values():
        assert sum(b['total_dates'] for b in strata.values())==5
        assert all(sum(b['primary_counts'].values())==b['total_dates'] for b in strata.values())
    assert report['days'][3]['strata']['roll_adjacency']=='ROLL_DAY'
    assert report['days'][3]['contract']=='NQM24'
    assert sum(x['date_count'] for x in report['chronological_status_spans'])==5
    assert q.verify_admission_audit(report,m)==report


def test_admission_not_zero_events_or_authorization():
    m=manifest('2024-03-11','2024-03-11');row=m['days'][0]
    row['gates']['calendar']='full';row['evidence']['calendar']='synthetic'
    m=q.admission_manifest(m['days'],m['source_hashes']);report=q.admission_audit(m)
    assert report['admitted_dates']==1 and report['execution_authorized'] is False
    assert 'no_event' not in report and report['outcomes']=='NOT_RUN'


def test_secondary_reasons_changes_and_provenance_only():
    a=manifest();b=copy.deepcopy(a)
    b['days'][0]['gates']['vendor']='degraded'
    b['days'][1]['evidence']['status']='new receipt'
    b=q.admission_manifest(b['days'],b['source_hashes'])
    result=q.admission_audit(b,a);c=result['comparison']
    assert c['scope_equal'] and len(c['changed_common_dates'])==2
    assert c['changed_common_dates'][0]['added_reasons']==['UNRESOLVED_VENDOR']
    assert c['changed_common_dates'][1]['changed_fields']==['evidence']
    assert sum(x['dates'] for x in c['transitions'])==5
    assert result['primary_counts']==q.admission_audit(a)['primary_counts']
    b=q.admission_manifest(a['days'],{'fixture':'b'*64})
    c=q.admission_audit(b,a)['comparison']
    assert c['source_receipts_changed'] and c['changed_common_dates']==[]


def test_narrowed_and_disjoint_extents_remain_visible():
    c=q.admission_audit(manifest('2024-03-11','2024-03-13'),manifest())['comparison']
    assert c['added_dates']==['2024-03-13'] and len(c['removed_dates'])==3 and c['common_dates']==2
    assert not c['scope_equal']
    c=q.admission_audit(manifest('2025-01-02','2025-01-03'),manifest())['comparison']
    assert c['common_dates']==0 and len(c['added_dates'])==2 and len(c['removed_dates'])==5


def test_warning_and_source_labels_are_honest():
    m=manifest('2024-03-11','2024-03-13');a,b,c=m['days']
    a['condition_scope']={'required_window_flags':True,'outside_window_date_flags':{'x':'degraded'}}
    b['condition_scope']={'required_window_flags':False,'outside_window_date_flags':{'x':'degraded'}}
    c['condition_scope']={'required_window_flags':False,'outside_window_date_flags':{}}
    a['gates']['status']='unknown';a['gates']['calendar']='short_window'
    a['evidence']['calendar']={'entry':{'source_id':'synthetic SER'},'source':{}}
    m=q.admission_manifest(m['days'],m['source_hashes']);x=q.admission_audit(m)
    assert set(x['strata']['vendor_quality_warning'])=={'REQUIRED_DATE','PRIOR_DATE_ONLY','NONE_REPORTED'}
    assert x['days'][0]['strata']['shortened_session']=='WINDOW_INSUFFICIENT'
    assert x['days'][1]['strata']['shortened_session']=='NOT_ESTABLISHED'
    assert x['days'][0]['strata']['calendar_source']=='synthetic SER'


@pytest.mark.parametrize('field',['counts','manifest_sha256','total_dates','days'])
def test_tampered_manifest_rejected(field):
    m=manifest();m[field]=None
    with pytest.raises((ValueError,TypeError,KeyError)):q.admission_audit(m)


def test_report_tamper_or_wrong_baseline_rejected():
    a=manifest();b=manifest('2024-03-11','2024-03-12');report=q.admission_audit(b,a)
    with pytest.raises(ValueError):q.verify_admission_audit(report,b)
    report['execution_authorized']=True
    with pytest.raises(ValueError):q.verify_admission_audit(report,b,a)


def cli(*args):
    return subprocess.run([sys.executable,'-S',str(ROOT/'tools/research_admission_audit.py'),*map(str,args)],capture_output=True,text=True)


def test_offline_cli_roundtrip_preserves_inputs_and_output(tmp_path):
    source=tmp_path/'admission.json';source.write_text(json.dumps(manifest()));original=source.read_bytes()
    target=tmp_path/'report.json'
    x=cli('--manifest',source,'--baseline',source,'--output',target)
    assert x.returncode==0,x.stderr
    result=json.loads(x.stdout);assert result['status']=='AUDIT_COMPLETE' and not result['execution_authorized']
    saved=target.read_bytes()
    assert cli('--manifest',source,'--baseline',source,'--verify',target).returncode==0
    assert cli('--manifest',source,'--output',target).returncode==2
    assert target.read_bytes()==saved and source.read_bytes()==original
    target.unlink();target.symlink_to(source)
    assert cli('--manifest',source,'--output',target).returncode==2 and source.read_bytes()==original


def test_cli_duplicate_keys_and_nonfinite_are_rejected(tmp_path):
    p=tmp_path/'bad.json';target=tmp_path/'report.json'
    for body in ('{"days":[],"days":[]}','{"value":NaN}'):
        p.write_text(body);x=cli('--manifest',p,'--output',target)
        assert x.returncode==2 and not target.exists()
