"""Derive a local Reploid comparison from the repaired Step 1 worker, retaining all model checks."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys

HERE=Path(__file__).resolve().parent
HOST='5ebabeb901091d5a8d2732bb0c283b563eb1f76d'
SOURCE='3cb5b8acdb6a6043721cf08e6654c8e2f2bc7eb6910a51d5d456fb81a79f2164'
INPUT='e508adbe601c07cc1e5ecb46caa7e10c28d8bed49004eb1fce7d8478e7a9833a'


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def change(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)


def files(root):
    f=root/'closure.sha256'
    assert digest(f)==SOURCE
    names=[]
    for line in f.read_text().splitlines():
        h,name=line.split('  ')
        assert digest(root/name)==h
        names.append(name)
    return names


def pin(root,names):
    assert len(set(names))==len(names)
    out=root/'closure.sha256'
    out.write_text(''.join(f'{digest(root/name)}  {name}\n' for name in sorted(names)))
    print('closure',digest(out),len(names))


def scheduler(root,repo):
    for name,h in [
            ('scheduler.js','f8dedf3791f647176d094ce94ed6b3897204fdc23106e0cb7b73f8cac70f44be'),
            ('policy.json','6bab3b44ed67ab2b7414af0e7f8a4eab3b6b27f0b8ab57b00ea71947565b1a99')]:
        data=subprocess.check_output(['git','-C',str(repo),'show',HOST+':packages/reploid/src/chat/'+name])
        assert sha256(data).hexdigest()==h
        with (root/name).open('xb') as handle:handle.write(data)
    return ['policy.json','scheduler.js']


def build(root,repo):
    names=files(root)+scheduler(root,repo)
    for name in ['session.mjs','ordinary.mjs']:
        with (root/name).open('xb') as out:out.write((HERE/name).read_bytes())
        names.append(name)
    s=(root/'study.mjs').read_text()
    s=change(s,'e3e4d0d3692926fa70709617d5b6e0ed3759a81f1d7e54d49f06865c218e8e52',INPUT)
    s=change(s,'run_name=open_desk','run_name=language_switch')
    s=change(s,'eval_dataset_paths=open_desk','eval_dataset_paths=language_desk')
    s=change(s,'const info=supplement(arm,profile,q.text);',"""const info=arm==='bare'||arm==='fixed'
      ? {ids:[],n:profile[arm].length,selected:arm==='fixed'?[0,1,2,3]:[]}
      : supplement(arm,profile,q.text);""")
    # The body retains the original cache and grammar code, including the two repair digests.
    begin=s.index('    for(const h of [...sequence].map(Number)){')
    end=s.index("    await reset();await audit('after');")
    s="""import {screen} from './session.mjs';
import {ordinary,guard as eligibility} from './ordinary.mjs';
"""+s[:begin]+"""    await screen({identity:'sha256:'+sha(raw),sequence,pack,log,mem,reset,restore,prepare,probe,
      decide,commitTurn,ordinary,guard:eligibility});
"""+s[end:]
    (root/'study.mjs').write_text(s)
    for name in ['study.mjs','ordinary.mjs','session.mjs','scheduler.js']:
        subprocess.run(['node','--check',root/name],check=True)
    pin(root,names)


if __name__=='__main__':
    build(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
