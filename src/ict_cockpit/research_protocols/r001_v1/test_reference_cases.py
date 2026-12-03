"""Independent tiny oracle for freeze boundary fixtures; NOT a production experiment engine."""
import json
import unittest
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

CASES = json.loads((Path(__file__).with_name('REFERENCE_CASES.json')).read_text())
NY = ZoneInfo('America/New_York')
TICK = 0.25

def on_grid(x):
    return abs(x/TICK - round(x/TICK)) < 1e-9

def pattern(a,c):
    if not all(on_grid(x) for x in (a['h'],a['l'],c['h'],c['l'])):
        raise ValueError('off_tick_grid')
    if c['l']-a['h'] >= TICK-1e-9:
        return {'side':'bull','gap_ticks':round((c['l']-a['h'])/TICK)}
    if a['l']-c['h'] >= TICK-1e-9:
        return {'side':'bear','gap_ticks':round((a['l']-c['h'])/TICK)}
    return None

def eligible_formation(c_open,c_close):
    op=datetime.fromisoformat(c_open)
    end=datetime.fromisoformat(c_close)
    assert end-op==timedelta(minutes=5)
    op=end.astimezone(NY)
    assert op.utcoffset() == end.utcoffset() # fixture dates do not cross DST boundaries
    return (op.hour==10 and op.minute in range(5,60,5))

def signed_ticks(side,c,future):
    return round((1 if side=='bull' else -1)*(future-c)/TICK)

def online_first_second(hhmm):
    es=[x for x in sorted(hhmm) if '10:05' <=x<='10:55']
    return (es[0] if es else None,es[1] if len(es)>1 else None)

class FreezeFixtureTests(unittest.TestCase):
    def test_patterns(self):
        for case in CASES['pattern_cases']:
            with self.subTest(case=case['id']):
                if 'expect_error' in case:
                    with self.assertRaisesRegex(ValueError,case['expect_error']):pattern(case['A'],case['C'])
                else:self.assertEqual(pattern(case['A'],case['C']),case['expect'])
    def test_timeboundaries(self):
        for case in CASES['formation_cases']:
            with self.subTest(case=case['id']):
                self.assertEqual(eligible_formation(case['C_open_ny'],case['C_close_ny']),case['eligible'])
    def test_outcomes(self):
        for case in CASES['outcome_cases']:
            with self.subTest(case=case['id']):
                self.assertEqual(signed_ticks(case['side'],case['C_close'],case['future_15m_close']),case['signed_ticks'])
    def test_online_policy(self):
        for case in CASES['policy_cases']:
            with self.subTest(case=case['id']):
                a,b=online_first_second(case['event_times'])
                self.assertEqual((a,b),(case['first'],case['second']))
                if not case['event_times']:
                    self.assertEqual(case['calendar_day_signed_ticks'],0)

if __name__=='__main__':unittest.main()
