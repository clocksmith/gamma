// One trusted local caller owns this private process. Never interpret the text of an item as a command.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {context,readSkill} from './skill.mjs';

export const sha=data=>createHash('sha256').update(data).digest('hex');
export const key=value=>sha(JSON.stringify(value));
export class Invalid extends Error {}
export function check(ok,problem='Invalid request'){
  if(!ok)throw new Invalid(problem);
}
export function object(value,required=[],optional=[]){
  check(typeof value==='object'&&value!==null&&!Array.isArray(value)&&
    Object.getPrototypeOf(value)===Object.prototype);
  check(required.every(k=>Object.hasOwn(value,k))&&
    Object.keys(value).every(k=>required.includes(k)||optional.includes(k)));
}
export const hex=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
const name=s=>typeof s==='string'&&/^[a-z][a-z0-9-]{0,31}$/.test(s)&&
    !['constructor','prototype'].includes(s);
function plain(s,n,line=true){
  check(typeof s==='string'&&s.trim()===s&&s.length>0&&s.length<=n&&
    !s.includes('<|')&&!/[\x00-\x09\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]/u.test(s)&&
    !/[\uD800-\uDFFF]/u.test(s)&&(!line||!s.includes('\n')),
    'Use plain text with no control tokens.');
  return s;
}
function words(encode,text,limit){
  const v=Array.from(encode(text));
  check(v.length>0&&v.length+3<=limit&&v.every(x=>Number.isInteger(x)&&x>=0&&x<200000),
    'Shorten the text or remove reserved tokens.');
  return v;
}
const sys=200002,user=200000,assistant=200001,start=200004,end=200010;

export function define(request,seed,identity,encode){
  object(request,['op','scope','jobs']);
  check(request.op==='open'&&name(request.scope));
  check(Array.isArray(request.jobs)&&request.jobs.length>0&&request.jobs.length<=20,'Choose one to twenty jobs.');
  const {role,grammar,tokenizer}=seed;
  const profile=key(['isolated-lesson-1',request.scope,identity,tokenizer,role,grammar]);
  const jobs=Object.create(null),headers=Object.create(null),titles=Object.create(null);
  for(const job of request.jobs){
    object(job,['id','title','questions']);
    const {id,questions:q}=job;
    check(name(id)&&!Object.hasOwn(jobs,id),'Give each job a different short lowercase ID.');
    check(Array.isArray(q)&&q.length===2&&q[0]!==q[1],'Give two different questions per job.');
    const title=plain(job.title,96)+'\n1. '+plain(q[0],190)+'\n2. '+plain(q[1],190);
    const header=[sys,start,...words(encode,title,112),end];
    headers[id]=header;
    titles[id]=title;
    jobs[id]=key([id,title,header]);
  }
  // A lesson is independent of the list of other jobs and of unrelated conversation tokens.
  return {definition:{jobs,headers,profile,role,grammar,chat:[]},titles};
}

export function item(encode,titles,x){
  object(x,['job','text'],['adjust']);
  const {job}=x;
  check(typeof job==='string'&&Object.hasOwn(titles,job),'Unknown job.');
  const adjust=Object.hasOwn(x,'adjust')?x.adjust:[false,false];
  check(Array.isArray(adjust)&&adjust.length===2&&adjust.every(v=>typeof v==='boolean'));
  const body='Item: '+plain(x.text,1000,false);
  const message=[user,start,...words(encode,body,128),end];
  return {job,message,text:titles[job]+'\n'+body,adjust};
}

export function visible(encode,items,answers){
  const text=items.map(x=>x.text).join('\n\n');
  const reply=answers.map((b,i)=>items[i].job+'\n1. '+(b[0]==='1'?'Yes':'No')+
                                              '\n2. '+(b[1]==='1'?'Yes':'No')).join('\n\n');
  return [user,start,...words(encode,text,640),end,assistant,start,...words(encode,reply,160),end];
}

export function save(p,model,job,revision){
  const parts=[revision.file,...revision.readers];
  const prefix=Buffer.alloc(52);
  prefix.write('IKJOB001');
  for(const [i,b] of parts.entries())prefix.writeUInt32LE(b.length,8+i*4);
  prefix.write(context(p,model,job),20,'hex');
  const body=Buffer.concat([prefix,...parts]);
  const bytes=Buffer.concat([body,Buffer.from(sha(body),'hex')]);
  assert(bytes.length<=40000);
  const approval=sha(bytes);
  const raw=bytes.toString('base64');
  const proof=unpack(p,model,job,raw,approval);
  assert.equal(proof.expected,revision.approval);
  return {approval,bytes:bytes.length,data:raw};
}

// The caller supplies a separate, already approved hash. No file access happens in this parser.
export function unpack(p,model,job,raw,approved){
  check(hex(approved)&&typeof raw==='string'&&raw.length<=53336&&raw.length>112);
  const bytes=Buffer.from(raw,'base64');
  check(bytes.length<=40000&&bytes.toString('base64')===raw&&sha(bytes)===approved,'Lesson digest mismatch.');
  try{
    let pos=52;
    const parts=[0,1,2].map(i=>{
      const length=bytes.readUInt32LE(8+i*4),from=pos;
      pos+=length;
      assert(pos<=bytes.length-32);
      return bytes.subarray(from,pos);
    });
    const stamp={bytes:bytes.length,digest:approved,parts:parts.map(sha)};
    const count=parts[0].readUIntLE(104,3);
    assert(count>=1&&count<=16);
    readSkill(bytes,{...p,rounds:count},model,job,{[job]:stamp});
    return {revision:{file:parts[0],readers:parts.slice(1)},expected:key(stamp.parts)};
  }catch{
    throw new Invalid('This lesson does not belong to this owner, model and job definition.');
  }
}
