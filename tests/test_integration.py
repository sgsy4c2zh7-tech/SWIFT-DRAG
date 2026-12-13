import sys,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from integration import build,iso,tec_rows,ion_rows
class TestIntegration(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,14,0,tzinfo=timezone.utc);self.issue=self.now-timedelta(hours=3);self.t=iso(self.now);self.i=iso(self.issue)
        self.tec={'version':'swifttec-kp-forecast-archive-v2','forecasts':[{'issue_utc':self.i,'source_type':'swpc_json','slots':[{'time_utc':self.t,'kp_forecast':5,'forecast_source':'swpc_json_predicted'}]}]}
        self.ion={'schema':'swift-ion-fof2-i-scale-v1','issued_at':self.i,'generated_at':self.i,'rows':[{'station':'WAKKANAI','valid_at':self.t,'issued_at':self.i,'prospective':True,'model_mhz':7,'forecast_scale':-2,'coefficient_source':'SWIFT_ION_PROVISIONAL'}]}
        self.drag={'schema':'swift-drag-v1','issued_at':self.i,'status':'AVAILABLE','frames':[{'time':self.t,'status':'AVAILABLE','kp':4,'f107':150}]}
    def test_align(self):
        d=build(self.drag,self.now,'tec','ion',lambda u:{'tec':self.tec,'ion':self.ion}[u]);r=d['rows'][0];self.assertEqual((r['tec_kp'],r['drag_kp'],r['ion']['WAKKANAI']['scale']),(5,4,-2));self.assertEqual(len(d['rows']),145)
    def test_swift_kp_optional(self):
        p={'updated_at':self.i,'model':'SWIFT-Kp-AI-test','forecast':[{'time':self.t,'kp':6}]}
        d=build(self.drag,self.now,'tec','ion',lambda u:{'tec':self.tec,'ion':self.ion,'swift':p}[u],swift_kp_url='swift');self.assertEqual(d['rows'][0]['swift_kp'],6)
        p['updated_at']=iso(self.now+timedelta(hours=1));d=build(self.drag,self.now,'tec','ion',lambda u:{'tec':self.tec,'ion':self.ion,'swift':p}[u],swift_kp_url='swift');self.assertIsNone(d['rows'][0]['swift_kp'])
    def test_missing(self):
        def fail(u):raise OSError('offline')
        d=build(self.drag,self.now,'tec','ion',fail);self.assertIsNone(d['rows'][0]['tec_kp']);self.assertEqual(d['sources']['ION']['status'],'UNAVAILABLE');self.assertEqual(d['rows'][0]['drag_kp'],4)
    def test_coldstart(self):
        self.tec['forecasts'][0]['source_type']='cold_start_actual_kp_history';self.assertRaises(ValueError,tec_rows,self.tec,self.now)
    def test_future(self):
        self.ion['issued_at']=iso(self.now+timedelta(hours=1));self.assertRaises(ValueError,ion_rows,self.ion,self.now)
if __name__=='__main__':unittest.main()
