import json,math,pathlib,unittest
import stat_oracle as o
P=pathlib.Path(__file__).parent
class TestSyntheticSpec(unittest.TestCase):
 def test_all_cases(self):
  cases=json.loads((P/'STAT_ACCEPTANCE_CASES.json').read_text())['cases']
  for c in cases:
   with self.subTest(c['id']):
    fn=c['function']
    if fn=='centered_p': self.assertAlmostEqual(o.centered_p(c['T'],c['boot']),c['expected'])
    elif fn=='basic_CI':
     for x,y in zip(o.basic_ci(c['T'],c['boot']),c['expected_basic']): self.assertAlmostEqual(x,y)
    elif fn=='vol_norm': self.assertEqual(o.vol_norm(c['signed_ticks'],c['pre_a_tr_ticks']),c['expected'])
    elif fn=='r1_dep_flags':self.assertEqual(o.dep_flags(c['cases']),(c['expected_reuse'],c['expected_overlap']))
    elif fn=='support':self.assertEqual(o.support(c['N'],c['informative_chunks'],c['informative_days']),c['expected'])
    elif fn=='holm_one_eligible':self.assertAlmostEqual(o.holm_one(c['p']),c['expected'])
    elif fn=='holm_two':
     for x,y in zip(o.holm_two(c['ps']),c['expected']):self.assertAlmostEqual(x,y)
    elif fn=='r3_day_mean':self.assertAlmostEqual(o.r3_day_mean(c['values']),c['expected'])
    elif fn=='component_diag':
     d=o.donor_component_diagnostics(c['cases'])
     self.assertEqual(d['components'],c['expected_components'])
     self.assertAlmostEqual(d['largest_case_fraction'],c['expected_largest_case_fraction'])
    elif fn=='inference_discordant':self.assertEqual(o.inference_discordant(c['p'],*c['ci']),c['expected'])
    else:self.fail(f'Unexpected test function {fn}')
 def test_secondary_zero_is_missing_not_zero(self):
  self.assertIsNone(o.vol_norm(10,[0]*12))
 def test_nominal_significance_is_not_supported_by_oracle(self):
  self.assertFalse(hasattr(o,'claim_edge'))
if __name__=='__main__':unittest.main()
