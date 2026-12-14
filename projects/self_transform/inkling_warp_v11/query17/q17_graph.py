"""Use the locked two-output training recipe, moving only the first slot to q."""
import inspect,textwrap
import torch as t
import train
from recurrent import cache
from batches import SITES,WEIGHT
from lattice import need,sha

QNAME='self_attn.q_proj.linear.weight'
SLOT={17:QNAME,23:WEIGHT}
DIMS={17:(3072,2304),23:(2304,3072)}
QUERY_FLOAT='b4f61c83a86cb25ccd2a4626ef22c09294c96fc61f0b5a9e6aa013951d68b214'
QUERY_HALF='fad788c1f0c7e5aec9a0c661a9395f8c7e4589b3bc371325b5462bcc5326528b'
QUERY_CODES='712af4a25e7d034b0ee806ff2ed18409602cbf36a77f2b6235ced5e30725eedc'

def source(src):
    """Use the original skip-to-step-17 hidden loop. Recompute the entire block."""
    parent=cache.cached_source(src)
    hidden=parent[parent.index('    def hidden('):parent.index('    def logits(')]
    block=src[src.index('    def block('):src.index('    def hidden(')]
    block=cache.replace_once(block,'        w = self.layers[i]', '''        if i==17 and msg is None and self._save_prefix:
            # Alias h for the unused fourth cache slot. The cache accounting
            # in recurrent.cache deduplicates this tensor by storage pointer.
            self._capture=(h,tuple(states),self._anchor,h)
        w = self.layers[i]''')
    block=cache.replace_once(block,'''        queries = l2(
            (q @ att("q_proj.linear.weight").T).view(n, 24, 128)''','''        projected=q @ att("q_proj.linear.weight").T
        if i==17:
            for params in self.active:
                if i in params:
                    A,B=params[i]
                    projected=projected+(q@A.T)@B.T
            if self._taps is not None:
                self._taps.append((i,q.detach(),projected))
                projected.retain_grad()
        queries = l2(
            projected.view(n, 24, 128)''')
    block=cache.replace_once(block,'''        for params in self.active:
            if i in params:
                A,B=params[i]
                attn=attn+((key@A.T)@B.T)''','''        if i==23:
            for params in self.active:
                if i in params:
                    A,B=params[i]
                    attn=attn+((key@A.T)@B.T)
            if self._taps is not None:
                self._taps.append((i,key.detach(),attn))
                attn.retain_grad()''')
    return textwrap.dedent(block+hidden)

def install(model):
    methods={}
    exec(compile(source(model.src),'recurrent-query','exec'),vars(model),methods)
    class Query(model.Model):
        _save_prefix=False
        _resume=None
        _taps=None
        hidden=methods['hidden']
        block=methods['block']
    return Query

def initializer():
    # Preserve the exact precursor, batching, gradient checks and SVD numerics.
    src=cache.replace_once(inspect.getsource(train.prepare),
                           'weights={i:m.layers[i][WEIGHT] for i in SITES}',
                           'weights={i:m.layers[i][SLOT[i]] for i in SITES}')
    methods={}
    exec(compile(src,'query-derivatives','exec'),dict(vars(train),SLOT=SLOT),methods)
    return methods['prepare']

def read_fit(blob,pin):
    need(len(blob)==172032 and sha(blob)==pin,'endpoint')
    params={}
    buf=t.frombuffer(bytearray(blob),dtype=t.float32)
    need(t.isfinite(buf).all(),'nonfinite factors')
    for v,s in zip(buf.view(2,-1),SITES,strict=True):
        h,w=DIMS[s]
        params[s]=(v[:4*w].view(4,w),v[4*w:].view(h,4))
    return params
