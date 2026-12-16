"""Check that the comparison separated forced text and causal cache state."""
import sys
import json
from recount import RAW,base,logits,require,read,score


def logs(name):
    return [json.loads(line) for line in (RAW/(name+'.jsonl')).read_text().splitlines()]


def report(label):
    data=logs(label)
    arms='literal header written marker late'.split()
    def get(event,arm=None):
        r,=[v for v in data if v['event']==event and v.get('arm')==arm]
        return r
    require(get('runtime')['threads']==6 and data[-1]['event']=='complete' and
            get('complete')['seconds']<1800 and get('complete')['peak_kib']<52*2**20,'run')
    fn=get('plan')['fn']
    require(get('plan')['packet']=='5f8055c51b638e437744f0643d39cf519daa5fbb3ab1842e754e2818c0c9e197','packet')
    def batches(rows,k):
        v=[r for r in rows if r['event']=='batch' and r['arm']==k]
        require([q['index'] for q in v]==[0,1],'batches')
        return v
    old=logs('visits01')
    base_run=logs('cpu01')
    ref=read(RAW/'visits01_e101.score.json')
    active,=[q for q in old if q['event']=='active' and q['arm']=='e101']
    require(ref['totals']['pass_native']==16,'reference')
    print('# How long does the packet have to be active?\n')
    print('Wins, losses and changed texts are relative to the 16/16 e101 reference.\n')
    print('| Intervention | Native | With translator | Facts | Wins | Losses | Text changes |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    totals={}
    for arm in arms:
        sc=score(label,get,arm,ref)
        b=batches(data,arm)
        d=get('decode',arm)
        p=sum(r['nodes'] for r in b)
        n=sum(r['issued'] for r in b)
        forced=sum(r['specified'] for r in b)
        require(sum(r['tokens'] for r in sc['items'].values())==n and not d['taps'],'generation')
        require(d['positions']==dict(literal=0,header=0,written=p,marker=16,late=n)[arm],'locations')
        require((forced==16 if arm=='literal' else forced>16 if arm=='header' else not forced),'output rule')
        hits=sum(z==fn for r in b for z in r['beginnings'])
        if arm in ('header','literal'):
            require(get('active',arm)['sha']==logits and hits==16,'unmodified')
        if arm=='written':
            require(get('active',arm)['sha']==active['sha'],'prompt treatment')
        totals[arm]=[p,n,forced,hits,d['positions'],sum(r['prefill'] for r in b),sum(r['decode'] for r in b)]
    for j in range(2):
        l,h,w,m,t=[batches(data,a)[j] for a in arms]
        require(l['first']==h['first']==batches(base_run,'base')[j]['first_logits'],'base prefill')
        require(w['first']==batches(old,'e101')[j]['first_logits'],'all prefix')
        require(l['history']==h['history'] and m['history']==t['history'] and m['first']==t['first'],'paired')
        require(l['prior']==m['prior']==t['prior']==h['prior'],'base ancestors')
    require(get('active','marker')['sha']==get('active','late')['sha'],'same fact schedule')
    print('\n| Arm | Prompt nodes | Output tokens | Forced | Began fn | Edited positions | Prefill s | Decode s |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    for arm,(p,n,f,hits,d,pre,dec) in totals.items():
        print(f'| {arm} | {p} | {n} | {f} | {hits} | {d} | {pre:.3f} | {dec:.3f} |')
    print(f"\nWall including validation {get('complete')['seconds']:.1f} s. Timings are single observations.")


if __name__=='__main__':
    report(sys.argv[1])
