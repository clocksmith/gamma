"""Derive two methods from the hash-pinned graph. No changes to earlier files."""
from pathlib import Path
import textwrap

def replace_once(text,needle,value):
    if text.count(needle)!=1:raise ValueError(f'expected exactly one {needle!r}')
    return text.replace(needle,value)

def cached_source(src):
    # Branch before computing the first attention prefix. The rest of block(),
    # including MLP message gating on passes 2 and 3, runs unmodified.
    a=src.index('        inp = (')
    b=src.index('        attn=key@att("o_proj.linear.weight").T',a)
    src=src[:a]+'''        if i==17 and msg is None and self._resume is not None:
            key=self._resume[3]
        else:
'''+textwrap.indent(src[a:b],'    ')+'''        if i==17 and msg is None and self._save_prefix:
            self._capture=(h,tuple(states),self._anchor,key)
'''+src[b:]
    # att() belongs to the skipped attention prefix. The resumed computation
    # must look up the current output matrix directly on the block.
    src=replace_once(src,'attn=key@att("o_proj.linear.weight").T',
                     'attn=key@w["self_attn.o_proj.linear.weight"].T')
    p=src.index('        a = self.conv(attn,')
    src=src[:p]+'''        if i in (17,23) and self._taps is not None:
            self._taps.append((i,key.detach(),attn))
            attn.retain_grad()
'''+src[p:]
    src=replace_once(src,'            if s == 6:\n                anchor = (h, states.copy())',
'''            if self._resume is not None:
                if s < 17:
                    continue
                if s == 17:
                    h,prior,anchor,key = self._resume
                    states = list(prior)
            if s == 6:
                anchor = (h, states.copy())
                if self._save_prefix:
                    self._anchor=anchor''')
    # Skip the embedding read on a cached path. The prefix belongs to this
    # batch and these base weights only, and never crosses a training run.
    a=src.index('        h = (\n            rms(m[')
    b=src.index('        states = []',a)
    src=src[:a]+'        if self._resume is None:\n'+textwrap.indent(src[a:b],'    ')+src[b:]
    return src

def install(model):
    """Compile just the cached control flow in the original module namespace."""
    src=cached_source(model.src)
    start=src.index('    def block(')
    end=src.index('    def logits(',start)
    methods={}
    exec(compile(textwrap.dedent(src[start:end]),'pass_one_cache','exec'),vars(model),methods)
    class Cached(model.Model):
        _resume=None
        _save_prefix=False
        _taps=None
        block=methods['block']
        hidden=methods['hidden']
    return Cached

def storage_bytes(cache):
    h,states,(base,old_states),key=cache
    arrays=[h,*states,base,*old_states,key]
    if any(x.requires_grad for x in arrays):raise ValueError('prefix unexpectedly trainable')
    return sum({x.untyped_storage().data_ptr():x.untyped_storage().nbytes() for x in arrays}.values())
