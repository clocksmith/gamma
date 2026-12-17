"""Mirror actual cached binary16 at a serial call boundary in the research worker."""
from pathlib import Path
from hashlib import sha256
import sys
from build import pin, change, digest

ORIGINAL='d040d28769b44b2b82ce11fbd271ebc95565e00a48167958fb7470683ae74d6c'
ROUND="""fn stored_round(x: f32) -> f32 {
    if (abs(x) < 0.00006103515625) {
        return round(x * 16777216.0) * 0.000000059604644775390625;
    }
    return quantizeToF16(x);
}
"""


def repair(src,root):
    assert src.name==root.name=='doppler'
    assert digest(src/'closure.sha256')==ORIGINAL
    root.mkdir(parents=True,exist_ok=False)
    paths=[]
    shader='src/gpu/kernels/inkling_attention_f16kv.wgsl'
    for line in (src/'closure.sha256').read_text().splitlines():
        h,rel=line.split('  ')
        assert not Path(rel).is_absolute() and '..' not in Path(rel).parts
        payload=(src/rel).read_bytes()
        assert sha256(payload).hexdigest()==h
        if rel==shader:
            wgsl=change(payload.decode(),'fn stored(',ROUND+'fn stored(')
            payload=change(wgsl,'f32(f16(x))','stored_round(x)').encode()
        out=root/rel
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_bytes(payload)
        paths.append(rel)
    assert shader in paths
    pin(root,paths)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    repair(*map(Path,sys.argv[1:]))
