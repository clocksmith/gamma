"""Independent recount of the feedback fits, using only public digests and scores."""
from hashlib import sha256
import struct
import sys
from paths_report import parse, heading
from recount import RAW, ST14, require

KINDS=['exchange','diagonal','offset']


def replay(run,replica=None):
    arms=[k+'1' for k in KINDS] if replica is None else [replica+x for x in '23']
    heading('Intervening on recurrent messages')
    rows,get,scores=parse(run,arms)
    data=get('study')
    src={f:h for h,f in map(str.split,(ST14/'TASKS.sha256').read_text().splitlines())}
    require(arms==data['arms'] and len(data['inputs'])==5 and all(src[f]==h for f,h in data['inputs'].items()),'inputs')
    require(rows[-1]['peak_kib']<52*2**20 and rows[-1]['seconds']<75*60,'resources')
    print('\n| Arm | B | Selected step | Validation loss | Fact RMS | Prefill + decode s | Adjusted rows |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    roots=set()
    options=[]
    for arm in arms:
        kind=arm[:-1]
        packet=(RAW/f'{run}_{arm}.bin').read_bytes()
        init=get('initialize',arm)
        active=get('active',arm)
        gen=get('decode',arm)
        closed=get('closed',arm)
        train=[x for x in rows if x.get('arm')==arm and x['event']=='update']
        val=[x for x in rows if x.get('arm')==arm and x['event']=='validation']
        require(len(packet)==2728 and struct.unpack('<4sBBH',packet[:8])==
                (b'FB15',KINDS.index(kind),24,2304),'header')
        require(sha256(packet[:-32]).digest()==packet[-32:] and 128 not in packet[8:2312]
                and all(abs(g)<=1 for g in struct.unpack('<96f',packet[2312:-32])),'domain')
        require(init['neutral'] and init['seed']==151900+int(arm[-1]),'seed')
        require([q['step'] for q in train]==list(range(1,17)) and [q['step'] for q in val]==[8,16],'updates')
        require(train[0]['adjoint_check']['relative']<1e-4 and train[0]['packet']==init['initial']
                and val[0]['packet']==train[8]['packet'],'trajectory')
        require(all(q['parts'][-1]>0 and q['gradient']>0 for q in train),'learn')
        roots.update(q['original'] for q in train+val)
        loss,step,digest=min((q['loss'],q['step'],q['packet']) for q in val)
        pick=get('selected',arm)
        require((pick['loss'],pick['step'],pick['packet'])==(loss,step,digest) and
                digest==sha256(packet).hexdigest()==active['packet'],'validation choice')
        require(closed['calls']>48 and closed['calls']%48==0 and closed['changed_rows']>0
                and gen['count']==16,'visits')
        options.append((loss,KINDS.index(kind),arm))
        print(f"| {arm} | 2,728 | {step} | {loss:.5f} | {active['rms']:.3f} | "
              f"{gen['seconds']:.2f} | {closed['changed_rows']:,} |")
    require(len(roots)==1,'weight check')
    if replica is None:
        a=min(options)[-1]
        eligible=scores[a][0]>=12 and get('active',a)['kept']==15
        print(f"\nValidation choice {a}. Additional orders eligible — {'yes' if eligible else 'no'}.")
    print(f"\nWall {rows[-1]['seconds']:.2f} s. Peak RSS {rows[-1]['peak_kib']:,} KiB. "
          'Adjusted rows include the factual probes. No timing inference.')


if __name__=='__main__':
    replay(*sys.argv[1:])
