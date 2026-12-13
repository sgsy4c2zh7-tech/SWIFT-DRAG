import sys,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from model import forecast
from drivers import iso
from unittest.mock import patch
NOW=datetime(2026,12,13,18,tzinfo=timezone.utc)
def forcing(t,issue,archive,drivers,quiet=False):
    return {'aps':[4 if quiet else 48]*7,'mode':['fixture'],'flux_mode':'forecast','f107a_mode':'centered_81d','kp':5,'f107':110,'f107a':120,'flux_days':81,'center_observed_days':41,'center_forecast_days':40}
def calc(t,f,a,la,lo):return np.full((len(a),len(la),len(lo)),1e-12*(1 if f['aps'][0]==4 else 2))
class Timeline(unittest.TestCase):
    @patch('model.forcing',forcing)
    def test_exact_main_integral(self):
        x=forecast(NOW,{}, {},calc);tl=x['timeline'];self.assertEqual(len(tl['frames']),145);self.assertEqual(tl['frames'][0]['hour'],0)
        for r in x['rows']:
            a=tl['alts'].index(r['alt']);i=tl['incs'].index(r['inc']);f=tl['frames'][r['horizon']*2];self.assertAlmostEqual(f['loss_m'][a][i],r['loss_m'],delta=.001);self.assertAlmostEqual(f['quiet_m'][a][i],r['quiet_m'],delta=.001)
        a=tl['alts'].index(400);i=tl['incs'].index(51.6);self.assertAlmostEqual(tl['frames'][1]['loss_m'][a][i],tl['frames'][1]['rate_m_day'][a][i]/48,delta=.00001)
    def test_gap_never_resumes_integral(self):
        def missing(t,*args,**kw):return None if t==NOW+timedelta(hours=25) else forcing(t,*args,**kw)
        with patch('model.forcing',missing):x=forecast(NOW,{}, {},calc,step_minutes=30)
        self.assertEqual(x['status'],'PARTIAL');f=x['timeline']['frames'];self.assertEqual(f[50]['status'],'DRIVER_MISSING');self.assertIsNone(f[51]['loss_m']);self.assertIsNotNone(f[51]['rate_m_day']);self.assertEqual({r['horizon'] for r in x['rows']},{24})
    @patch('model.forcing',forcing)
    def test_flux_provenance(self):
        f=forecast(NOW,{}, {},calc,step_minutes=180)['timeline']['frames'][1];self.assertEqual((f['f107'],f['f107a'],f['flux_mode']),(110,120,'forecast'))
