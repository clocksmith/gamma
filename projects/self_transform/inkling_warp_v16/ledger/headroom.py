"""Hindsight ceilings for the *recorded* alternatives. There is no answer selector here."""
from pathlib import Path
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from chronology import packed,digest


def report(rows,key):
    r=json.loads(rows)
    assert digest(key)==r['truth']
    truth=json.loads(key)
    methods=r['methods']
    assert len(methods)==84
    histories=['direct','retrieve','plain','own','short','note','selective']
    groups={
        'default':['direct'],
        'default_and_reader':['direct','corrected'],
        'shared_and_activated':['direct']+[k for k in methods if k.startswith(('cache_shared-','cache_activated-'))],
        'all_reader_sizes_and_adapters':['direct','corrected','cache_reader_calibrate','cache_reader_medium',
              'cache_reader_large','cache_reader_output']+[k for k in methods if k.startswith(('cache_shared-','cache_activated-'))],
        'every_head_on_full_examples':['direct','pooled_common','pooled_joint','pooled_confidence']+
                  [k for k in methods if k.startswith('cache_')],
        'three_histories':['direct','retrieve','plain'],
        'online_histories':['direct','retrieve','plain','selective'],
        'seven_histories':histories,
        'history_plus_rule':['direct','application'],
        'history_plus_larger':['direct','larger_plain','larger_examples'],
        'all_inkling':[k for k,q in methods.items() if q['measurement'] not in
                       ('text-only','outside-author','tried-ten','shared-larger')]}
    def ceiling(names):
        assert len(names)==len(set(names))
        pairs=fields=unanimous_wrong=unanimous=one=0
        freq=[0]*(len(names)+1)
        for idx,k in enumerate(r['order']):
            expected=truth[k]
            answers=[methods[n]['answers'][idx] for n in names]
            variants=set(answers)
            correct=answers.count(expected)
            pairs+=int(correct>0)
            fields+=int(all(expected[j] in {s[j] for s in variants} for j in range(2)))
            unanimous_wrong+=int(len(variants)==1 and not correct)
            unanimous+=int(len(variants)==1)
            one+=int(correct==1)
            freq[correct]+=1
        assert 160-freq[0]==pairs<=fields<=160
        return dict(names=names,pairs=pairs,fields=fields,unique_right=one,
                    agreement=unanimous,all_agreed_wrong=unanimous_wrong,correct_histogram=freq)
    return dict(rows=digest(rows),unique_sequences=len({tuple(m['answers']) for m in methods.values()}),
                groups={k:ceiling(v) for k,v in groups.items()})


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    key,out=map(Path,sys.argv[1:])
    q=report((HERE/'comparison.json').read_bytes(),key.read_bytes())
    with out.open('xb') as f:f.write(packed(q))
    for k,v in q['groups'].items():
        print(k,len(v['names']),*[v[t]for t in ('pairs','fields','agreement','all_agreed_wrong','unique_right')])
