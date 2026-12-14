"""Independent arithmetic reference for the prospective HMPT roster.

No training, prompts, scoring or native code. Legacy mode is a mechanical
fixture using the earlier C, V and D factors in place of M, P and T.
"""
from __future__ import annotations
import json,sys,hashlib
from pathlib import Path
from collections import Counter
import numpy as np
from pooled import pooled
from oracle import derive
from oracle import sha,need,floats

DIR=Path(__file__).resolve().parent
ALPHABET='HMPT'
SITES=('11','17','23')
SETS=[''.join(letter for j,letter in enumerate(ALPHABET) if i>>j&1) for i in range(16)]
H,W,N=2304,3072,32


def load(k):return json.loads(Path(k).read_bytes())


def unpack(raw,letter,legacy):
    need(hashlib.sha256(raw[:-32]).digest()==raw[-32:] and raw[8:16]==bytes.fromhex('ddc09c8c476cdecd'),'packet')
    if letter=='H':
        need(len(raw)==4092 and raw[:8]==b'Q212\x01\x01\x03\x00','small header')
        values=np.zeros((3,21504),'<f4')
        off=16
        for layer in values:
            for n,start,stride in ((W,0,1),(H,4*W,4)):
                scale=float(np.frombuffer(raw,dtype='<f2',count=1,offset=off)[0])
                off+=2
                need(0<scale<1000,'scale')
                for j in range(n):
                    at=raw[off+j//4]>>(2*(j%4))&3
                    layer[start+stride*j]=(-1,-3,1,3)[at]*scale
                off+=n//4
        need(off+32==len(raw),'small size')
    else:
        magic=b'LR12' if legacy else b'RA12'
        need(len(raw)==258096 and raw[:8]==magic+b'\x01\x04\x00\x00','full header')
        values=np.frombuffer(raw,'<f4',offset=16,count=3*21504).reshape(3,21504)
    need(np.isfinite(values).all(),'finite')
    return values


def collect(legacy):
    files={'H':DIR/'../generation/functions-run/q2.bin'}
    if legacy:
        records={}
        for l in (DIR/'../float_merge/PLAN.md').read_text().splitlines():
            row=[t.strip() for t in l.split('|')]
            if len(row)==5 and row[1] in list('HCVD'):records[row[1]]=DIR/'..'/row[2]
        files.update(dict(zip('MPT',[records[k] for k in 'CVD'],strict=True)))
    else:
        files.update(M=DIR/'../slot_calls/slot-ranks/r4.bin',P=DIR/'../speech_tasks/speech-runs/phones/r4.bin',
                     T=DIR/'../speech_tasks/speech-runs/tags/r4.bin')
    ids={k:sha(v.read_bytes()) for k,v in files.items()}
    if not legacy:need(ids==load(DIR/'../two_byte/fit-pins.json'),'frozen roster')
    items={k:unpack(files[k].read_bytes(),k,legacy) for k in ALPHABET}
    return ids,items


def shifts(tiles,i,r):
    for key,mats in tiles.items():
        values=mats[i]
        a=values[:4*W].reshape(4,W)
        b=values[4*W:].reshape(H,4)[r:r+N]
        d=np.zeros((N,W),'<f4')
        for j in range(4):d+=b[:,j:j+1]*a[j:j+1]
        need(np.max(np.abs(d))<=1.,'delta')
        yield key,d


def measure(tab,tiles,i,prior):
    rawhash,shash,lhash=(hashlib.sha256() for _ in range(3))
    sums={k:Counter() for k in SETS}
    outputs={k:{t:hashlib.sha256() for t in ('target','half','grid','carried')} for k in SETS}
    lo,hi=0,0
    for r in range(0,H,N):
        tile=np.frombuffer(sys.stdin.buffer.read(N*W*2),'<u2').reshape(N,W)
        rawhash.update(tile)
        raw=floats(tile)
        e,h,q,v,book=pooled(tile,tab)
        shash.update(e)
        lhash.update(book)
        delta=dict(shifts(tiles,i,r))
        rounded={k:np.rint(d/h).astype('i8') for k,d in delta.items()}
        for name in SETS:
            shift=np.zeros((N,W),'<f4')
            whole=np.zeros((N,W),'i8')
            for key in name:
                shift+=delta[key]
                whole+=rounded[key]
            f=np.where(shift==0,raw,raw+shift)
            fp=f.astype('<f2')
            plain=q+whole
            code=v+whole
            lo=min(lo,int(plain.min()),int(code.min()))
            hi=max(hi,int(plain.max()),int(code.max()))
            need(lo>=-32768 and hi<=32767,('subset overflow',name,i,r))
            out=outputs[name]
            out['target'].update(f)
            out['half'].update(fp)
            out['grid'].update(plain.astype('<i2'))
            out['carried'].update(code.astype('<i2'))
            sums[name]['signal']+=float(np.square(shift.astype('d')).sum())
            for k,d in (('grid',h*plain),('carried',h*code),('half',fp.astype('d'))):
                sums[name][k]+=float(np.square(d-f).sum())
    need([t.hexdigest() for t in (rawhash,shash,lhash)]==
         [prior[k] for k in ('source','shifts','block_ledger')],'same starting state')
    destinations={m:{k:v.hexdigest() for k,v in d.items()} for m,d in outputs.items()}
    need(destinations['']==prior['targets'][''],'same empty')
    return dict({k:prior[k] for k in ('source','shifts','block_ledger','index_bits','min_margin')},
                low=lo,high=hi,targets=destinations,norms=sums)


def run(legacy):
    fixed=load(DIR/'../integer_bridge/grouped.json')
    tab,checks=derive()
    need(checks==fixed['alphabet'],'fields')
    files,items=collect(legacy)
    sites={k:measure(tab,items,i,fixed['sites'][k]) for i,k in enumerate(SITES)}
    need(not sys.stdin.buffer.read(1),'trailing bytes')
    scores={}
    for key in SETS[1:]:
        def norm(what):return sum(site['norms'][key][what] for site in sites.values())
        scores[key]={k:(norm(k)/norm('signal'))**.5 for k in ('grid','carried','half')}
    accepted=all(t['carried']<=.05 for t in scores.values())
    return dict(sites=sites,relative=scores,eligible=accepted,fixture=legacy,packets=files,
                decoded=sha(np.stack(list(items.values()))))


if __name__=='__main__':
    need(sys.argv[1:] in (['--fixture'],['--hmpt']),'stream')
    print(json.dumps(run(sys.argv[1]=='--fixture'),indent=1,sort_keys=True,allow_nan=False))
