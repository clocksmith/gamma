 if(mode==='check'){
  const {choose,calibrate}=await import('./select.mjs');
  const {kernel}=await import('./gpu.mjs');
  const [y,n]=await rows();
  const dir=Int32Array.from(unpack(y,'f16'),(x,i)=>x>=half(n.readUInt16LE(i*2))?1:-1);
  y.fill(0);n.fill(0);
  const run=await kernel(device,weight,dir,get,pin);
  const fit=JSON.parse(read('fit.json'));
  const pairs=choose(fit.map(r=>({key:new Float32Array(Uint8Array.from(Buffer.from(r.key,'base64')).buffer),y:r.y})));
  const tick=()=>performance.now();
  async function change(p,inv,expected){
    guard();
    const start=tick();
    const kernelMs=await run(p,inv);
    const state=await digest();
    assert.equal(state,expected);guard();
    return {state,kernelMs,verifiedMs:tick()-start};
  }
  const programs=[];
  for(const f of [1,0,2,3]){
    for(const sign of [1,-1]){
      const begin=tick();
      const {p,...info}=calibrate(pin,await get(weight,0,weight.size),half,dir,pairs,f,sign);
      const prepMs=tick()-begin;
      programs.push({p,f,sign,info});
      log({type:'packet',f,sign,packet:p.toString('base64'),...info,prepMs});
    }
  }
  const skip=Number(process.env.SKIP??0);
  for(const [idx,{p,f,sign,info}] of programs.entries()){
    if(idx<skip)continue;
    const apply=await change(p,false,info.expected);
    log({type:'on',idx,f,sign,apply});
    for(const r of cases){
      const result=await infer(messages(r));
      log({type:'obs',idx,id:r.id,...result});
    }
    const undo=await change(p,true,before);
    const replay=await infer(sample);
    assert.deepEqual(replay.scores,warm.scores);
    log({type:'off',idx,f,sign,undo,replay});
  }
 }
