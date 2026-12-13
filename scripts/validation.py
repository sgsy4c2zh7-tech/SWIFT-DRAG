"""Prospective cohort validation: independent epochs and frozen predictions.
No real satellite predictions; calibration is group-level and conditional.
"""
from collections import defaultdict
from bisect import bisect_left, bisect_right
from statistics import median,mean
from datetime import timedelta
import math
from drivers import utc,iso,slot
from debris import group
from model import BREF

def summarize(rows):
    if not rows:return {'n':0,'mae_m':None,'rmse_m':None,'bias_m':None,'hit_pct':None}
    err=[r['pred']-r['obs'] for r in rows]
    return {'n':len(rows),'mae_m':round(mean(map(abs,err)),2),'rmse_m':round(math.sqrt(mean(x*x for x in err)),2),'bias_m':round(mean(err),2),'hit_pct':round(100*mean(abs(e)<=max(100,.3*abs(r['obs'])) for e,r in zip(err,rows)),2)}
def kp_max(start,end,weather):
    q=slot(start);values=[]
    while q<end:
        k=weather['observed_kp'].get(iso(q))
        if k is None:return None
        values.append(k);q+=timedelta(hours=3)
    return max(values) if values else None

def score(issues,history,weather,now):
    by=defaultdict(list)
    for r in history:by[r['id']].append(r)
    index=defaultdict(dict)
    for ident,series in by.items():
        series.sort(key=lambda r:r['epoch']);times=[utc(r['epoch']) for r in series]
        for g in {r['group'] for r in series}:index[g][ident]=(series,times)
    best={}
    for issue in issues:
        t=utc(issue['issued_at']);targets=issue.get('cohorts',[])
        if t>=now:continue
        for p in targets:
            end=t+timedelta(hours=p['horizon']);g=p['group']
            if end+timedelta(hours=6)>now:continue
            kp=kp_max(t,end,weather)
            if kp is None:continue
            for ident,(series,times) in index[g].items():
                start=[r for r in series[bisect_left(times,t-timedelta(hours=6)):bisect_right(times,t)] if r['group']==g and utc(r['received_at'])<=t]
                if not start:continue
                a=max(start,key=lambda r:r['epoch']);b=min((r for r in series[bisect_left(times,end-timedelta(hours=6)):bisect_right(times,end+timedelta(hours=6))] if utc(r['epoch'])>t and utc(r['received_at'])<=now),key=lambda r:abs((utc(r['epoch'])-end).total_seconds()),default=None)
                if b is None or abs(b['inc']-a['inc'])>.1 or abs(b['ecc']-a['ecc'])>.003:continue
                duration=(utc(b['epoch'])-utc(a['epoch'])).total_seconds()/3600
                if not .8*p['horizon']<=duration<=1.2*p['horizon']:continue
                obs=a['a_m']-b['a_m']
                if abs(obs)>50000 or obs< -1000:continue
                # Compare at approximate matched durations. Preserve signed observed changes.
                factor=duration/p['horizon']; key=(ident,b['epoch'],p['horizon'])
                row={'id':ident,'model_version':issue.get('model_version','legacy'),'group':g,'horizon':p['horizon'],'issued_at':issue['issued_at'],'target':iso(end),'obs':obs,'base':p['base']*factor,'emp':p['emp']*factor,'ai':p['ai']*factor,'quiet':p['quiet']*factor,'kp':kp,'emp_available':p.get('emp_available',False),'ai_available':p.get('ai_available',False),'duration_h':duration,'epoch_end':b['epoch'],'available_at':b['received_at'],'start_offset_h':(utc(a['epoch'])-t).total_seconds()/3600,'end_offset_h':(utc(b['epoch'])-end).total_seconds()/3600}
                row['intervals']={m:[x*factor for x in bounds] for m,bounds in p.get('intervals',{}).items()}
                gap=abs(row['start_offset_h'])+abs(row['end_offset_h'])
                if key not in best or gap<best[key][0]:best[key]=(gap,row)
    return [v[1] for v in best.values()]
