"""Synthetic receipt boundaries; no real calendar is certified here."""
import copy
import importlib.util
import json
import pytest
from ict_cockpit.analysis import research_source_readiness as q, research as r
from test_research_admission import calendar_record


def seal(x):
    x['independent_review']['receipt_sha256']=r.digest({k:v for k,v in x.items() if k!='independent_review'})
    return x


def receipt():
    fields=('provider product_name artifact_id artifact_version_asof license_terms_or_permission '
      'source_url_or_correspondence root_mapping_evidence contract_applicability collection_method '
      'primary_exchange_source_class correction_policy unscheduled_change_handling completeness_statement '
      'interval_semantics trade_date_alignment').split()
    x={k:'Synthetic documented '+k for k in fields}
    x.update(source_class='archival_vendor_product_specific_exchange_provenance',exchange='CME',platform='Globex',root='NQ',
      retrieved_at_utc='2026-12-07T00:00:00Z',last_update='2026-12-06T00:00:00Z',
      normalized_entries_sha256='b'*64,known_limitations=[],documented_exceptions=['2025-01-09'],scope_gaps=[],sha256='a'*64,
      iana_zone='America/New_York',resolution_seconds=60,coverage_start='2025-01-09',coverage_end='2025-01-10',
      calendar_dates=['2025-01-09','2025-01-10'],independent_review=dict(reviewer='synthetic independent reviewer',
        reviewed_at='2026-12-07T00:00:00Z',normalization_verified=True,artifact_sha256='a'*64,artifact_hash_verified=True,
        checks={k:dict(verified=True,evidence='Synthetic documentary reference') for k in q.calendar_policy()['primary_policy']['archival_vendor_requirements']},
        audit=dict(selected_before_outcomes=True,preselected_dates=['2025-01-09'],results={'2025-01-09':dict(match=True,primary_CME_reference='synthetic dated SER')}),conflict_dates=[]))
    return seal(x)


def registry(x=None, day='2025-01-09'):
    c=calendar_record('complete_session',day+'T08:00:00-05:00',day+'T12:00:00-05:00')
    c['entries'][0]['date']=day
    x=receipt() if x is None else x
    x['normalized_entries_sha256']=r.digest(c['entries']);seal(x)
    c['sources']['s']={'receipt':x}
    return c


def test_verified_receipt_and_unchanged_direct_cme_closure():
    assert q.calendar_evidence(registry(),'2025-01-09')['calendar']=='full'
    assert q.calendar_evidence(calendar_record(),'2025-01-09')['calendar']=='short_window'


@pytest.mark.parametrize('field',list(receipt()))
def test_missing_field_fails_closed(field):
    x=receipt();x.pop(field)
    if field!='independent_review':seal(x)
    assert q.calendar_source_receipt(x,'2025-01-09')['decision']!='PASS'


@pytest.mark.parametrize('field',list(q.calendar_policy()['primary_policy']['archival_vendor_requirements']))
def test_each_normative_class_requires_independent_documentation(field):
    x=receipt();x['independent_review']['checks'].pop(field)
    assert q.calendar_source_receipt(x,'2025-01-09')['decision']=='UNKNOWN'


def test_conflict_gap_and_outside_range():
    x=receipt();x['independent_review']['conflict_dates']=['2025-01-09']
    result=q.calendar_evidence(registry(x),'2025-01-09')
    assert result['calendar']=='unknown' and result['evidence']['source_validation']['decision']=='FAIL'
    x=receipt();x['scope_gaps']=['2025-01-09'];seal(x)
    assert q.calendar_evidence(registry(x),'2025-01-09')['calendar']=='unknown'
    assert q.calendar_evidence(registry(day='2025-01-11'),'2025-01-11')['calendar']=='out_of_coverage'


def test_review_binding_and_dst_offset():
    x=receipt();x['artifact_version_asof']='new unchecked revision'
    assert q.calendar_source_receipt(x,'2025-01-09')['decision']=='UNKNOWN'
    c=registry();c['entries'][0]['start']='2025-01-09T08:00:00-04:00'
    x=c['sources']['s']['receipt'];x['normalized_entries_sha256']=r.digest(c['entries']);seal(x)
    assert q.calendar_evidence(c,'2025-01-09')['calendar']=='unknown'


def test_audit_conflict_cannot_be_omitted():
    x=receipt();x['independent_review']['audit']['results']={}
    assert q.calendar_source_receipt(x,'2025-01-09')['decision']=='UNKNOWN'


def test_supplied_oracle_and_production_gates():
    spec=importlib.util.spec_from_file_location('calendar_oracle',q.CALENDAR_PROTOCOL_DIR/'test_calendar_policy.py')
    oracle=importlib.util.module_from_spec(spec);spec.loader.exec_module(oracle)
    oracle.test_fixtures();oracle.test_no_admission_by_bars_alone();oracle.test_conservation()
    cases=json.loads((q.CALENDAR_PROTOCOL_DIR/'SYNTHETIC_ACCEPTANCE_CASES.json').read_bytes())['cases']
    for case in cases:
        x=receipt();checks=x['independent_review']['checks']
        if not case['NQ_product_verified']:x['root']='ES'
        if not case['CME_provenance']:checks['evidence_chain']['verified']=False
        if not case['complete_exception_coverage']:checks['revision_handling']['verified']=False
        if not case['timezone_resolved']:checks['time_fields']['verified']=False
        if case['calendar_source']=='none':x['source_class']='none'
        seal(x)
        c=registry(x,day='2025-01-11' if case.get('out_of_coverage') else '2025-01-09')
        if case['required_window_scheduled'] is False:
            c['entries'][0]['kind']='nontrading_interval'
            x['normalized_entries_sha256']=r.digest(c['entries']);seal(x)
        calendar=q.calendar_evidence(c,c['entries'][0]['date'])['calendar']
        gates=dict(calendar=calendar,contract_defined=True,bars_complete=not case.get('bar_missing',False),
          status='N' if case.get('verified_halt') else 'Y',interruption_overlap=case.get('verified_halt',False),
          vendor='unknown' if case.get('vendor_unknown') else 'available',inherited_verified=True,source_corrupt=False)
        assert q.admission_classify(gates)['primary_status']==oracle.classify(case)==case['expect'],case['id']


def test_normalized_interval_cannot_change_after_review():
    c=registry();c['entries'][0]['start']='2025-01-09T10:00:00-05:00'
    result=q.calendar_evidence(c,'2025-01-09')
    assert result['calendar']=='unknown'
    assert 'normalized_entries_binding' in result['evidence']['source_validation']['problems']
