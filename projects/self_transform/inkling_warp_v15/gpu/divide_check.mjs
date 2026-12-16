// Exercise route packing and partial rows without a device or checkpoint.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {divide,fragments,readTable} from './divide.mjs';

const bytes=readFileSync(process.argv[2]),digest=createHash('sha256').update(bytes).digest('hex');
const tables=readTable(bytes,digest);
for(let i=0;i<bytes.length;i++){
  const q=Buffer.from(bytes);q[i]^=1;
  assert.throws(()=>readTable(q,createHash('sha256').update(q).digest('hex')));
}
let checks=0, chunks=0;
for(let i=0;i<24;i++){
  const table=tables[i];
  for(let step of [1,3,6,13,61,119,127]){
    for(let n of [1,2,63,64,1024]){
      const ids=Array.from({length:n*8},(_,r)=>(r*step+i)%128);
      const counts=new Uint32Array(ids.length),used=new Set();
      for(const g of divide(i,ids,table)){
        assert(g.hostRows.length<=(i<20?28:14));
        for(const x of g.hostRows){assert(!used.has(x));used.add(x);}
        for(const key of g.ids){
          const lane=key>>>16, slot=(key>>8)&255,e=key&255;
          assert.equal(e,ids[lane]);
          assert.equal(table[e],g.hostRows.length?64+g.hostRows[slot]:slot);
          counts[lane]++;checks++;
        }
      }
      assert(counts.every(x=>x===1));
    }
  }
  for(const w of [17,31,303,1024]){
    const bank=Buffer.alloc(128*w),data=Buffer.alloc(128*w);
    for(let k=0;k<data.length;k++)data[k]=(k*191+Math.floor(k/w))%256;
    for(let from=0;from<data.length;){
      const n=Math.min(data.length-from,(19+from*31+i*17)%253+1);
      let size=0;
      for(const f of fragments(from,n,w,table)){
        const dest=(f.host?64*w:0)+f.at;
        assert.equal(data.copy(bank,dest,from+f.src,from+f.src+f.z),f.z);
        size+=f.z;chunks++;
      }
      assert.equal(size,n);from+=n;
    }
    for(let j=0;j<128;j++)assert(data.subarray(j*w,(j+1)*w).equals(bank.subarray(table[j]*w,(table[j]+1)*w)));
  }
}
console.log('Verified',checks,'routed rows and',chunks,'field fragments across 24 layers.');
