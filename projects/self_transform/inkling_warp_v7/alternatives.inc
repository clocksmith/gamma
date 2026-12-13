 if(mode==='prompt'){
  const {choose,calibrate}=await import('./select.mjs');
  const {kernel}=await import('./gpu.mjs');
  const {randomPairs,activation,peft,retrieve}=await import('./alternatives.mjs');
  const [y,n]=await rows();
  const dir=Int32Array.from(unpack(y,'f16'),(x,i)=>x>=half(n.readUInt16LE(i*2))?1:-1);
  y.fill(0);n.fill(0);
  const run=await kernel(device,weight,dir,get,pin);
  const fit=JSON.parse(read('fit.json')).map(r=>({key:new Float32Array(Uint8Array.from(Buffer.from(r.key,'base64')).buffer),y:r.y}));
  const pairs=choose(fit);
  const reference=calibrate(pin,await get(weight,0,weight.size),half,dir,pairs,1,1);
  const norm=Math.sqrt(reference.energy)*.5;
  const keyHook=globalThis.keyHook;
  const order=['rank','nonlinear-act','linear-act','random','retrieve'];
  for(const [i,arm] of order.entries())for(const sign of arm==='retrieve'?[1]:[1,-1]){
    const idx=i*2+(sign<0?1:0);
    if(idx<Number(process.env.SKIP||0))continue;
    guard();
    let adapter=null,handler=null,patch=null;
    const t=performance.now();
    const details={};
    await session.resetGenerationState();
    if(arm==='rank'){
      const data=peft(fit,dir,norm*sign);
      const checksum=hash(data),name='iw7-dev-'+checksum.slice(0,16);
      const spec={id:name,name,version:'0.1.0',baseModel:model.id,rank:1,alpha:1,
       targetModules:['o_proj'],weightsFormat:'safetensors',
       weightsPath:'https://training.invalid/'+checksum+'/adapter_model.safetensors',
       weightsSize:data.length,checksum,checksumAlgorithm:'sha256'};
      adapter=await session.prepareLoRA(spec,{signal,weightsLayout:'peft',
       fetchUrl:async()=>data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength)});
      const s=performance.now();
      await session.activatePreparedLoRA(adapter);assert.equal(session.activeLoRA,name);
      Object.assign(details,{norm,checksum,bytes:data.length,toggle:performance.now()-s});
    }else if(arm.endsWith('-act')){
      handler=await activation(device,pairs,fit,Number(arm==='nonlinear-act'),sign);
      globalThis.keyHook=handler.hook;
      Object.assign(details,{scale:handler.scale,rms:handler.rms,relative:handler.relative,bytes:handler.bytes});
    }else if(arm==='random'){
      const {p,expected,...meta}=calibrate(pin,await get(weight,0,weight.size),half,dir,randomPairs(),1,sign);
      patch=p;
      const dispatch=await run(p,false);assert.equal(await digest(),expected);
      Object.assign(details,{expected,packet:p.toString('base64'),dispatch,...meta});
    }
    log({type:'on',idx,arm,sign,details,prepMs:performance.now()-t});
    let total=0;
    for(const r of cases){
      if(arm==='retrieve'&&r.part==='fit')continue;
      const result=await infer(messages(arm==='retrieve'?{...r,text:retrieve(r,cases.slice(0,8))}:r));
      total+=result.tokens;
      log({type:'obs',idx,arm,sign,id:r.id,...result});
    }
    if(handler)assert.equal(handler.tokens(),total);
    await session.resetGenerationState();
    const off=performance.now();
    if(patch)await run(patch,true);
    if(handler){globalThis.keyHook=keyHook;handler.close()}
    if(adapter){await session.unloadLoRA();assert(!session.activeLoRA);adapter.release()}
    const detach=performance.now()-off;
    const state=await digest();assert.equal(state,before);
    const verified=performance.now()-off;
    const replay=await infer(sample);assert.deepEqual(replay.scores,warm.scores);
    log({type:'off',idx,arm,sign,detach,verified,state,replay,total});
  }
 }
