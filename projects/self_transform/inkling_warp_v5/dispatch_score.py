"""Recount model-directed swaps without using the generated policy as the answer key."""
import hashlib
import json
import sys
from pathlib import Path


def sha(name):
    return hashlib.sha256(Path(name).read_bytes()).hexdigest()


def events(name):
    return [json.loads(line) for line in Path(name).read_text().splitlines()]


def evaluate(file, constrained=False):
    trace=events(file)
    assert trace[0]['source']==sha('choose.mjs' if constrained else 'dispatch.mjs')
    assert trace[0]['start']==trace[-1]['end'] and trace[-1]['type']=='done'
    ref=events('c2.jsonl')
    assert trace[2]['base']==ref[2]['base']
    def rows(t):
        return [r for r in trace if r['type']==t]
    replies={r['name']:r for r in rows('reply')}
    assert len(replies)==len(rows('reply'))==53
    vocab=rows('vocab')[0]['tokens']
    (a,_),(b,_),_,_=vocab
    assert len(set(dict(vocab).values()))==4
    commands=[b+' '+a,'KEEP',a+' '+b,'KEEP']
    decisions=['NO','YES','NO','YES'],['100','126'],['YES','NO','YES','NO'],['65','88']
    if constrained:
        commands=[a+' '+b,'KEEP',b+' '+a,'KEEP']
        decisions=['YES','NO']*2,['79','105'],['NO','YES']*2,['64','104']
        for i in range(4):
            row=replies[f'{i}/compile']
            options=row['candidates']
            assert [c['target'] for c in options]==list('ABC')
            assert all(float('-inf')<c['logp']<=0 for c in options)
            idx=max(range(3),key=lambda k:options[k]['logp'])
            assert row['text']==[a+' '+b,b+' '+a,'KEEP'][idx]
    def answer(key):
        return replies[key]['text'].strip()
    emitted=[answer(f'{i}/compile') for i in range(4)]
    ops=list(filter(lambda text:text in (a+' '+b,b+' '+a),emitted))
    records=rows('dictionary')
    swaps=rows('swap')
    assert len(records)==len(ops) and len(swaps)==2*len(ops)
    reads={}
    for i,(record,cmd) in enumerate(zip(records,ops)):
        pkt=bytes.fromhex(record['hex'])
        assert len(pkt)==52 and pkt[:4]==b'SW05' and pkt[4:20].hex()==trace[0]['pin'][:32]
        assert hashlib.sha256(pkt[:36]).digest()[:16]==pkt[36:]
        first,last=cmd.split()
        ids=[dict(vocab)[v] for v in (first,'approved',last,'denied')]
        assert ids==[int.from_bytes(pkt[j:j+4],'little') for j in range(20,36,4)]
        old=record['before']
        for token,digest in zip(ids,old):
            assert reads.setdefault(token,digest)==digest
        on,off=swaps[2*i:2*i+2]
        assert not on['undo'] and off['undo']
        assert on['after']==[old[j^1] for j in range(4)] and off['after']==old
    arms={}
    for arm in ('base','text','fixed','weights'):
        scored=[[answer(f'{i}/{j}/{arm}')==s for j,s in enumerate(batch)] for i,batch in enumerate(decisions)]
        tasks=scored[0]+scored[2]
        arms[arm]=dict(correct=sum(tasks),pairs=sum(all(tasks[k:k+2]) for k in range(0,8,2)),
                       arithmetic=scored[1]+scored[3],
                       generation_ms=round(sum(r['ms'] for k,r in replies.items() if k.endswith('/'+arm)),3))
    good=arms['weights']['pairs']==4 and emitted==commands and all(
          (not was) or now for was,now in zip(arms['base']['arithmetic'],arms['weights']['arithmetic']))
    return dict(commands=emitted,expected=commands,arms=arms,gate=good,
                inference_ms=[replies[f'{i}/compile']['ms'] for i in range(4)],
                verified_ms=[x['verifiedMs'] for x in swaps],
                capability=rows('capability'),cache=rows('cache'))


if __name__=='__main__':
    print(json.dumps(evaluate(sys.argv[1],'--choice' in sys.argv),indent=2))
