"""Emit one disposable Doppler replay with a single expert copy and a staged complement."""
from pathlib import Path
from hashlib import sha256
import sys
import subprocess

gpu = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve()
op = 'src/gpu/kernels/inkling-ops.js'
assert root.name=='doppler' and root.parent.name.startswith('part') and not (root/'.git').exists()
for label in ('PAGED','CODE','WARM','WARM-WINDOW','WARM-FIX','WARM-ENTRY','NARROW'):
    for h,name in map(str.split,(gpu/(label+'.sha256')).read_text().splitlines()):
        if name==op and label=='PAGED':continue
        assert sha256((root/name).read_bytes()).hexdigest()==h,name


def change(t,a,b):
    assert t.count(a)==1,a
    return t.replace(a,b)


def between(t,a,b,v):
    i=t.index(a)
    j=t.index(b,i)
    return change(t,t[i:j],v)


def save(name,text,edit=False):
    p=root/name
    assert p.resolve()==p and not p.is_symlink()
    with p.open('w' if edit else 'x') as f:
        f.write(text)
    if name.endswith(('.js','.mjs')):
        subprocess.run(['node','--check',str(p)],check=True)
    print(sha256(p.read_bytes()).hexdigest(),name,sep='  ')


def verified(file,sha):
    b=(root/'src/gpu/kernels'/file).read_bytes()
    assert sha256(b).hexdigest()==sha
    return b.decode()


# Preserve the pretrained arithmetic and the route's original accumulation slot.
for name,h in [('nvfp4','8fc3def06627effa4503722332caaf44d9cfb22953a7bbc2c432b703334394ca'),
               ('mxfp8','b4961c78f7de5b9c67934cef42e6f0e53af3c0d39a6bc1d8416f1c28d23df457')]:
    m=verified('inkling_expert_matmul_'+name+'.wgsl',h)
    m=change(m,'let route = group.y;', '''let item = group.y;
    let descriptor = top_k_indices[item];
    let route = descriptor >> 16u;
    let destination = select(item, route, u.input_per_route != 0u);''')
    m=change(m,'let expert_idx = top_k_indices[route];','let expert_idx = (descriptor >> 8u) & 255u;')
    m=change(m,'select(route / u.top_k, route,','select(route / u.top_k, item,')
    m=change(m,'output[route * u.out_dim + out_row]', 'output[destination * u.out_dim + out_row]')
    if name=='nvfp4':
        m=change(m,'expert_amax[expert_idx]', 'expert_amax[descriptor & 255u]')
    save('part-'+name+'.wgsl',m)

# The table holds 0..63 for resident experts, 64..127 for the host complement.
r=verified('inkling_moe_router.wgsl','a59901aac3b1e5a6f0cb5e9a5746eda4f5429a9e86ca5e660e0ceba7832867b7')
r=change(r,'@compute','@group(0) @binding(5) var<storage, read> addresses: array<u32>;\n\n@compute')
r=change(r,'chosen[e] = 0u;', 'chosen[e] = select(1u, 0u, addresses[e] < 64u);')
r=change(r,'top_k_indices[out_base + k] = e_idx;',
         'top_k_indices[out_base + k] = ((out_base + k) << 16u) | (addresses[e_idx] << 8u) | e_idx;')
save('part-router.wgsl',r)
for name in ['divide.mjs','partition.mjs']:
    save(name,(gpu/name).read_text())

code=(root/op).read_text()
code=change(code,'  const topK = globalThis.study.expertCount(moeWeights.studyLayer,numTokens,requestedWidth);',
'''  const topK = requestedWidth;
  if(topK!==8 || hiddenSize!==2304 || intermediateSize!==1152 || numExperts!==128 || routeScale!==8)
    throw Error('unexpected mixture');''')
code=between(code,"    await unifiedKernelWrapper(\n      'inkling_moe_router',",
             "    await unifiedKernelWrapper(\n      'inkling_expert_reduce',",
"""    const study=globalThis.study, layer=moeWeights.studyLayer;
    const active=study.restricted(layer,numTokens);
    const bias=asBuffer(moeWeights.correctionBias);
    if(active==='fast'){
      study.select(recorder,layer,routerLogits.buffer,bias,indicesBuf,weightsBuf);
    }else{
      const table=active==='reference'?await study.reference(layer,bias):bias;
      await unifiedKernelWrapper(
        'inkling_moe_router',target,'f32',
        [routerLogits.buffer,table,indicesBuf,weightsBuf],
        {num_tokens:numTokens,num_experts:numExperts,top_k:topK,route_scale:routeScale},
        numTokens
      );
    }
    const packed=[moeWeights.gateUpProj,moeWeights.downProj];
    const fp4=layer<20;
    await study.process(recorder,moeWeights,indicesBuf,numTokens,active==='fast',
      asBuffer(inputBuf),gateUpBuf,actBuf,downBuf,
      fp4?packed.map(x=>asBuffer(x.amax)):null,fp4?packed.map(x=>asBuffer(x.outerScaleDenom)):null,
      count=>unifiedKernelWrapper(
        'inkling_softcapped_swiglu',target,'f32',[gateUpBuf,actBuf],
        {num_rows:count,intermediate_size:intermediateSize,gate_softcap:gateSoftcap,up_softcap:upSoftcap},
        Math.ceil((count*intermediateSize)/WORKGROUP_SIZES.DEFAULT)
      ));
""")
save(op,code,True)

