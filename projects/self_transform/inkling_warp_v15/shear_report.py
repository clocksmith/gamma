"""Replay selection and charge all program bytes without requiring Inkling."""
import json
import math
from hashlib import sha256
from pathlib import Path
import struct
import sys
from choice_report import fitted,SCHEMA
from calls_report import ORDER,INPUTS
from recount import base,logits,RAW

MODES=['native','permuted','random','repeat','static','context']
PENALTIES=[2.,.5,.125,.03125]


def grade(label):
    assert __debug__
    ref,before,_,_=fitted('choice01')
    logs=list(map(json.loads,(RAW/(label+'.jsonl')).read_bytes().splitlines()))
    events=lambda e:[x for x in logs if x['event']==e]
    run,=events('runtime')
    assert run['threads']==6 and run['device']=='cpu'
    first,=events('open')
    assert first['logits']==logits and first['model']==base
    assert [(x['arm'],x['model'],x['sha']) for x in events('restored')]==[
        ('capture',base,logits),('selection',base,logits)]
    assert max(x.get('peak_kib',0) for x in logs)<52*2**20
    end,=events('complete')
    assert logs[-1]==end and end['seconds']<4800
    assignment,=events('input')
    assert (assignment['input'],assignment['order'],assignment['schema'])==(INPUTS,ORDER,SCHEMA)
    assert assignment['modes']==MODES and assignment['penalties']==PENALTIES
    assert (assignment['read'],assignment['write'])==(84,64)
    for x,y in zip(ref,events('captured'),strict=True):
        assert all(x[k]==y[k]for k in 'index split desk positions decisions features target copy'.split())
        assert len(y['initial'])==64
    old,=events('reference')
    assert (before['hits'],before['copy_hits'])==(old['val']['hits'],old['val']['copy'])
    assert abs(before['loss']-old['val']['loss'])<.0001
    selected=events('selected')
    assert [x['mode']for x in selected]==MODES
    def counts(x,train=False):
        assert len(x['bits'])==(192 if train else 64) and set(x['bits'])<={'0','1'}
        assert x['bits'].count('1')==x['greedy'] and 0<=x['loss']<1.e3
        assert 0<=x['copy']<=(422 if train else 143)
        assert x['copy']<=x['hits']<=x['n']==(1277 if train else 422)
    counts(old['train'],True)
    counts(old['val'])
    for i,r in enumerate(selected):
        m=r['mode']
        trials=[v for v in events('trial') if v['mode']==m]
        assert [z['penalty']for z in trials]==PENALTIES
        for z in trials:
            assert 1<=z['steps']<=70
            counts(z['val'])
        best=min(trials,key=lambda z:(z['val']['loss'],-z['penalty']))
        assert all(r[k]==best[k]for k in ['packet','val','penalty'])
        counts(r['train'],True)
        buf=(RAW/(label+'_'+m+'.bin')).read_bytes()
        assert sha256(buf).hexdigest()==r['packet'] and sha256(buf[:-32]).digest()==buf[-32:]
        d=[168,168,168,168,84,0][i]
        assert struct.unpack_from('<4sBBHHHH',buf)==(b'SHC1',i,1,64,d,41,939)
        assert sha256(buf[14:953]).hexdigest()==SCHEMA
        assert r['size']==len(buf)==953+4*d+128+64*(d+41)+32<=16384
        scales=struct.unpack_from('<'+'e'*(2*d+64),buf,953)
        assert all(math.isfinite(v)for v in scales) and min(scales[d:])>0
        assert 128 not in buf[953+4*d+128:-32] and r['error']<.005 and 0<=r['rank']<=64
    assert selected[0]['basis']==selected[4]['basis'] and selected[5]['basis'] is None
    assert len({r['basis'] for r in selected[:4]})==4
    return old,selected,end


def table(label):
    old,sel,stop=grade(label)
    print('# Recombining output rows to choose an action and its fields\n')
    print('The model is given the correct preceding tokens. Path counts require every choice to be correct.\n')
    print('| Source | Bytes | Penalty | Current rank | Fit /192 | Validation /64 | Decisions /422 | Copy /143 | Loss |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    ref=dict(mode='base',size=0,penalty='-',rank=0,**old)
    for x in [ref,*sel]:
        v=x['val']
        print(f"| {x['mode']} | {x['size']:,} | {x['penalty']} | {x['rank']} | {x['train']['greedy']} |"
              f" {v['greedy']} | {v['hits']} | {v['copy']} | {v['loss']:.5f} |")
    hits=lambda z:{i for i,x in enumerate(z['val']['bits'])if x=='1'}
    native=hits(sel[0])
    print('\n| Native against | Gained | Lost | Net |')
    print('|---|---:|---:|---:|')
    for alt in [ref,*sel[1:]]:
        u=hits(alt)
        print('|',alt['mode'],'|',len(native-u),'|',len(u-native),'|',len(native)-len(u),'|')
    other=max(sel[1:],key=lambda u:(len(hits(u)),-u['val']['loss']))
    advance=max(len(native),len(hits(other)))>=40
    print('\nBest alternative',other['mode']+'.')
    print('Free generation:',', '.join(dict.fromkeys(['native','static',other['mode']])) if advance else 'stop')
    print('Native lead over every control of five or more:',len(native)-max(len(hits(other)),len(hits(ref)))>=5)
    print(f"\nMaximum error from composing the rows in FP32 {max(r['error']for r in sel):.7f}. "
          f"Stored trace {old['bytes']:,} B. Total {stop['seconds']:.2f} s. Peak RSS {stop['peak_kib']:,} KiB.")
    print('All activation and reference hashes and both post-run checks agree. No reserve or live task contributes.')


if __name__=='__main__':
    table(sys.argv[1])
