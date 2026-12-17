"""Build a private Reploid reviewer with read-only state capture. No new checkpoint."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
REF=HERE.parent/'preview'
sys.path.insert(0,str(HERE.parent/'language'))
from assemble import change, digest, pin

ORIGINAL='dc7157d8ca7db4493a2e78e66e4024bf8b828a3f8768277b880e8f18e632d565'
PANEL='177a3e6c218dae11f7c58efdb12ef19d736f4219fb0784c28a2614e1ca4730c6'
TRAIN='ca31d38b4cad8c2e2891acd867dc19e919c61b6550f75d884c7d559fcfe1a534'


def read(name,expected):
    data=(REF/'receipts'/name).read_bytes()
    assert sha256(data).hexdigest()==expected
    return json.loads(data)


def positions(public):
    shown={public['demos'][j]['group'] for j in public['fixed']}
    p=[j for j,d in enumerate(public['demos']) if d['group'] not in shown]
    assert len(shown)==8 and len(p)==112
    return p


def payload(which):
    assert which in ['review','support']
    public=read('inputs.json',PANEL)
    if which=='support':
        raw=read('train.json',TRAIN)
        assert raw['grammar']==public['grammar'] and raw['chat']==public['chat']
        items=[raw['cases'][i] for i in positions(public)]
    else:items=public['cases']
    assert len(items)==len({c['text'] for c in items}) and all(set(c)=={'ids','text'} for c in items)
    data=dict(mode=which,cases=items,chat=public['chat'],recall=public['recall'],
              grammar=public['grammar'],prefix=public['roles']['fixed'])
    return json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()


def pack(src,dest,mode):
    assert src.name=='doppler' and digest(src/'closure.sha256')==ORIGINAL
    dest.mkdir(exist_ok=False,parents=True)
    root=dest/'worker/doppler'
    inp=dest/'inputs.json'
    inp.write_bytes(payload(mode))
    print(mode,digest(inp))
    names=[]
    for line in (src/'closure.sha256').read_text().splitlines():
        h,name=line.split('  ')
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        data=(src/name).read_bytes()
        assert sha256(data).hexdigest()==h
        if name=='review.mjs':
            data=(HERE/'collect.mjs').read_bytes()
        if name=='study.mjs':
            s=change(data.decode(),PANEL,sha256(payload('review')).hexdigest())
            s=change(s,TRAIN,sha256(payload('support')).hexdigest())
            assert s.count('answer_preview')==2
            data=s.replace('answer_preview','review_states').encode()
        p=root/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(data)
        names.append(name)
    for name in ['review.mjs','study.mjs']:
        subprocess.run(['node','--check',root/name],check=True)
    pin(root,names)
    (dest/'guard.mjs').write_bytes((HERE.parent/'step1/guard.mjs').read_bytes())
    entries=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    (dest/'transfer.sha256').write_text(''.join(digest(dest/f)+'  '+f+'\n' for f in entries))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    pack(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
