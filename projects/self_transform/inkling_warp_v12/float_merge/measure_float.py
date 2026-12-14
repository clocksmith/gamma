"""Compare four already trained LoRAs without fitting, prompts or model inference."""
from __future__ import annotations
import hashlib,sys,json,math,resource,time,platform
import numpy as np
import handoff
from control import (check,HEIGHT,WIDTH,HERE,SITES,TAGS,Bits,native,checksum,move,catalogue,
                     product,alphabet,nearest,restore,forward)

TILE = 96
SETS = [''.join(k for j,k in enumerate(TAGS) if (mask>>j)&1) for mask in range(1,16)]


def err(x,y):
    d = x.astype('d')-y
    return float(np.max(np.abs(d))),float(np.square(d).sum())


def changed(x,y):
    return int(np.count_nonzero(x.view('<u4')!=y.view('<u4')))


def summary():
    return dict(count=0,raw=0,snap=0,repaired=0,changed=0,restored=0,peak_shift=0.,
                repair_max=0.,repair_ss=0.,grid_max=0.,grid_ss=0.,delta_ss=0.)


def compare(api,live,d,stats,tape,acc):
    # External measurement uses a source tile, inaccessible to the inverse.
    source = live.copy()
    zero = np.zeros_like(d)
    check(alphabet(source) and np.isfinite(d).all() and np.abs(d).max()<=1.,'domain')
    target = forward(source,d)
    stats['peak_shift'] = max(stats['peak_shift'],float(np.abs(d).max()))
    stats['count'] += source.size
    stats['changed'] += changed(source,target)
    stats['delta_ss'] += err(target,source)[1]
    sub = np.where(d==0,target,target-d)
    snaps = nearest(sub)
    stats['raw'] += changed(sub,source)
    stats['snap'] += changed(snaps,source)
    cursor = tape.pack(source,target,d)
    returned,k = restore(target,d,tape.data,cursor)
    check(k==tape.used and not changed(source,returned),'auxiliary return')
    move(api,live,zero,d)
    # Every changed destination must be a failure of the cheaper inverse.
    mask = (snaps.view('<u4')!=source.view('<u4'))
    check(np.array_equal(mask,live.view('<u4')!=target.view('<u4')),'preserved ordinary words')
    stats['repaired'] += int(mask.sum())
    acc['ordinary'].update(memoryview(target).cast('B'))
    acc['local'].update(memoryview(live).cast('B'))
    delta = d.astype('d')*8388608
    coarse = (np.copysign(np.floor(np.abs(delta)+.5),delta)/8388608.).astype('<f4')
    grid = forward(source,coarse)
    for item,other in (('repair',live),('grid',grid)):
        top,ss = err(target,other)
        stats[item+'_max'] = max(stats[item+'_max'],top)
        stats[item+'_ss'] += ss
    # The only numerical inputs to this call are live, the known displacement and zero.
    move(api,live,d,zero)
    stats['restored'] += live.size-changed(live,source)
    check(not changed(live,source),'inverse failed')


def run(matrices,root):
    api = native()
    models = catalogue()
    out = {tag:{} for tag in SETS}
    for i in SITES:
        matrix = matrices[i]
        before = checksum(matrix)
        check(before==root['matrices'][str(i)]['word_sha'],'source')
        sets = {tag:summary() for tag in SETS}
        tapes = {tag:Bits() for tag in SETS}
        hashes = {tag:{k:hashlib.sha256() for k in ('ordinary','local')} for tag in SETS}
        for off in range(0,HEIGHT,TILE):
            block = matrix[off:off+TILE]
            tiles = {k:product(f[i],off,off+len(block)) for k,f in models.items()}
            for name in SETS:
                delta = np.zeros_like(block)
                for k in name:delta += tiles[k]
                compare(api,block,delta,sets[name],tapes[name],hashes[name])
            del tiles
        end = checksum(matrix)
        check(end==before,'whole matrix')
        for name,r in sets.items():
            tape = tapes[name]
            check(len(tape.data)==math.ceil(tape.used/8),'padding')
            out[name][i] = dict(**r,word_sha=end,ambiguity=tape.entries,largest=tape.largest,
                side_bits=tape.used,side_bytes=len(tape.data),side_sha=hashlib.sha256(tape.data).hexdigest(),
                hashes={k:z.hexdigest() for k,z in hashes[name].items()})
        print('checked layer',i,file=sys.stderr,flush=True)
    return out


if __name__=='__main__':
    check(sys.argv[1:]==['--stream'],'expected --stream')
    manifest = json.loads((HERE/'../response/domain.json').read_bytes())
    start = time.perf_counter()
    mat = handoff.receive(sys.stdin.buffer,manifest)
    begin = time.perf_counter()
    values = run(mat,manifest)
    end = time.perf_counter()
    print(json.dumps(dict(states=values,root=manifest['sha'],input_s=begin-start,measure_s=end-begin,
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,arch=platform.machine(),
        system=platform.system(),numpy=np.__version__,tile=TILE),sort_keys=True,indent=1,allow_nan=False))
