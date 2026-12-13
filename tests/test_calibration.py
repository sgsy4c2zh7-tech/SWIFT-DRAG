import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from datetime import datetime,timedelta,timezone
from calibration import fit,apply,object_holdout
from drivers import iso
from debris import group
NOW=datetime(2026,12,13,tzinfo=timezone.utc)
G=group(400,98)
class CalibrationTests(unittest.TestCase):
 def fixture(self,test_ratio=2):
  tr=[str(i) for i in range(100) if not object_holdout(str(i))][:5];te=[str(i) for i in range(100) if object_holdout(str(i))][:2]
  def r(i,d,ratio):
   start=NOW-timedelta(days=d);end=start+timedelta(days=3)
   return {'id':i,'group':G,'horizon':72,'issued_at':iso(start),'target':iso(end),'available_at':iso(end),'base':100.,'quiet':80.,'obs':100.*ratio,'kp':2}
  return [r(i,d,2) for i in tr for d in range(50,42,-1)]+[r(i,d,test_ratio) for i in te for d in range(15,5,-1)]
 def test_empty(self):self.assertEqual(fit([],NOW)[:2],({},None))
 def test_gate(self):
  # Provide sufficient late holdout issuance rows for the 75th percentile cut.
  r=self.fixture();f,_,m=fit(r,NOW);self.assertEqual(f[G],2);self.assertTrue(m['group_skill'][G]['emp_accepted'])
 def test_reject(self):self.assertEqual(fit(self.fixture(1),NOW)[0],{})
 def test_signed_holdout(self):self.assertEqual(fit(self.fixture(-1),NOW)[0],{})
 def test_same_multiplier(self):
  rows=[{'alt':400,'inc':98,'horizon':h,'loss_m':h*2,'quiet_m':h} for h in (24,48,72)]
  cs,fs=apply(rows,{G:2},lambda _:3);self.assertEqual(fs['400:98'],{'emp':2,'ai':3});self.assertTrue(all(r['ai']==r['base']*3 and r['emp']==r['base']*2 for r in cs))
 def test_partial_fallback(self):
  cs,fs=apply([{'alt':400,'inc':98,'horizon':24,'loss_m':1,'quiet_m':1}],{G:2},lambda _:3);self.assertFalse(cs[0]['ai_available']);self.assertFalse(cs[0]['emp_available']);self.assertEqual(cs[0]['ai'],1)
 def test_ai_acceptance_fixture(self):
  tr=[str(i) for i in range(100) if not object_holdout(str(i))][:10];te=[str(i) for i in range(100) if object_holdout(str(i))][:6]
  def r(i,d):
   start=NOW-timedelta(days=d);end=start+timedelta(days=3);base=100. if (int(i)+d)%2 else 1000.
   return {'id':i,'group':G,'horizon':72,'issued_at':iso(start),'target':iso(end),'available_at':iso(end),'base':base,'quiet':base*.8,'obs':base*(.5 if base==100 else 3),'kp':2}
  rs=[r(i,d) for i in tr for d in range(100,75,-1)]+[r(i,d) for i in te for d in range(40,10,-1)]
  f,ai,m=fit(rs,NOW);self.assertEqual(m['status'],'ACCEPTED_RESEARCH');self.assertIsNotNone(ai);self.assertGreater(ai({'group':G,'base':1000.,'quiet':800.}),2)
