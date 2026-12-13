"""Research cohort calibration. A constant positive factor preserves time integration.
Fit and gate using 72h frozen comparisons, separated by issuance time and object ID.
No calibrated density or individual-object prediction is produced.
"""
from collections import defaultdict
from statistics import median, mean
import hashlib, math
from drivers import utc
from debris import group


def object_holdout(ident):
    return int(hashlib.sha256(str(ident).encode()).hexdigest()[:8],16)%5==0


def features(r):
    g=r['group']
    return [math.log1p(r['base']),math.log1p(r['quiet']),float(g.split('-')[0]),float(g.split('/')[1].split('-')[0])]


def bounded(x): return max(.25,min(4.,x))


def fit(matches,now):
    valid=[r for r in matches if r['horizon']==72 and utc(r['available_at'])<=now and utc(r['target'])<now and r['base']>30 and all(math.isfinite(r[k]) for k in ('base','quiet','obs')) and r['quiet']>=0]
    meta={'status':'INSUFFICIENT_DATA','n':len(valid),'group_factors':{},'group_skill':{},'fit_horizon_h':72,'method':'constant-cohort-factor-v1','ai_groups':[]}
    if not valid:return {},None,meta
    split=sorted(utc(r['issued_at']) for r in valid)[int(.75*len(valid))]
    tr=[r for r in valid if r['obs']>0 and utc(r['target'])<split and utc(r['available_at'])<split and not object_holdout(r['id'])]
    te=[r for r in valid if utc(r['issued_at'])>=split and object_holdout(r['id'])]
    meta.update(train_n=len(tr),holdout_n=len(te),split_utc=split.isoformat())
    # Equal weight per object within each group for quiet calibration.
    groups=defaultdict(list); tests=defaultdict(list)
    for r in tr:
        if r['kp']<4:groups[r['group']].append(r)
    for r in te:tests[r['group']].append(r)
    factors={}
    for g,rs in groups.items():
        per=defaultdict(list)
        for r in rs:per[r['id']].append(r['obs']/r['base'])
        ts=tests[g]
        if len(rs)<20 or len(per)<5 or len(ts)<10 or len({r['id'] for r in ts})<2:continue
        f=bounded(median([median(v) for v in per.values()])); base=mean(abs(r['base']-r['obs']) for r in ts); emp=mean(abs(r['base']*f-r['obs']) for r in ts)
        meta['group_skill'][g]={'n':len(ts),'base_mae':base,'emp_mae':emp,'emp_accepted':emp<.95*base}
        if emp<.95*base:factors[g]=f
    meta['group_factors']=factors
    if len(valid)<200 or len(tr)<100 or len(te)<30 or len({r['id'] for r in te})<5:return factors,None,meta
    try:
        import numpy as np
        from sklearn.ensemble import HistGradientBoostingRegressor
        est=HistGradientBoostingRegressor(max_iter=80,max_leaf_nodes=8,min_samples_leaf=20,l2_regularization=2,random_state=42)
        est.fit([features(r) for r in tr],[math.log(bounded(r['obs']/r['base'])) for r in tr])
        pred=lambda r:bounded(float(np.exp(est.predict([features(r)])[0])))
        eligible=set(r['group'] for r in tr)
        accepted=set()
        for g,ts in tests.items():
            if g not in eligible or len(ts)<10 or len({r['id'] for r in ts})<2:continue
            skill=meta['group_skill'].setdefault(g,{'n':len(ts)})
            base=mean(abs(r['base']-r['obs']) for r in ts); emp=mean(abs(r['base']*factors.get(g,1)-r['obs']) for r in ts); err=mean(abs(r['base']*pred(r)-r['obs']) for r in ts)
            skill.update(base_mae=base,emp_mae=emp,ai_mae=err,ai_accepted=err<.95*min(base,emp))
            if skill['ai_accepted']:accepted.add(g)
        meta['ai_groups']=sorted(accepted);meta['status']='ACCEPTED_RESEARCH' if accepted else 'REJECTED_NO_IMPROVEMENT'
        return factors,(lambda r:pred(r) if r['group'] in accepted else None),meta
    except (ImportError,ValueError,RuntimeError) as e:
        meta.update(status='TRAINING_FAILED',warning=str(e)[:100]);return factors,None,meta


def apply(rows,factors,ai):
    """One factor per broad cohort from its 72h representative mean, all horizons."""
    by=defaultdict(list)
    for r in rows:
        g=group(r['alt'],r['inc'])
        if g:by[g,r['horizon']].append(r)
    registry={}
    for (g,h),rs in by.items():
        if h!=72:continue
        e=factors.get(g);a=ai({'group':g,'base':mean(r['loss_m'] for r in rs),'quiet':mean(r['quiet_m'] for r in rs)}) if ai else None
        registry[g]={'emp':e,'ai':a}
    out=[]
    for (g,h),rs in sorted(by.items()):
        base=mean(r['loss_m'] for r in rs);q=mean(r['quiet_m'] for r in rs);f=registry.get(g,{})
        e=f.get('emp');a=f.get('ai')
        out.append({'group':g,'horizon':h,'base':base,'quiet':q,'emp':base*(e or 1),'ai':base*(a or e or 1),'emp_available':e is not None,'ai_available':a is not None})
    # explicit per-cell map avoids duplicate altitude/inclination bin logic in JS
    cells={f"{r['alt']}:{r['inc']:g}":registry.get(group(r['alt'],r['inc']),{}) for r in rows}
    return out,cells
