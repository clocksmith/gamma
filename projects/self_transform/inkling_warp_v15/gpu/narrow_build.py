"""Change the declared width of the outer expert operator after first logits only."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys

root=Path(sys.argv[1]).resolve()
gpu=Path(__file__).resolve().parent
assert root.name=='doppler' and root.parent.name.startswith('narrow') and not (root/'.git').exists()
for label in ('PAGED','CODE','WARM','WARM-WINDOW','WARM-FIX','WARM-ENTRY'):
    for h,name in map(str.split,(gpu/(label+'.sha256')).read_text().splitlines()):
        assert sha256((root/name).read_bytes()).hexdigest()==h,name


def change(text,a,b):
    assert text.count(a)==1,a
    return text.replace(a,b)


def write(name,value,replace=False):
    file=root/name
    assert file.resolve()==file and not file.is_symlink()
    with file.open('w' if replace else 'x') as f:f.write(value)
    subprocess.run(['node','--check',file],check=True)
    print(sha256(file.read_bytes()).hexdigest(),name,sep='  ')


# All allocation sizes, readbacks and dispatch dimensions use the effective width.
op='src/gpu/kernels/inkling-ops.js'
src=(root/op).read_text()
src=change(src,'    topK,\n    routeScale = 8.0,','    topK: requestedWidth,\n    routeScale = 8.0,')
key='  const totalRoutes = numTokens * topK;\n\n  const inTensor'
src=change(src,key,'''  const topK = globalThis.study.expertCount(moeWeights.studyLayer,numTokens,requestedWidth);
'''+key)
write(op,src,True)

pages=(root/'warm-fix-pages.mjs').read_text()
pages=change(pages,'&&k===8&&n>=1','&&(k===8||(k===6&&n===1))&&n>=1')
pages=change(pages,'v={outer:0','v={narrow:0,outer:0')
pages=change(pages,'    v.outer++;','    v.outer++;\n    if(k===6)v.narrow++;')
write('narrow-pages.mjs',pages)

run=change((root/'warm-entry.mjs').read_text(),"'./warm-fix-pages.mjs'","'./narrow-pages.mjs'")
run=change(run,'  globalThis.study={begin:', '  let serving=false;\n  globalThis.study={begin:')
mark='    record(ids){'
run=change(run,mark,'''    expertCount(layer,n,k){
      assert.equal(k,8);
      assert.equal(layer,layerAt((calls-1)%48));
      if(!serving||!tokens.length||hot(layer))return k;
      assert.equal(n,1);
      return 6;
    },
'''+mark)
run=change(run,'study:"warm"','study:"warm",variant:"outer6"')
run=change(run,'run_name=st15_warm','run_name=st15_narrow')
run=change(run,'    pendingPrefix=snap;', '    serving=true;pendingPrefix=snap;')
run=change(run,'    const finish=now();\n    assert.equal(pendingPrefix,null);',
           '    const finish=now();\n    serving=false;assert.equal(pendingPrefix,null);')
run=change(run,'    const answer={case:item.case','    assert.equal(work.page.narrow,12*(tokens.length-1));\n    const answer={case:item.case')
write('narrow.mjs',run)
guard=change((root/'warm-entry-guard.mjs').read_text(),"'warm-entry.mjs'","'narrow.mjs'")
write('narrow-guard.mjs',guard.replace('^warm','^narrow'))
