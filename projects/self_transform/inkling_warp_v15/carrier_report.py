"""Choose without reading development; validate saved programs and independent scores."""
import json
import sys
from words_report import HERE, R, require, read_log, sha


def report(label, selection=False):
    rows = read_log(label+'.jsonl',22)
    sources = read_log('words01.jsonl',7)
    arc, = [r for r in sources if r.get('arm')=='forward' and r['event']=='features']
    inp, = [r for r in rows if r['event']=='source']
    require(inp==dict(event='source',sha=arc['sha'],train=3855,val=959),'source')
    spectrum = [r for r in rows if r['event']=='spectrum']
    require([r['index'] for r in spectrum]==[0,1,2],'states')
    controls = {q.split()[1]:q.split()[0] for q in (HERE/'words/SHA256SUMS').read_text().splitlines()}
    kinds = 'raw trim clip center project scale residual change'.split()
    fits = [r for r in rows if r['event']=='fit']
    require([(r['index'],r['kind']) for r in fits]==[(i,name) for i in range(3)
            for name in (kinds if i else kinds[:6])],'treatments')
    def rank(r):
        exact,hits,loss = r['validation']
        return hits,exact,-loss,-r['bytes']
    win = [max((r for r in fits if r['index']==j),key=rank)['arm'] for j in range(3)]
    keys = list(dict.fromkeys(win+['p2project','p2raw','p3raw']))
    if selection:
        print(*keys)
        return
    print('| Visit | Training mean energy | Largest 16 | Fixed 16 from second visit |')
    print('|---|---:|---:|---:|')
    for p in spectrum:
        print(f"| {p['index']+1} | {p['mean']:.3%} | {p['top']:.3%} | {p['fixed']:.3%} |")
    print()
    print('| Reader | Bytes | Words / 959 | Sentences / 64 | Dev words / 1,182 | Dev sentences / 80 |')
    print('|---|---:|---:|---:|---:|---:|')
    scores = {}
    for r in fits:
        a,k,j = r['arm'],r['index'],kinds.index(r['kind'])
        require(a==f'p{k+1}'+kinds[j],'name')
        packet = (R/f'{label}_{a}.car').read_bytes()
        require(r['bytes']==len(packet)==10005+[0,32,0,4608,4608,4608,0,0][j],'cost')
        require(packet[:5]==b'CAR1'+bytes([j]) and packet[5:13]==b'POS1'+bytes([0,k,0,1]),'header')
        require(r['program']==sha(packet) and sha(packet[:-32])==packet[-32:].hex()
                and sha(packet[5:9941])==packet[9941:9973].hex(),'digest')
        words = total = '–'
        if a in keys:
            s = json.loads((R/f'{label}_{a}.score.json').read_text())
            require(s['sha256']==dict(keys=controls['dev-keys.json'],prompts=controls['dev-prompts.json'],
                        predictions=r['prediction'],scorer=sha((HERE/'score_words.py').read_bytes())),'grade')
            values = s['per_id'].values()
            require(sum(q['words'] for q in values)==s['words']==1182 and len(values)==s['sentences']==80,'coverage')
            require(all((q['right']==q['words'])==q['pass'] for q in values),'sentence')
            words,total = s['right'],s['exact']
            require(sum(q['right'] for q in values)==words and sum(q['pass'] for q in values)==total,'tally')
            scores[a] = s
        text = '**'+a+'**' if a in win else a
        print(f"| {text} | {len(packet):,} | {r['validation'][1]} | {r['validation'][0]} | {words} | {total} |")
    require(scores['p3raw']==json.loads((R/'tag01_forward.score.json').read_text()),'original controls')
    best = scores[win[2]]
    print('\nBold indicates the validation choice by depth. Unscored rows have no development grade.')
    for name in dict.fromkeys(win[:2]+['p2project']):
        s = scores[name]
        both = [(s['per_id'][k],v) for k,v in best['per_id'].items()]
        require(all(p['words']==q['words'] for p,q in both),'alignment')
        wins = sum(p['pass'] and not q['pass'] for p,q in both)
        losses = sum(q['pass'] and not p['pass'] for p,q in both)
        ok = s['right']>=best['right'] and wins>=losses
        print(f"\n{name} versus {win[2]} gains {wins} whole sentences and loses {losses}. "
              f"Word difference {s['right']-best['right']:+d}. Both metrics matched or exceeded: {ok}.")
    print(f"\nFit and prediction process {rows[-1]['seconds']:.2f} s, peak {rows[-1]['rss_kib']:,} KiB.")


if __name__=='__main__':
    report(sys.argv[1],sys.argv[2:]==['select'])
