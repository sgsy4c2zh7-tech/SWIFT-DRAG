"""NRLMSIS 2.1 gridded density and orbit-population exposure, not orbit determination."""
import math
import numpy as np
from datetime import timedelta
from drivers import forcing,iso
from debris import MU,R,ALT,INC,BANDS,IBANDS
LATS=np.arange(-90,91,10);LONS=np.arange(-180,180,15);BREF=.02

def density(t,driver,alts,lats,lons):
    import pymsis
    a,la,lo=np.meshgrid(alts,lats,lons,indexing='ij');n=a.size
    out=pymsis.calculate(np.full(n,np.datetime64(t.replace(tzinfo=None),'s')),lo.ravel(),la.ravel(),a.ravel(),f107s=np.full(n,driver['f107']),f107as=np.full(n,driver['f107a']),aps=np.tile(driver['aps'],(n,1)),version=2.1,geomagnetic_activity=-1)
    v=np.asarray(out)[:,0].reshape(a.shape)
    if not np.all(np.isfinite(v)&(v>0)):raise ValueError('invalid MSIS density')
    return v

def orbit_mean(grid,inc):
    # Randomized orbital planes / local times; circular orbit quadrature.
    lat=np.degrees(np.arcsin(np.sin(np.radians(inc))*np.sin(np.linspace(0,2*np.pi,96,endpoint=False))))
    zonal=grid.mean(axis=2)
    return np.array([np.interp(lat,LATS,v).mean() for v in zonal])
def rate(rho,h,b=BREF):return rho*b*np.sqrt(MU*(R+np.asarray(h)*1000)) # positive loss m/s

def forecast(issue,archive,drivers,calc=density,step_minutes=30):
    grids=[]; rows=[]; frames=[];timeline=[];cum=np.zeros((len(ALT),len(INC)));qc=cum.copy();valid=True;prev=None
    for k in range(72*60//step_minutes+1):
        t=issue+timedelta(minutes=k*step_minutes);f=forcing(t,issue,archive,drivers);q=forcing(t,issue,archive,drivers,True)
        if f is None:
            valid=False;prev=None;frames.append({'time':iso(t),'status':'DRIVER_MISSING'});timeline.append({'hour':k*step_minutes/60,'time':iso(t),'status':'DRIVER_MISSING'});continue
        g=calc(t,f,ALT,LATS,LONS);quiet=calc(t,q,ALT,LATS,LONS);o=np.stack([orbit_mean(g,i) for i in INC],axis=1);oq=np.stack([orbit_mean(quiet,i) for i in INC],axis=1)
        rr=rate(o,np.array(ALT)[:,None]);rq=rate(oq,np.array(ALT)[:,None]);
        if prev is not None and valid:cum+=(rr+prev[0])*step_minutes*30;qc+=(rq+prev[1])*step_minutes*30
        prev=rr,rq;h=k*step_minutes/60
        frames.append({'time':iso(t),'status':'AVAILABLE','mode':f['mode'],'flux_mode':f['flux_mode'],'f107a_mode':f['f107a_mode'],'kp':f['kp'],'f107':f['f107'],'f107a':f['f107a'],'flux_days':f['flux_days'],'center_observed_days':f['center_observed_days'],'center_forecast_days':f['center_forecast_days']})
        # Preserve the exact quadrature/integration used by the main forecast.
        matrix=lambda x:np.round(x,6).tolist()
        timeline.append({'hour':h,'time':iso(t),'status':'AVAILABLE','rate_m_day':matrix(rr*86400),'quiet_rate_m_day':matrix(rq*86400),'loss_m':matrix(cum) if valid else None,'quiet_m':matrix(qc) if valid else None,'kp':f['kp'],'f107':f['f107'],'f107a':f['f107a'],'flux_mode':f['flux_mode'],'f107a_mode':f['f107a_mode']})
        # Dense map frames only every 3h, log density float32 for compact transport.
        if k%(180//step_minutes)==0:grids.append({'hour':h,'logrho':np.round(np.log10(g),3).tolist(),'ratio':np.round(g/quiet,3).tolist()})
        if h in (24,48,72) and valid:
            for ai,a in enumerate(ALT):
                for ii,i in enumerate(INC):rows.append({'alt':a,'inc':i,'horizon':int(h),'loss_m':round(float(cum[ai,ii]),3),'quiet_m':round(float(qc[ai,ii]),3),'extra_m':round(float(cum[ai,ii]-qc[ai,ii]),3)})
    return {'issued_at':iso(issue),'status':'AVAILABLE' if len(rows)==len(ALT)*len(INC)*3 else ('PARTIAL' if rows or grids else 'DRIVER_MISSING'),'rows':rows,'frames':frames,'map':{'alts':ALT,'lats':LATS.tolist(),'lons':LONS.tolist(),'frames':grids},'b_ref':BREF,'timeline':{'alts':ALT,'incs':INC,'step_minutes':step_minutes,'frames':timeline}}
