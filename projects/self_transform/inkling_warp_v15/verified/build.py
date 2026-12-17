"""Compile a trial worker from the reviewed, numerically isolated question worker."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'language'))
from assemble import change,digest,pin

SOURCE='771d95a2d98c52b4294eb68b593a01d9ce2629543a0c92ec1c542c51fd1e8e8a'
DATA='194a4ed2bb19b870ead2922c4e4f5201fbacb963879f8b3607893d9209671781'


def shader(s):
    # Every verification has the last 4, 9 or 14 tokens, with an optional
    # leading portion of the draft. Earlier segments have traversed the f16
    # cache in the reference. The active segment has not.
    s=change(s,'override WORKGROUP_SIZE:', '''override VERIFY_SUFFIX: u32 = 0u;
fn segment_start(i: u32, n: u32) -> u32 {
    if (i + 4u >= n) { return n - 4u; }
    if (i + 9u >= n) { return n - 9u; }
    if (i + 14u >= n) { return n - 14u; }
    return 0u;
}
fn stored(x: f32, pos: u32, cut: u32) -> f32 {
    if (VERIFY_SUFFIX != 0u && pos < cut) { return f32(f16(x)); }
    return x;
}
override WORKGROUP_SIZE:''')
    s=change(s,'let first = origin(q_idx);','''let first = origin(q_idx);
    let cut = u.start_pos + segment_start(q_idx, u.num_tokens);''')
    for dest,pos in [('k_new','k_pos'),('v_new','k_pos_k')]:
        old=dest+'[kv_base + d]'
        s=change(s,old,'stored('+old+', '+pos+', cut)')
    return s


def kernel(s):
    assert s.count('if (updateHistory && !globalThis.study.query) {')==2
    s=s.replace('if (updateHistory && !globalThis.study.query) {','if (updateHistory) {')
    k='''          num_tokens: numTokens,
          width,
          history_len: kernelSize - 1,'''
    assert s.count(k)==2
    s=s.replace(k,k.replace('num_tokens: numTokens,','num_tokens: globalThis.study.query?.keep ?? numTokens,'))
    s=change(s,"s?.width ? {QUESTION_WIDTH:s.width} : null", "s && operation === 'inkling_attention' ? {VERIFY_SUFFIX:1} : null")
    return s


def slot(s):
    a=s.index('    if (globalThis.study.query) {')
    b=s.index('    // 6.',a)
    assert s[a:b].count('await writeKVSlot(')==1
    return s[:a]+'''    const draft=globalThis.study.query;
    if (draft) {
      if (context.onAfterLoopSlotKVWrite || kvCache.kvDtype!=='f16') throw Error('Unexpected rollback path');
      draft.slots++;
    }
    const knownCount=draft?.keep ?? numTokens;
    await writeKVSlot(recorder, kvCache, stateSlotId, kStates, vStates, startPos, knownCount, kvWidth);
    loopSession.slotSeqLens[stateSlotId] = Math.max(loopSession.slotSeqLens[stateSlotId], startPos + knownCount);

'''+s[b:]


def worker(s):
    s=change(s,'./study-questions.mjs','./decide.mjs')
    s=change(s,'a8021684a6ebe192ea4f7f49f3622fd71daf40793a21b956ff573e325a4b49cc',DATA)
    assert s.count('independent_questions')==2
    s=s.replace('independent_questions','verified_review')
    s=change(s,'  async function query(ids,width,ends) {','''  async function query(ids,keep,ends) {
    assert.equal(state.kvCache.kvDtype,'f16');
    // Choose the serial arithmetic for all projections. Never offset positions.
    const width=16;''')
    a=s.index('  async function query(')
    b=s.index('  const snapshot=',a)
    body=s[a:b]
    body=change(body,'ids,width,ends,tokens','ids,width,ends,tokens,keep')
    x=body.index('    assert.equal(position,base+ids.length);')
    body=body[:x]+body[x:].replace('v===base','v===base+keep').replace('Len,base);','Len,base+keep);').replace('Seen,base);','Seen,base+keep);').replace('position=base;','position=base+keep;')
    return s[:a]+body+s[b:]


def query(s):
    s='// Only the first input segment is known. Store just those keys, values and convolution tails.\n'+s[s.index('import assert'):]
    s=change(s,'ids,width,ends,tokens','ids,width,ends,tokens,keep')
    s=change(s,'  assert(width===0 || (width===16 && n%width===0));','''  assert(width===16 && ends[0]+1===keep && Number.isSafeInteger(keep) && keep>1 && keep<32);
  assert(ends.at(-1)===n-1 && [4,9,14].includes(n) || (n===keep+14 && ends.at(-1)===n-1));
  assert.deepEqual(ends.slice(1).map((p,j)=>p-ends[j]),[5,5,4].slice(4-ends.length));''')
    s=change(s,'job={n,width,attention:', 'job={n,width,keep,attention:')
    a=s.index('    // Only the single JS cursor')
    b=s.index('    holder.query=null;',a)
    s=s[:a]+'''    assert.equal(state.currentSeqLen,pos+n);
    state.currentSeqLen=pos+keep;
'''+s[b:]
    s=change(s,"      const scores=[logits", "      for(const value of logits)assert(Number.isFinite(value));\n      const scores=[logits")
    return s


def build(src,root):
    assert src.name==root.name=='doppler' and digest(src/'closure.sha256')==SOURCE
    root.mkdir(parents=True,exist_ok=False)
    paths=[]
    for line in (src/'closure.sha256').read_text().splitlines():
        h,name=line.split('  ')
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        raw=(src/name).read_bytes()
        assert sha256(raw).hexdigest()==h
        dst=root/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(raw)
        paths.append(name)
    for rel,fn in [('src/gpu/kernels/inkling_attention_f16kv.wgsl',shader),
                   ('src/gpu/kernels/inkling-ops.js',kernel),
                   ('src/inference/pipelines/text/loop/loop-layer-executor.js',slot),
                   ('study.mjs',worker),('query.mjs',query)]:
        assert rel in paths
        p=root/rel
        p.write_text(fn(p.read_text()))
        if p.suffix!='.wgsl':subprocess.run(['node','--check',p],check=True)
    for f in [HERE/'decide.mjs',HERE/'receipts/task/review.json',HERE.parent/'preview/checker.py']:
        (root/f.name).write_bytes(f.read_bytes())
        paths.append(f.name)
    subprocess.run(['node','--check',root/'decide.mjs'],check=True)
    pin(root,paths)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable checks')
    build(*map(Path,sys.argv[1:]))
