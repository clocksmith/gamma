const {records,leak}=JSON.parse(read('diagnostic.json'));
const task=tasks[0], choice=JSON.parse(read('fresh/choices.json'))[task];
const packet=Buffer.from(choice.packet,'hex'), demos=unpack(packet);
let retentionProbe=false,margin=null,project=false;
const basis={22:[],23:[]}, samples={22:0,23:0};
function orthogonal(x,l){
  const a=Float64Array.from(x);
  for(let pass=0;pass<2;pass++)for(const q of basis[l]){
    let t=0;
    for(let j=0;j<W;j++)t+=a[j]*q[j];
    for(let j=0;j<W;j++)a[j]-=t*q[j];
  }
  return a;
}
function key(x,l){
  if(!project)return normalized(x);
  const a=orthogonal(x,l);
  assert(norm(a)>1e-6*norm(x));
  return Float32Array.from(normalized(a));
}
const refs=JSON.parse(read('references.json'));
for(const [sys,user,answer] of refs){
  const row={messages:[{role:'system',content:sys},{role:'user',content:user}],target:answer+'#'};
  const r=await score(row,true);
  for(const l of layers){
    const k=new Float32Array(await snapshot(keyBuffers[l]));
    for(let i=0;i<r.promptTokenCount+r.tokenCount-1;i++){
      assert(coverage[l][i]);
      samples[l]++;
      const x=k.subarray(i*W,(i+1)*W),a=orthogonal(x,l);
      if(norm(a)>1e-4*norm(x))basis[l].push(normalized(a));
    }
  }
}
for(const l of layers)log({type:'basis',l,rank:basis[l].length,samples:samples[l],
  bytes:basis[l].length*W*8,referenceBytes:read('references.json').length});
const other=read('retention.jsonl').toString().trim().split('\n').map(JSON.parse);
const cases=[...records.filter(p=>p.id.endsWith('00')),...other,leak];
assert.equal(cases.length,13);
for(const arm of ['base','trajectory','dropClosing','projected']){
  if(arm!=='base'){
    project=arm==='projected';
    const f=await fit(demos);
    assert.deepEqual(f.positions,choice.positions);
    if(arm==='dropClosing')f.d=(await fit(demos,false)).d;
    const actual=await install(f,grid[packet[4]]);
    if(arm==='trajectory')assert.deepEqual(actual,choice.gridRows[choice.idx].hashes);
    log({type:'edit',arm,actual});
  }
  for(const p of cases)log({type:'answer',arm,id:p.id,...await gen(p)});
  retentionProbe=true;
  await score({...leak,target:'36\n"'},true);
  retentionProbe=false;
  assert(margin && Number.isFinite(margin.diff));
  log({type:'margin',arm,...margin});
  assert.deepEqual(await install(null,0),baseline);
  log({type:'reset',arm,baseline});
}
