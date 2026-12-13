"""All fields identical except that a rounded mean log loss may differ by one ULP."""
from pathlib import Path
import math,sys
from score import decode

def compare(stored,new,at=()):
    assert type(stored) is type(new),at
    if type(stored)==dict:
        assert stored.keys()==new.keys(),at
        return sum(compare(stored[k],new[k],at+(k,)) for k in stored)
    if type(stored)==list:
        return sum(compare(x,y,at+(i,)) for i,(x,y) in enumerate(zip(stored,new,strict=True)))
    if stored==new:return 0
    assert at and at[-1]=='bce' and type(new)==float and math.isfinite(new),at
    assert math.nextafter(stored,new)==new,(at,stored,new)
    print('One ULP in mean loss',at,stored,new)
    return 1

if __name__=='__main__':
    print('Mean losses differing by a single ULP',compare(decode(Path('verdict.json').read_text()),decode(sys.stdin.read())))
