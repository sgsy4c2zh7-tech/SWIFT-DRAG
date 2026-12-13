import sys,unittest,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from datetime import datetime,timedelta,timezone
import numpy as np
from drivers import ap,forcing,iso,slot,build,merge_obs,KURL,FURL,DURL
from debris import a_from_mm,parse_csv,sample,ingest,group,MU,R
from model import rate,orbit_mean,forecast,LATS,LONS
from validation import score,summarize,corrections
NOW=datetime(2026,12,13,18,tzinfo=timezone.utc)
class Tests(unittest.TestCase):
 def test_ap(self):self.assertEqual([ap(0),ap(3),ap(9)],[0,15,400])
 def test_parse(self):
  src={KURL:[{'time_tag':iso(NOW-timedelta(hours=3)),'kp':3,'observed':'observed'},{'time_tag':iso(NOW),'kp':5,'observed':'predicted'}],FURL:[{'time_tag':iso(NOW-timedelta(days=1)),'flux':120}],DURL:{'issued':iso(NOW),'data':[{'time':iso(NOW),'metric':'ap','value':15}]}}
  d=build(NOW,src.__getitem__);self.assertEqual(len(d['observed_kp']),1);self.assertEqual(len(d['predicted_kp']),1);self.assertEqual(d['daily_forecast'][NOW.date().isoformat()]['ap'],15)
 def test_forcing_missing(self):self.assertIsNone(forcing(NOW,NOW,{'observed_kp':{},'observed_flux':{}},{'daily_forecast':{},'predicted_kp':{},'estimated_kp':{}}))
 def drivers(self):
  obs={iso(NOW-timedelta(hours=3*j)):2 for j in range(1,25)};flux={(NOW-timedelta(days=j)).date().isoformat():[iso(NOW-timedelta(days=j)),100] for j in range(1,82)};pred={iso(NOW+timedelta(hours=3*j)):5 for j in range(25)};daily={(NOW+timedelta(days=j)).date().isoformat():{'f107':105,'ap':48} for j in range(4)};return {'observed_kp':obs,'observed_flux':flux},{'predicted_kp':pred,'estimated_kp':{},'daily_forecast':daily}
 def test_forcing(self):
  w,d=self.drivers();f=forcing(NOW,NOW,w,d);self.assertEqual(len(f['aps']),7);self.assertEqual(f['aps'][1],48);self.assertEqual(forcing(NOW,NOW,w,d,True)['aps'],[4.]*7)
 def test_rate(self):self.assertAlmostEqual(rate(1e-12,400)*86400,89.77,delta=.2)
 def test_forecast_fixture(self):
  w,d=self.drivers();calc=lambda t,f,a,la,lo:np.full((len(a),len(la),len(lo)),1e-12*(1 if f['aps'][1]==4 else 2));x=forecast(NOW,w,d,calc,step_minutes=180);self.assertEqual(x['status'],'AVAILABLE');r=next(r for r in x['rows'] if r['alt']==400 and r['horizon']==72);self.assertAlmostEqual(r['loss_m'],2*r['quiet_m'],delta=.01);self.assertAlmostEqual(r['extra_m'],r['quiet_m'],delta=.01)
 def test_debris(self):
  n=86400/(2*math.pi)*math.sqrt(MU/(R+400000)**3);src='OBJECT_TYPE,OBJECT_NAME,NORAD_CAT_ID,EPOCH,MEAN_MOTION,ECCENTRICITY,INCLINATION\n'+f'DEBRIS,TEST DEB,100001,{iso(NOW)},{n},0.001,51.6\nPAYLOAD,TEST,100002,{iso(NOW)},{n},0.001,51.6\n';rows=parse_csv(src,NOW);self.assertEqual(len(rows),1);self.assertAlmostEqual(rows[0]['h_km'],400);self.assertEqual(len(ingest([],rows+rows,NOW)),1)
 def test_score_no_leak(self):
  a={'id':'a','group':'400-500km/30-60deg','epoch':iso(NOW),'received_at':iso(NOW+timedelta(hours=1)),'a_m':6771000,'inc':51.6,'ecc':.001};b=dict(a,epoch=iso(NOW+timedelta(hours=24)),received_at=iso(NOW+timedelta(hours=25)),a_m=6770900);p={'issued_at':iso(NOW),'cohorts':[{'group':a['group'],'horizon':24,'base':100,'quiet':50,'emp':100,'ai':100}]};weather={'observed_kp':{iso(NOW+timedelta(hours=3*j)):2 for j in range(8)}};self.assertFalse(score([p],[a,b],weather,NOW+timedelta(hours=31)));a['received_at']=iso(NOW);self.assertEqual(len(score([p],[a,b],weather,NOW+timedelta(hours=31))),1)
 def test_empty(self):self.assertIsNone(summarize([])['mae_m']);self.assertEqual(corrections([],NOW)[2]['status'],'INSUFFICIENT_DATA')
if __name__=='__main__':unittest.main()
