"""Daily solar-flux forecast, causal residual calibration and frozen verification."""
from datetime import timedelta,date
from statistics import mean,median
from math import sqrt
from drivers import utc,iso

def observations(weather,now):
    # Only completed UTC days and observations already available at issue time.
    return {d:v[1] for d,v in weather['observed_flux'].items()
            if date.fromisoformat(d)<now.date() and utc(v[0])<=now}

def metrics(rows,key):
    e=[r[key]-r['actual'] for r in rows if r.get(key) is not None]
    return {'n':len(e),'mae':round(mean(map(abs,e)),3) if e else None,
            'rmse':round(sqrt(mean(x*x for x in e)),3) if e else None,
            'bias':round(mean(e),3) if e else None,
            'hit_10':round(100*mean(abs(x)<=10 for x in e),2) if e else None}

def update(now,weather,drivers,archive):
    today=now.date(); actual=observations(weather,now)
    # At most one immutable prospective issue per UTC day; no fabricated hindcasts.
    archive=[i for i in archive if now-timedelta(days=365)<=utc(i['issued_at'])<=now]
    matched=[]
    for i in archive:
        for r in i['rows']:
            if r['date'] in actual and date.fromisoformat(r['date'])>utc(i['issued_at']).date():
                matched.append({**r,'issued_at':i['issued_at'],'actual':actual[r['date']]})
    # Estimate daily lead-specific median NOAA residual, gated by chronological holdout.
    coeff={}
    for lead in range(1,45):
        rr=sorted((r for r in matched if r['lead']==lead),key=lambda r:r['date'])
        rr=rr[-90:]; n=len(rr); bias=0.; status='INSUFFICIENT_DATA'; holdout=None
        if n>=20:
            cut=int(n*.7); train,test=rr[:cut],rr[cut:]
            b=max(-25.,min(25.,median(r['actual']-r['noaa'] for r in train)))
            raw=mean(abs(r['actual']-r['noaa']) for r in test)
            adj=mean(abs(r['actual']-max(50,min(400,r['noaa']+b))) for r in test)
            holdout={'n':len(test),'noaa_mae':round(raw,3),'candidate_mae':round(adj,3)}
            status='GATED_NO_IMPROVEMENT'
            if adj+0.1<raw: bias=b;status='ACTIVE'
        coeff[lead]={'n':n,'bias_sfu':round(bias,3),'status':status,'holdout':holdout}
    rows=[]
    for d,v in sorted(drivers['daily_forecast'].items()):
        lead=(date.fromisoformat(d)-today).days
        if not 0<=lead<=44 or 'f107' not in v:continue
        raw=v['f107']; c=coeff.get(lead,{'bias_sfu':0,'status':'SAME_DAY_NO_CORRECTION'})
        rows.append({'date':d,'lead':lead,'noaa':raw,'swift':round(max(50,min(400,raw+c['bias_sfu'])),3),
                     'recurrence27':actual.get((date.fromisoformat(d)-timedelta(days=27)).isoformat()),'mode':c['status']})
    if rows and not any(utc(i['issued_at']).date()==today for i in archive):
        archive.append({'issued_at':iso(now),'noaa_issued_at':drivers.get('daily_issued_at'),'rows':[r for r in rows if r['lead']>0]})
    # Compare NOAA and SWIFT on identical frozen issue/target pairs.
    verification=[]
    for lead in range(1,45):
        rr=[r for r in matched if r['lead']==lead]
        verification.append({'lead':lead,'noaa':metrics(rr,'noaa'),'swift':metrics(rr,'swift'),'recurrence27':metrics(rr,'recurrence27')})
    product={'schema':'swift-f107-v1','issued_at':iso(now),'noaa_issued_at':drivers.get('daily_issued_at'),
             'status':'AVAILABLE' if rows else 'UNAVAILABLE','unit':'sfu','rows':rows,'observations':actual,
             'coefficients':coeff,'verification':verification,'archive_issues':len(archive),
             'method':'NOAA + bounded median residual by lead, chronological holdout gate; day 0 uncorrected'}
    return product,archive
