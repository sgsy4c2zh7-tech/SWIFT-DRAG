"""NOAA drivers: separate observed/estimated and issued future values."""
import json, urllib.request, math
from datetime import datetime, timezone, timedelta
from statistics import mean
UTC=timezone.utc
KURL='https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json'
FURL='https://services.swpc.noaa.gov/json/f107_cm_flux.json'
DURL='https://services.swpc.noaa.gov/json/45-day-forecast.json'
AP=(0,2,3,4,5,6,7,9,12,15,18,22,27,32,39,48,56,67,80,94,111,132,154,179,207,236,300,400)
def utc(s):
    t=datetime.fromisoformat(str(s).replace('Z','+00:00'));return (t if t.tzinfo else t.replace(tzinfo=UTC)).astimezone(UTC)
def iso(t):return t.astimezone(UTC).isoformat().replace('+00:00','Z')
def slot(t):return t.replace(hour=t.hour//3*3,minute=0,second=0,microsecond=0)
def ap(k):
    if not math.isfinite(k) or not 0<=k<=9:raise ValueError('Kp outside 0..9')
    return AP[round(k*3)]
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'SWIFT-DRAG research/1.0'}),timeout=35) as r:
        b=r.read(8_000_001)
    if len(b)>8_000_000:raise ValueError('response too large')
    return json.loads(b)
def records(x):
    if isinstance(x,list) and x and isinstance(x[0],list):return [dict(zip(x[0],r)) for r in x[1:]]
    return x if isinstance(x,list) else []
def build(now,fetch=get):
    obs={}; estimated={}; pred={}; flux={}; day={}; warnings=[]
    for url in (KURL,FURL,DURL):
        try:
            x=fetch(url)
            if url==KURL:
                for r in records(x):
                    try:
                        t=utc(r['time_tag']);k=float(r['kp']);kind=r.get('observed')
                        if t!=slot(t) or not 0<=k<=9:continue
                        if kind=='observed' and t+timedelta(hours=3)<=now:obs[iso(t)]=k
                        elif kind=='estimated' and t<=now:estimated[iso(t)]=k
                        elif kind=='predicted' and t+timedelta(hours=3)>now:pred[iso(t)]=k
                    except (ValueError,KeyError,TypeError):continue
            elif url==FURL:
                for r in records(x):
                    try:
                        t=utc(r.get('time_tag') or r.get('time'));v=float(r.get('flux',r.get('f10.7')))
                        if t<=now and 50<=v<=400:
                            d=t.date().isoformat();old=flux.get(d)
                            if old is None or t>utc(old[0]):flux[d]=[iso(t),v]
                    except (ValueError,TypeError,KeyError):continue
            else:
                if utc(x['issued'])>now or now-utc(x['issued'])>timedelta(days=3):raise ValueError('stale or future issue')
                for r in x['data']:
                    try:
                        d=utc(r['time']).date().isoformat();k=r['metric'];v=float(r['value'])
                        if (k=='f107' and 50<=v<=400) or (k=='ap' and 0<=v<=400):day.setdefault(d,{})[k]=v
                    except (ValueError,KeyError,TypeError):continue
        except (OSError,ValueError,KeyError,TypeError) as e:warnings.append(url+': '+str(e)[:180])
    return {'issued_at':iso(now),'observed_kp':obs,'estimated_kp':estimated,'predicted_kp':pred,'observed_flux':flux,'daily_forecast':day,'warnings':warnings}
def merge_obs(archive,new,now):
    cutoff=now-timedelta(days=365)
    for key in ('observed_kp','observed_flux'):
        a=archive.setdefault(key,{});a.update(new[key]);archive[key]={k:v for k,v in a.items() if utc(k)>=cutoff}
    return archive

def forcing(t,issue,archive,drivers,quiet=False):
    """Storm-time 7 Ap inputs; missing historical/future slots stay missing.
    Daily NOAA Ap only as explicit low-resolution future fallback. 81-day trailing
    F10.7 uses >=60 days; shorter (>=20) explicitly labelled proxy.
    """
    obs=archive['observed_kp'];daily=drivers['daily_forecast'];pred=drivers['predicted_kp'];est=drivers['estimated_kp'];s=slot(t); modes=set(); vals=[]
    for j in range(20):
        q=s-timedelta(hours=3*j);k=iso(q)
        if q+timedelta(hours=3)<=issue and k in obs:v=ap(obs[k]);modes.add('observed')
        elif q<=issue and k in est:v=ap(est[k]);modes.add('estimated')
        elif q+timedelta(hours=3)>issue and k in pred:v=ap(pred[k]);modes.add('3h_forecast')
        elif q+timedelta(hours=3)>issue and 'ap' in daily.get(q.date().isoformat(),{}):v=daily[q.date().isoformat()]['ap'];modes.add('daily_ap_fallback')
        else:return None
        vals.append(v)
    flux=archive['observed_flux'];prev=(t-timedelta(days=1)).date().isoformat();f=flux.get(prev)
    if f is not None and utc(f[0])<=issue:fv=f[1];fm='observed'
    elif prev>=issue.date().isoformat() and 'f107' in daily.get(prev,{}):fv=daily[prev]['f107'];fm='forecast'
    else:
        candidates=[(d,v[1]) for d,v in flux.items() if d<=prev and utc(v[0])<=issue and utc(d)>=issue-timedelta(days=4)]
        if not candidates:return None
        fv=max(candidates)[1];fm='persistence'
    past=[v[1] for d,v in flux.items() if utc(v[0])<=issue and issue-timedelta(days=81)<=utc(d)<issue]
    if len(past)<20:return None
    aa=[mean(vals[:8]),*vals[:4],mean(vals[4:12]),mean(vals[12:20])]
    return {'f107':fv,'f107a':mean(past),'flux_days':len(past),'aps':[4.]*7 if quiet else aa,'mode':sorted(modes),'flux_mode':fm,'f107a_mode':'trailing_81d' if len(past)>=60 else 'short_trailing_proxy','kp':pred.get(iso(s),est.get(iso(s),obs.get(iso(s))))}
