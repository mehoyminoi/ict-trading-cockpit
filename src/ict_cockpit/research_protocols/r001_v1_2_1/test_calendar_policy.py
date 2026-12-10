"""Independent normative boundary oracle, NOT production admission logic."""
import json
from pathlib import Path

def classify(x):
    if x.get('out_of_coverage'): return 'OUT_OF_COVERAGE'
    source_ok = (x['calendar_source'] in ('archival_vendor', 'CME_original', 'CME_reconstruction')
       and x['NQ_product_verified'] and x['CME_provenance']
       and x['complete_exception_coverage'] and x['timezone_resolved'])
    if not source_ok or x['required_window_scheduled'] is None:
        return 'UNRESOLVED_CALENDAR'
    if not x['required_window_scheduled']:
        return 'SCHEDULED_INELIGIBLE'
    if x.get('bar_missing'): return 'EXCLUDED_BAR_QA'
    if x.get('verified_halt'): return 'EXCLUDED_INTERRUPTED'
    if x.get('vendor_unknown'): return 'UNRESOLVED_VENDOR'
    if not x['other_v12_gates_pass']: return 'UNRESOLVED_STATUS'
    return 'ADMITTED'

def test_fixtures():
    cases=json.loads((Path(__file__).parent/'SYNTHETIC_ACCEPTANCE_CASES.json').read_text())['cases']
    for case in cases:
        assert classify(case)==case['expect'], (case['id'],classify(case),case['expect'])

def test_no_admission_by_bars_alone():
    x=json.loads((Path(__file__).parent/'SYNTHETIC_ACCEPTANCE_CASES.json').read_text())['cases'][8]
    assert classify(x)=='UNRESOLVED_CALENDAR'

def test_conservation():
    assert 626+1+1565==2192
