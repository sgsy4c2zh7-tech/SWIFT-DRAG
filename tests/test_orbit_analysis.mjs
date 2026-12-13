import test from 'node:test';import assert from 'node:assert/strict';import {series,level,milestones,crossing} from '../docs/orbit-analysis-core.mjs';
const f=(hour,r,q,l=10,ql=5)=>({hour,time:'x',status:'AVAILABLE',rate_m_day:[[r]],quiet_rate_m_day:[[q]],loss_m:l===null?null:[[l]],quiet_m:ql===null?null:[[ql]]});
const data={alts:[400],incs:[51.6],b_ref:.02,frames:[f(0,100,100,0,0),f(.5,140,100),f(1,140,100),f(1.5,160,100),f(2,160,100)]};
test('scales reference, subtracts quiet, percent independent of CdA/m',()=>{const r=series(data,400,51.6,.04)[1];assert.equal(r.rate,280);assert.equal(r.loss,20);assert.equal(r.extra,10);assert.equal(r.percent,40);});
test('consecutive onset and max',()=>{const m=milestones(series(data,400,51.6,.02));assert.equal(m.onset,.5);assert.equal(m.noticeable,.5);assert.equal(m.high,1.5);assert.equal(m.peak,1.5);});
test('tiny quiet rate does not trigger alone',()=>{assert.equal(level({percent:200,extraRate:.01}),0);assert.equal(level({percent:null,extraRate:1}),null);});
test('missing frames cannot connect milestones or cumulative',()=>{const d={...data,frames:[f(0,200,100),{hour:.5,status:'DRIVER_MISSING'},f(1,200,100,null,null)]};const r=series(d,400,51.6,.02);assert.equal(r[1].rate,null);assert.equal(r[2].loss,null);assert.equal(milestones(r).onset,null);});
test('threshold crossing and missing',()=>{const r=series(data,400,51.6,.02);assert.equal(crossing(r,5),.5);assert.equal(crossing(r,100),null);});
test('unavailable choice returns empty',()=>assert.deepEqual(series(data,500,51.6,.02),[]));