# Preserve the existing generation loop, source controls and warm-state comparisons.
t=(root/'narrow.mjs').read_text()
t=change(t,"import {readHost,attachBanks,hot} from './narrow-pages.mjs';",
         "import {openBanks} from './divide.mjs';\nimport {runtime} from './partition.mjs';")
t=change(t,'study:"warm",variant:"outer6"','study:"partition",variant:"prompt-full-tail64"')
t=change(t,'run_name=st15_narrow','run_name=st15_partition')
t=between(t,'  const host=readHost(', '  async function attach(arm)', '''  const config=JSON.parse(readFileSync(resolve(folder,'profile.json')));
  assert(['fresh','base'].includes(config.calibration));
  const bankFile=readFileSync(resolve(folder,'profile.bin'));
  const host=await openBanks(device,root,JSON.parse(raw),b=>blake.hash(b),guard,bankFile,config.digest);
  const pages=await runtime(device,host,guard);
  log('parts',{ms:now()-tStart,host:host.hostCount,selected:host.gpuCount,sha:host.original,
    bytes:host.bytes,arena:host.arena,inputs:sha(inputs),fresh:sha(fresh),config,...memory()});
  const inspect=async phase=>{
    const t=now(), result=await host.audit();
    log('inspected',{phase,...result,elapsed:now()-t,...memory()});
  };
  await inspect('begin');
  const controls=new Map();
  let treatment='fast';
''')
t=between(t,'  globalThis.study={begin:', '    mark(rec,flag,p,n)', '''  globalThis.study={begin:0,end:48,includes:i=>Number.isInteger(i)&&i>=0&&i<24,
    hot:()=>false,guard,select:pages.select,process:pages.process,
    restricted(layer,n){
      assert.equal(layer,layerAt((calls-1)%48));
      if(!serving||!tokens.length)return 'original';
      assert.equal(n,1);
      return treatment;
    },
    async reference(layer,b){
      assert(folder.endsWith('check'));
      if(!controls.has(layer)){
        const copy=await readback([b]);
        const v=new Float32Array(copy.buffer,copy.byteOffset,128);
        assert(v.every(q=>Number.isFinite(q)&&Math.abs(q)<10000));
        const packet=bankFile.subarray(8+layer*16,8+(layer+1)*16);
        for(let e=0;e<128;e++)if(!(packet[e>>3]&(1<<(e%8))))v[e]=-1e20;
        controls.set(layer,upload(v));
      }
      return controls.get(layer);
    },
''')
t=change(t,'    assert.equal(page.outer,calls/4);\n    assert.equal(page.rows,12*position);',
         '    assert.equal(page.prompt,calls);assert.equal(page.tail,0);assert.equal(page.inputs,48*position);')
t=between(t,'    let choicesFile=null;', '    const resultHash=json(hashes);',
          '    const choicesFile=null;assert.equal(kind,"fact");\n')
t=change(t,'    assert.equal(page.outer,calls/4);\n    assert.equal(page.rows,12*n);',
         '''    assert.equal(page.prompt+page.tail,calls);
    assert.equal(page.inputs+page.tail,48*n);''')
t=change(t,'  const key=arm=>json([sha(raw),sha(inputs),arm,',
         '  const key=arm=>json([sha(raw),sha(inputs),config.digest,"fullprefix",arm,')
t=change(t,'  let treatment=\'fast\';', "  let treatment='fast',atFirst;")
t=change(t,'    if(!tokens.length)first=now();','    if(!tokens.length){first=now();atFirst=pages.stats();}')
t=change(t,'cleanup:done-finish,wall:done-start,...work','cleanup:done-finish,wall:done-start,pre:atFirst,...work')
t=change(t,'    assert.equal(work.page.narrow,12*(tokens.length-1));',
         '''    assert.equal(work.page.tail,treatment==='fast'?48*(tokens.length-1):0);''')
t=change(t,"    log('serve',{arm,index,round,order,", "    log(treatment==='fast'?'serve':'comparison',{treatment,arm,index,round,order,")
mark='    for(let round=0;round<repeats;round++){'
t=change(t,mark,'''    const trusted={};
    if(repeats===1){
      for(const arm of arms){
        treatment='original';
        await request(arm,0,0,0);
        treatment='reference';
        trusted[arm]=await request(arm,0,0,1);
      }
      assert.equal(controls.size,24);
      treatment='fast';
    }
'''+mark)
t=change(t,'          if(!round)answers[arm][index]=y;',
         '          if(repeats===1)assert.deepEqual(y,trusted[arm]);\n          if(!round)answers[arm][index]=y;')
t=change(t,"    host.check();\n    log('immutable',{host:host.sha,",
         """    await inspect('end');
    log('immutable',{host:host.original,profile:sha(bankFile),""")
t=change(t,'    pages.destroy();','    pages.destroy();host.destroy();controls.forEach(b=>b.destroy());')
save('part.mjs',t)
g=(root/'narrow-guard.mjs').read_text()
save('part-guard.mjs',change(change(g,"'narrow.mjs'","'part.mjs'"),'^narrow','^part'))
