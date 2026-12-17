"""Build a separate physical worker from the pinned twenty-job cache source."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
OLD='803bf4128358a9d88fcc44c42763e824dabbf0cf81248b399b6dc59f73259e82'
INPUT='909167cdca9ad3576d3df44f2e7c81ae32cfc113f0a4c1db5ff23626ec657e15'
GUARD='af245c1fbd050cf064ddff99be3b52310e490242970902cf65c3a2a25a9fd3b9'

def sha(b):
    return hashlib.sha256(b).hexdigest()

def replace(s,x,y,n=1):
    assert s.count(x)==n,(x,s.count(x))
    return s.replace(x,y)

def short(b):
    # Two interleaved jobs in the first three feedback rounds. No new cases.
    data=json.loads(b)
    data['mode']='smoke'
    group=[row['job'] for row in data['cases'][:2]]
    indexes=[i for i,x in enumerate(data['cases'][:60]) if x['job'] in group]
    assert len(indexes)==6
    data['cases']=[dict(data['cases'][i],near=[]) for i in indexes]
    data['feedback']=[data['feedback'][i] for i in indexes[:4]]
    assert all(set(x['job'] for x in data['cases'][i:i+2])==set(group) for i in [0,2,4])
    return (json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()

def study(s,smoke):
    s=replace(s,'import {archive,historyDigest}',"import {branches} from './pages.mjs';\nimport {layout,historyDigest}")
    s=replace(s,'  const cache=async(ids,name)=>{',"""  let shelf;
  const cache=async(ids,name)=>{
    shelf??=branches(device,state,layout);""")
    s=replace(s,'snap:await archive(device,state,ids,ticket)',"snap:await shelf.capture(ids,ticket,name[1]==='chat')")
    s=replace(s,'await run({identity:',"await run({shelf:()=>shelf.stats(),identity:")
    s=replace(s,'92c70debf9a1d85cd22f02afcc4eeae34f5dfe967c08e39e7ad99e2fbf43c2d4',sha(smoke))
    s=replace(s,'run_name=job_stream','run_name=share_history')
    return s

def review(s):
    s=replace(s,"import {variants} from './memory.mjs';","import {journal} from './history.mjs';\nconst variants=['small'];")
    s=replace(s,'run({identity','run({shelf,identity')
    s=replace(s,"  const known=[]","  assert(mode==='cache'||mode==='smoke');\n  const book=journal(pack,model,out);\n  const known=[]")
    s=replace(s,"mode==='cache'","(mode==='cache'||mode==='smoke')",3)
    s=replace(s,"(mode==='cache'||mode==='smoke')||mode==='smoke'","mode==='cache'||mode==='smoke'")
    s=replace(s,"mode==='smoke'||mode==='plain'","mode==='smoke'||mode==='cache'",2)
    a=s.index('  function hostBytes(')
    b=s.index('  const outcomes=',a)
    s=s[:a]+"""  function hostBytes(){
    const {retained,peaks}=shelf();
    peakHost=peaks.image;
    return retained.image;
  }
"""+s[b:]
    s=replace(s,'hostBytes(handoff.snap.size);','hostBytes();')
    s=replace(s,'hostBytes(handoff.snap.size+z.snap.size);','hostBytes();')
    s=replace(s,'let stored=null;','let stored=null,lesson=null;')
    s=replace(s,"known.push(feedback);","known.push(feedback);lesson=book.commit(i,feedback);")
    s=replace(s,"results,stored,host:hostBytes(),peakHost","results,stored,lesson,library:book.bytes(),host:hostBytes(),peakHost")
    s=replace(s,"        log('checkpoint',{i,history:","        const written=book.save();\n        log('checkpoint',{i,written,pages:shelf(),history:")
    s=replace(s,"    const t=now();\n    for(const v of entries.values())","""    const recovery=await book.recover(entries,common,restore,choose,push,cache,stats);
    log('reimport',{...recovery,pages:shelf(),...mem()});
    const t=now();
    for(const v of entries.values())""")
    s=replace(s,"await session.close();root.snap.destroy();common.snap.destroy();","""await session.close();root.snap.destroy();common.snap.destroy();
    const summary=shelf();
    assert.equal(summary.retained.slots,0);
    assert.equal(summary.retained.bufferBytes,0);
    log('released',{...summary,...mem()});""")
    return s

def assemble(base,dest,mode):
    if not __debug__:raise RuntimeError('enable assertions')
    assert mode in ['smoke','cache']
    src=base/'worker/doppler'
    full=(base/'inputs.json').read_bytes()
    guard=(base/'guard.mjs').read_bytes()
    claim=(src/'closure.sha256').read_bytes()
    assert sha(full)==INPUT and sha(guard)==GUARD and sha(claim)==OLD
    smoke=short(full)
    dest.mkdir(exist_ok=False,parents=True)
    target=dest/'worker/doppler'
    dest.joinpath('inputs.json').write_bytes(smoke if mode=='smoke' else full)
    dest.joinpath('guard.mjs').write_bytes(guard)
    names={}
    def copy(name,b):
        assert name not in names and '..' not in Path(name).parts and not Path(name).is_absolute()
        dest=target/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(b)
        names[name]=sha(b)
    for line in claim.decode().splitlines():
        digest,name=line.split('  ')
        b=(src/name).read_bytes()
        assert sha(b)==digest
        if name=='study.mjs':b=study(b.decode(),smoke).encode()
        if name=='review.mjs':b=review(b.decode()).encode()
        if name=='chat_state.mjs':b=replace(b.decode(),'function layout(state,n)','export function layout(state,n)').encode()
        copy(name,b)
    for name in ['pages.mjs','lesson.mjs','history.mjs']:
        copy(name,(HERE/name).read_bytes())
    for name in ['study.mjs','review.mjs','chat_state.mjs','pages.mjs','lesson.mjs','history.mjs']:
        subprocess.run(['node','--check',target/name],check=True)
    closure=''.join(f'{d}  {k}\n' for k,d in sorted(names.items())).encode()
    target.joinpath('closure.sha256').write_bytes(closure)
    seq=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    dest.joinpath('transfer.sha256').write_text(''.join(f'{sha((dest/k).read_bytes())}  {k}\n' for k in seq))
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2) as out:
        for x in sorted(dest.rglob('*')):
            if x.is_file():out.add(x,arcname=str(x.relative_to(dest)),recursive=False)
    print(mode,len(names),sha(closure),sha((dest/'inputs.json').read_bytes()))

if __name__=='__main__':
    assemble(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
