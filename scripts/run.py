import argparse,json,os,gzip,csv,sys
from pathlib import Path
from datetime import datetime,timedelta,timezone
from drivers import build,merge_obs,iso,utc
from debris import parse_csv,sample,ingest,fetch_groups,resolve_groups,daily_loss,merge_daily_loss,ELEMENT_DAYS,LOSS_DAYS
from model import forecast
from f107 import update as update_f107
from validation import score,report,trends,merge_matches
from calibration import fit,apply
import research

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
    if a.reset_fetch_block:
        state.pop('blocked',None);state.pop('last_error',None)
    for f in sorted(a.input.glob('*.csv')):
        if f.name.endswith('.template.csv'):continue
        try:rows+=parse_csv(f.read_text(encoding='utf-8-sig'),now)
        except (OSError,ValueError) as e:warnings.append(f.name+': '+str(e)[:120])
    groups=resolve_groups(a.groups);fetched,w=fetch_groups(state,now,groups);rows+=fetched;warnings+=w;save(h/'fetch.json.gz',state)
    # Migrate old history before pruning; keep derived losses and frozen comparisons independently.
    combined=ingest(old,sample(rows,selected),now,days=LOSS_DAYS)
    actual=merge_daily_loss(read(h/'daily_loss.json.gz',[]),daily_loss(combined,now),now)
    save(h/'daily_loss.json.gz',actual)
    issues=read(h/'issues.json.gz',[]);cut=now-timedelta(days=LOSS_DAYS);issues=[i for i in issues if utc(i['issued_at'])>=cut]
    matches=merge_matches(read(h/'matches.json.gz',[]),score(issues,combined,weather,now),now)
    save(h/'matches.json.gz',matches)
    hist=ingest(combined,[],now);save(h/'debris.json.gz',hist);save(h/'cohort.json.gz',selected)
    factors,ai,meta=fit(matches,now)
    try:result=forecast(now,weather,d)
    except (ImportError,ValueError,RuntimeError,OSError) as e:result={'issued_at':iso(now),'status':'MODEL_ERROR','rows':[],'frames':[],'map':{'frames':[]},'b_ref':.02};warnings.append('MSIS: '+str(e)[:200])
    group_rows,cells=apply(result['rows'],factors,ai)
    result['model_factors']=cells
    registry=research.ranges(matches,now);research.attach(group_rows,registry)
    if group_rows and not any(i['issued_at']==result['issued_at'] for i in issues):issues.append({'issued_at':result['issued_at'],'cohorts':group_rows,'model_version':'v2.0'})
    save(h/'issues.json.gz',issues)
    count={}
    for g in set(selected.values()):
        n=len({r['id'] for r in hist if r['group']==g});count[g]=n
    result.update({'schema':'swift-drag-v1','cohorts':group_rows,'validation':report(matches),'trends':trends(matches),'validation_v16':report([r for r in matches if r.get('model_version') in ('v1.6','v2.0')]),'trends_v16':trends([r for r in matches if r.get('model_version') in ('v1.6','v2.0')]),'calibration':meta,'coverage':count,'history':{'selected_n':len({r['id'] for r in hist}),'epoch_n':len(hist),'issued_n':len(issues),'matched_n':len(matches),'fetch_blocked':bool(state.get('blocked')),'auto_groups_enabled':bool(groups),'element_retention_days':ELEMENT_DAYS,'loss_retention_days':LOSS_DAYS,'daily_loss_days':len({r['day'] for r in actual}),'last_fetch_attempt':state.get('last_attempt'),'last_fetch_success':state.get('last_success')},'warnings':warnings,'assumptions':['Representative circular orbital populations; uniform plane/local-time sampling.','Fixed altitude, no drag feedback, no winds or corotation, reference CdA/m=0.02 m2/kg.','Quiet comparison holds solar flux fixed, all ap=4.','GP mean-motion-derived semi-major axis is a proxy, not precise observed height.','Empirical/AI cohort factors conflate density and effective area-to-mass; not independently validated density correction.']})
    publish(a.docs/'daily-loss.json',{'issued_at':iso(now),'retention_days':LOSS_DAYS,'rows':actual})
    timeline=result.pop('timeline',{'alts':[],'incs':[],'step_minutes':30,'frames':[]});publish(a.docs/'orbit-timeline.json',{'schema':'swift-drag-timeline-v1','issued_at':result['issued_at'],'status':result['status'],'b_ref':result['b_ref'],**timeline})
    publish(a.docs/'research.json',research.build(result,timeline,actual,weather,matches,registry,now))
    maps=result.pop('map');publish(a.docs/'density.json',{'issued_at':result['issued_at'],**maps});publish(a.docs/'forecast.json',result)
    print(result['status'],'cohorts',len(group_rows),'samples',len(selected),'epochs',len(hist),'matches',len(matches),'warnings',warnings)
if __name__=='__main__':main()
