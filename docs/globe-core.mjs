export const PALETTE=['#244b9b','#277ac9','#24b6c5','#50c889','#d1d454','#f7a33e','#f46a3d','#e83451'];
export const LIMITS={loss_m:[0,10,30,100,300,1000,3000,10000],extra_m:[0,10,30,100,300,1000,3000,10000],logrho:[-16,-15,-14,-13,-12,-11,-10,-9],ratio:[0,.5,1,1.5,2,3,5,10]};
export function color(value,key){if(!Number.isFinite(value))return '#8492a0';if(key==='extra_m'&&value<0)return '#a78bfa';let i=LIMITS[key].findLastIndex(x=>value>=x);return PALETTE[Math.max(0,i)];}
export function orbitPoint(inc,plane,u){const r=Math.PI/180,i=inc*r,p=plane*r;const x=Math.cos(u),y=Math.sin(u)*Math.cos(i),z=Math.sin(u)*Math.sin(i);return {lat:Math.asin(Math.max(-1,Math.min(1,z)))/r,lon:Math.atan2(x*Math.sin(p)+y*Math.cos(p),x*Math.cos(p)-y*Math.sin(p))/r};}
export function interpolate(map,frame,key,alt,lat,lon){const a=map.alts.indexOf(alt),g=frame?.[key]?.[a];if(!g||map.lats.length<2||map.lons.length<2)return null;const lats=map.lats,lons=map.lons;const y=Math.max(lats[0],Math.min(lats.at(-1),lat));let j=lats.findIndex(v=>v>=y);if(j<=0)j=1;const fy=(y-lats[j-1])/(lats[j]-lats[j-1]);const dx=lons[1]-lons[0],xx=((lon-lons[0])%360+360)%360/dx,k=Math.floor(xx)%lons.length,k2=(k+1)%lons.length,fx=xx-Math.floor(xx);const v=[g[j-1]?.[k],g[j-1]?.[k2],g[j]?.[k],g[j]?.[k2]];if(!v.every(Number.isFinite))return null;return (v[0]*(1-fx)+v[1]*fx)*(1-fy)+(v[2]*(1-fx)+v[3]*fx)*fy;}
export function rank(rows,h,key){return rows.filter(r=>r.horizon===h&&Number.isFinite(r[key])).slice().sort((a,b)=>b[key]-a[key]||a.alt-b.alt||a.inc-b.inc);}
export function frameAt(map,hour){return map?.frames?.find(f=>f.hour===hour)??null;}
export function matching(f,m){return !!f?.issued_at&&f.issued_at===m?.issued_at;}
export function keyOf(a,i){return `${a}:${i}`;}
