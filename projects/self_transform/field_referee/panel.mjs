// Physical one-fork development panel. No references or tool invocation in this process.
import assert from 'node:assert/strict';
import {BAR, END, EQ, LIMIT, bestId, language, logTotal, uncertainty} from './grammar.mjs';
import {sha, key} from './rivals.mjs';
import {lens} from './lens.mjs';

const now=()=>performance.now();
const digest=row=>sha(Buffer.from(row.buffer,row.byteOffset,row.byteLength));

export async function prefix(io,q,readout) {
  const {pack,reset,next,deviceReader}=io, ids=[], legal=language(pack,q);
  await reset();
  let row=await next(q.ids), chosen;
  do {
    chosen=bestId(row,legal(ids));
    ids.push(chosen);
    if(chosen===BAR)deviceReader.arm(q.ids.length+ids.length);
    row=await next([chosen]);
  } while(chosen!==BAR);
  const t=now();
  const block=await deviceReader.finish();
  const options=legal(ids);
  const signals={...uncertainty(row,options),...readout.measure(block,options,row),state:sha(block)};
  signals.readoutMs=now()-t;
  return {ids,row,legal,signals};
}

// Force exactly one prefix-conditioned name including '='. All later token
// decisions, including optional fields and termination, belong to Inkling.
export async function finish(io,start,role=null,signal=null) {
  const {next,pack}=io, ids=start.ids.slice();
  const forced=role===null?[]:span(pack,role,start.optional);
  let logp=0,row=start.row;
  const hashes=[];
  for(let i=0;ids.length<LIMIT;i++) {
    const options=start.legal(ids);
    const id=forced[i]??bestId(row,options);
    assert(options.includes(id));
    if(i<forced.length)logp+=row[id]-logTotal(row);
    ids.push(id);
    row=await next([id]);
    signal?.throwIfAborted();
    hashes.push(digest(row));
    if(id===END) {
      assert(i+1>=forced.length);
      if (!start.optional || id!==forced[0]) assert(ids.indexOf(EQ,start.ids.length)>start.ids.length);
      return {ids,logp,steps:key(hashes),after:hashes.at(-1)};
    }
  }
  throw Error('termination missing');
}

export function roleOf(pack,start,ids) {
  const needle=ids.slice(start.ids.length,ids.indexOf(EQ));
  const index=pack.roles.findIndex(name=>name.length===needle.length&&name.every((x,i)=>needle[i]===x));
  assert(index>=0);
  return index;
}

export function span(pack,role,optional) {
  if(!optional) return pack.roles[role].concat(EQ);
  return role===pack.roles.length?[END]:[BAR,...pack.roles[role],EQ];
}

export function valid(legal,ids,suffix) {
  const path=ids.slice();
  for (const id of suffix) {
    if(!legal(path).includes(id))return false;
    path.push(id);
  }
  return true;
}

