"""Independent synthetic acceptance oracle only; not the production research engine."""
from datetime import date,timedelta
import calendar,json,pathlib,unittest
ROOT=pathlib.Path(__file__).parent

def third_friday(y,m):
 return next(date(y,m,d) for d in range(15,22) if date(y,m,d).weekday()==4)

def roll_monday(y,m):
 return third_friday(y,m)-timedelta(days=4)

def contract_for_ny_date(d):
 quarters=[(y,m,c) for y in (d.year-1,d.year,d.year+1) for m,c in ((3,'H'),(6,'M'),(9,'U'),(12,'Z'))]
 effective=[(roll_monday(y,m),y,c) for y,m,c in quarters if roll_monday(y,m)<=d]
 _,year,code=max(effective)
 newcode={'H':'M','M':'U','U':'Z','Z':'H'}[code]
 return f'NQ{newcode}{(year+1 if code=="Z" else year)%100:02d}'

def classify(x):
 if x['calendar']=='out_of_coverage': return 'OUT_OF_COVERAGE'
 if x['calendar']=='weekend': return 'WEEKEND'
 if x['calendar'] in ('short_window','closed'): return 'SCHEDULED_INELIGIBLE'
 if x['calendar']=='unknown': return 'UNRESOLVED_CALENDAR'
 if not x['contract_defined']: return 'UNRESOLVED_CONTRACT'
 if not x['bars_complete']: return 'EXCLUDED_BAR_QA'
 if x['interruption_overlap'] or x['status']=='N': return 'EXCLUDED_INTERRUPTED'
 if x['status']=='unknown': return 'UNRESOLVED_STATUS'
 if x['source_corrupt'] or x['vendor']=='missing': return 'EXCLUDED_SOURCE'
 if x['vendor'] in ('degraded','unknown','pending'): return 'UNRESOLVED_VENDOR'
 if not x['inherited_verified']: return 'UNRESOLVED_INHERITED_STATE'
 return 'ADMITTED'

class Acceptance(unittest.TestCase):
 def test_all_sample_cases(self):
  cases=json.loads((ROOT/'SYNTHETIC_ACCEPTANCE_CASES.json').read_text())
  for item in cases:
   with self.subTest(item['id']):self.assertEqual(classify(item['input']),item['expected_primary_status'])
 def test_calendar_reference(self):
  entries=json.loads((ROOT/'ROLL_CALENDAR_2020_2025.json').read_text())
  self.assertEqual(len(entries),24)
  for e in entries:
   d=date.fromisoformat(e['roll_monday']);prev=d-timedelta(days=1)
   self.assertEqual(contract_for_ny_date(d),e['new_lead_contract'])
   self.assertNotEqual(contract_for_ny_date(prev),e['new_lead_contract'])
 def test_specific_boundaries(self):
  self.assertEqual(contract_for_ny_date(date(2025,3,14)),'NQH25')
  self.assertEqual(contract_for_ny_date(date(2025,3,17)),'NQM25')
  self.assertEqual(contract_for_ny_date(date(2021,2,15)),'NQH21')
 def test_schema_and_cases(self):
  spec=json.loads((ROOT/'R001_SAMPLE_ADMISSION_v1.2.json').read_text())
  self.assertEqual(spec['window']['required_bar_count'],33)
  self.assertEqual(spec['admission']['policy'],'all_independent_gates_pass')
  self.assertFalse(spec['contract']['intrawindow_splice'])

if __name__=='__main__':unittest.main()
