// A pair of independently removable corrections. Never feed revised choices to the base decoder.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const D=2304, blocks=6, N=16384, header=112, trailer=32;
const widths={calibrate:0,output:D,small:448,medium:1920,large:7936};
export const variants=Object.keys(widths);
export const hex=b=>createHash('sha256').update(b).digest('hex');
const sha=b=>createHash('sha256').update(b).digest();
const valid=x=>typeof x==='string' && /^[a-f0-9]{64}$/.test(x);
const numeric=x=>{assert(Number.isFinite(x));return x;};
const dot=(a,b)=>{
  assert(a.length===b.length);
  let s=0;
  for(let i=0;i<a.length;i++)s+=a[i]*b[i];
  return s;
};
const scaleUnit=x=>{
  const s=Math.sqrt(numeric(dot(x,x)));
  assert(s>0);
  for(let i=0;i<x.length;i++)x[i]/=s;
  return x;
};
function state(raw){
  assert.equal(raw.byteLength,D*blocks*4);
  const a=new Float64Array(new Float32Array(raw.buffer,raw.byteOffset,D*blocks));
  for(let i=0;i<blocks;i++)scaleUnit(a.subarray(i*D,(i+1)*D));
  return a;
}

// An orthogonal, task-independent sketch. The same prefix of coordinates is used at every budget.
function project(x){
  const z=new Float64Array(N);
  let seed=0x67bd491f;
  for(let i=0;i<x.length;i++){
    seed^=seed<<13; seed^=seed>>>17; seed^=seed<<5;
    const y=i<D?x[i]:x[i]-x[i-D];
    z[i]=seed<0?y:-y;
  }
  for(let step=1;step<N;step*=2){
    for(let start=0;start<N;start+=2*step)for(let k=start;k<start+step;k++){
      const v=z[k],w=z[k+step]; z[k]=v+w;z[k+step]=v-w;
    }
  }
  return z;
}

// Each record stores one confirmed label, the original score and a short vector.
function compress(kind,raw){
  const n=widths[kind];
  if(!n)return Buffer.alloc(0);
  const x=state(raw);
  const a=kind==='output'?x.subarray(5*D):project(x).subarray(0,n);
  let peak=0;
  for(const t of a)peak=Math.max(peak,Math.abs(t));
  assert(peak>0);
  const b=Buffer.alloc(n);
  for(let i=0;i<n;i++)b.writeInt8(Math.round(a[i]*127/peak),i);
  return b;
}
function expand(b){
  const a=Float64Array.from(new Int8Array(b.buffer,b.byteOffset,b.byteLength));
  return a.length?scaleUnit(a):a;
}

function open(data,approved,id){
  const {model,job,role,kind,field}=id;
  assert(valid(model)&&valid(job)&&valid(role)&&valid(approved)&&variants.includes(kind));
  assert(field===0||field===1);
  assert(Buffer.isBuffer(data)&&data.length>=header+trailer&&data.length<=131072);
  assert.equal(approved,hex(data));
  const body=data.subarray(0,-trailer);
  assert(sha(body).equals(data.subarray(-trailer)));
  assert.equal(body.toString('hex',0,4),'494b5331');
  assert.equal(body[4],variants.indexOf(kind));
  assert.equal(body[5],field);
  const n=body.readUInt16LE(6),d=body.readUInt32LE(8);
  assert(n<=16&&d===widths[kind]&&body.readUInt32LE(12)===0);
  assert.equal(body.length,header+n*(8+d));
  for(const [k,h] of [model,job,role].entries())assert.equal(body.toString('hex',16+32*k,48+32*k),h);
  const examples=[];
  for(let i=0,p=header;i<n;i++,p+=8+d){
    const y=body.readUInt32LE(p);
    assert(y<2);
    examples.push({label:y,gap:numeric(body.readFloatLE(p+4)),x:expand(body.subarray(p+8,p+8+d))});
  }
  return examples;
}

export function start(id){
  const b=Buffer.alloc(header);
  b.write('IKS1');b[4]=variants.indexOf(id.kind);b[5]=id.field;
  b.writeUInt32LE(widths[id.kind],8);
  for(const [k,h] of [id.model,id.job,id.role].entries())b.write(h,16+32*k,'hex');
  const data=Buffer.concat([b,sha(b)]);
  open(data,hex(data),id);
  return data;
}

export function observe(id,pair,gap,raw){
  const examples=open(pair.data,pair.approved,id);
  const coded=compress(id.kind,raw);
  const out=adjust(examples,numeric(gap),expand(coded));
  // The caller can present this decision before providing any feedback.
  let used=false;
  return {score:out, vote:out>0?'1':'0',correct(label){
    assert(['0','1'].includes(label)&&!used&&examples.length<16);
    assert.equal(hex(pair.data),pair.approved);
    const rec=Buffer.alloc(8);
    rec.writeUInt32LE(+label);rec.writeFloatLE(gap,4);
    const next=Buffer.concat([pair.data.subarray(0,-trailer),rec,coded]);
    next.writeUInt16LE(examples.length+1,6);
    used=true;
    return Buffer.concat([next,sha(next)]);
  }};
}

// Solve the small regularized system in example space. The input dimension never sets solver cost.
function solve(K,y) {
  const n=y.length;
  const x=y.slice();
  for(let i=0;i<n;i++){
    for(let j=0;j<=i;j++){
      let v=K[i][j];
      for(let k=0;k<j;k++)v-=K[i][k]*K[j][k];
      K[i][j]=i===j?Math.sqrt(v):v/K[j][j];
    }
    for(let j=0;j<i;j++)x[i]-=K[i][j]*x[j];
    x[i]/=K[i][i];
  }
  for(let i=n-1;i>=0;i--){
    for(let j=i+1;j<n;j++)x[i]-=K[j][i]*x[j];
    x[i]/=K[i][i];
  }
  return x;
}

function adjust(examples,gap,q){
  const n=examples.length, prior=x=>Math.tanh(x/3);
  if(!n)return prior(gap);
  const center=new Float64Array(q.length);
  for(const {x} of examples)for(let i=0;i<x.length;i++)center[i]+=x[i]/n;
  const features=x=>x.map((v,i)=>v-center[i]);
  const z=examples.map(e=>features(e.x));
  const r=features(q),p=examples.map(e=>prior(e.gap)),base=prior(gap);
  const scale=Math.max(.015,z.reduce((s,v)=>s+dot(v,v),0)/n);
  // The first two terms also define the confidence-only control, on the exact same examples.
  const kernel=(x,u,y,v)=>1+u*v+dot(x,y)/scale;
  const K=z.map((x,i)=>z.map((y,j)=>kernel(x,p[i],y,p[j])+(i===j?2:0)));
  const rhs=examples.map((e,i)=>2*e.label-1-p[i]);
  const a=solve(K,rhs);
  return numeric(base+dot(a,z.map((x,i)=>kernel(x,p[i],r,base))));
}

export function archive(data){return {data,approved:hex(data)};}
export function count(data,id){return open(data.data,data.approved,id).length;}
