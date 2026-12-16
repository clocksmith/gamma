"""Require byte-level parity with the value mask before interpreting timed results."""
import sys
import json
from recount import RAW,ST14,base,logits,read,require,score,digest
from value_code import export,load


def report(name):
    d=RAW.parent/'value.bin'
    data=d.read_bytes()
    require(data==export((ST14/'task_packets/rank1.bin').read_bytes()),'export')
    a,b,g=load(data)
    def events(prefix):
        return list(map(json.loads,(RAW/(prefix+'.jsonl')).read_text().splitlines()))
    def lookup(name):
        records=events(name)
        def get(key,arm=None):
            r,=[q for q in records if q['event']==key and q.get('arm')==arm]
            return r
        require(records[-1]['event']=='complete' and get('open')['model']==base and
                get('open')['logits']==logits and get('runtime')['threads']==6,'identity')
        return get
    o=lookup('family01')
    get=lookup(name)
    require(get('value')['packet']==digest(d) and get('value')['bytes']==3440,'value packet')
    require(get('complete')['peak_kib']<52*2**20 and get('complete')['seconds']<1080,'cap')
    for k in ['active','decode']:
        require(get(k,'plain')['sha']==o(k,'vonly')['sha'],'prior mask')
    def batch(p,arm):
        return [(q['first_logits'],q['output_ids']) for q in events(p) if q['event']=='batch' and q['arm']==arm]
    require(len(batch(name,'plain'))==2 and batch(name,'plain')==batch('family01','vonly'),'trajectories')
    print('# One standalone value program\n')
    print(f'Two signed-byte vectors {len(a)} + {len(b)} B. {len(g)} signed three-byte gains. '
          f'Header 8 B. Digest 32 B. Total {len(data):,} B. The timed variant also takes a schedule choice.\n')
    print('| Variant | Native | With translator | Kept | Wins | Losses | Text changes |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    ref=read(RAW/'family01_v111.score.json')
    grades={}
    for arm,c in [('plain',48),('timed',36)]:
        n=get('uses',arm)
        require(n['calls']>0 and n['corrected']==c*n['calls'] and n['slot']==0,'visit count')
        grades[arm]=score(name,get,arm,ref)
    print('\nRelative to the full attention edit at trained strength. All unscaled value outputs, '
          'first logits, token-ID digests and active factual logits match the earlier mask.\n')
    print('| Variant | Lost | Gained | Factual RMS | Generate s |')
    print('|---|---|---|---:|---:|')
    def successes(v):
        return {k for k,q in v['items'].items() if q['pass_native']}
    for arm,s in grades.items():
        x,y=successes(ref),successes(s)
        label=lambda a:', '.join(sorted(a)) or 'none'
        print(f"| {arm} | {label(x-y)} | {label(y-x)} | {get('active',arm)['rms']:.4f} | "
              f"{get('decode',arm)['seconds']:.2f} |")


if __name__=='__main__':
    report(sys.argv[1])
