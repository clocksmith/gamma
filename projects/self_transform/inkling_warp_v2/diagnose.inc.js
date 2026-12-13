const {records,leak}=JSON.parse(read('diagnostic.json'));
const task=tasks[0], choice=JSON.parse(read('fresh/choices.json'))[task];
const packet=Buffer.from(choice.packet,'hex'), demos=unpack(packet);
let retentionProbe=false,margin=null;
const previous=fs.existsSync(file)?read(file).toString().trim().split('\n').filter(Boolean).map(JSON.parse):[];
for(const row of previous)if(row.type==='open')assert.equal(row.source,hash(read('diagnose.mjs')));
function examples(p){
  const turns=[p.messages[0]];
  for(const d of demos)turns.push(d.messages[1],{role:'assistant',content:d.target});
  turns.push(p.messages[1]);
  const n=session.advanced.tokenizePrompt(turns,{useChatTemplate:true}).length;
  assert(n+64<=768);
  return {id:p.id,messages:turns};
}
for(const arm of ['base','lora','trajectory','dropClosing','icl']){
  const probes=arm==='dropClosing'?[]:records;
  const left=probes.filter(p=>!previous.some(r=>r.type==='answer'&&r.arm===arm&&r.id===p.id));
  const leakTest=arm!=='icl'&&!previous.some(r=>r.type==='leak'&&r.arm===arm);
  if(!left.length&&!leakTest)continue;
  await session.resetGenerationState();
  if(arm==='lora')await lora(task);
  if(arm==='trajectory'||arm==='dropClosing'){
    const f=await fit(demos);
    assert.deepEqual(f.positions,choice.positions);
    if(arm==='dropClosing'){
      const ablated=await fit(demos,false);
      f.d=ablated.d; // hold the original per-layer multipliers fixed
    }
    const actual=await install(f,grid[packet[4]]);
    if(arm==='trajectory')assert.deepEqual(actual,choice.gridRows[choice.idx].hashes);
    log({type:'edit',arm,actual});
  }
  if(leakTest){
    const r=await gen(leak);
    retentionProbe=true;
    await score({...leak,target:'36\n"'},true);
    retentionProbe=false;
    assert(margin && Number.isFinite(margin.diff));
    log({type:'leak',arm,...r,...margin});
  }
  for(const p of left)log({type:'answer',arm,id:p.id,...await gen(arm==='icl'?examples(p):p)});
  if(arm==='lora')await session.unloadLoRA();
  assert(!session.activeLoRA);
  assert.deepEqual(await install(null,0),baseline);
  log({type:'reset',arm,baseline});
}
