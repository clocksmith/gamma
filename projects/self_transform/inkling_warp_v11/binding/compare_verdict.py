"""Permit one representable step on intercepts only. Discrete decisions must agree exactly."""
from pathlib import Path
import math,sys
from score import decode

def compare(left,right):
    a,b=decode(left),decode(right)
    gaps={}
    for task,p in a['tasks'].items():
        x=p.pop('q16_intercept')
        y=b['tasks'][task].pop('q16_intercept')
        assert math.isfinite(x) and math.isfinite(y)
        assert x==y or math.nextafter(x,y)==y
        gaps[task]=abs(x-y)
    assert a==b
    return gaps

if __name__=='__main__':
    dest=Path('verdict.json').read_text()
    print('Absolute differences between archived intercepts', compare(dest,Path('verdict.mac.json').read_text()))
    print('Absolute differences on this machine',compare(dest,sys.stdin.read()))
