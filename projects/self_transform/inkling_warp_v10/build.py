"""Adapt the pinned v9 transpose path for recurrent-adapter training."""
import hashlib
from pathlib import Path
s=Path('engine.py').read_text()
assert hashlib.sha256(s.encode()).hexdigest()=='382c9bc3795a9aa24435d1139ddefd0dddc47f31dc4531cb916c90ee53b32383'
p=s.index("src=src[:start]")
q=s.index("exec(compile",p)
s=s[:p]+'''src=src[:start]+"""        key=heads * (q @ att("o_proj.gate_proj.weight").T).sigmoid()
        attn=key@att("o_proj.linear.weight").T
        for params in self.active:
            if i in params:
                A,B=params[i]
                attn=attn+((key@A.T)@B.T)
"""+src[end:]
src=src.replace("dist = t.arange(n)[:, None] - t.arange(n)[None, :]", "dist = self.dist")
src=src.replace("assert 0 < len(ids) <= 128","assert 0 < len(ids) <= 900 and self.dist.size(0)==len(ids)")
src=src.replace("conv(","self.conv(").replace("def self.conv(","def conv(")
# Map single-span uint8 weights privately, limiting anonymous allocations.
p=src.index("            buf = t.empty(meta")
q=src.index('            w = buf.view',p)
src=src[:p]+"""            if dtype is t.uint8 and len(meta.get('spans',[meta]))==1:
                span=meta.get('spans',[meta])[0]
                sh=m['shards'][span.get('shardIndex',span.get('shard'))]
                length=(path/sh['filename']).stat().st_size
                buf=t.from_file(str(path/sh['filename']),shared=False,size=length,dtype=t.uint8)[span['offset']:span['offset']+meta['size']]
                self.mapped+=buf.numel()
            else:
"""+''.join('    '+l for l in src[p:q].splitlines(True))+src[q:]
src=src.replace('guard(60)','guard(50);self.mapped=0')
''' +s[q:]
Path('model.py').write_text(s)
