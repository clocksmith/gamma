// CPU contract test for a proposed recurrent arm. Does not edit the runtime.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {deriveFixedLoopScheduleSteps} from './node_modules/dopplerx/src/config/schema/execution/execution-schedule.schema.js';
const manifest=JSON.parse(fs.readFileSync(process.env.MODEL+'/manifest.json'));
const {executionSchedule,layerPattern}=manifest.inference;
const steps=deriveFixedLoopScheduleSteps(executionSchedule,layerPattern.layerTypes);
function capture(step,first){
  if(step.weightLayerId===17){
    assert.deepEqual([17,29,41][step.passId],step.stepId);
    return first===17 && step.passId===0 && !step.readsPriorPass;
  }
  return step.weightLayerId===23 || (first===22 && step.weightLayerId===22);
}
const repeated=steps.filter(s=>s.weightLayerId===17);
assert.deepEqual(repeated.map(s=>s.stepId),[17,29,41]);
assert.deepEqual(repeated.map(s=>s.passId),[0,1,2]);
assert.throws(()=>capture({...repeated[2],passId:0},17));
const result={repeated};
for(const first of [17,22]){
  const slots=steps.filter(s=>capture(s,first)).map(s=>s.stepId);
  assert.deepEqual(slots,[first===17?17:46,47]);
  result[first]=slots;
}
console.log(JSON.stringify(result,null,2));
