"""Read-only cross-product research dashboard; does not modify model forcing."""
import argparse,json,math,os,urllib.request
from datetime import datetime,timedelta,timezone
from pathlib import Path
from urllib.parse import urlparse
UTC=timezone.utc
STATIONS=('WAKKANAI','KOKUBUNJI','YAMAGAWA','OKINAWA')
BASE='https://sgsy4c2zh7-tech.github.io/'
DEFAULT_TEC=BASE+'tec_tool_globalgrid_f107_copy/data/ai/kp_forecast_archive.json'
DEFAULT_ION=BASE+'SWIFT-ION/i_scale.json'

def dt(s):
    t=datetime.fromisoformat(str(s).replace('Z','+00:00'))
    if t.tzinfo is None: raise ValueError('timezone required')
    return t.astimezone(UTC)
def iso(t): return t.isoformat().replace('+00:00','Z')
def num(x,lo,hi): return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and lo<=x<=hi
def get(url):
    u=urlparse(url)
    if u.scheme!='https' or not u.hostname or u.username or u.password: raise ValueError('HTTPS public endpoint required')
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'SWIFT research dashboard/1.1'}),timeout=25) as r:
        if urlparse(r.geturl()).scheme!='https':raise ValueError('HTTPS required after redirect')
        b=r.read(24_000_001)
    if len(b)>24_000_000:raise ValueError('response exceeds 24 MB')
    return json.loads(b)
def fresh(t,now):return now-timedelta(hours=24)<=t<=now
def tec_rows(p,now):
    if p.get('version')!='swifttec-kp-forecast-archive-v2':raise ValueError('TEC schema mismatch')
    issues=[]
    for i in p['forecasts']:
        try:
            t=dt(i['issue_utc']);src=i.get('source_type','')
            if fresh(t,now) and src in ('swpc_json','swpc_text_3day','swpc_json_forecast','swpc_json_3day'):issues.append((t,i))
            elif fresh(t,now) and src.startswith('swpc_json') and 'cold' not in src:issues.append((t,i))
        except (ValueError,KeyError,TypeError):continue
    if not issues:raise ValueError('no recent real forecast issue')
    t,i=max(issues,key=lambda x:x[0]);rows={}
    for r in i['slots']:
        try:
            v=dt(r['time_utc']);k=r['kp_forecast'];s=r.get('forecast_source','')
            if v<t or v>t+timedelta(hours=72) or not num(k,0,9) or s not in ('swpc_json_predicted','swpc_json_forecast','swpc_text_3day'):continue
            if v.minute or v.second or v.hour%3:continue
            rows[v]=k
        except (ValueError,KeyError,TypeError):continue
    if not rows:raise ValueError('no prospective Kp slots')
    return t,rows

def ion_rows(p,now):
    if p.get('schema')!='swift-ion-fof2-i-scale-v1':raise ValueError('ION schema mismatch')
    t=dt(p['issued_at']);g=dt(p['generated_at'])
    if not fresh(t,now) or not t<=g<=now:raise ValueError('stale/future ION issue')
    out={}
    for r in p['rows']:
        try:
            v=dt(r['valid_at']);s=r['station'];m=r['model_mhz'];z=r.get('forecast_scale')
            if s not in STATIONS or r.get('prospective') is not True or not t<v<=t+timedelta(hours=72) or dt(r['issued_at'])!=t or v<g or v.minute%30 or v.second:continue
            out[v,s]={'fof2_mhz':m if num(m,0,100) else None,'scale':z if num(z,-3,3) and int(z)==z else None,'coefficient_source':str(r.get('coefficient_source','UNAVAILABLE'))[:160]}
        except (ValueError,KeyError,TypeError):continue
    if not out:raise ValueError('no prospective ION rows')
    return t,out

