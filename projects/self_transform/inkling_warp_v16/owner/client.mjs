// A local, single-user session. No listener. A model answer cannot call these operations.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync} from 'node:fs';
import {createInterface} from 'node:readline';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {trial} from './trial.mjs';
import {terminal} from './terminal.mjs';
const [label,sequence,pid,intent='terminal',last]=process.argv.slice(2);
assert(/^desk[0-9]+$/.test(label)&&sequence==='0'&&/^[0-9]+$/.test(pid));
assert(['trial','reload','terminal'].includes(intent));
assert(process.platform==='linux'&&process.arch==='x64');
const sha=x=>createHash('sha256').update(x).digest('hex');
const source=readFileSync('transfer.sha256','utf8');
for(const row of source.trim().split('\n')){
  const [digest,path]=row.split('  ');
  assert(!path.includes('..')&&!path.startsWith('/'));
  assert.equal(sha(readFileSync(path)),digest);
}
let prior=null;
if(intent==='reload'){
  assert(/^desk[0-9]+$/.test(last)&&last!==label);
  assert.equal(readFileSync(last+'/health','utf8'),'ok\n');
  prior=JSON.parse(readFileSync(last+'/receipt.json','utf8')).result;
  assert.equal(sha(Buffer.from(prior.packet.data,'base64')),prior.packet.approval);
}
const proc=spawn(process.execPath,['guard.mjs',label,sequence,pid],
                 {stdio:['pipe','inherit','inherit','pipe']});
const finished=once(proc,'exit');
const receiver=createInterface({input:proc.stdio[3],crlfDelay:Infinity});
const replies=receiver[Symbol.asyncIterator]();
async function receive(){
  const {value,done}=await replies.next();
  if(done)throw Error('Worker closed the channel. Check the run log.');
  return JSON.parse(value);
}
const timeline=[];
let no=0,closed=false;
const start=performance.now();
async function request(r){
  assert(!closed);
  const clock=performance.now();
  const line=JSON.stringify(r);
  assert(Buffer.byteLength(line)<=65536);
  if(!proc.stdin.write(line+'\n'))await once(proc.stdin,'drain');
  const response=await receive();
  assert.equal(response.n,++no);
  closed=Boolean(response.closing);
  if(intent!=='terminal'){
    const {ticket,data,...publicPart}=response;
    timeline.push({op:r.op,wall:performance.now()-clock,...publicPart});
  }
  return response;
}
let error,result,boot;
try{
  const ready=await receive();
  assert(ready.ready);
  boot=performance.now()-start;
  if(intent==='terminal')await terminal(request);
  else result=await trial(request,prior);
}catch(e){
  error=e;
}finally{
  // EOF also discards a pending recommendation. Never abandon a busy device process.
  proc.stdin.end();
  const [rc,signal]=await finished;
  if(error)throw error;
  assert(!rc&&rc===0&&!signal);
}
if(intent!=='terminal'){
  const data={intent,result,timeline,boot,wall:performance.now()-start,source:sha(source)};
  writeFileSync(label+'/receipt.json',JSON.stringify(data)+'\n',{flag:'wx',mode:0o600});
  console.log('verified',intent,no,'acknowledged',result.packet.bytes,'lesson bytes');
}
