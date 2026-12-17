// Failure injection uses a synthetic model but real correction files.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {lessonBook} from './book.mjs';

const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const owner='local-owner';
const one={job:'letters',message:[200000,200004,13,200010]};
const two={job:'claims',message:[200000,200004,14,200010]};
const enabled=[one,two].map(x=>x.job);
const headers=Object.fromEntries(enabled.map((j,i)=>[j,[200002,200004,50+i,200010]]));
const jobs=Object.fromEntries(enabled.map(j=>[j,hash(j)]));
const grammar={parts:[[200001,200004,16,13],[198,17,13]],tokens:{0:1201,1:1523},end:[200010]};
const initial=[7,8,9],common={ids:initial};
let seq=[],live=0,steps=0,at=0,fail=0;
const restore=async entry=>{seq=entry.ids.slice();};
const push=async ids=>{seq.push(...ids);steps++;};
const choose=async ids=>{
  await push(ids);
  const h=hash(seq),delta=(parseInt(h.slice(0,2),16)-125)/57;
  return {hash:h,chosen:delta>0?'1':'0',scores:[0,delta]};
};
const stats=n=>({calls:n,route:hash(seq)});
const deviceReader={
  arm(n){assert.equal(at,0);at=n;},
  async finish(){
    assert.equal(at,seq.length);at=0;
    const raw=new Float32Array(2304*6);
    for(let i=0;i<raw.length;i++)raw[i]=((i+seq.length)%131-65)/64;
    return Buffer.from(raw.buffer);
  }
};
const cache=async ids=>{
  if(fail&&!--fail)throw Error('Write fault');
  assert.deepEqual(ids,seq);
  let open=true;live++;
  return {ids,snap:{signature:hash(ids),destroy(){assert(open);open=false;live--;}}};
};
const service=()=>lessonBook({owner,model:hash('model'),profile:hash('profile'),jobs,headers,grammar,
                             common,restore,cache,choose,push,stats,deviceReader});
const app=service();
const snap=()=>enabled.map(j=>app.inspect(owner,j));
for(const x of enabled)app.grant(owner,x);
assert.throws(()=>app.grant(owner,'letters'));
assert.throws(()=>app.revoke('intruder','letters'),/Wrong owner/);
await assert.rejects(app.ask('intruder',[one]),/Wrong owner/);
await assert.rejects(app.ask(owner,[one,one]));
await assert.rejects(app.ask(owner,[one,{...two,message:[200000,200004,200002,200010]}]));
assert.equal(steps,0);
const first=await app.ask(owner,[one,two],{teach:true});
assert.throws(()=>app.undo(owner,one.job),/Settle/);
await assert.rejects(app.confirm(owner,'invalid',['11','00']),/Stale/);
await assert.rejects(app.confirm(owner,first.ticket,['01','0x']));
app.decline(owner,first.ticket);
assert.equal(live,0);
const aborted=new AbortController();
await assert.rejects(app.ask(owner,[one,two],{teach:true,signal:aborted.signal,
  onChoice(i,c){if(i===1&&!c)aborted.abort(Error('Interrupted'));}}),/Interrupted/);
assert.equal(live,0);
const a=await app.ask(owner,[one,two],{teach:true});
assert.notEqual(a.ticket,first.ticket);
await assert.rejects(app.confirm(owner,first.ticket,['01','00']),/Stale/);
fail=2;
await assert.rejects(app.confirm(owner,a.ticket,['11','10']),/Write fault/);
assert.equal(live,0);
assert(snap().every(x=>x.examples===0));
const r=await app.ask(owner,[one,two],{teach:true});
const b=app.confirm(owner,r.ticket,['11','10']);
await assert.rejects(app.ask(owner,[one]),/unavailable/);
await b;
assert.equal(live,2);
const initialVersions=snap();
const measured=steps;
app.undo(owner,'letters');
assert.equal(app.inspect(owner,'letters').examples,0);
assert.deepEqual(snap()[1],initialVersions[1]);
assert.throws(()=>app.undo(owner,'letters'));
app.redo(owner,'letters');
assert.equal(steps,measured);
assert.deepEqual(snap(),initialVersions);
assert.equal(app.totals(owner).versions,2);
const exported=app.save(owner,'letters'),approval=exported.approval;
const v=await app.ask(owner,[one],{teach:true});
await app.confirm(owner,v.ticket,['00']);
assert.equal(app.totals(owner).versions,3);
assert.equal(live,3);
app.undo(owner,'letters');
assert.equal(app.inspect(owner,'letters').approval,approval);
const w=await app.ask(owner,[one],{teach:true});
await app.confirm(owner,w.ticket,['01']);
assert.throws(()=>app.redo(owner,'letters'));
assert.equal(live,3);
app.undo(owner,'letters');
app.revoke(owner,'letters');
assert.equal(live,1);
await assert.rejects(app.ask(owner,[two,one]),/unavailable/);
app.grant(owner,'letters');
const bad=structuredClone({file:exported.file});
const corrupt={...exported,file:Buffer.from(bad.file)};
corrupt.file[22]^=1;
await assert.rejects(app.install(owner,'letters',corrupt,approval),/Approval mismatch/);
await assert.rejects(app.install(owner,'letters',exported,'0'.repeat(64)),/Approval mismatch/);
await app.install(owner,'letters',exported,approval);
assert.equal(app.inspect(owner,'letters').history,initialVersions[0].history);
assert.equal(live,2);
exported.readers[0].fill(0);
assert.equal(app.save(owner,'letters').approval,approval);
await assert.rejects(app.install(owner,'letters',exported,approval),/Revoke/);
for(let i=1;i<16;i++){
  const ask=await app.ask(owner,[two],{teach:true});
  await app.confirm(owner,ask.ticket,['01']);
}
assert.equal(app.inspect(owner,'claims').examples,16);
await assert.rejects(app.ask(owner,[two],{teach:true}),/window full/);
const q=await app.ask(owner,[two]);
assert.equal(q.ticket,null);
await app.ask(owner,[one],{teach:true});
app.close(owner);
assert.equal(live,0);
assert.throws(()=>app.grant(owner,'claims'));
console.log('Two verified files, rejection, pair abort, write failure, fork, revoke, restore, limit and cleanup passed.');
