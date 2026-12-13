const packets=JSON.parse(read('packets.json')).map(r=>Buffer.from(r.hex,'hex'));
async function nll(kind){
  const loss=[];
  for(const row of support[tasks[0]]){
    const r=await score(row,false);
    loss.push(-r.meanLogProb);
  }
  log({type:'nll',kind,loss,mean:loss.reduce((a,b)=>a+b)/loss.length});
}
const probe=JSON.parse(read('prompts.jsonl').toString().split('\n')[0]);
const before=await gen(probe);
log({type:'probe',label:'before',...before});
await nll(-1);
const seen=[];
for(const [i,packet] of packets.entries()){
  seen[i]=await move(packet,1,'single');
  assert(seen[i].every((s,j)=>s.q!==base[j].q&&s.gpu!==base[j].gpu));
  await nll(i);
  // Development diagnostic only. Record edited codes, never the original.
  const edited=[];
  for(const l of layers)edited[l]=new Int16Array(await snapshot(state[l].codes));
  assert.deepEqual(await move(packet,-1,'single'),base);
  let sum=0,n=0,largest=0;
  for(const l of layers){
    const q=new Int16Array(await snapshot(state[l].codes));
    const scale=new Float32Array(await snapshot(state[l].scales));
    for(let j=0;j<q.length;j++){
      const diff=edited[l][j]-q[j];
      if(diff){sum+=(diff*scale[Math.floor(j/W)])**2;n++;largest=Math.max(largest,Math.abs(diff))}
    }
    edited[l].fill(0);q.fill(0);
  }
  log({type:'movement',kind:i,n,largest,norm:Math.sqrt(sum)});
}
const A=packets[1],B=packets[3];
assert.deepEqual(await move(A,1,'A'),seen[1]);
const AB=await move(B,1,'AB');
assert.deepEqual(await move(B,-1,'A'),seen[1]);
assert.deepEqual(await move(A,-1,'clear'),base);
assert.deepEqual(await move(B,1,'retain-B'),seen[3]);
const BA=await move(A,1,'BA');
assert.deepEqual(await move(A,-1,'retain-B'),seen[3]);
assert.deepEqual(await move(B,-1,'clear'),base);
const after=await gen(probe);assert.equal(after.text,before.text);
log({type:'reset',...after,orderMatters:JSON.stringify(AB)!==JSON.stringify(BA)});
stop();
