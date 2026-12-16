"""Independent accounting for three small terminal programs. No PyTorch needed."""
from hashlib import sha256
import json
import math
import struct
import sys
from recount import RAW,ST14,read,base,logits,score,require


def report(prefix):
    kinds={'now':1,'last':2,'tape':4}
    events=[json.loads(x) for x in (RAW/(prefix+'.jsonl')).read_text().splitlines()]
    def pick(event,arm=None):
        out,=[r for r in events if r['event']==event and r.get('arm')==arm]
        return out
    require(events[0]['threads']==6 and events[-1]['event']=='complete' and
            events[-1]['seconds']<6000 and events[-1]['peak_kib']<52*2**20,'run')
    require((pick('open')['model'],pick('open')['logits'])==(base,logits),'reference')
    require(all(pick('restored',k)['sha']==logits and pick('restored',k)['model']==base
                for k in ('features',*kinds,'rebind')),'recovery')
    trace=pick('captured')
    require(len(trace['batches'])==5 and all(x['n']*(4*2304*4+8)==x['bytes'] for x in trace['batches']),'capture')
    print('# Terminal correction from shared model features\n')
    print('| Arm | Native /16 | With translator | Kept /15 | Wins | Losses | Changed texts |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    ref=read(ST14/'receipts/direct_rank1.score.json')
    for arm in kinds:
        score(prefix,pick,arm,ref)
    total=sum(z['bytes'] for z in trace['batches'])
    print(f"\nWins and losses relative to the existing 15/16 full edit. One shared capture "
          f"{trace['seconds']:.2f} s and {total:,} bytes of features and target IDs.\n")
    print('| Arm | Packet B | Decoded B | Step | Validation NLL | Fit s | Generate s | Generated |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    order=None
    for arm,k in kinds.items():
        checks=pick('adjoint',arm)
        require(checks['relative']<1.e-4,'derivative')
        train=[r for r in events if r['event']=='update' and r['arm']==arm]
        valid=[r for r in events if r['event']=='validation' and r['arm']==arm]
        require([r['step'] for r in train]==list(range(1,33)) and [r['step'] for r in valid]==[8,16,24,32],'steps')
        require(all(math.isfinite(r['loss']) and r['loss']>=0 and 0<=r['hits']<=r['n'] for r in train+valid),'fit')
        current=[r['batch'] for r in train]
        if order is None:order=current
        require(order==current and all(sorted(order[i:i+4])==[0,1,2,3] for i in range(0,32,4)),'order')
        chosen=pick('selected',arm)
        blob=(RAW/(prefix+'_'+arm+'.bin')).read_bytes()
        require(len(blob)==chosen['bytes']==40+6*2304+12*k and
                blob[:8]==struct.pack('<4sBBH',b'CUT1',k,3,2304) and
                sha256(blob[:-32]).digest()==blob[-32:] and sha256(blob).hexdigest()==chosen['packet'],'packet')
        require((chosen['loss'],chosen['step'],chosen['packet'])==
                min((v['loss'],v['step'],v['packet']) for v in valid),'validation')
        decoded=pick('active',arm)['parameter_bytes']
        require(decoded==4*(6*2304+3*k),'decoded')
        m=pick('decode',arm)
        print(f"| {arm} | {len(blob)} | {decoded} | {chosen['step']} | {chosen['loss']:.5f} | "
              f"{chosen['seconds']:.2f} | {m['seconds']:.2f} | {m['tokens']} |")
    q=pick('replay')
    require(q['paths']==4 and len(q['states'])==2,'histories')
    print('\n| Frontier | Shared state digest prefix | Existing cache B | Extra h B | Distinct next logits |')
    print('|---|---|---:|---:|---:|')
    for i,r in enumerate(q['states']):
        require(set(r['heads'])=={'base',*kinds} and r['extra']==3*2304*4,'frontier')
        print(f"| {i} | {r['state'][:16]} | {r['bytes']:,} | {r['extra']:,} | {len(set(r['heads'].values()))} |")
    print(f"\nTotal time {events[-1]['seconds']:.1f} s and peak {events[-1]['peak_kib']/2**20:.2f} GiB.")


if __name__=='__main__':
    report(sys.argv[1])
