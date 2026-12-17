// Recover exactly the published local observation pipeline. Keep temporary vectors private.
import assert from 'node:assert/strict';
import {readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {start, observe, archive, hex} from '../memory.mjs';

const begin=performance.now();
const [dir, input, dst]=process.argv.slice(2);
const source=readFileSync(join(dir,'events.jsonl'));
const samples=readFileSync(join(dir,'samples.f32'));
const tree=readFileSync(input);
assert.equal(hex(tree),'909167cdca9ad3576d3df44f2e7c81ae32cfc113f0a4c1db5ff23626ec657e15');
assert.equal(hex(source),'9b2748d892a920ae5313fcf735a46fa0401c2296f5e2a42aa33b14c993c32853');
assert.equal(hex(samples),'88bfeac55b0b5fed47b3d1a3d23a55e20950673381f661e474be84f3172434f4');
const events=source.toString().trimEnd().split('\n').map(JSON.parse);
const {model}=events[0], {jobs,profile:role}=JSON.parse(tree);
const data=[], states=new Map();
let row=0, pending;
const half=2304*6*4;
for(const x of events){
  if(x.repeat)continue;
  if(x.event==='predicted'){
    assert(!pending&&x.i===row&&x.offset===row*2*half);
    const raw=samples.subarray(x.offset,x.offset+2*half);
    assert.equal(hex(raw),x.tag);
    const currents=x.fields.map(({scores},field)=>{
      const id={job:jobs[x.job],role,model,kind:'small',field};
      const name=x.job+'-'+field;
      const single=raw.subarray(field*half,(field+1)*half);
      const pair=archive(states.get(name)??start(id));
      assert.equal(pair.approved,x.proposed.small.checksums[field]);
      const gap=scores[1]-scores[0];
      const answer=observe(id,pair,gap,single);
      assert.equal(answer.score,x.proposed.small.scores[field]);
      assert.equal(answer.vote,x.proposed.small.prediction[field]);
      // Obtain the existing feature serialization on a disposable empty copy.
      // Dummy zero is never appended to the live profile.
      const tmp=observe(id,archive(start(id)),gap,single).correct('0');
      const feature=tmp.subarray(120,-32);
      assert.equal(feature.length,448);
      return {name,answer,visible:{gap,bytes:feature.toString('base64'),local:answer.score}};
    });
    pending={job:x.job,i:x.i,currents};
  }else if(x.event==='feedback'){
    assert(pending&&pending.i===row&&x.i===row);
    const {job,currents}=pending;
    data.push({job,i:row,fields:currents.map(x=>x.visible),label:x.label});
    if(row<320){
      assert.match(x.label,/^[01]{2}$/);
      for(const [j,{name,answer}] of currents.entries()){
        const file=answer.correct(x.label[j]);
        assert.equal(hex(file),x.results.small.after[j]);
        states.set(name,file);
      }
    }else assert.equal(x.label,null);
    pending=null;
    row++;
  }
}
assert(row===480&&states.size===40&&!pending);
for(const [key,b] of states)assert(b.equals(readFileSync(join(dir,'catalog',key+'-small.bin'))));
const text=JSON.stringify(data)+'\n';
writeFileSync(dst,text,{flag:'wx',mode:0o600});
console.log({source:hex(source),derived:hex(Buffer.from(text)),files:states.size,
  storage:[...states.values()].reduce((n,x)=>n+x.length,0),ms:performance.now()-begin,rss:process.resourceUsage().maxRSS});
