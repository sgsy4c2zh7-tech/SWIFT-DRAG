import {milestones} from './orbit-analysis-core.mjs';
export function modelResponse(rows,step=.5){
 const m=milestones(rows,5,step,[10,30,50]);const first=rows.find(r=>Number.isFinite(r.kp)&&r.kp>=5);const k=first?.hour??null;
 const end=Math.max(k??0,m.onset??0), prefix=rows.filter(r=>r.hour<=end);
 const complete=prefix.length>0&&prefix[0].hour===0&&prefix.every((r,i)=>Number.isFinite(r.kp)&&Number.isFinite(r.extraRate)&&Number.isFinite(r.percent)&&(i===0||Math.abs(r.hour-prefix[i-1].hour-step)<1e-8));
 return {kpOnset:k,onset:m.onset,peak:m.peak,lag:complete&&k>0&&m.onset>0&&m.onset>=k?m.onset-k:null};
}
