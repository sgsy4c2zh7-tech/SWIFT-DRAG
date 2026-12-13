import argparse,json,os,gzip,csv,sys
from pathlib import Path
from datetime import datetime,timedelta,timezone
from drivers import build,merge_obs,iso,utc
from debris import parse_csv,sample,ingest,fetch_groups
from model import forecast
from f107 import update as update_f107
from validation import score,corrections,cohorts,report,trends

def read(p,default):
    if not p.exists():return default
    with gzip.open(p,'rt',encoding='utf-8') as f:return json.load(f)
def save(p,x):
    p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp');tmp.write_bytes(gzip.compress(json.dumps(x,allow_nan=False,separators=(',',':')).encode(),mtime=0));tmp.replace(p)
def publish(p,x):
    p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf-8');tmp.replace(p)
def main():
    p=argparse.ArgumentParser();p.add_argument('--history',type=Path,default=Path('history'));p.add_argument('--docs',type=Path,default=Path('docs'));p.add_argument('--input',type=Path,default=Path('data/input'));p.add_argument('--groups',default=os.getenv('DEBRIS_GROUPS',''));p.add_argument('--reset-fetch-block',action='store_true');a=p.parse_args();now=datetime.now(timezone.utc).replace(second=0,microsecond=0);h=a.history
    weather=read(h/'weather.json.gz',{'observed_kp':{},'observed_flux':{}});d=build(now);weather=merge_obs(weather,d,now);save(h/'weather.json.gz',weather)
    solar,solar_archive=update_f107(now,weather,d,read(h/'f107_issues.json.gz',[]))
    save(h/'f107_issues.json.gz',solar_archive);publish(a.docs/'f107.json',solar)
    for r in solar['rows']:
        d['daily_forecast'][r['date']].update(swift_f107=r['swift'],swift_mode=r['mode'])
    state=read(h/'fetch.json.gz',{});selected=read(h/'cohort.json.gz',{});old=read(h/'debris.json.gz',[]);rows=[];warnings=list(d['warnings']);
    if a.reset_fetch_block:state.pop('blocked',None)
    for f in sorted(a.input.glob('*.csv')):
        if f.name.endswith('.template.csv'):continue
        try:rows+=parse_csv(f.read_text(encoding='utf-8-sig'),now)
        except (OSError,ValueError) as e:warnings.append(f.name+': '+str(e)[:120])
    fetched,w=fetch_groups(state,now,[x.strip().lower() for x in a.groups.split(',') if x.strip()]);rows+=fetched;warnings+=w;save(h/'fetch.json.gz',state)
    hist=ingest(old,sample(rows,selected),now);save(h/'debris.json.gz',hist);save(h/'cohort.json.gz',selected)
    issues=read(h/'issues.json.gz',[]);cut=now-timedelta(days=365);issues=[i for i in issues if utc(i['issued_at'])>=cut];matches=score(issues,hist,weather,now);factors,ai,meta=corrections(matches,now)
    try:result=forecast(now,weather,d)
    except (ImportError,ValueError,RuntimeError,OSError) as e:result={'issued_at':iso(now),'status':'MODEL_ERROR','rows':[],'frames':[],'map':{'frames':[]},'b_ref':.02};warnings.append('MSIS: '+str(e)[:200])
    group_rows=cohorts(result['rows'],factors,ai)
    if group_rows and not any(i['issued_at']==result['issued_at'] for i in issues):issues.append({'issued_at':result['issued_at'],'cohorts':group_rows})
    save(h/'issues.json.gz',issues)
    # Historical verification calculated again from frozen issues and first-seen elements.
    save(h/'matches.json.gz',matches)
    count={}
    for g in set(selected.values()):
        n=len({r['id'] for r in hist if r['group']==g});count[g]=n
    result.update({'schema':'swift-drag-v1','cohorts':group_rows,'validation':report(matches),'trends':trends(matches),'calibration':meta,'coverage':count,'history':{'selected_n':len(selected),'epoch_n':len(hist),'issued_n':len(issues),'matched_n':len(matches),'fetch_blocked':bool(state.get('blocked')),'auto_groups_enabled':bool(a.groups)},'warnings':warnings,'assumptions':['Representative circular orbital populations; uniform plane/local-time sampling.','Fixed altitude, no drag feedback, no winds or corotation, reference CdA/m=0.02 m2/kg.','Quiet comparison holds solar flux fixed, all ap=4.','GP mean-motion-derived semi-major axis is a proxy, not precise observed height.','Empirical/AI cohort factors conflate density and effective area-to-mass; not independently validated density correction.']})
    maps=result.pop('map');publish(a.docs/'density.json',{'issued_at':result['issued_at'],**maps});publish(a.docs/'forecast.json',result)
    print(result['status'],'cohorts',len(group_rows),'samples',len(selected),'epochs',len(hist),'matches',len(matches),'warnings',warnings)
if __name__=='__main__':main()
