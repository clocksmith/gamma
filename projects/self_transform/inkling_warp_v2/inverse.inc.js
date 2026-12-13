// No reads of edited weights from disk. Only the current lattice is persistent.
const packets=Object.values(JSON.parse(read('packets.json'))).map(x=>Buffer.from(x,'hex'));
const view=async l=>stamp(new Uint16Array(await snapshot(destination(l))));
async function write(l){
  const {q,scale}=state[l], buf=new Uint16Array(q.length);
  for(let i=0;i<q.length;i++)buf[i]=float32ToFloat16(q[i]*scale[Math.floor(i/W)]);
  dev.queue.writeBuffer(destination(l),0,buf);
  assert.equal(await view(l),stamp(buf));
  guard();
}
async function hashes(){
  const h=[];
  for(const l of layers)h.push({q:stamp(state[l].q),scale:stamp(state[l].scale),gpu:await view(l)});
  return h;
}
const probes = JSON.parse(read('probe.json'));
async function answers(label,rows){
  const out=[];
  for(const p of rows){
    const r=await gen(p);
    log({type:'probe',label,id:p.id,...r});
    out.push(r.text);
  }
  return out;
}
let scores=0;
async function directions(which, sites){
  const d=Object.fromEntries(sites.map(l=>[l,new Float32Array(H*W)]));
  for(const row of decode(packets[which],pin)){
    const r=await score(row,true);
    scores++;
    assert(row.mid>0 && row.mid<r.tokenCount-1);
    const pos=[0,row.mid,r.tokenCount-1];
    for(const l of sites)keys[l]=new Float32Array(await snapshot(keyBuffers[l]));
    for(const [i,j] of pos.entries()){
      const at=r.promptTokenCount-1+j;
      const a=embedding(r.targetTokenIds[j]),b=embedding(row.contrasts[i]);
      for(const l of sites){
        assert(coverage[l][at]);
        const v=normalized(keys[l].subarray(at*W,(at+1)*W));
        const u=normalized(a.map((x,k)=>((x-b[k])*gamma[k]*(1+conv[l][k*4+3]))/Math.sqrt(5)));
        const z=d[l];
        for(let k=0;k<H;k++)for(let j=0;j<W;j++)z[k*W+j]+=u[k]*v[j];
      }
    }
    for(const l of sites)keys[l]=null;
  }
  return d;
}
const before=await answers('native',probes);
for(const l of layers)await write(l);
const base=await hashes();
const qout=await answers('lattice',probes);
log({type:'lattice',original:layers.map(l=>originalHash[l]),base,
  equal:before.map((s,i)=>s===qout[i]),weights:2*H*W*2,scales:2*H*4,
  gpuKeyBytes:2*512*W*4,packetBytes:packets.map(p=>p.length),memory:process.memoryUsage()});
const seen={};
async function transition(ids,sign){
  const startTime=performance.now(),initialScores=scores;
  const order=sign>0?[23,22]:[22,23];
  // Replay fresh for each layer, even when a single pass could provide both.
  // The current projection never affects its own key.
  for(const l of order){
    for(const id of ids){
      const z=(await directions(id,[l]))[l];
      const factor=grid[packets[id][4]]/(Math.SQRT2*norm(z));
      const changed=change(state[l],z,factor,sign);
      await write(l);
      log({type:'step',ids,id,l,sign,direction:stamp(z),factor,...changed,hashes:await hashes()});
    }
  }
  const now=await hashes();
  const key=ids.slice().sort().join('');
  if(sign<0)assert.deepEqual(now,base);
  else if(seen[key])assert.deepEqual(now,seen[key]);
  else seen[key]=now;
  log({type:'transition',ids,sign,now,ms:performance.now()-startTime,passes:scores-initialScores,
       peakRSSKiB:process.resourceUsage().maxRSS});
}
for(const id of [0,1]){
  await transition([id],1);
  await answers('active'+id,probes.slice(2*id,2*id+2));
  await transition([id],-1);
}
await transition([0,1],1);
await transition([0,1],-1);
await transition([1],1); // remove A by clearing both then replaying B
await transition([1],-1);
assert.deepEqual(await answers('reset',probes),qout);
log({type:'verified',scores,base,peakRSSKiB:process.resourceUsage().maxRSS});
