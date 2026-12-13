"""Research-only debris history; no active spacecraft; publish aggregate statistics only."""
import csv, hashlib, io, json, math, gzip, urllib.request
from pathlib import Path
from collections import defaultdict
from datetime import timedelta
from drivers import utc,iso
MU=3.986004418e14;R=6371e3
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
            if not all(map(math.isfinite,(n,e,i,a))) or not (0<=e<=.02 and 180< (a*(1-e)-R)/1000 and group(h,i)) or t>now or t<now-timedelta(days=365):continue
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
    """Opt-in only; documented debris groups; stop on HTTP error until reset."""
    if not groups or state.get('blocked'):return [],[]
    allowed={'fengyun-1c-debris','cosmos-2251-debris','iridium-33-debris'}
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
        except (OSError,ValueError) as e:state['blocked']=True;warnings.append(g+': '+str(e)[:120]);break
    return rows,warnings

def ingest(history,rows,now):
    cutoff=iso(now-timedelta(days=365));existing={(r['id'],r['epoch']):r for r in history if r['epoch']>=cutoff}
    for r in rows:
        if r['epoch']>=cutoff:
            # Keep first-seen element and its availability timestamp, not a revised fit.
            existing.setdefault((r['id'],r['epoch']),dict(r,received_at=iso(now)))
    return sorted(existing.values(),key=lambda r:(r['id'],r['epoch']))
