"""Make a new executable from the verified split-bank Doppler worker. Do not alter it."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys


def swap(t,old,new):
    assert t.count(old)==1,old[:100]
    return t.replace(old,new)


def build(root):
    gpu=Path(__file__).resolve().parent
    assert __debug__ and root.name=='doppler' and root.parent.name.startswith('partchat')
    assert not (root/'.git').exists()
    for label in ('PAGED','CODE','WARM','WARM-WINDOW','WARM-FIX','WARM-ENTRY','NARROW','PARTITION'):
        for h,name in map(str.split,(gpu/(label+'.sha256')).read_text().splitlines()):
            if name=='src/gpu/kernels/inkling-ops.js' and label!='PARTITION':continue
            assert sha256((root/name).read_bytes()).hexdigest()==h,name

    def save(name,body):
        p=root/name
        assert p.resolve()==p and not p.is_symlink()
        with p.open('x') as f:f.write(body)
        subprocess.run(['node','--check',str(p)],check=True)
        print(sha256(p.read_bytes()).hexdigest(),name,sep='  ')

    for name in ('scope.mjs','interpret.mjs'):save(name,(gpu.parent/name).read_text())
    save('chat_actions.mjs',(gpu/'chat_actions.mjs').read_text())
    save('chat_state.mjs',(root/'warm-state.mjs').read_text()+'\n'+(gpu/'chat_history.mjs').read_text())
    save('chat-guard.mjs',swap((root/'part-guard.mjs').read_text(),"'part.mjs'","'chat.mjs'"))
    t=(root/'part.mjs').read_text()
    t=swap(t,"import {capture,historyDigest} from './warm-state.mjs';",
           "import {archive,historyDigest} from './chat_state.mjs';\nimport {engine,source} from './chat_actions.mjs';")
    t=swap(t,'st15_partition pairs_input_spec=dev-prompts.json','st15_chat pairs_input_spec=conversation.json')
    t=swap(t,'study:"partition",variant:"prompt-full-tail64"','study:"chat",variant:"full",source')
    t=swap(t,'const fresh=readFileSync(\'../../inkling_warp_v15/receipts/breadth01_attention1.bin\');',
           "const fresh=readFileSync(resolve(folder,'grep.bin'));")
    t=swap(t,"'5c8c0ffad2126ab50859d0e3be44638e42784cbef8c967512666d34b549f9707'",
           "readFileSync(resolve(folder,'grep.pin'),'utf8').trim()")
    t=swap(t,"const activeArms=['fresh','timed'];","const activeArms=['fresh'];")
    i=t.index('  // One isolated reader')
    j=t.index('  }finally{\n    for(const snap of history.values())',i)
    win=t[t.index('  async function serviceWindow()',i):t.index('  const clearSequence',i)]
    t=t[:i]+win+(gpu/'chat.js.in').read_text()+t[j:]
    save('chat.mjs',t)


if __name__=='__main__':
    build(Path(sys.argv[1]).resolve())
