// Independent numerical replay in the file consumer, including removal and invalid packets.
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {fields,kinds,attachToDraft,stride} from './read.mjs';

const [folder,samples,job]=process.argv.slice(2);
const {identity,margins,checks}=JSON.parse(readFileSync(job));
const start=performance.now(),input=readFileSync(samples);
assert.equal(input.byteLength,margins.length*4*stride);
const packets={};
for(const k of kinds)packets[k]=fields.map(f=>readFileSync(join(folder,k,f+'.sgr')));
const load=performance.now()-start;
const summary={load,worst:0,tests:0,transitions:0,active:[],first:[]};
for(const [i,values] of margins.entries()){
  const block=input.subarray(i*4*stride,(i+1)*4*stride);
  for(const [name,plan] of Object.entries(checks)){
    const limited=['early','early_terminal','first'].includes(name);
    const a=performance.now();
    const session=attachToDraft(limited?block.subarray(0,stride):block,limited?values.slice(0,1):values,identity);
    const b=performance.now();
    const on=j=>session.attach(fields[j],packets[plan.variants[j]][j],plan.ids[j]);
    for(let j=0;j<4;j++)on(j);
    const c=performance.now(),v=session.inspect(),d=performance.now();
    for(const [j,k] of fields.entries()){
      const delta=Math.abs(v[k]-plan.outputs[i][j]);
      summary.worst=Math.max(summary.worst,delta);
      assert(delta<1e-8 && ((v[k]>0)===(plan.outputs[i][j]>0)));
      summary.tests++;
      assert(session.detach(k));
    }
    const e=performance.now();
    if(name==='adaptive'||name==='first'){
      summary[name==='first'?'first':'active'].push([b-a,c-b,d-c,e-d]);
      // In a cyclic Gray code exactly one active file changes at every step.
      let previous=0;
      for(let m=1;m<=16;m++){
        const mask=(m^(m>>1))&15;
        const real=m===16?0:mask;
        const j=Math.log2(previous^real);
        assert(Number.isInteger(j));
        if(real&(1<<j))on(j);else assert(session.detach(fields[j]));
        const expected=Object.fromEntries(fields.flatMap((k,i)=>(real>>i)&1?[[k,v[k]]]:[]));
        assert.deepEqual(session.inspect(),expected);
        summary.transitions++;
        previous=real;
      }
      if(!i){
        on(0);
        const bad=Buffer.from(packets[plan.variants[0]][0]);bad[20]^=1;
        assert.throws(()=>session.attach(fields[0],bad,plan.ids[0]));
        assert.throws(()=>session.attach(fields[0],packets[plan.variants[1]][1],plan.ids[1]));
        assert.throws(()=>session.attach(fields[0],packets[plan.variants[0]][0],'0'.repeat(64)));
        assert.deepEqual(session.inspect(),{[fields[0]]:v[fields[0]]});
      }
    }
    session.clear();assert.deepEqual(session.inspect(),{});
  }
}
process.stdout.write(JSON.stringify(summary)+'\n');
