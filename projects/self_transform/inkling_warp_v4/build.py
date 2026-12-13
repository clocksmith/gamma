import hashlib,json
from pathlib import Path
prev=Path('../inkling_warp_v3')
s=(prev/'qualify.mjs').read_text()
assert hashlib.sha256(s.encode()).hexdigest()=='cfd988d172433f5e5bc3872914d5b407cdecd626dd8ae8a8a4cbec70e775db24'
pre=s[:s.index('async function extract(')]
arch=[json.loads(l) for l in (prev/'result.jsonl').read_text().splitlines()]
pkt=next(r['hex'] for r in arch if r['type']=='packet')
expected=next(r['hashes'] for r in arch if r['type']=='move')
Path('reference.json').write_text(json.dumps(dict(pkt=pkt,expected=expected))+'\n')
body=s[:s.index('async function generate(')].replace('qualify.mjs','profile.mjs')
body=body.replace('let passes=0;', '''let passes=0,scoreMs=0,downloadMs=0,uploadMs=0;''').replace('const r=await score(row,true);','const tm=tick(),r=await score(row,true);scoreMs+=tick()-tm;').replace('const vs=new Float32Array(await snapshot(keyBuffers[l]));','const tk=tick(),vs=new Float32Array(await snapshot(keyBuffers[l]));downloadMs+=tick()-tk;')
body=body.replace('cache[l]={buf:op.storage(buf),gain:', '''const t=tick(),deviceBuffer=op.storage(buf);
    await dev.queue.onSubmittedWorkDone();uploadMs+=tick()-t;
    if(sites.length===2)fs.writeFileSync(file+'.'+l,buf,{flag:'wx'});
    cache[l]={buf:deviceBuffer,gain:''')
body+="""
const {pkt,expected}=JSON.parse(read('reference.json'));
const packet=Buffer.from(pkt,'hex');
for(const sign of [1,-1]){
  scoreMs=downloadMs=uploadMs=passes=0;
  const t=tick();
  for(const sites of sign>0?[[22,23]]:[[22],[23]]){
    const c=await expand(packet,sites);
    const hashes=await move(tasks[0],c,[...sites].reverse(),sign,'profile');
    release(c);
    assert.deepEqual(hashes,sign>0?expected:sites[0]===22?[base[0],expected[1]]:base);
  }
  log({type:'profile',sign,passes,scoreMs,downloadMs,uploadMs,elapsedMs:tick()-t});
}
guard();log({type:'done',end:check()});
}finally{await session?.close();await gpu.close()}
"""
Path('profile.mjs').write_text(body)
