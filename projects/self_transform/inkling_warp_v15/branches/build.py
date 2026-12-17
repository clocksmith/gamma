"""Derive a private read-only prefill test from the pinned preview worker."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'language'))
from assemble import change, digest, pin

BASE='dc7157d8ca7db4493a2e78e66e4024bf8b828a3f8768277b880e8f18e632d565'
DATA='a8021684a6ebe192ea4f7f49f3622fd71daf40793a21b956ff573e325a4b49cc'
OPS=('inkling_attention','inkling_attention_f16kv','inkling_scaled_l2_clip',
     'inkling_dynamic_short_conv','inkling_short_conv')


def shader(source,name):
    # Each query shares exactly the same logical start, with its own physical strip.
    s=change(source,'override WORKGROUP_SIZE','''override QUESTION_WIDTH: u32 = 0u;
fn origin(row: u32) -> u32 {
    return row / max(1u, QUESTION_WIDTH) * QUESTION_WIDTH;
}
override WORKGROUP_SIZE''')
    if name.startswith('inkling_attention'):
        s=change(s,'let q_pos = u.start_pos + q_idx;',
                   'let first = origin(q_idx);\n    let q_pos = u.start_pos + q_idx - first;')
        for row in ['k_pos','k_pos_k']:
            s=change(s,row+' - u.start_pos,',row+' - u.start_pos + first,')
    elif name=='inkling_scaled_l2_clip':
        s=change(s,'u.start_pos + token_idx + 1u','u.start_pos + token_idx - origin(token_idx) + 1u')
    else:
        s=change(s,'let ctx_pos = token_idx +','let ctx_pos = token_idx - origin(token_idx) +')
        s=change(s,'let in_tok = ctx_pos - hist_len;', 'let in_tok = origin(token_idx) + ctx_pos - hist_len;')
    return s


def operations(s):
    for call in OPS:
        if call.endswith('f16kv'):continue
        begin=s.index("'"+call+"',")
        start=s.rindex('unifiedKernelWrapper(',0,begin)
        s=s[:start]+'questionKernel('+s[start+len('unifiedKernelWrapper('):]
    assert s.count('if (updateHistory) {')==2
    s=s.replace('if (updateHistory) {','if (updateHistory && !globalThis.study.query) {')
    return s+"""
function questionKernel(operation, target, variant, buffers, uniforms, groups) {
  const s = globalThis.study.query;
  if (s) {
    if (s.n !== uniforms.num_tokens) throw Error('Question was split');
    if (operation === 'inkling_attention') s.attention++;
    else if (operation === 'inkling_scaled_l2_clip') s.scale++;
    else s.convolution++;
  }
  return unifiedKernelWrapper(operation, target, variant, buffers, uniforms, groups,
    s?.width ? {QUESTION_WIDTH:s.width} : null);
}
"""


def study(s):
    s=change(s,"import {run} from './review.mjs';","""import {run} from './study-questions.mjs';
import {ask} from './query.mjs';""")
    s=change(s,"assert.equal(pack.mode,sequence==='0'?'review':'support');","assert(['0','1'].includes(sequence));")
    a=s.index('assert.equal(sha(input)')
    b=s.index('const pack=',a)
    s=s[:a]+"assert.equal(sha(input),'"+DATA+"');\n"+s[b:]
    s=change(s,'run_name=answer_preview','run_name=independent_questions')
    s=change(s,'eval_dataset_paths=answer_preview','eval_dataset_paths=independent_questions')
    s=change(s,'  const cache=async(ids,name)=>',"""  async function query(ids,width,ends) {
    const base=position;
    assert.equal(base,state.currentSeqLen);
    assert.equal(base,state.kvCache.currentSeqLen);
    assert(!globalThis.study.query && base>0);
    pages.reset();calls=marks=0;
    const cycle=await ask({device,state,gen,opts,ids,width,ends,tokens});
    assert.equal(position,base+ids.length);
    assert.equal(state.currentSeqLen,base);
    assert.equal(state.kvCache.currentSeqLen,base);
    assert.equal(state.kvCache.totalTokensSeen,base);
    assert([...state.loopSession.slotSeqLens].every(v=>v===base));
    position=base;
    return {...cycle,n:ids.length,...stats(ids.length)};
  }
  const snapshot=async()=>historyDigest(device,state,position);
  const stock=async ids=>{
    pages.reset();calls=marks=0;
    const field=await choose(ids,['0','1']);
    return {field,n:ids.length,...stats(ids.length)};
  };
  const cache=async(ids,name)=>""")
    s=change(s,'log,mem,stats,probe,activity,deviceReader','log,mem,stats,probe,activity,query,snapshot,sequence,stock')
    return s


def build(src,root):
    assert src.name==root.name=='doppler' and digest(src/'closure.sha256')==BASE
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
    def patch(rel,fn):
        assert rel in paths
        p=root/rel
        p.write_text(fn(p.read_text()))
    for name in OPS:
        patch('src/gpu/kernels/'+name+'.wgsl',lambda s:shader(s,name))
    patch('src/gpu/kernels/inkling-ops.js',operations)
    loop='src/inference/pipelines/text/loop/loop-layer-executor.js'
    def protect(s):
        a=s.index('    await writeKVSlot(')
        b=s.index('    // 6.',a)
        assert 'slotSeqLens' in s[a:b]
        return s[:a]+'''    if (globalThis.study.query) {
      if (context.onAfterLoopSlotKVWrite) throw Error('Query cannot update a slot');
      globalThis.study.query.slots++;
    } else {
'''+s[a:b]+'    }\n'+s[b:]
    patch(loop,protect)
    patch('study.mjs',study)
    for name in ('query.mjs','study-questions.mjs'):
        with (root/name).open('xb') as f:f.write((HERE/name).read_bytes())
        paths.append(name)
    for name in ('query.mjs','study-questions.mjs','study.mjs',loop,'src/gpu/kernels/inkling-ops.js'):
        subprocess.run(['node','--check',root/name],check=True)
    pin(root,paths)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Verification required')
    build(*map(Path,sys.argv[1:]))
