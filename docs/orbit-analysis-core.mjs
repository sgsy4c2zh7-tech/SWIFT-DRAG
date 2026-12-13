import {selectFactor} from './calibration.mjs';
export const LEVELS=[10,30,50];
export function series(data,alt,inc,b,mode='base'){
  const a=data.alts.indexOf(alt),i=data.incs.indexOf(inc);
  if(a<0||i<0||!Number.isFinite(b)||b<.001||b>.2||!(data.b_ref>0))return [];
  const {factor,model}=selectFactor(data,alt,inc,mode);const scale=b/data.b_ref*factor;
  const read=(f,k)=>{const v=f[k]?.[a]?.[i];return Number.isFinite(v)?v*scale:null};
  return data.frames.map(f=>{
    const valid=f.status==='AVAILABLE',rate=valid?read(f,'rate_m_day'):null,quietRate=valid?read(f,'quiet_rate_m_day'):null,loss=valid?read(f,'loss_m'):null,quiet=valid?read(f,'quiet_m'):null;
    const extraRate=rate!==null&&quietRate!==null?rate-quietRate:null;
    return {model,factor,hour:f.hour,time:f.time,rate,quietRate,loss,quiet,extra:loss!==null&&quiet!==null?loss-quiet:null,extraRate,percent:extraRate!==null&&quietRate>0?100*extraRate/quietRate:null,kp:f.kp??null,f107:f.f107??null,f107a:f.f107a??null,flux_mode:f.flux_mode??null,f107a_mode:f.f107a_mode??null};
  });
}
export function level(r,min=5,levels=LEVELS){if(!Number.isFinite(r?.percent)||!Number.isFinite(r?.extraRate))return null;if(r.extraRate<min)return 0;return levels.reduce((n,t)=>n+(r.percent>=t?1:0),0);}
export function milestones(rows,min=5,step=.5,levels=LEVELS){
  const out=[null,null,null];let peak=null;
  rows.forEach((r,i)=>{if(Number.isFinite(r.extraRate)&&(peak===null||r.extraRate>peak.extraRate))peak=r;
    if(i===0)return;const prev=rows[i-1];if(Math.abs(r.hour-prev.hour-step)>1e-7)return;
    const a=level(prev,min,levels),b=level(r,min,levels);if(a===null||b===null)return;
    out.forEach((v,j)=>{if(v===null&&a>=j+1&&b>=j+1)out[j]=prev.hour;});
  });return {onset:out[0],noticeable:out[1],high:out[2],peak:peak?.extraRate>0?peak.hour:null,peakExtra:peak?.extraRate>0?peak.extraRate:null};
}
export function crossing(rows,threshold){return rows.find(r=>Number.isFinite(r.extra)&&r.extra>=threshold)?.hour??null;}
