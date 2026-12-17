import assert from 'node:assert/strict';
import {variants,hex} from './memory.mjs';
import {catalog} from './catalog.mjs';
let s=523346;
function random(){
 s=Math.imul(48271,s)|0;return s/2147483648;
}
const raw=()=>Buffer.from(Float32Array.from({length:6*2304},random).buffer);
const sign=x=>x>0?'1':'0';
const model=hex('model'),role=hex('role');
for(const k of variants){
  const db=catalog(model,role,k);
  const tasks=['a','b'].map(hex);
  const input=Array.from({length:4},()=>[raw(),raw()]);
  for(let n=0;n<16;n++){
    for(const job of tasks){
      const i=n%4;
      const choice=db.ask(job,[0,0],input[i]);
      assert.equal(choice.result.steps,n);
      if(!n)assert.equal(choice.result.prediction,'00');
      choice.alone(1);choice.alone(0);
      assert.throws(()=>choice.commit('0'));
      assert.throws(()=>db.ask(job,[0,0],input[i]));
      const target=(i^(job===tasks[1]?3:0)).toString(2).padStart(2,'0');
      choice.commit(target);
      assert.throws(()=>choice.commit(target));
    }
  }
  const [x,y]=tasks;
  const state=db.state(),b=db.bytes();
  const parallel=catalog(model,role,k);
  const pair=db.freeze(x);
  parallel.restore(x,pair);
  assert.throws(()=>parallel.restore(y,pair));
  assert.throws(()=>parallel.restore(x,[pair[1],pair[0]]));
  assert.throws(()=>catalog(hex('another'),role,k).restore(x,pair));
  assert.throws(()=>catalog(model,hex('else'),k).restore(x,pair));
  const f=i=>db.ask(x,[0,0],input[i]);
  for(let i=0;i<4;i++){
    const a=f(i),c=parallel.ask(x,[0,0],input[i]);
    assert.deepEqual(a.result,c.result);
    if(k!=='calibrate')assert.equal(a.result.prediction,i.toString(2).padStart(2,'0'));
    assert.throws(()=>a.commit('11'));
    a.commit(null);c.commit(null);
  }
  const survive=db.freeze(y);
  assert(db.forget(x));
  assert.deepEqual(survive,db.freeze(y));
  const base=f(1);
  assert.equal(base.result.steps,0);assert.equal(base.result.prediction,'00');
  base.commit(null);
  db.restore(x,pair);
  pair[0].data[35]^=1;
  assert.throws(()=>db.restore(x,pair));assert.equal(db.state(),state);
  assert.equal(db.bytes(),b);
  console.log(k,b/2,'bytes/job, cancellation, conflict, replay and clean removal passed');
}
