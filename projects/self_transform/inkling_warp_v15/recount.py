"""Check the recorded masks and paired CPU runs. No model, clock or label access."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / 'receipts'
ST14 = HERE.parent / 'inkling_warp_v14'
base = 'db5164e8ccda3779561ba5ad76cc63f262c00b8a346c5c282b3c816ffe896a3b'
logits = '1d71fc86783e4a2802809948aee26ff880505c4f451467cbce625623786b307d'


def require(value, name):
    if not value:
        raise ValueError(name)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def log(name, count):
    rows = [json.loads(x) for x in (RAW / (name+'.jsonl')).read_text().splitlines()]
    require(rows[-1] == dict(event='complete', count=count), 'incomplete run')
    def one(event, arm=None):
        row, = [q for q in rows if q['event']==event and q.get('arm')==arm]
        return row
    check = one('open')
    require((check['model'], check['logits'])==(base, logits), 'open state')
    require(one('runtime')['threads']==6, 'thread count')
    return one, rows


def read(path):
    return json.loads(path.read_bytes())


def score(name, get, arm, reference):
    s = read(RAW / (name+'_'+arm+'.score.json'))
    h = dict(s['sha256'])
    require(h.pop('predictions')==get('decode',arm)['sha'], 'scored wrong decode')
    require(h=={k:v for k,v in reference['sha256'].items() if k!='predictions'}, 'wrong grading input')
    r = get('restored',arm)
    require(r['model']==base and r['sha']==logits, 'recovery')
    items = s['items']
    require(set(items)==set(reference['items']) and len(items)==16, 'item set')
    for key in ('pass_native','pass_alternate'):
        require(sum(v[key] for v in items.values())==s['totals'][key], 'tally')
    a = {k for k in items if items[k]['pass_native']}
    b = {k for k in items if reference['items'][k]['pass_native']}
    diff = [k for k in items if items[k]['sha_text']!=reference['items'][k]['sha_text']]
    kept = get('active',arm)['kept'] if arm!='base' else 15
    print(f"| {arm} | {len(a)} | {s['totals']['pass_alternate']} | {kept} | {len(a-b)} | {len(b-a)} | {len(diff)} |")
    return s


def main():
    ref = read(ST14/'receipts/direct_rank1.score.json')
    require(ref['totals']['pass_native']==15, 'reference')
    require(ref['sha256']['score.py']==digest(ST14/'score.py'), 'scorer')
    m, _ = log('masks01',2)
    c, events = log('cpu01',4)
    require(m('inputs')['source']==c('preflight')['packet']==digest(ST14/'task_packets/rank1.bin'),'source')
    sites = m('sites')
    require(len(sites['before'])==len(sites['full'])==96, 'sites')
    require(m('restored','rank1')['model']==base and m('restored','rank1')['sha']==logits, 'original')
    print("""# ST15 | Hemlock development only

Wins, losses and changed texts are paired with the installed ST14 shared rank-one packet. Native and translated totals each use 16 requests. Retention uses 15 previously correct probes.

| Arm | Native | Including translator | Kept | Wins | Losses | Changed texts |
|---|---:|---:|---:|---:|---:|---:|""")
    for arm,n,words in [('gates',24,7077888),('qkv',72,283115520)]:
        q=m('active',arm)
        require(q['sites']==[sites['full' if (i%4==3)==(arm=='gates') else 'before'][i] for i in range(96)], 'mask')
        require(q['changed']==q['count']==n and q['words']==words, 'coverage')
        require(all(m('closed',arm)[k]==v for k,v in sites['initial'].items()), 'precision recovery')
        score('masks01',m,arm,ref)
    arms = ['external1','neutral','base','external2']
    scores = {a:score('cpu01',c,a,ref) for a in arms}
    require(scores['base']==read(ST14/'receipts/base.score.json'), 'base drift')
    def hashes(a):
        return [(p['index'],p['output_ids'],p['first_logits']) for p in events
                if p.get('arm')==a and p['event']=='batch']
    for a,b in [('external1','external2'),('neutral','base')]:
        require(scores[a]==scores[b] and len(hashes(a))==2 and hashes(a)==hashes(b), 'repeat')
    print("""
| CPU run | Total s | Correction s | Setup and removal ms | Conditional saving | Projection calls |
|---|---:|---:|---:|---:|---:|""")
    for a in arms:
        t = c('clock',a)
        total = t['total_ns']
        if a=='base':
            print(f"| base | {total/1e9:.4f} | – | – | – | – |")
            continue
        require(t['calls']==[[96]*4,[48*t['steps']]*4] and t['factor_bytes']==57856,'missing calls')
        corr = sum(map(sum,t['correction_ns']))
        extra = t['open_ns']+t['close_ns']
        require(0<corr<total and extra>0, 'clock')
        print(f"| {a} | {total/1e9:.4f} | {corr/1e9:.4f} | {extra/1e6:.4f} | {100*(corr+extra)/(total+extra):.4f}% | {sum(map(sum,t['calls']))} |")


if __name__=='__main__':
    main()
