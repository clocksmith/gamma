"""Build from the fully placed expert worker. The decision to append follows the user's reply."""
from pathlib import Path
import subprocess
import sys
import tarfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'branch'))
from package import GUARD,INPUT,sha,short,replace

BASE='f490ae16ee70e59c9ec84ad3ca51e4b094cbf372b054960b729bc658e1e00339'


def review(s):
    s=replace(s,"import {journal}","import {lessons} from './when.mjs';\nimport {journal}")
    s=replace(s,"  const known=[],entries=new Map();","  const observe=lessons();\n  const entries=new Map();")
    a=s.index('  const demo=')
    b=s.index('  const session=',a)
    s=s[:a]+s[b:]
    a=s.index('      const nearest=')
    b=s.index('      const samples=',a)
    s=s[:a]+"""      const ids=(entry===common?headers[job]:[]).concat(q.message,parts[0]);
"""+s[b:]
    s=replace(s,"    let stored=null,lesson=null;","    let stored=null,lesson=null,decision=null;")
    s=replace(s,"""      assert.equal(known.length,i);known.push(feedback);lesson=book.commit(i,feedback);
      if((mode==='cache'||mode==='smoke')){""",
    """      decision=observe(i,job,h.chosen,feedback);
      if(decision.keep){
        lesson=book.commit(i,feedback);""")
    s=replace(s,"""        entries.set(job,z);
      }
    }else assert(!handoff);""","""        entries.set(job,z);
      }else{
        assert(entries.has(job));
        handoff.snap.destroy();
      }
    }else assert(!handoff);""")
    s=replace(s,"results,stored,lesson,library","results,stored,lesson,decision,library")
    assert 'known' not in s and 'nearest' not in s
    return s


def build(src,dest,practice):
    if not __debug__:raise RuntimeError('requires assertions')
    tree=src/'worker/doppler'
    original=(tree/'closure.sha256').read_bytes()
    data=(src/'inputs.json').read_bytes()
    guard=(src/'guard.mjs').read_bytes()
    assert sha(original)==BASE and sha(data)==INPUT and sha(guard)==GUARD
    dest.mkdir(parents=True,exist_ok=False)
    folder=dest/'worker/doppler'
    folder.mkdir(parents=True)
    (dest/'guard.mjs').write_bytes(guard)
    (dest/'inputs.json').write_bytes(short(data) if practice else data)
    names={}
    for line in original.decode().splitlines():
        h,n=line.split('  ')
        assert n not in names and n!='when.mjs' and not n.startswith('/') and '..' not in Path(n).parts
        b=(tree/n).read_bytes()
        assert sha(b)==h
        if n=='review.mjs':b=review(b.decode()).encode()
        if n=='study.mjs':b=replace(b.decode(),'run_name=local_experts','run_name=corrections').encode()
        f=folder/n
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_bytes(b)
        names[n]=sha(b)
    policy=(HERE/'when.mjs').read_bytes()
    (folder/'when.mjs').write_bytes(policy)
    names['when.mjs']=sha(policy)
    for path in ['when.mjs','review.mjs','study.mjs']:subprocess.run(['node','--check',folder/path],check=True)
    manifest=''.join(f'{h}  {n}\n' for n,h in sorted(names.items())).encode()
    (folder/'closure.sha256').write_bytes(manifest)
    seq=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    (dest/'transfer.sha256').write_text(''.join(f'{sha((dest/p).read_bytes())}  {p}\n' for p in seq))
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2) as z:
        for f in sorted(dest.rglob('*')):
            if f.is_file():z.add(f,arcname=str(f.relative_to(dest)),recursive=False)
    print(dest.name,len(names),sha(manifest))


if __name__=='__main__':
    assert sys.argv[3] in ('smoke','cache')
    build(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]=='smoke')
