// Exercise the actual local Reploid scheduler, parser, revision book and byte format.
// Simulated tensors. Supply a model directory to exercise the real tokenizer.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {Readable} from 'node:stream';

const dir=resolve(process.argv[2]);
const url=n=>pathToFileURL(join(dir,n));
const {trial}=await import(url('trial.mjs'));
const {serve}=await import(url('worker/doppler/controller.mjs'));
const {messages,run}=await import(url('worker/doppler/review.mjs'));
const {define,unpack,key}=await import(url('worker/doppler/spec.mjs'));
const pack=JSON.parse(readFileSync(join(dir,'inputs.json')));
const identity='sha256:ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17';
let encode=t=>({' Yes':[155156],' No':[150166]})[t]??Array.from(t,c=>c.codePointAt(0)%99001);
if(process.argv[3]){
  const src=process.argv[3];
  const {Tokenizer}=await import(url('worker/doppler/src/inference/tokenizer.js'));
  const {parseManifest}=await import(url('worker/doppler/src/formats/rdrr/parsing.js'));
  const t=new Tokenizer();
  await t.initialize(parseManifest(readFileSync(join(src,'manifest.json'),'utf8')),
                  {loadTokenizerJson:async()=>readFileSync(join(src,'tokenizer.json'),'utf8')});
  encode=s=>t.encode(s);
  assert.deepEqual(encode(' voices'),[193067]);
}
assert.equal(pack.grammar.tokens['1'],155156);
assert(!('cases'in pack)&&!('feedback'in pack));
const bad=Buffer.from('{"op":"x","op":"close"}\n'+'z'.repeat(70000)+'\n[3]\n{"op":"hi"}\n');
const parsed=[];
for await(const v of messages(Readable.from([bad.subarray(0,65550),bad.subarray(65550)])))parsed.push(v);
assert.deepEqual(parsed,[null,null,[3],{op:'hi'}]);
const encodeReq=x=>Buffer.from(JSON.stringify(x)+'\n');

class Channel {
  constructor(){this.receivers=[];this.pending=[];}
  emit(data){if(this.receivers.length)this.receivers.shift()(data);else this.pending.push(data);}
  receive(){if(this.pending.length)return Promise.resolve(this.pending.shift());return new Promise(f=>this.receivers.push(f));}
}
async function test(use){
  const logData=[];
  let ids=[],prefix=0,armed=null;
  const live={lessons:0,chat:0,rebuild:0};
  const io={identity,pack,encode,log:(e,p)=>logData.push([e,p]),mem:()=>({}),stats(n){
    assert.equal(ids.length-prefix,n);
    return {routes:key(ids),visits:n*48};
  },async reset(){ids=[];prefix=0;},
  async restore(s){assert(s.alive);ids=s.ids.slice();prefix=ids.length;},
  async push(row){ids.push(...row);},
  async signature(){return key(ids);},
  async cache(row,name){
    assert.deepEqual(ids,row);
    const k=name[0]==='job'?'lessons':name[0];
    live[k]++;
    const item={ids:row.slice(),alive:true,ticket:key(name),
      snap:{signature:key(row),destroy(){assert(item.alive);item.alive=false;live[k]--;}}};
    return item;
  },
  async choose(words,options){
    ids.push(...words);
    const hash=key(ids),gap=(parseInt(hash.slice(0,4),16)%999-500)/80;
    return {hash,scores:[0,gap],chosen:options[Number(gap>0)]};
  },
  async probe(h,d,arm,s,phase){assert(s.alive);return [{hash:key(s.ids),chosen:'unit'}];},
  deviceReader:{arm(n){assert.equal(armed,null);armed=n;},
    async finish(){
      assert.equal(armed,ids.length);armed=null;
      const v=new Float32Array(13824),p=ids[ids.length-5];
      for(let i=0;i<v.length;i++)v[i]=((i*11+p+ids.length)%97-40)/39;
      return Buffer.from(v.buffer);
    }},
  shelf:()=>Object.fromEntries(Object.entries(live).map(([k,n])=>[k,{retained:{slots:n,bufferBytes:16*n}}]))};
  if(!use){await run(io);return;}
  const out=new Channel(),input=new Channel();
  async function* take(){for(;;){const b=await input.receive();if(b===null)return;yield b;}}
  const done=serve(io,messages(take()),async response=>out.emit(JSON.parse(JSON.stringify(response))));
  const receive=()=>Promise.race([out.receive(),done.then(()=>{throw Error('Closed channel');})]);
  assert((await receive()).ready);
  const result=await Promise.race([use(async r=>{input.emit(encodeReq(r));return receive();}),done.then(()=>{throw Error('Aborted');})]);
  input.emit(null);
  await done;
  assert.equal(armed,null);
  assert.deepEqual(live,{lessons:0,chat:0,rebuild:0});
  assert.equal(logData.filter(([e])=>e==='verified').length,1);
  assert(!JSON.stringify(logData).includes('orange print'));
  return result;
}
if(process.argv[4]==='port'){
  await test(null);
  process.exit(0);
}
if(process.argv[4]==='interactive'){
  const {terminal}=await import(url('terminal.mjs'));
  await test(terminal);
  process.exit(0);
}
const t=await test(r=>trial(r,null));
const u=await test(r=>trial(r,t));
assert.equal(t.final,t.original);assert.notEqual(u.final,u.original);
assert.deepEqual(t.reference,u.reference);
const art={id:'prints',title:'Open studio desk',questions:[
  'Do I put this on the pickup shelf?', 'Do I add a backing board?']};
const settings={op:'open',scope:'studio',jobs:[art]};
const load={op:'load',job:'prints',approved:t.packet.approval,data:t.packet.data};
for(const d of [{...settings,scope:'gallery'},{...settings,jobs:[{...art,title:'Different job'}]}]){
  const {definition}=define(d,pack,identity,encode);
  assert.throws(()=>unpack(definition,identity.slice(7),'prints',load.data,load.approved),/belong/);
}
await test(async r=>{
  const jobs=Array.from({length:20},(_,i)=>({...art,id:'demo-'+i,title:'Local task '+i}));
  assert(!(await r({...settings,jobs:jobs.concat(art)})).ok);
  assert(!(await r({...settings,jobs:[art,art]})).ok);
  assert(!(await r({...settings,jobs:[{...art,id:'constructor'}]})).ok);
  assert((await r({...settings,jobs})).ok);
  assert(!(await r(load)).ok);
  for(let i=0;i<20;i++){
    const job=jobs[i].id;
    const items=[{job,text:'A new print for room '+i}];
    const reply=await r({op:'teach',items});
    assert(reply.ok&&reply.ticket);
    assert((await r({op:'confirm',ticket:reply.ticket,answers:['10']})).ok);
    assert(!(await r({op:'ask',items:[...items,...items]})).ok);
    assert((await r({op:'ask',items,keep:i%3===0})).ok);
  }
  assert.equal((await r({op:'status'})).totals.enabled,20);
  const ticket=await r({op:'teach',items:[{job:jobs[0].id,text:'Canceled at EOF.'}]});
  assert(ticket.ok);
});
console.log('Two fresh sessions, twenty jobs, reload, removal, interrupted feedback, untrusted input and replay passed.');
