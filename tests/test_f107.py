import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from datetime import datetime,timedelta,timezone
from drivers import forcing,iso,build,DURL,FURL,KURL
from f107 import update
NOW=datetime(2026,12,13,18,tzinfo=timezone.utc)
def day(t):return t.date().isoformat()
class Solar(unittest.TestCase):
 def fixture(self):
  w={'observed_kp':{iso(NOW-timedelta(hours=3*j)):2 for j in range(1,25)},'observed_flux':{day(NOW-timedelta(days=j)):[iso(NOW-timedelta(days=j)),100] for j in range(1,82)}}
  d={'daily_forecast':{day(NOW+timedelta(days=j)):{'f107':140,'ap':15} for j in range(45)},'predicted_kp':{iso(NOW+timedelta(hours=3*j)):3 for j in range(25)},'estimated_kp':{}}
  return w,d
 def test_centered(self):
  w,d=self.fixture();f=forcing(NOW,NOW,w,d);self.assertEqual(f['flux_days'],81);self.assertEqual(f['f107a_mode'],'centered_81d');self.assertAlmostEqual(f['f107a'],(40*100+41*140)/81);self.assertEqual(f['f107'],100)
 def test_corrected_input(self):
  w,d=self.fixture();d['daily_forecast'][day(NOW)].update(swift_f107=150,swift_mode='ACTIVE');f=forcing(NOW+timedelta(days=1),NOW,w,d);self.assertEqual(f['f107'],150);self.assertEqual(f['flux_mode'],'swift_corrected')
 def test_cold_start(self):
  w,d=self.fixture();p,a=update(NOW,w,d,[]);self.assertEqual(len(p['rows']),45);self.assertEqual(p['rows'][1]['swift'],140);self.assertEqual(len(a),1);self.assertEqual(p['verification'][0]['swift']['n'],0);self.assertIsNone(p['rows'][-1]['recurrence27']);_,a2=update(NOW+timedelta(hours=1),w,d,a);self.assertEqual(a,a2)
 def test_causal_gate(self):
  w,d=self.fixture();a=[]
  for j in range(2,27):
   t=NOW-timedelta(days=j);a.append({'issued_at':iso(t),'rows':[{'date':day(t+timedelta(days=1)),'lead':1,'noaa':90,'swift':90,'recurrence27':None}]})
  p,a=update(NOW,w,d,a);self.assertEqual(p['coefficients'][1]['status'],'ACTIVE');self.assertEqual(p['rows'][1]['swift'],150);self.assertEqual(p['verification'][0]['swift']['mae'],10)
 def test_missing(self):
  w,d=self.fixture();d['daily_forecast']={};p,a=update(NOW,w,d,[]);self.assertEqual(p['status'],'UNAVAILABLE');self.assertFalse(a)
 def test_schema(self):
  x={KURL:[],FURL:[],DURL:{'issued':iso(NOW),'data':[{'time':day(NOW),'metric':'f107','value':100}]}};d=build(NOW,x.__getitem__);self.assertEqual(d['daily_issued_at'],iso(NOW));self.assertEqual(d['daily_forecast'][day(NOW)]['f107'],100)
if __name__=='__main__':unittest.main()
