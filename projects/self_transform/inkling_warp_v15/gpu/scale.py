"""Extend a disposable, hash-checked TWIN archive. Never change installed Doppler."""
import hashlib
from pathlib import Path
import sys

home=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()
if root.name!='doppler' or (root/'.git').exists():
    raise ValueError('expected scratch Doppler only')


def read(name,expected):
    data=(root/name).read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError(name)
    return data.decode()


s=read('twin.mjs','d4a1e7e1440c36063dca7e97ad8e487e37698c39d72520cd7a9fc9db29af812a')
read('src/inference/pipelines/text/execution/schedule-executor.js',
     '9f035448013397d7bee12ae15beefb041259d07ce2f3f057d58f5be2bccf24bd')
s=s[:s.index('  const shader=device')]+(home/'scale.js.in').read_text()+s[s.index("  if(mode==='probe')"):]
s=s[:s.index("    await trial('verify'")]+"""    for(const arm of kinds)await trial('verify',0,0,arm);
    if(mode==='measure')for(let i=0;i<6;i++){
      const order=kinds.map((_,j)=>kinds[(j+3*i+stage)%8]);
      if(i%2)order.reverse();
      for(const f of [i%2,1-i%2])await trial('noise',i,f,'null');
      for(let j=0;j<2;j++)for(const arm of (j?[...order].reverse():order)){
        const pair=2*i+(i+j)%2;
        for(const f of [i%2,1-i%2])await trial('pair',pair,f,arm);
      }
    }
"""+s[s.index("  } finally {\n    twin?.kvCache"):]
for a,b in [
    ('run_name=st15_twin ','run_name=st15_scale '),
    ('function trial(kind,pair,flip)','function trial(kind,pair,flip,arm)'),
    ('req={kind,pair,flip,','req={kind,pair,flip,arm,'),
    ("if(active){dispatch(rec,layer,n,list,'zero');hits++;}",
     'if(active)hits+=dispatch(rec,layer,n,list,req.arm);'),
    ("kind==='noise'?0:calls/2","kind==='noise'?0:calls/2*(arm.startsWith('packed')?1:Number(arm.slice(6)))"),
    ("writeFileSync(reportPath(stage,'base'),a,", "if(arm===kinds[0])writeFileSync(reportPath(stage,'base'),a,"),
    ("log('boundary',{sha:sha(a)", "log('boundary',{arm,sha:sha(a)")]:
    if s.count(a)!=1:
        raise ValueError(a)
    s=s.replace(a,b)
for name,data in [('scale.mjs',s),('packed.wgsl',(home/'packed.wgsl').read_text())]:
    with (root/name).open('x') as f:
        f.write(data)
    print(name,hashlib.sha256(data.encode()).hexdigest())
