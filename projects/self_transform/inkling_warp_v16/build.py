"""Build the physical worker from the exact validated six-state Reploid reader."""
import hashlib
from pathlib import Path
import json
import subprocess
import sys
import tarfile
from inputs import inputs, HERE, V15
from chronology import packed,digest

ORIGINAL='4a65fcb27d113894265f7a6011daab0a0a7ac7930bd6ff81c237e81be9de8546'
MODES=('smoke','plain','cache','retrieve')


def worker(src, dest, queue, tok, mode, old=V15):
    assert digest((src/'closure.sha256').read_bytes())==ORIGINAL
    guard=(old/'step1/guard.mjs').read_bytes()
    assert digest(guard)=='ae5155f46633b57b1243527fa1968a79031a6c0ac97f6d305be7553774dd949c'
    payloads=[packed(inputs(tok,queue,k,old)) for k in MODES]
    dest.mkdir(exist_ok=False,parents=True)
    root=dest/'worker/doppler'
    (dest/'inputs.json').write_bytes(payloads[MODES.index(mode)])
    (dest/'guard.mjs').write_bytes(guard.replace(b'Open CI desk, unmodified Doppler, ',b'20 local jobs, isolated feedback, '))
    sources={}
    def add(k,b):
        assert k not in sources
        assert not Path(k).is_absolute() and '..' not in Path(k).parts
        p=root/k
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(b)
        sources[k]=digest(b)
    for line in (src/'closure.sha256').read_text().splitlines():
        h,k=line.split('  ')
        data=(src/k).read_bytes()
        assert digest(data)==h
        if k=='review.mjs':
            data=(HERE/'stream.mjs').read_bytes()
        if k=='study.mjs':
            s=data.decode()
            old_assert=next(x for x in s.splitlines() if x.startswith('assert.equal(sha(input)'))
            codes=json.dumps([digest(x) for x in payloads],separators=(',',':'))
            s=s.replace(old_assert,"assert.equal(sha(input),"+codes+"[Number(sequence)]);")
            previous="assert.equal(pack.mode,sequence==='0'?'review':'support');"
            assert previous in s
            s=s.replace(previous,'assert.equal(pack.mode,'+json.dumps(MODES)+'[Number(sequence)]);')
            assert s.count('review_states')==2
            data=s.replace('review_states','job_stream').encode()
        add(k,data)
    for k in ['catalog.mjs','memory.mjs']:
        add(k,(HERE/k).read_bytes())
    for k in ['study.mjs','review.mjs','catalog.mjs','memory.mjs']:
        subprocess.run(['node','--check',root/k],check=True)
    closure=''.join(f'{h}  {k}\n' for k,h in sorted(sources.items())).encode()
    (root/'closure.sha256').write_bytes(closure)
    extra=['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    (dest/'transfer.sha256').write_text(''.join(f'{digest((dest/k).read_bytes())}  {k}\n' for k in extra))
    with tarfile.open(dest.with_suffix('.tgz'),'x:gz',compresslevel=2) as tf:
        for x in sorted(dest.rglob('*')):
            if x.is_file():tf.add(x,arcname=str(x.relative_to(dest)),recursive=False)
    print(mode,len(sources),digest(closure),digest((dest/'inputs.json').read_bytes()))


if __name__=='__main__':
    if not __debug__:raise SystemExit("Enable assertions")
    worker(*(Path(z) for z in sys.argv[1:5]),sys.argv[5],*map(Path,sys.argv[6:]))