async function second(io,q,base,initial,checkpoint,readout,info,live) {
  const {pack,signature,snapshot,next,deviceReader,log,mem}=io;
  const init=now();
  const ids=base.ids.slice(0,base.ids.findIndex((x,i)=>i>initial.ids.length&&(x===BAR||x===END)));
  const suffix=ids.slice(initial.ids.length);
  assert(suffix.length>=3&&suffix.includes(EQ));
  await checkpoint.restore(q.ids.concat(initial.ids),suffix);
  let row;
  for(let i=0;i<suffix.length;i++){
    if(i===suffix.length-1)deviceReader.arm(q.ids.length+ids.length);
    row=await next([suffix[i]]);
  }
  const raw=await deviceReader.finish();
  const fork={row,ids,optional:true,legal:initial.legal};
  const legal=fork.legal(ids);
  const leading=[BAR,END].filter(x=>legal.includes(x));
  assert.equal(bestId(row,legal),base.ids[ids.length]);
  assert(leading.includes(END));
  const signals={...uncertainty(row,leading),...readout.measure(raw,leading,row),state:sha(raw)};
  const roles=Array.from({length:39},(_,i)=>i).filter(j=>valid(fork.legal,ids,span(pack,j,true)));
  const baseRole=roles.find(j=>span(pack,j,true).every((x,i)=>x===base.ids[ids.length+i]));
  assert(Number.isInteger(baseRole));
  const root=q.ids.concat(ids),saved=await snapshot(root);
  try {
    const before=await signature(),branches=[];
    for(const role of roles){
      const t=now();
      await saved.restore(root,span(pack,role,true));
      const ms=now()-t;
      if(role===baseRole) assert.equal(await signature(),before);
      const b=await finish(io,fork,role);
      const usage=io.stats(b.ids.length-ids.length);
      if(role===baseRole) {
        assert.deepEqual(b.ids,base.ids);
        assert.equal(b.after,base.after);
        assert.equal(await signature(),live);
      }
      branches.push({role,...b,ms:now()-t,restoreMs:ms,routes:usage.routes});
      if(branches.length%10===0)log('branches',{...info,optional:true,n:branches.length,elapsed:now()-init,...mem()});
    }
    await saved.restore(root,[END]);
    assert.equal(await signature(),before);
    log('optional',{...info,prefix:ids,base:base.ids,baseRole,signals,branches,
      parity:true,signature:before,ms:now()-init,bytes:saved.size,...mem()});
  } finally {saved.destroy();}
}

async function panel(io,q,readout,index) {
  const {pack,stats,log,mem,activity,snapshot,signature}=io;
  const init=now(), peer=activity();
  const start=await prefix(io,q,readout);
  const root=q.ids.concat(start.ids),enter=now();
  const before=await signature();
  const saved=await snapshot(root);
  const cap=now()-enter;
  const info={index,case:q.case};
  const baseline=await finish(io,start);
  const baseMs=now()-init-cap;
  const baseRole=roleOf(pack,start,baseline.ids);
  const liveDigest=await signature();
  const liveStats=stats(q.ids.length+baseline.ids.length);
  log('base',{...info,ids:baseline.ids,baseRole,baseMs,cap,root:key(root),before,liveDigest,
    signature:digest(start.row),signals:start.signals,bytes:saved.size,...liveStats,...mem()});
  const branches=[];
  try {
    const order=pack.roles.map((_,i)=>i).sort((a,b)=>key([q.case,a]).localeCompare(key([q.case,b])));
    for (const role of order) {
      const t=now();
      await saved.restore(root,pack.roles[role]);
      const ms=now()-t;
      if(role===baseRole||branches.length===0) assert.equal(await signature(),before);
      const b=await finish(io,start,role);
      const usage=stats(b.ids.length-start.ids.length);
      if(role===baseRole) {
        assert.deepEqual(b.ids,baseline.ids);
        assert.equal(b.steps,baseline.steps);
        assert.equal(b.after,baseline.after);
        assert.equal(await signature(),liveDigest);
      }
      branches.push({role,...b,ms:now()-t,restoreMs:ms,routes:usage.routes});
      if(branches.length%10===0)log('branches',{...info,n:branches.length,elapsed:now()-init,...mem()});
    }
    await saved.restore(root,[END]);
    assert.equal(await signature(),before);
    await second(io,q,baseline,start,saved,readout,info,liveDigest);
  } finally {saved.destroy();}
  const done=activity();
  log('panel',{...info,base:baseline.ids,baseRole,branches,ms:now()-init,peerNs:done-peer,
    parity:true,signature:before,after:baseline.after,...mem()});
}

export async function run(io) {
  const {pack,raw,model,log}=io;
  const readout=lens(JSON.parse(raw),model,pack);
  const a=Number(process.env.START??0);
  const b=Number(process.env.STOP??pack.items.length);
  assert(Number.isInteger(a)&&Number.isInteger(b)&&0<=a&&a<b&&b<=pack.items.length);
  log('range',{a,b,readoutBytes:readout.bytes,practice:pack.practice});
  for(let i=a;i<b;i++) await panel(io,pack.items[i],readout,i);
}
