import sys,unittest
from pathlib import Path
from datetime import datetime,timedelta,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from research import ranges,attach,coverage,response,quantile
from drivers import iso
NOW=datetime(2026,12,13,tzinfo=timezone.utc)
G='400-500km/95-110deg'
def fixture(n=24):
    rows=[]
    for day in range(n):
        t=NOW-timedelta(days=day+2)
        for j in range(5):
            rows.append(dict(id=str(j),group=G,horizon=24,model_version='v2.0',issued_at=iso(t-timedelta(days=1)),target=iso(t),epoch_end=iso(t),available_at=iso(t+timedelta(hours=1)),duration_h=24,base=100,obs=100+day,emp=120,ai=130,emp_available=False,ai_available=False))
    return rows
class ResearchTests(unittest.TestCase):
    def test_quantile(self):self.assertAlmostEqual(quantile([0,10],.1),1)
    def test_ranges(self):
        r=ranges(fixture(),NOW);self.assertEqual(set(r),{G+'|24|base'});q=r[G+'|24|base'];self.assertEqual(q['n_days'],24);self.assertEqual(q['n_objects'],5);self.assertAlmostEqual(q['lo_m'],2.3);self.assertAlmostEqual(q['hi_m'],20.7)
    def test_insufficient_and_future(self):
        self.assertEqual(ranges(fixture(19),NOW),{});rs=fixture();rs=[dict(x,available_at=iso(NOW+timedelta(hours=1))) for x in rs];self.assertEqual(ranges(rs,NOW),{})
    def test_overlap(self):
        r=fixture();self.assertEqual(ranges(r+r,NOW),ranges(r,NOW))
    def test_attach_and_coverage(self):
        p=[dict(group=G,horizon=24,base=100,emp=120,ai=130)];attach(p,ranges(fixture(),NOW));self.assertEqual(p[0]['intervals'],{'base':[102.3,120.7]});rs=[dict(r,intervals={'base':[90,200]}) for r in fixture()];self.assertEqual(coverage(rs)[G+'|24|base']['coverage_pct'],100)
    def test_lag(self):
        days=[NOW-timedelta(days=40-i) for i in range(40)];weather={'observed_kp':{iso(d-timedelta(hours=3*j)):i%10 for i,d in enumerate(days) for j in range(1,9)}};actual=[dict(day=d.date().isoformat(),group=G,n=5,loss_m_per_day=(i%10)*10) for i,d in enumerate(days)];r=response(actual,weather,NOW)[G];self.assertEqual(r['lags'][0]['n'],37);self.assertEqual(r['lags'][0]['r'],1);self.assertIsNone(response(actual[:10],weather,NOW)[G]['lags'][0]['r'])
