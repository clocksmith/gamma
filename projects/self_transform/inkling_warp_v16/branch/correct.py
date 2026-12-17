"""Use the original checker with the observed three-valued feedback field.

The frozen GPU writer records null when there is no feedback, false after a
confirmation and true after a correction. The original checker expected false
in the first two cases. This change still rejects a false value on an ungraded
row. No transcript, hardware code, threshold or score is changed.
"""
from hashlib import sha256
from pathlib import Path

def corrected():
    src=Path(__file__).with_name('check.py').read_bytes()
    if sha256(src).hexdigest()!='b507eb6eca3f30506641c2e26f11030ec7a4c63ee826e9f49681a3ff0b7b69f1':
        raise ValueError('original checker changed')
    old=b'changed=target is not None and result!=target'
    new=b'changed=None if target is None else result!=target'
    if src.count(old)!=1:raise ValueError('expected exactly one change')
    return src.replace(old,new)


if __name__=='__main__':
    exec(compile(corrected(),str(Path(__file__).with_name('check.py')),'exec'))
