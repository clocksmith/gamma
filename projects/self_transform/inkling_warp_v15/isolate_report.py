"""Report positional transfer and verify both independent 504-byte programs."""
from hashlib import sha256
from math import isfinite
from statistics import mean
import struct
import sys
from paths_report import parse
from recount import RAW,require
from tiny import decode,encode


def report(name):
    arms='raw seed move swap roll bias sign direction'.split()
    print('# Where does the shared direction matter?\n')
    print('Gains and losses are relative to the 15-success installed ST14 attention edit.\n')
    print('| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    records,get,scores=parse(name,arms)
    cap=get('features')
    require(len(cap['count'])==24 and cap['bytes']==sum(cap['count'])*2304*4,'capture')
    require(records[-1]['seconds']<2700,'ceiling')
    print('\n| Arm | Mean response energy fit (%) | Worst site (%) | Decode including prefill s |')
    print('|---|---:|---:|---:|')
    for a in arms:
        done=get('closed',a)
        require(done['peak_kib']<52*2**20 and done['calls']>0 and done['calls']%48==0,'visits')
        q=get('fit',a)
        v=q['projection']
        require(len(v)==24 and all(isfinite(x) and 0<=x<1+1e-8 for x in v),'fit')
        if a in ('sign','direction'):
            b=(RAW/f'{name}_{a}.bin').read_bytes()
            require(len(b)==q['packet']==504 and sha256(b).hexdigest()==q['sha_packet'],'length')
            r,g,scales=decode(b)
            require(encode(r,g,scales)==b and sha256(struct.pack('<24f',*scales)).hexdigest()==q['coefficient'],'roundtrip')
        else:
            require(q['packet']==0,'diagnostics')
        print(f"| {a} | {100*mean(v):.3f} | {100*min(v):.3f} | {get('decode',a)['seconds']:.2f} |")
    print('\nResponse fit measures the squared projection at each physical site on captured training inputs '
          'before encoding its gain. Free generation uses the serialized gains for sign and direction.')
    print(f"\nActivation capture and setup {cap['seconds']:.2f} s, captured {cap['bytes']:,} bytes, "
          f"total wall {records[-1]['seconds']:.2f} s including checks.")


if __name__=='__main__':
    report(sys.argv[1])
