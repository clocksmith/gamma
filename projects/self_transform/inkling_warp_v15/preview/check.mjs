// Portable decision file. Load bytes as data only. Bind to the model identity before use.
import {createHash} from 'node:crypto';
import {STEPS,SIZE,BYTES} from './states.mjs';

export const checks=['supported','responsive','disclosed','completed'];
export const modes=['prelude','one','two','three','coda','depth','mean','concat','difference'];
const sum=b=>createHash('sha256').update(b).digest();
const must=(test,message)=>{if(!test)throw Error(message);};

export function decode(bytes,model){
  must(bytes.byteLength<=16384&&bytes.byteLength>=112,'invalid size');
  const data=Buffer.from(bytes),end=data.length-32;
  must(sum(data.subarray(0,end)).equals(data.subarray(end)),'bad checksum');
  must(data.subarray(0,4).toString()==='RVP1','invalid format');
  must(data.subarray(12,44).toString('hex')===model,'wrong checkpoint');
  const id=checks[data[4]],mode=modes[data[5]],k=data[6],bias=data.readFloatLE(8);
  must(id&&mode&&data[7]<5&&Number.isFinite(bias),'invalid fields');
  must(k===(data[5]<7?1:6)&&end===76+k*(4+SIZE),'bad layout');
  const scale=Array.from({length:k},(_,i)=>data.readFloatLE(76+4*i));
  must(scale.every(x=>Number.isFinite(x)&&x>0),'invalid scale');
  const q=new Int8Array(data.buffer,data.byteOffset+76+4*k,k*SIZE);
  const vote=sample=>{
    let pred=bias;
    for(let a=0;a<k;a++){
      let value=0;
      for(let d=0;d<SIZE;d++){
        let x;
        if(data[5]<6)x=sample[data[5]*SIZE+d];
        else if(data[5]===6){
          x=0;
          for(let t=0;t<STEPS.length;t++)x+=sample[t*SIZE+d];
          x/=STEPS.length;
        }else{
          x=sample[a*SIZE+d];
          if(data[5]===8&&a>0)x-=sample[(a-1)*SIZE+d];
        }
        value+=q[a*SIZE+d]*x;
      }
      pred+=value*scale[a];
    }
    must(Number.isFinite(pred),'invalid decision');
    return pred;
  };
  return Object.freeze({id,mode,bytes:data.length,signature:sum(data).toString('hex'),
    supportDigest:data.subarray(44,76).toString('hex'),vote});
}

// Keep no token stream and mutate no model state. The caller owns the lifetime of a draft.
export function preview(raw,model){
  must(raw.length===BYTES,'wrong sample size');
  const sample=new Float64Array(STEPS.length*SIZE);
  for(let i=0;i<sample.length;i+=SIZE){
    let mass=0;
    for(let j=0;j<SIZE;j++){
      const x=sample[i+j]=raw.readFloatLE(4*(i+j));
      mass+=x*x;
    }
    must(Number.isFinite(mass)&&mass>0,'invalid sample');
    const n=Math.sqrt(mass);
    for(let j=0;j<SIZE;j++)sample[i+j]/=n;
  }
  const active=new Map();
  let live=true;
  return Object.freeze({
    add(bytes){
      must(live,'closed');
      const program=decode(bytes,model);
      must(!active.has(program.id),'already loaded');
      active.set(program.id,program);
      return program.id;
    },
    remove(id){must(live&&active.delete(id),'inactive');},
    read(){
      must(live,'closed');
      return Object.fromEntries(checks.filter(c=>active.has(c)).map(c=>[c,active.get(c).vote(sample)]));
    },
    close(){live=false;sample.fill(0);active.clear();}
  });
}
