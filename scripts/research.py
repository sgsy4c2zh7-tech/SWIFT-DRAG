"""Prospective empirical cohort prediction ranges and daily response diagnostics.
Not a confidence interval for a particular object or a density measurement.
"""
from collections import defaultdict
from datetime import timedelta, date
from statistics import median, mean
import math
from drivers import utc, iso
from debris import group

MODELS=('base','emp','ai')
def quantile(xs,p):
    xs=sorted(xs);i=(len(xs)-1)*p;j=int(i);return xs[j]+(xs[min(j+1,len(xs)-1)]-xs[j])*(i-j)

def ranges(matches,now):
    # Frozen forecast residuals, nonoverlapping issue windows per object/horizon.
    buckets=defaultdict(list)
    for r in matches:
        if r.get('model_version') not in ('v1.6','v2.0') or utc(r['available_at'])>now or not now-timedelta(days=365)<=utc(r['target'])<now:continue
        for m in MODELS:
            if m!='base' and not r.get(m+'_available'):continue
            p=r.get(m);obs=r.get('obs');dur=r.get('duration_h')
            if not all(isinstance(v,(int,float)) and math.isfinite(v) for v in (p,obs,dur)) or dur<=0 or p<30:continue
            buckets[r['group'],r['horizon'],m].append(r)
    out={}
    for (g,h,m),rs in buckets.items():
        last={};blocks=defaultdict(list)
        for r in sorted(rs,key=lambda r:r['issued_at']):
            t=utc(r['issued_at']);ident=r['id'];start=t+timedelta(hours=r.get('start_offset_h',0));end=utc(r['epoch_end'])
            if ident in last and start<last[ident]:continue
            last[ident]=end
            # Normalize residual to nominal horizon; retain signed observations.
            blocks[r['target'][:10]].append((ident,(r['obs']-r[m])*h/r['duration_h']))
        # Equal weight per date, with each object represented at most once within date.
        daily=[];ids=set()
        for day,vals in sorted(blocks.items()):
            per=defaultdict(list)
            for ident,v in vals:per[ident].append(v);ids.add(ident)
            daily.append(median([median(v) for v in per.values()]))
        if len(daily)<20 or len(ids)<5:continue
        out[f'{g}|{h}|{m}']={'n_days':len(daily),'n_objects':len(ids),'lo_m':round(quantile(daily,.1),3),'hi_m':round(quantile(daily,.9),3),'method':'daily-cohort-median-residual-p10-p90'}
    return out

def attach(cohorts,registry):
    for p in cohorts:
        p['intervals']={}
        for m in MODELS:
            q=registry.get(f"{p['group']}|{p['horizon']}|{m}")
            if q and (m=='base' or p.get(m+'_available')):
                p['intervals'][m]=[p[m]+q['lo_m'],p[m]+q['hi_m']]

def coverage(matches):
    buckets=defaultdict(list)
    for r in matches:
        for m,b in r.get('intervals',{}).items():
            if m in MODELS and len(b)==2 and all(math.isfinite(v) for v in b):
                buckets[r['group'],r['horizon'],m,r['target'][:10]].append((r['obs'],b,r['id']))
    by=defaultdict(list)
    for (g,h,m,day),rs in buckets.items():
        if len({r[2] for r in rs})<5:continue
        obs=median([r[0] for r in rs]);lo=median([r[1][0] for r in rs]);hi=median([r[1][1] for r in rs]);by[g,h,m].append(lo<=obs<=hi)
    return {f'{g}|{h}|{m}':{'n_days':len(v),'coverage_pct':round(100*mean(v),1)} for (g,h,m),v in by.items()}

def correlation(x,y):
    a=mean(x);b=mean(y);den=math.sqrt(sum((v-a)**2 for v in x)*sum((v-b)**2 for v in y));return sum((v-a)*(w-b) for v,w in zip(x,y))/den if den else None

def response(actual,weather,now):
    # day labels the end of the GP interval; Kp window is preceding UTC day.
    kp={}
    for day in {date.fromisoformat(r['day'])-timedelta(days=j) for r in actual for j in range(4)}:
        end=utc(day.isoformat());vals=[weather.get('observed_kp',{}).get(iso(end-timedelta(hours=3*j))) for j in range(1,9)]
        if all(isinstance(v,(int,float)) and math.isfinite(v) for v in vals):kp[day]=max(vals)
    groups=defaultdict(dict)
    for r in actual:
        day=date.fromisoformat(r['day'])
        if r['n']>=5 and math.isfinite(r['loss_m_per_day']):groups[r['group']][day]=r
    out={}
    for g,rs in groups.items():
        rows=[{'day':d.isoformat(),'kp':kp.get(d),'loss':r['loss_m_per_day'],'n':r['n']} for d,r in sorted(rs.items())]
        lags=[]
        # Same set of paired loss dates for every lag, to avoid changing samples.
        ds=[d for d in sorted(rs) if all(d-timedelta(days=j) in kp for j in range(4))]
        for lag in range(4):
            c=correlation([kp[d-timedelta(days=lag)] for d in ds],[rs[d]['loss_m_per_day'] for d in ds]) if len(ds)>=30 else None
            lags.append({'lag_days':lag,'n':len(ds),'r':round(c,3) if c is not None else None})
        out[g]={'rows':rows,'lags':lags}
    return out

def build(result,timeline,actual,weather,matches,registry,now):
    return {'schema':'swift-drag-research-v2','issued_at':result['issued_at'],'generated_at':iso(now),'ranges':registry,'coverage':coverage(matches),'response':response(actual,weather,now),'cells':{f"{r['alt']}:{r['inc']:g}":group(r['alt'],r['inc']) for r in result['rows']},'cohorts':result['cohorts'],'model_status':result['status'],'calibration':result['calibration'],'history':result['history']}
