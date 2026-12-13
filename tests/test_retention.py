import sys, unittest, math
from pathlib import Path
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from drivers import iso
from debris import ingest,parse_csv,resolve_groups,DEFAULT_GROUPS,fetch_groups,daily_loss,merge_daily_loss,R,MU
from validation import merge_matches
NOW=datetime(2026,12,14,12,tzinfo=timezone.utc)
G='400-500km/30-60deg'
def row(i,t,a=6771000):
    return {'id':str(i),'epoch':iso(t),'received_at':iso(t),'group':G,'a_m':a,'inc':51.6,'ecc':.001}
class RetentionTests(unittest.TestCase):
    def test_default_and_off(self):
        self.assertEqual(resolve_groups(''),list(DEFAULT_GROUPS));self.assertEqual(resolve_groups('off'),[])
        self.assertEqual(resolve_groups('fengyun-1c-debris,fengyun-1c-debris'),['fengyun-1c-debris'])
    def test_fetch_interval_and_lock(self):
        with patch('debris.urllib.request.build_opener') as mock:
            self.assertEqual(fetch_groups({'blocked':True},NOW,DEFAULT_GROUPS),([],[]))
            self.assertEqual(fetch_groups({'last_attempt':iso(NOW-timedelta(hours=2))},NOW,DEFAULT_GROUPS),([],[]))
            mock.assert_not_called()
    def test_fetch_stops_on_error(self):
        with patch('debris.urllib.request.build_opener') as mock:
            mock.return_value.open.side_effect=OSError('HTTP 403')
            state={};rows,warnings=fetch_groups(state,NOW,DEFAULT_GROUPS)
            self.assertFalse(rows);self.assertTrue(warnings);self.assertTrue(state['blocked']);self.assertEqual(mock.call_count,1)
    def test_epoch_30d_boundary_and_duplicates(self):
        old=[row(1,NOW-timedelta(days=30)),row(2,NOW-timedelta(days=30,seconds=1)),row(3,NOW+timedelta(seconds=1))]
        new=[row(4,NOW),row(4,NOW,6770000)]
        self.assertEqual([r['id'] for r in ingest(old,new,NOW)],['1','4'])
        self.assertEqual(ingest(old,new,NOW)[1]['a_m'],6771000)
    def test_parser_age_limit(self):
        n=86400/(2*math.pi)*math.sqrt(MU/(R+450000)**3)
        header='OBJECT_NAME,NORAD_CAT_ID,EPOCH,MEAN_MOTION,ECCENTRICITY,INCLINATION\n'
        def line(i,t):return f'TEST DEB,{i},{iso(t)},{n},0.001,51.6\n'
        data=header+line(100001,NOW-timedelta(days=30))+line(100002,NOW-timedelta(days=31))
        self.assertEqual(len(parse_csv(data,NOW,True)),1)
    def test_daily_loss_independent_and_migration(self):
        end=NOW.replace(hour=0)-timedelta(days=50)
        raw=[r for i in range(5) for r in (row(i,end-timedelta(days=1)),row(i,end,6770900))]
        self.assertFalse(ingest(raw,[],NOW))
        loss=daily_loss(raw,NOW);self.assertEqual(len(loss),2);self.assertEqual(loss[0]['loss_m_per_day'],100)
        self.assertEqual(merge_daily_loss(loss,[],NOW+timedelta(days=10)),loss)
        self.assertFalse(merge_daily_loss(loss,[],NOW+timedelta(days=365)))
        self.assertFalse(daily_loss(raw[:8],NOW))
    def test_daily_loss_signed_and_duration(self):
        end=NOW.replace(hour=0);raw=[r for i in range(5) for r in (row(i,end-timedelta(hours=23)),row(i,end,6771100))]
        self.assertAlmostEqual(daily_loss(raw,NOW)[0]['loss_m_per_day'],-104.35)
    def test_daily_archive_preserves_more_complete_row(self):
        d=NOW.date().isoformat();a={'day':d,'group':G,'n':6,'loss_m_per_day':20};b=dict(a,n=5,loss_m_per_day=100)
        self.assertEqual(merge_daily_loss([a],[b],NOW),[a])
    def test_frozen_match_retains_after_epochs_expire(self):
        t=NOW-timedelta(days=70);a={'id':'a','group':G,'target':iso(t),'epoch_end':iso(t),'horizon':24,'available_at':iso(t),'obs':100};b=dict(a,obs=200)
        self.assertEqual(merge_matches([a],[b],NOW),[a]);self.assertEqual(merge_matches([a],[],NOW),[a]);self.assertFalse(merge_matches([a],[],NOW+timedelta(days=365)))
if __name__=='__main__':unittest.main()
