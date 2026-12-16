"""Can simple agreement protect a user from a bad assistant call?"""
from collections import Counter
from pathlib import Path
import json
from hashlib import sha256
import sys
from desks import key,TOKEN,DESKS
from trials_report import grades
from recount import RAW

PANEL=('near','shared','atlas')


def check(directory,tokenizer):
    from tokenizers import Tokenizer
    assert __debug__ and sha256(tokenizer.read_bytes()).hexdigest()==TOKEN
    tok=Tokenizer.from_file(str(tokenizer))
    logs,_=grades(directory.name)
    # Group equal predictions without exposing any strings or target labels.
    data={}
    for q in logs:
        if q['event']!='decode':continue
        desk,mode=q['arm'].split('_')
        if mode not in PANEL:continue
        raw=(directory/(q['arm']+'.private')).read_bytes()
        assert sha256(raw).hexdigest()==q['output']
        for k,v in json.loads(raw).items():
            assert v[-1]==200010
            txt=tok.decode(v[:-1],skip_special_tokens=False)
            title,fields=txt.split('|',1)
            assert title in DESKS[desk].split()
            data.setdefault(key(k),{})[mode]=[title,fields,key(txt)]
    out={}
    for k,e in data.items():
        assert e.keys()==set(PANEL)
        # For each component the lowest equal prediction is the group ID.
        out[k]=[[min(j for j,b in enumerate(PANEL) if e[b][i]==e[a][i])
                    for a in PANEL] for i in (0,1)]+[[e[a][2] for a in PANEL]]
    return json.dumps(out,separators=(',',':'),sort_keys=True)


def table():
    assert __debug__
    logs,trial=grades('usual01')
    grades_by_case=[{q['case']:q for q in trial[name]['items']} for name in PANEL]
    grouped=json.loads((RAW/'agreement.json').read_bytes())
    assert len(grouped)==128 and all(q.keys()==grouped.keys() for q in grades_by_case)
    scored=Counter()
    pairs=Counter()
    for k,(a,f,hashes) in grouped.items():
        rows=[lab[k] for lab in grades_by_case]
        assert [q['answer'] for q in rows]==hashes
        for i in range(3):
            for j in range(3):
                assert ((a[i],f[i])==(a[j],f[j]))==(hashes[i]==hashes[j])
                for name,seq in [('action',a),('fields',f)]:
                    assert seq[i]<=i and seq[seq[i]]==seq[i]
                    if seq[i]==seq[j]:assert rows[i][name]==rows[j][name]
                    if rows[i][name] and rows[j][name]:assert seq[i]==seq[j]
        def modal(values):return max(range(3),key=lambda i:values.count(values[i]))
        near=rows[0]['exact']
        ed=rows[1]['exact']
        op=rows[modal(a)]['action']
        field=rows[modal(f)]['fields']
        scored['action']+=op
        scored['fields']+=field
        scored['vote']+=op and field
        selected=rows[modal(hashes)]['exact']
        scored['whole']+=selected
        scored['fixed']+=selected and not near
        scored['broke']+=near and not selected
        scored['vote_act']+=op and rows[0]['fields']
        scored['vote_fields']+=rows[0]['action'] and field
        scored['better']+=op and field and not near
        scored['worse']+=near and not (op and field)
        scored['near']+=near
        scored['ed']+=ed
        scored['union']+=near or ed
        scored['union2']+=any(q['action'] for q in rows[:2]) and any(q['fields'] for q in rows[:2])
        scored['union3']+=any(q['exact'] for q in rows)
        scored['all']+=len(set(hashes))==1
        scored['safe']+=len(set(hashes))==1 and near
        pairs[hashes[0]==hashes[1],near,ed]+=1
    print('# Agreement among the two strongest grammar runs and the representative prompt\n')
    print('| Retrieval and edit | Both correct | Retrieval only | Edit only | Neither |')
    print('|---|---:|---:|---:|---:|')
    for k in (True,False):
        print('|',('Same answer' if k else 'Different answers'),'|',
              ' | '.join(str(pairs[k,i,j]) for i,j in [(1,1),(1,0),(0,1),(0,0)]),'|')
    print(f"\nThree-way agreement {scored['safe']}/{scored['all']} correct among accepted calls.")
    print(f"\nMajority vote with retrieval first on ties, over 128 requests\n")
    for k,name in [('action','Correct actions'),('fields','Right field lists'),('whole','Whole-call vote'),
                   ('vote_act','Action vote with retrieval fields'),('vote_fields','Field vote with retrieval action'),
                   ('vote','Separate votes')]:
        print(f"* {name} {scored[k]}")
    print(f"\nThe whole-call vote fixed {scored['fixed']} and broke {scored['broke']} relative to retrieval.")
    e=[x for x in logs if x['event']=='batch' and x['arm'].split('_')[1] in PANEL]
    print(f"\nRecorded work for the three policies combined, {sum(x['prefix']for x in e):,} input tokens, {sum(x['emitted']for x in e):,} outputs, {sum(x['prefill_s']+x['decode_s']for x in e):.2f} s for prefill and generation.")
    print(f"\nSeparate votes fixed {scored['better']} retrieval errors and broke {scored['worse']} successes.")
    print(f"\nWith answers known, choosing either whole response could reach {scored['union']}. Mixing action and field sources could reach {scored['union2']}. Allowing a third whole response could reach {scored['union3']}.")


if __name__=='__main__':
    if len(sys.argv)==1:table()
    else:
        args=list(map(Path,sys.argv[1:]))
        data=check(*args)
        assert check(*args)==data
        print(data)
