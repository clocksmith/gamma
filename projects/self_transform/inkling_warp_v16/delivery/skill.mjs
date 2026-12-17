// Data only. Authorization belongs to the owner of the current conversation.
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {decode,moves} from './lesson.mjs';
import {count} from './memory.mjs';
const hash=x=>createHash('sha256').update(x).digest('hex');

export const context=(p,model,j)=>hash(JSON.stringify([model,p.profile,p.jobs[j],p.chat,p.role,
  p.headers[j],p.grammar.parts,p.grammar.end,p.grammar.tokens['0'],p.grammar.tokens['1']]));

export function readSkill(data,p,model,j,approved){
  assert(Buffer.isBuffer(data)&&data.length>=84&&data.length<=40000);
  assert(Object.hasOwn(approved,j));
  const stamp=approved[j];
  assert.equal(stamp.bytes,data.length);
  assert.equal(hash(data),stamp.digest);
  assert.equal(data.subarray(0,8).toString(),'IKJOB001');
  assert.equal(data.subarray(20,52).toString('hex'),context(p,model,j));
  assert.equal(data.subarray(-32).toString('hex'),hash(data.subarray(0,-32)));
  let i=52;
  const parts=Array.from({length:3},(_,k)=>{
    const n=data.readUInt32LE(8+4*k);
    assert(n>0&&i+n<=data.length-32);
    const part=data.subarray(i,i+n);i+=n;
    assert.equal(hash(part),stamp.parts[k]);
    return part;
  });
  assert.equal(i,data.length-32);
  const id={model,job:p.jobs[j],profile:p.profile,header:p.headers[j]};
  const rows=decode(id,parts[0],stamp.parts[0]);
  assert.equal(rows.length,p.rounds);
  const records=[0,1].map(field=>{
    const x={data:parts[1+field],approved:stamp.parts[1+field]};
    const ident={model,role:p.profile,job:id.job,field,kind:'small'};
    assert.equal(count(x,ident),rows.length);
    for(const [k,r] of rows.entries())assert.equal(x.data.readUInt32LE(112+456*k),Number(r.label[field]));
    return x;
  });
  return {records,steps:moves(id,rows,p.grammar)};
}