def swift_kp_rows(p,now):
    t=dt(p['updated_at'])
    if not fresh(t,now) or not str(p.get('model','')).startswith('SWIFT-Kp-'):raise ValueError('stale or unrecognized SWIFT-Kp issue')
    out={}
    for r in p['forecast']:
        try:
            v=dt(r['time']);k=r['kp']
            if t<=v<=t+timedelta(hours=72) and not v.minute and not v.second and not v.hour%3 and num(k,0,9):out[v]=k
        except (KeyError,ValueError,TypeError):continue
    if not out:raise ValueError('no prospective SWIFT-Kp slots')
    return t,out

def build(drag,now,tec_url,ion_url,fetch=get,swift_kp_url=None):
    if drag.get('schema')!='swift-drag-v1':raise ValueError('DRAG schema mismatch')
    issue=dt(drag['issued_at']);sources={};data={}
    for key,url,parser in [('TEC',tec_url,tec_rows),('ION',ion_url,ion_rows)]:
        try:
            t,r=parser(fetch(url),now);data[key]=r;sources[key]={'status':'AVAILABLE','issued_at':iso(t)}
        except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
            sources[key]={'status':'UNAVAILABLE','reason':str(e)[:180]};data[key]={}
    data['Kp']={}
    if swift_kp_url:
        try:
            t,r=swift_kp_rows(fetch(swift_kp_url),now);data['Kp']=r;sources['Kp']={'status':'AVAILABLE','issued_at':iso(t)}
        except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:sources['Kp']={'status':'UNAVAILABLE','reason':str(e)[:180]}
    else:sources['Kp']={'status':'NOT_CONFIGURED','reason':'Set SWIFT_KP_URL'}
    sources['DRAG']={'status':drag.get('status','UNKNOWN') if fresh(issue,now) else 'STALE','issued_at':iso(issue)}
    frames={}
    if fresh(issue,now):
        for r in drag.get('frames',[]):
            try:
                t=dt(r['time']);
                if issue<=t<=issue+timedelta(hours=72) and r.get('status')=='AVAILABLE':frames[t]=r
            except (ValueError,KeyError,TypeError):continue
    start=now.replace(minute=(now.minute//30)*30,second=0,microsecond=0)
    if start<now:start+=timedelta(minutes=30)
    rows=[]
    for n in range(145):
        t=start+timedelta(minutes=30*n)
        slot=t.replace(hour=t.hour//3*3,minute=0)
        nearest=min(frames,key=lambda x:abs(x-t),default=None)
        f=frames[nearest] if nearest is not None and abs(nearest-t)<=timedelta(minutes=15) else {}
        rows.append({'valid_at':iso(t),'tec_kp':data['TEC'].get(slot),'swift_kp':data['Kp'].get(slot),'drag_kp':f.get('kp') if num(f.get('kp'),0,9) else None,'f107':f.get('f107') if num(f.get('f107'),0,500) else None,'drag_frame_at':iso(nearest) if f else None,'ion':{s:data['ION'].get((t,s)) for s in STATIONS}})
    return {'schema':'swift-linked-research-v1','generated_at':iso(now),'sources':sources,'rows':rows,'links':{'TEC':BASE+'tec_tool_globalgrid_f107_copy/','ION':BASE+'SWIFT-ION/','DRAG':'./index.html'}}

def main():
    p=argparse.ArgumentParser();p.add_argument('--docs',type=Path,default=Path('docs'));a=p.parse_args();now=datetime.now(UTC)
    d=json.loads((a.docs/'forecast.json').read_text());out=build(d,now,os.getenv('SWIFT_TEC_KP_URL') or DEFAULT_TEC,os.getenv('SWIFT_ION_ISCALE_URL') or DEFAULT_ION,swift_kp_url=os.getenv('SWIFT_KP_URL'))
    tmp=a.docs/'integration.tmp';tmp.write_text(json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf-8');tmp.replace(a.docs/'integration.json');print('SWIFT integration',[(k,v['status']) for k,v in out['sources'].items()])
if __name__=='__main__':main()
