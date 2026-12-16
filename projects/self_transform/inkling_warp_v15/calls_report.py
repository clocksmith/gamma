"""Verify the shared attention fit and compare complete native assistant calls."""
from hashlib import sha256
import math
import sys

from assistant_controls import combined
from desk_report import verified,cost
from desks import DESKS
from recount import RAW,require,base,logits

ORDER='7a08d2c18df9806d339b6a7f9c79bc90284d30aa58d58c1dffcd463246162a2c'
INPUTS='115e656fc05a1a4bdc4c7fdf1ea4173b2a0fa6ef2e95ec32554cbd71ac6dff54'


def confirm(log,arm,packet):
    def group(event):return [r for r in log if r['event']==event]
    def one(event):
        r,=group(event)
        return r
    q=one('study')
    require(q['order']==ORDER and q['input']==INPUTS and q['desks']==list(DESKS),'data')
    u=one('initial')
    z=group('update')
    v=group('validation')
    require([q['step'] for q in z]==list(range(1,65)) and u['seed']==151935 and
            u['bytes']==12360 and u['initial']==z[0]['packet'] and len(v)==36,'fit')
    require(z[0]['adjoint_check']['relative']<.0001 and
            all(q['gradient']>0 and math.isfinite(q['gradient']) for q in z),'derivative')
    require(all(q['original']==u['site_digest'] and 0<=q['hits']<=q['tokens'] and
                math.isfinite(q['loss']) and q['loss']>=0 for q in z+v),'integrity')
    require([sum(r['tokens'] for r in z[i:i+32]) for i in (0,32)]==[1402,1315],'examples')
    options=[]
    for step,offer in zip((32,64),group('candidate'),strict=True):
        h=[q for q in v if q['step']==step]
        require(len(h)==18 and offer['step']==step and
                sum(q['tokens'] for q in h)==offer['tokens']==894 and
                all(q['packet']==offer['packet'] for q in h),'validation')
        loss=sum(q['tokens']*q['loss'] for q in h)/894
        require(abs(loss-offer['loss'])<1e-10,'weighted mean')
        options.append((loss,step,offer['packet']))
    a=one('selected')
    require(min(options)==(a['loss'],a['step'],a['packet']) and
            len(packet)==12360 and packet[:4]==b'S15P' and sha256(packet).hexdigest()==a['packet']
            and sha256(packet[:-32]).digest()==packet[-32:],'selection')
    require(all(q['bytes']==48416 and q['packet']==a['packet'] for q in group('attached')),'loaded bytes')
    require([r['arm'] for r in group('restored')]==['training',*arm] and
            all((r['model'],r['sha'])==(base,logits) for r in group('restored')),'rollback')
    for event in ('attached','active','decode','closed'):
        require([q['arm'] for q in group(event)]==arm,'served')
    facts=group('active')
    require(all(r['sha']==facts[0]['sha'] and r['kept']==15-len(r['lost'])==facts[0]['kept']
                for r in facts),'active checks')
    require(log[-1]['seconds']<105*60 and log[-1]['peak_kib']<52*2**20,'budget')
    return options,a,facts[0]


def report(label):
    arms=[d+'_shared' for d in DESKS]
    log,grades=verified(label,arms)
    options,a,fact=confirm(log,arms,(RAW/(label+'_shared.bin')).read_bytes())
    d,p=combined()
    ref=p['near'][0]&p['block6-linked'][1]
    ordinary=set.intersection(*p['catalog'])
    near=set.intersection(*p['near'])
    require([len(x) for x in (ref,ordinary,near)]==[67,19,59],'controls')
    fields=set()
    actions=set()
    valid=set()
    for desk,arm in zip(DESKS,arms,strict=True):
        rows=grades[arm]
        require({q['case'] for q in rows}=={u for u in d if d[u]==desk},'matched')
        for q in rows:
            for k,x in (('fields',fields),('action',actions),('valid',valid)):
                if q[k]:x.add(q['case'])
    correct=fields&actions
    print('# One shared program for 32 actions')
    print('\nFields require every name, value and position. Gains and losses use retrieved actions and block-six fields.')
    print('\n| Domain | Cases | Valid | Action | Fields | Complete | Catalog | Retrieval | Combined | Won | Lost |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for desk in (*DESKS,'all'):
        ids={k for k,v in d.items() if v==desk or desk=='all'}
        cells=[ids,valid,actions,fields,correct,ordinary,near,ref,correct-ref,ref-correct]
        print('|',desk,'|',' | '.join(str(len(v&ids)) for v in cells),'|')
    print(f"\nToken losses {options[0][0]:.5f} at 32 and {options[1][0]:.5f} at 64 updates. Chose step {a['step']}.")
    print(f"\n{fact['kept']}/15 factual answers retained. Active logit RMS change {fact['rms']:.5f}.")
    print(f"\nProgram uses 12,360 bytes and expands to 48,416 bytes. Fitting and validation took {a['seconds']:.2f} s.")
    cost(log,['shared'])
    print(f"\nWall {log[-1]['seconds']:.2f} s including all checks. Peak RSS {log[-1]['peak_kib']:,} KiB.")
    print('Meets the global screening threshold.' if len(correct)>=80 and fact['kept']==15
          else 'Misses the global screening threshold.')


if __name__=='__main__':
    report(sys.argv[1])
