"""Receipt checks for the fitting comparison. This script does not open any role keys."""
from hashlib import sha256
import json
import math
import sys
import struct
from recount import RAW,base,logits,require
from calls_report import INPUTS,ORDER

SCHEMA='3c45323983d9a0902150dffd4a61698b5765559b14bc6f72f6abb9992803efb4'
ARMS=['plain','values','context','focused']


def fitted(label):
    events=[json.loads(s) for s in (RAW/(label+'.jsonl')).read_bytes().splitlines()]
    def rows(name):
        return [x for x in events if x['event']==name]
    def one(name):
        x,=rows(name)
        return x
    require(one('runtime')['threads']==6 and one('complete')==events[-1] and
            one('complete')['seconds']<4800 and max(x.get('peak_kib',0) for x in events)<52*2**20,'budget')
    q=one('input')
    require(q['input']==INPUTS and q['schema']==SCHEMA and q['order']==ORDER and q['seed']==151942,'data')
    require((one('open')['model'],one('open')['logits'])==(base,logits),'start')
    require([(r['arm'],r['model'],r['sha']) for r in rows('restored')]==[
            (a,base,logits) for a in ('capture','selection')],'undo')
    features=rows('features')
    for name,expected in [('train',(64,2717,1277,422)),('validation',(18,894,422,143))]:
        z=[r for r in features if r['split']==name]
        require([r['index'] for r in z]==list(range(expected[0])) and
                tuple(sum(r[k] for r in z) for k in ('positions','decisions','copy'))==expected[1:],'counts')
    for r in rows('trial')+rows('uncorrected'):
        require((r['n'],r['copy'])==(422,143) and 0<=r['copy_hits']<=143 and
                0<=r['hits']-r['copy_hits']<=279 and math.isfinite(r['loss']),'decisions')
    selected=rows('selected')
    require([x['arm'] for x in selected]==ARMS and len(rows('trial'))==32,'fits')
    best=[]
    for i,r in enumerate(selected):
        trials=[q for q in rows('trial') if q['arm']==r['arm']]
        require([x['epoch'] for x in trials]==list(range(1,9)) and all(x['train']==1277 for x in trials),'search')
        pick=min(trials,key=lambda q:q['loss'])
        require(all(pick[k]==r[k] for k in ('packet','epoch','loss')),'choice')
        buf=(RAW/(label+'_'+r['arm']+'.bin')).read_bytes()
        matrices=1 if i<2 else 74
        require(struct.unpack('<4sBBHHH',buf[:12])==(b'CAL1',i,3,2304,matrices,939),'header')
        require(len(buf)==r['nbytes']==12+939+2*3*2304+matrices*18+32 and
                sha256(buf).hexdigest()==r['packet'] and sha256(buf[: -32]).digest()==buf[-32:] and
                sha256(buf[12:951]).hexdigest()==SCHEMA,'program')
        best.append({**pick,**r})
    return features,one('uncorrected'),best,one('complete')


def report(label):
    f,base_trial,best,total=fitted(label)
    print('# Choosing among output corrections using the 64 validation requests\n')
    print('| Program | Bytes | Epoch | Loss | Correct decisions /422 | Copied tokens /143 | Fit s |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for q in [dict(arm='base',nbytes=0,epoch=0,seconds=0,**base_trial),*best]:
        print(f"| {q['arm']} | {q['nbytes']:,} | {q['epoch']} | {q['loss']:.5f} |"
              f" {q['hits']} | {q['copy_hits']} | {q['seconds']:.2f} |")
    print(f"\nShared capture {sum(r['seconds'] for r in f):.2f} s, {sum(r['bytes'] for r in f):,} bytes retained for fitting.")
    print(f"Total {total['seconds']:.2f} s, peak {total['peak_kib']:,} KiB.")
    print('These are individual decisions given correct earlier tokens. Complete calls use free generation.')


if __name__=='__main__':
    report(sys.argv[1])
