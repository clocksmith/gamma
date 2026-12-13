import {decode,encode} from './packet.mjs';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const json=name=>JSON.parse(readFileSync(name));
const rows=readFileSync('result.jsonl','utf8').trim().split('\n').map(JSON.parse);
const support=json('supports.json');
const pin=rows[0].pin;
for(const task of Object.keys(support)){
  const item=rows.find(r=>r.type==='packet'&&r.task===task);
  const blob=Buffer.from(item.hex,'hex');
  const packet=decode(pin,blob);
  assert.deepEqual(packet.layers,[22,23]);
  assert.deepEqual(packet.rows,support[task].map(({positions,ids,...r})=>({...r,ids:ids.slice(0,2)})));
  assert.deepEqual(encode(pin,22,packet.rows,packet.gains),blob);
}
const slots=json('schedule.json');
assert.deepEqual(slots[17],[17,47]);
assert.deepEqual(slots[22],[46,47]);
assert.deepEqual(slots.repeated.map(s=>[s.stepId,s.passId,s.readsPriorPass]),[[17,0,false],[29,1,true],[41,2,true]]);
