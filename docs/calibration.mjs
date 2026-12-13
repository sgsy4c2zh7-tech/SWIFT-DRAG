export const MODEL_NAMES={base:'物理',emp:'経験',ai:'AI',auto:'自動選択'};
export function selectFactor(data,alt,inc,mode='base'){
 const f=data?.model_factors?.[`${alt}:${inc}`]??{};
 const valid=v=>Number.isFinite(v)&&v>=.25&&v<=4;
 if((mode==='auto'||mode==='ai')&&valid(f.ai))return {factor:f.ai,model:'ai'};
 if((mode==='auto'||mode==='ai'||mode==='emp')&&valid(f.emp))return {factor:f.emp,model:'emp'};
 return {factor:1,model:'base'};
}
export function correctedRow(data,r,mode){if(!r)return r;const {factor,model}=selectFactor(data,r.alt,r.inc,mode);const scale=k=>Number.isFinite(r[k])?r[k]*factor:null;return {...r,loss_m:scale('loss_m'),quiet_m:scale('quiet_m'),extra_m:scale('extra_m'),factor,model};}
export function modelLabel(model,requested){return MODEL_NAMES[model]+(requested!=='auto'&&requested!==model?'（代替）':'');}
export function initModel(select){const v=new URLSearchParams(location.search).get('model');if(Object.hasOwn(MODEL_NAMES,v))select.value=v;}
