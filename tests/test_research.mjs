import test from 'node:test';import assert from 'node:assert/strict';import {modelResponse} from '../docs/research-core.mjs';
const rows=Array.from({length:10},(_,i)=>({hour:i*.5,kp:i>=2?5:3,extraRate:i>=4?12:0,percent:i>=4?20:0}));
test('model response lag',()=>{const r=modelResponse(rows);assert.equal(r.kpOnset,1);assert.equal(r.onset,2);assert.equal(r.lag,1)});
test('missing and ongoing event',()=>{assert.equal(modelResponse(rows.filter((_,i)=>i!==1)).lag,null);assert.equal(modelResponse(rows.map(r=>({...r,kp:5}))).lag,null);assert.equal(modelResponse(rows.map(r=>({...r,kp:null}))).lag,null)});
