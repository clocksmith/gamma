"""Create a worker without any training texts or labels. Only compact project files are transferred."""
import sys,tarfile,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'runner'))
from prepare import canonical,read,digest,unique,save

MODEL='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
SOURCE=['6809714df546e3e4786bcdda1c34c0dc8186d7d9a7f70101d3b1b6a7167d8d3c',
        '9dc92cb015faaf316ac2794183b97dbd896189e087802bc6a62ba77dbfae9f10']
INPUT=['43a45445db2c8bdcdba75247f13896cbd21a083ce75788a51f569febb8bf800a',
       '879638c9a7b40f7423801330c7d325277b3f3bc224c0dfc47d88d6a72716ea28']
GUARD='af245c1fbd050cf064ddff99be3b52310e490242970902cf65c3a2a25a9fd3b9'


def change(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b)


def prepare(src,trained,check):
    q=read(src/'inputs.json')
    use=int(not q['toy'])
    assert digest((src/'inputs.json').read_bytes())==INPUT[use]
    record=trained/'lessons.json'
    assert digest(record.read_bytes())==check
    data=read(record)
    assert data['mode']=='plain'and data['task']=='learn'
    reader=data['results']['change8']
    assets={}
    approval={}
    assert sorted(q['headers'])==sorted(q['definition'])==sorted(reader['files'])
    for j,pair in reader['files'].items():
        assert set(pair)=={'A','B'}
        approval[j]={}
        for p,entry in pair.items():
            name=j+'-'+p+'.skill'
            assert name==entry['name']
            b=(trained/'change8'/name).read_bytes()
            assert len(b)==entry['bytes']<=16384 and digest(b)==entry['sha256']
            assert digest(b[:-32])==b[-32:].hex()
            addr=entry['address']
            assert [addr[k]for k in ('version','kind','mode','job','role')]==['projects1','change8','plain',j,p]
            approval[j][p]=dict(checkpoint=MODEL,job=j,role=p,root=addr['root'],sha=digest(b),question=q['definition'][j])
            assets['approved/'+name]=b
    start=len(q.pop('feedback'))
    q['cases']=[{k:r[k] for k in ['i','job','id','message','text']}for r in q['cases'][start:]]
    assert len(q['cases'])==(2 if q['toy']else 160)
    q['registry']=approval
    assert sorted(q)==sorted('cases chat definition grammar headers mode recall registry role toy'.split())
    assert sum(map(len,assets.values()))==reader['bytes']
    return use,q,assets


def build(src,trained,check,dest):
    use,q,assets=prepare(src,trained,check)
    dest.mkdir()
    node=dest/'worker/doppler'
    node.mkdir(parents=True)
    old=src/'worker/doppler'
    manifest=(old/'closure.sha256').read_bytes()
    assert digest(manifest)==SOURCE[use]
    guard=(src/'guard.mjs').read_bytes()
    assert digest(guard)==GUARD
    # Higher preflight threshold for storing the complete expert bank.
    guard=change(guard.decode(),'jet?19:50','jet?33:50')
    guard=change(guard,'jet?3.5:32','jet?6:32').encode()
    payload=canonical(q)
    files={}
    for line in manifest.decode().splitlines():
        pin,name=line.split('  ')
        assert not Path(name).is_absolute() and '..' not in name and name not in files
        data=(old/name).read_bytes()
        assert digest(data)==pin
        if name=='review.mjs':
            data=(HERE/'receive.mjs').read_bytes()
        elif name=='study.mjs':
            text=data.decode()
            for a,b in [(INPUT[use],digest(payload)),('run_name=project_plain','run_name=portable_readout'),
                        ('jet?3.5:32','jet?6:32'),
                        ('  assert(!jet);','  assert(jet);assert(guard().avail>=33*gib);'),
                        ('streamed:jet','streamed:false'),
                        ("readFileSync('bank.bin'),bankID,jet","readFileSync('bank.bin'),bankID,false")]:
                text=change(text,a,b)
            data=text.encode()
        out=node/name
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_bytes(data)
        files[name]=digest(data)
    helper=node/'bridge.mjs'
    assert not helper.exists()
    helper.write_bytes((HERE/'reader.mjs').read_bytes())
    files[helper.name]=digest(helper.read_bytes())
    for file in ['review.mjs','bridge.mjs','study.mjs']:
        subprocess.run(['node','--check',node/file],check=True)
    closure=''.join(f'{h}  {p}\n'for p,h in sorted(files.items())).encode()
    top={'inputs.json':payload,'guard.mjs':guard,'worker/doppler/closure.sha256':closure,**assets}
    for f,d in top.items():
        p=dest/f
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(d)
    transfer=''.join(f'{digest(b)}  {k}\n'for k,b in sorted(top.items())).encode()
    (dest/'transfer.sha256').write_bytes(transfer)
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2)as z:
        for p in sorted(dest.rglob('*')):
            if p.is_file():z.add(p,arcname=str(p.relative_to(dest)),recursive=False)
    print(len(q['cases']),len(assets),sum(map(len,assets.values())),len(canonical(q['registry'])),
          len(payload),digest(transfer))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    src,trained,pin,dest=sys.argv[1:]
    build(Path(src),Path(trained),pin,Path(dest))
