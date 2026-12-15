"""Reconcile the word reader, independent scorer and encoded classifiers."""
from pathlib import Path
import hashlib
import json
import struct


HERE=Path(__file__).resolve().parent
R=HERE/'receipts'
MODES='forward mirror shuffle open allopen echo backward lookahead twoway'.split()


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def read_log(file,count):
    rows=list(map(json.loads,(R/file).read_text().splitlines()))
    require(rows[-1]==dict(event='complete',count=count),'incomplete')
    return rows


def run():
    streams=read_log('words01.jsonl',7)
    fits=read_log('tag01.jsonl',9)
    roots=[x for x in streams if x['event']=='open']
    root,=roots
    traces={x['arm']:x for x in streams if x['event']=='features'}
    require(list(traces)==MODES[:7],'streams')
    for m,x in traces.items():
        restored,=[p for p in streams if p['event']=='restored' and p['arm']==m]
        require(restored['sha']==root['logits'] and restored['model']==root['model'],'state')
        chunks=[q for q in streams if q.get('arm')==m and q['event']=='chunk']
        require(sum(q['items'] for q in chunks)==400 and sum(q['tokens'] for q in chunks)==x['tokens'],'coverage')
        require(x['word_count']==5996 and x['bytes']==4*5996*2304*4,'features')
    require(len({traces[m]['pass_hashes'][0] for m in MODES[:4]})==1,'before second visit')
    require(len({traces[m]['pass_hashes'][1] for m in MODES[:4]})==4,'after second visit')
    controls={q.split()[1]:q.split()[0] for q in (HERE/'words/SHA256SUMS').read_text().splitlines()}
    queries={x['arm']:x for x in fits if x['event']=='prediction'}
    require(list(queries)==MODES,'modes')
    scores={}
    for idx,m in enumerate(MODES):
        p=queries[m]
        s=json.loads((R/f'tag01_{m}.score.json').read_bytes())
        b=(R/f'tag01_{m}.tag').read_bytes()
        require(sha(b)==p['program'] and sha(b[:-32])==b[-32:].hex() and len(b)==9968,'payload')
        magic,mode,tap,lag,version=struct.unpack_from('<4sBBBB',b)
        require(magic==b'POS1' and version==1 and idx==mode,'header')
        winner=max((r for r in fits if r.get('arm')==m and r['event']=='tune'),key=lambda x:x['validation'])
        require(winner['validation']==p['validation'] and (winner['tap'],winner['lag'])==(tap,lag),'selection')
        require(s['sha256']==dict(keys=controls['dev-keys.json'],prompts=controls['dev-prompts.json'],
                        predictions=p['sha'],scorer=sha((HERE/'score_words.py').read_bytes())),'grade inputs')
        vals=s['per_id'].values()
        require(len(vals)==s['sentences']==80 and s['words']==sum(r['words'] for r in vals)==1182,'counts')
        require(sum(r['right'] for r in vals)==s['right'] and sum(r['pass'] for r in vals)==s['exact'],'tallies')
        scores[m]=s
    mirror=scores['mirror']
    for other in scores.values():
        require({i:u['words'] for i,u in other['per_id'].items()}==
                {i:u['words'] for i,u in mirror['per_id'].items()},'unaligned cases')
    successes=lambda s:{k for k,v in s['per_id'].items() if v['pass']}
    print("""# One reversed reading pass | development scorecard

Paired wins count sentences mirror alone got entirely right. Losses count the reverse. Every method uses a 9,968-byte program. All 80 development documents are distinct. Selection used 64 different documents. The reserve is closed.

| Reader | State | Validation / 64 | Exact / 80 | Tokens / 1,182 | Mirror wins | Mirror losses | Net |
|---|---|---:|---:|---:|---:|---:|---:|""")
    pass1=pass2=True
    for m,s in scores.items():
        w=len(successes(mirror)-successes(s))
        l=len(successes(s)-successes(mirror))
        if m in ('forward','shuffle'):
            pass1 &= w-l>=8
        elif m!='mirror':
            pass2 &= w-l>=4
        t=queries[m]
        tap=t['tap']+(f" +{t['lag']}" if t['lag'] else '')
        print(f"| {m} | {tap} | {t['validation'][0]} | {s['exact']} | {s['right']} | {w} | {l} | {w-l:+d} |")
    print(f"\nEight-sentence margin over forward and shuffle — {'pass' if pass1 else 'fail'}.")
    print(f"\nFour-sentence margin over every remaining control — {'pass' if pass2 else 'fail'}.")
    union=set().union(*(successes(s) for s in scores.values()))
    print(f"\nAn oracle choosing one complete output per sentence from all nine readers would get {len(union)}/80.")
    print("""
## CPU work

Total encoder seconds cover 400 examples per stream including fit and validation. They include graph construction and feature collection. Readout seconds include fitting all choices, selection, packet write, replay and scoring input preparation. Lookahead uses saved forward features. Twoway consumes forward and backward. The training study stores more states than a deployed reader would require.

| Arm | Input subtokens | Encoder seconds | Readout seconds | Graph bytes at largest batch |
|---|---:|---:|---:|---:|""")
    for m,q in queries.items():
        source={'lookahead':['forward'],'twoway':['forward','backward']}.get(m,[m])
        z=[traces[k] for k in source]
        print(f"| {m} | {sum(a['tokens'] for a in z)} | {sum(a['seconds'] for a in z):.2f} | {q['seconds']:.2f} | {max(a['graph_bytes'] for a in z):,} |")


if __name__=='__main__':
    run()
