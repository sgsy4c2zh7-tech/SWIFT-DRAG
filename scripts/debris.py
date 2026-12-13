"""Research-only debris history; no active spacecraft; publish aggregate statistics only."""
import csv, hashlib, io, json, math, gzip, urllib.request
from pathlib import Path
from collections import defaultdict
from datetime import timedelta
from bisect import bisect_left, bisect_right
from statistics import median
from drivers import utc,iso
MU=3.986004418e14;R=6371e3
ELEMENT_DAYS=30
LOSS_DAYS=365
DEFAULT_GROUPS=('fengyun-1c-debris','iridium-33-debris','cosmos-2251-debris')

def resolve_groups(value):
    """Blank means defaults; off explicitly disables downloads."""
    if value.strip().lower() in ('off','none','disabled'):return []
    return list(dict.fromkeys(x.strip().lower() for x in value.split(',') if x.strip())) or list(DEFAULT_GROUPS)
ALT=list(range(200,1001,50)); INC=[0,30,51.6,70,90,98,110]
# Broad, non-operational categories for validation.
BANDS=[(200,300),(300,400),(400,500),(500,600),(600,700),(700,800),(800,900),(900,1001)]
IBANDS=[(0,30),(30,60),(60,85),(85,95),(95,110.01)]
def group(h,i):
    return next((f'{a}-{min(b,1000)}km/{c:g}-{min(d,110):g}deg' for a,b in BANDS for c,d in IBANDS if a<=h<b and c<=i<d),None)
def a_from_mm(n):return (MU/(n*2*math.pi/86400)**2)**(1/3)
def parse_csv(text,now,verified_debris=False):
    out=[]
    for r in csv.DictReader(io.StringIO(text.lstrip('\ufeff'))):
        try:
            name=r.get('OBJECT_NAME','').upper();typ=r.get('OBJECT_TYPE','').upper()
            if not (typ=='DEBRIS' or (verified_debris and (' DEB' in name or name.endswith('DEB')))):continue
            ident=str(int(r['NORAD_CAT_ID']));t=utc(r['EPOCH']);n=float(r['MEAN_MOTION']);e=float(r['ECCENTRICITY']);i=float(r['INCLINATION']);a=a_from_mm(n);h=(a-R)/1000
            if not all(map(math.isfinite,(n,e,i,a))) or not (0<=e<=.02 and 180< (a*(1-e)-R)/1000 and group(h,i)) or t>now or t<now-timedelta(days=ELEMENT_DAYS):continue
            out.append({'id':hashlib.sha256(('SWIFT-DRAG-v1:'+ident).encode()).hexdigest()[:20],'epoch':iso(t),'a_m':a,'h_km':h,'inc':i,'ecc':e,'group':group(h,i)})
        except (KeyError,TypeError,ValueError,ZeroDivisionError,OverflowError):continue
    return out

def sample(rows,selected,cap=8):
    # Stable cohort; do not replace members because of their observed decay.
    latest={}
    for r in rows:
        if r['id'] not in latest or r['epoch']>latest[r['id']]['epoch']:latest[r['id']]=r
    counts=defaultdict(int)
    for g in selected.values():counts[g]+=1
    for i,r in sorted(latest.items()):
        if i not in selected and counts[r['group']]<cap:selected[i]=r['group'];counts[r['group']]+=1
    return [r for r in rows if r['id'] in selected]

