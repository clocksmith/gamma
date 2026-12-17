"""Keep all content checks, excluding only lesson serialization time from cross-run equality."""
import sys
import math
from argparse import ArgumentParser
from pathlib import Path
import check

def content(records):
    for row in records:
        if row['event']=='feedback' and row['lesson'] is not None:
            value=row['lesson']
            assert set(value)=={'job','n','bytes','digest','ms'}
            assert math.isfinite(value['ms']) and value['ms']>=0
            yield dict(row,lesson={k:v for k,v in value.items() if k!='ms'})
        else:yield row


def audit(run,reference,pin,local):
    original=check.trace
    def trace(candidate,prior,build):
        original(list(content(candidate)),list(content(prior)),build)
    check.trace=trace
    try:return check.audit(run,reference,pin,local)
    finally:check.trace=original


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    p=ArgumentParser()
    p.add_argument('run',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--private',action='store_true')
    p.add_argument('--small',action='store_true')
    a=p.parse_args()
    r=check.ROOT/'resident'/('direct-practice.zip' if a.small else 'direct-history.zip')
    report=audit(a.run,r,check.HERE/('smoke.sha256' if a.small else 'cache.sha256'),a.private)
    with a.out.open('xb') as stream:stream.write(check.packed(report))
    print(report['attempts'],report['boundary'],report['upper'],report['total_ms'],report['later'])