def corrections(matches,now):
    # Group quiet calibration with multiple debris, only data already available.
    valid=[r for r in matches if utc(r['available_at'])<=now and utc(r['target'])<now and r['base']>30 and r['obs']>0]
    groups=defaultdict(list)
    for r in valid:
        if r['kp']<4:groups[r['group']].append(r)
    factors={}
    for g,rs in groups.items():
        if len(rs)>=20 and len({r['id'] for r in rs})>=5:
            per=defaultdict(list)
            for r in rs:per[r['id']].append(r['obs']/r['base'])
            factors[g]=max(.25,min(4.,median([median(v) for v in per.values()])))
    # AI: use disjoint object ids and chronological holdout; test against empirical.
    # No future observed Kp as a predictor: use only issued baseline, horizon, group.
    def features(r):return [math.log1p(max(0,r['base'])),math.log1p(max(0,r['quiet'])),r['horizon'],float(r['group'].split('-')[0]),float(r['group'].split('/')[1].split('-')[0])]
    ai=None; meta={'status':'INSUFFICIENT_DATA','n':len(valid),'group_factors':factors}
    if len(valid)>=200:
        try:
            import numpy as np
            from sklearn.ensemble import HistGradientBoostingRegressor
            split=sorted(r['target'] for r in valid)[int(.75*len(valid))]
            tr=[r for r in valid if r['target']<split and utc(r['available_at'])<utc(split) and int(r['id'][:4],16)%5!=0]
            te=[r for r in valid if r['target']>=split and int(r['id'][:4],16)%5==0]
            if len(tr)>=100 and len(te)>=30 and len({r['id'] for r in te})>=5:
                # Compare with the empirical prediction frozen at issue time.
                est=HistGradientBoostingRegressor(max_iter=80,max_leaf_nodes=8,min_samples_leaf=20,l2_regularization=2,random_state=42)
                est.fit([features(r) for r in tr],[math.log(max(.25,min(4,r['obs']/r['base']))) for r in tr])
                pv=[r['base']*float(np.clip(np.exp(v),.25,4)) for r,v in zip(te,est.predict([features(r) for r in te]))]
                err=mean(abs(p-r['obs']) for p,r in zip(pv,te));base=mean(abs(r['emp']-r['obs']) for r in te)
                meta.update({'holdout_n':len(te),'holdout_ai_mae':err,'holdout_emp_mae':base,'status':'REJECTED_NO_IMPROVEMENT'})
                if err<base*.95:
                    ai=lambda r:float(np.clip(np.exp(est.predict([features(r)])[0]),.25,4));meta['status']='ACCEPTED_RESEARCH'
        except (ImportError,ValueError) as e:meta['status']='TRAINING_FAILED';meta['warning']=str(e)[:100]
    return factors,ai,meta

def cohorts(rows,factors,ai):
    by=defaultdict(list)
    for r in rows:
        g=group(r['alt'],r['inc'])
        if g:by[g,r['horizon']].append(r)
    out=[]
    for (g,h),rs in sorted(by.items()):
        base=mean(r['loss_m'] for r in rs);q=mean(r['quiet_m'] for r in rs)
        f=factors.get(g,1.);r={'group':g,'horizon':h,'base':base,'quiet':q,'emp':base*f,'ai':base*f,'emp_available':g in factors,'ai_available':ai is not None}
        if ai:r['ai']=base*ai(r)
        out.append(r)
    return out

def report(matches):
    buckets=defaultdict(list)
    for r in matches:
        k='quiet' if r['kp']<4 else 'active' if r['kp']<5 else 'storm'
        for g in ('ALL',r['group']):
            for a in ('ALL',k):buckets[g,r['horizon'],a].append(r)
    out=[]
    for (g,h,k),rs in sorted(buckets.items()):
        # Do not expose tiny cohorts.
        ids=len({r['id'] for r in rs})
        if ids<5:continue
        out.append({'group':g,'horizon':h,'observed_kp_class':k,'debris_n':ids,'median_observed_m':round(median(r['obs'] for r in rs),2),'models':{s:summarize([{'pred':r[s],'obs':r['obs']} for r in rs if s=='base' or r.get(s+'_available')]) for s in ('base','emp','ai')}})
    return out


def trends(matches):
    buckets=defaultdict(list)
    for r in matches:
        day=r['target'][:10]
        for g in ('ALL',r['group']):buckets[day,g,r['horizon']].append(r)
    out=[]
    for (day,g,h),rs in sorted(buckets.items()):
        by=defaultdict(list)
        for r in rs:by[r['id']].append(r)
        if len(by)<5:continue
        # Equal weight per debris to avoid domination by frequent updates.
        row={'day':day,'group':g,'horizon':h,'n':len(by),'kp_max':max(r['kp'] for r in rs)}
        for key in ('obs','base','emp','ai'):
            vals=[]
            for records in by.values():
                v=[r[key] for r in records if key in ('obs','base') or r.get(key+'_available')]
                if v:vals.append(median(v))
            row[key]=round(median(vals),2) if len(vals)>=5 else None
        out.append(row)
    return out


def merge_matches(previous,new,now):
    """Freeze scored matches; retain independently of the short GP history."""
    cutoff=now-timedelta(days=365);out={}
    for r in [*previous,*new]:
        if cutoff<=utc(r['target'])<=now and utc(r['available_at'])<=now:
            out.setdefault((r['id'],r['epoch_end'],r['horizon']),r)
    return sorted(out.values(),key=lambda r:(r['target'],r['group'],r['id'],r['horizon']))