def fetch_groups(state,now,groups):
    """Documented debris groups; stop on HTTP error until reset."""
    if not groups:return [],[]
    if state.get('blocked'):return [],[state['last_error']] if state.get('last_error') else []
    allowed=set(DEFAULT_GROUPS)
    if any(g not in allowed for g in groups):return [],['unapproved group; use documented import CSV']
    if state.get('last_attempt') and now-utc(state['last_attempt'])<timedelta(hours=3):return [],[]
    state['last_attempt']=iso(now);rows=[];warnings=[]
    for g in groups:
        try:
            url='https://celestrak.org/NORAD/elements/gp.php?GROUP='+g+'&FORMAT=csv'
            class NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self,*args,**kwargs):return None
            req=urllib.request.Request(url,headers={'User-Agent':'SWIFT-DRAG research','Accept-Encoding':'gzip'})
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=35) as f:
                if f.status!=200:raise ValueError('HTTP '+str(f.status))
                b=f.read(8_000_001)
                if f.headers.get('Content-Encoding')=='gzip':
                    with gzip.GzipFile(fileobj=io.BytesIO(b)) as gz:b=gz.read(16_000_001)
            if len(b)>16_000_000:raise ValueError('oversized file')
            batch=parse_csv(b.decode('utf-8-sig'),now,True)
            if not batch:raise ValueError('no eligible debris or unexpected schema')
            rows+=batch
        except (OSError,ValueError) as e:
            state['blocked']=True;state['last_error']=g+': '+str(e)[:120];warnings.append(state['last_error']);break
    if not warnings:state['last_success']=iso(now);state.pop('last_error',None)
    return rows,warnings

def ingest(history,rows,now,days=ELEMENT_DAYS):
    cutoff=iso(now-timedelta(days=days));end=iso(now);existing={(r['id'],r['epoch']):r for r in history if cutoff<=r['epoch']<=end}
    for r in rows:
        if cutoff<=r['epoch']<=end:
            # Keep first-seen element and its availability timestamp, not a revised fit.
            existing.setdefault((r['id'],r['epoch']),dict(r,received_at=iso(now)))
    return sorted(existing.values(),key=lambda r:(r['id'],r['epoch']))


def daily_loss(history, now):
    """Daily, group-level signed semi-major-axis change proxy; independent of Kp/forecasts.
    Match GP epochs around adjacent UTC midnights, with at most 6h offset;
    normalize the observed interval to 24h. Require five distinct samples.
    """
    by=defaultdict(list)
    for r in history:
        if utc(r['epoch'])<=now and utc(r['received_at'])<=now:by[r['id']].append(r)
    buckets=defaultdict(list)
    for series in by.values():
        series.sort(key=lambda r:r['epoch']);times=[utc(r['epoch']) for r in series]
        if len(times)<2:continue
        first=max(times[0],now-timedelta(days=LOSS_DAYS)).replace(hour=0,minute=0,second=0,microsecond=0)
        last=min(times[-1]+timedelta(hours=6),now-timedelta(hours=6))
        def nearest(t):
            lo=bisect_left(times,t-timedelta(hours=6));hi=bisect_right(times,t+timedelta(hours=6))
            return min(range(lo,hi),key=lambda j:(abs((times[j]-t).total_seconds()),times[j]),default=None)
        end=first
        while end<=last:
            j=nearest(end-timedelta(days=1));k=nearest(end)
            if j is not None and k is not None and j<k:
                a,b=series[j],series[k];hours=(times[k]-times[j]).total_seconds()/3600;change=a['a_m']-b['a_m']
                if 19.2<=hours<=28.8 and abs(b['inc']-a['inc'])<=.1 and abs(b['ecc']-a['ecc'])<=.003 and -1000<=change<=50000:
                    value=change*24/hours
                    for g in ('ALL',a['group']):buckets[end.date().isoformat(),g].append(value)
            end+=timedelta(days=1)
    return [{'day':day,'group':g,'n':len(values),'loss_m_per_day':round(median(values),2)} for (day,g),values in sorted(buckets.items()) if len(values)>=5]

def merge_daily_loss(previous,new,now):
    cutoff=(now.date()-timedelta(days=LOSS_DAYS-1)).isoformat();end=now.date().isoformat()
    out={(r['day'],r['group']):r for r in previous if cutoff<=r['day']<=end}
    for r in new:
        key=r['day'],r['group']
        if cutoff<=r['day']<=end and (key not in out or r['n']>out[key]['n']):out[key]=r
    return [out[k] for k in sorted(out)]
