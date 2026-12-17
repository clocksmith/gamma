"""Choose the serial reduction order without changing the physical number of tokens."""
from pathlib import Path
import json
import subprocess
import sys
from audit import WORKER, verify
from build import change, digest, pin

SELECTION='src/gpu/kernels/matmul-selection.js'


def patch(src,root):
    assert digest(src/'closure.sha256')==WORKER and src.name==root.name=='doppler'
    root.mkdir(parents=True,exist_ok=False)
    paths=[]
    for line in (src/'closure.sha256').read_text().splitlines():
        h,name=line.split('  ')
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        assert h==digest(src/name)
        dst=root/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes((src/name).read_bytes())
        paths.append(name)
    assert SELECTION in paths and 'query.mjs' in paths
    p=root/SELECTION
    s=p.read_text()
    s=change(s,"  const inputsAreF16 =", """  // A batch of independent questions should use each question's reduction
  // order. Only the kernel choice uses the logical width. M and the dispatch
  // still cover the full physical batch.
  const task=globalThis.study?.query;
  const independent=task?.width === 16 && task.n===prefillRows;
  const rowsForSelection=independent ? task.width : prefillRows;
  const inputsAreF16 =""")
    assert s.count('prefillRows >= tiledPrefillMinRows')==2
    s=s.replace('prefillRows >= tiledPrefillMinRows','rowsForSelection >= tiledPrefillMinRows')
    s=change(s,'        if (M <= tiledPrefillMinRows) {',"""        const batch=globalThis.study?.query;
        const adaptiveRows=batch?.width===16 && batch.n===M ? batch.width : M;
        if (adaptiveRows <= tiledPrefillMinRows) {""")
    s=change(s,'  const useTiled = isPrefill',"""  if (independent && isPrefill && transposeB===true && (useF16Matmul || useF16wF32a)
      && prefillRows>=tiledPrefillMinRows && rowsForSelection<tiledPrefillMinRows) {
    globalThis.study.keptSerial++;
  }
  const useTiled = isPrefill""")
    p.write_text(s)
    q=root/'query.mjs'
    s=change(q.read_text(),'  holder.query=job;', '  holder.keptSerial=0;\n  holder.query=job;')
    s=change(s,'return {fields,job,hidden:', 'return {fields,job,keptSerial:holder.keptSerial,hidden:')
    q.write_text(s)
    for js in [p,q]:subprocess.run(['node','--check',js],check=True)
    pin(root,paths)


def recount(folder,expected):
    data=verify(folder,expected)
    changed=[]
    for row in (folder/'events.jsonl').read_text().splitlines():
        r=json.loads(row)
        if r['event']!='trial':continue
        for g in r['details']:
            expected_override=(g['job']['width']==16 and g['n']>=32)
            assert (g['keptSerial']>0)==expected_override
            if expected_override:changed.append(g['keptSerial'])
    assert changed
    data['serial_kernel_selections']=dict(minimum=min(changed),maximum=max(changed),queries=len(changed))
    return data


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable checks')
    if sys.argv[1]=='build':patch(*map(Path,sys.argv[2:]))
    elif sys.argv[1]=='verify':
        print(json.dumps(recount(Path(sys.argv[2]),sys.argv[3]),sort_keys=True,indent=2))
    else:raise SystemExit('Use build or verify')
