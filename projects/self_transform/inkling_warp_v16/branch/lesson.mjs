// A local user's ordered feedback. Never includes preceding chat state or generates tool requests.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';

export const sha=b=>createHash('sha256').update(b).digest('hex');
const marker=Buffer.from('JOBS001\0');
const hex=h=>assert(typeof h==='string'&&/^[a-f0-9]{64}$/.test(h));

function words(ids,role,limit){
  assert(Array.isArray(ids)&&ids.length>=4&&ids.length<=limit);
  assert(ids[0]===role&&ids[1]===200004&&ids.at(-1)===200010);
  for(let i=2;i<ids.length-1;i++)assert(Number.isInteger(ids[i])&&ids[i]>=0&&ids[i]<200000);
}
function header(id){
  for(const k of ['model','profile','job'])hex(id[k]);
  words(id.header,200002,112);
  return Buffer.concat([marker,...[id.model,id.profile,id.job].map(x=>Buffer.from(x,'hex'))]);
}
export function encode(id,examples){
  const base=header(id);
  assert(Array.isArray(examples)&&examples.length>=1&&examples.length<=50);
  const packed=[examples.length,id.header.length,...id.header];
  for(const {message,label} of examples){
    words(message,200000,128);
    assert(typeof label==='string'&&/^[01]{2}$/.test(label));
    packed.push(message.length,parseInt(label,2),...message);
  }
  const body=Buffer.alloc(packed.length*3);
  packed.forEach((x,i)=>body.writeUIntLE(x,3*i,3));
  const data=Buffer.concat([base,body]);
  const file=Buffer.concat([data,Buffer.from(sha(data),'hex')]);
  return {file,digest:sha(file)};
}

export function decode(id,file,approved){
  // The approved digest comes independently from this session's allowlist.
  assert(Buffer.isBuffer(file)&&file.length<=20480&&file.length>=168);
  hex(approved);assert.equal(sha(file),approved);
  const tag=header(id);
  assert(file.subarray(0,tag.length).equals(tag));
  assert.equal(file.subarray(-32).toString('hex'),sha(file.subarray(0,-32)));
  const payload=file.subarray(tag.length,-32);
  let cursor=0;
  function get(){
    assert(cursor+3<=payload.length);
    const v=payload.readUIntLE(cursor,3);
    cursor+=3;
    return v;
  }
  const n=get(),count=get();
  assert(n>=1&&n<=50&&count===id.header.length);
  assert.deepEqual(Array.from({length:count},get),id.header);
  const examples=[];
  for(let i=0;i<n;i++){
    const length=get(),bits=get();
    assert(length>=4&&length<=128&&bits<=3);
    const message=Array.from({length},get);
    words(message,200000,128);
    examples.push({message,label:bits.toString(2).padStart(2,'0')});
  }
  assert.equal(cursor,payload.length);
  return examples;
}

export function moves(id,examples,grammar){
  const {parts,tokens,end}=grammar;
  return examples.map(({message,label},i)=>({
    ask:[...(i?[]:id.header),...message,...parts[0]],
    answer:[tokens[label[0]],...parts[1],tokens[label[1]],...end]
  }));
}
