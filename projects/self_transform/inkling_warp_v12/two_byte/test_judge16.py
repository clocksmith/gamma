"""Exercise the private-file interface with fabricated answers and empty generations.
Run on the replay host with the public tokenizer. Never open a development label.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import defaultdict
import sys,hashlib
import judge16 as g


def save(p,obj):
    with p.open('xb') as f:f.write(g.pack(obj))


def exercise(dir,tok,layout):
    # No real input utterances, task labels or private results.
    fake='synthetic fixture'
    data=defaultdict(dict)
    work=[]
    for job in layout['jobs']:
        task=job['task']
        blocks=layout['schedule'][task][job['prompt']]
        b=blocks[job['group']]
        empty={k:[g.END] for k in b['keys']}
        data[task+'-'+job['arm']].update(empty)
        work.append(dict(job=job,work=dict(keys=b['keys'],inputs=b['stored'],output_ids=g.pin(empty))))
    meta={}
    for key,seq in data.items():
        save(dir/(key+'.private'),seq)
        meta[key]=dict(sha=g.pin(seq),count=len(seq),tokens=len(seq))
    save(dir/'work.json',work)
    save(dir/'outputs.json',meta)
    save(dir/'opening.json',dict(scope=dict(full=fake)))
    save(dir/'closing.json',dict(outputs=g.pin(meta),inputs=g.pin(layout),stamp=dict(full=fake)))
    call=dict(dev=[dict(case=k,action='invented',args=[['a','b']],target='invented|a=b') for k in data['M-base']])
    save(dir/'mock-calls',call)
    save(dir/'mock-index',dict(metadata=g.pin(call)))
    lang=dir/'speech_tasks'
    lang.mkdir()
    g.HERE=dir/'two_byte'
    g.HERE.mkdir()
    save(g.HERE/'requests.json',layout)
    for j,tag in [('P','phones'),('T','tags')]:
        records=dict(dev=[dict(case=k,target='A B') for k in data[j+'-base']])
        save(lang/(tag+'-judge.json'),records)
        save(lang/(tag+'-index.json'),dict(audit=g.pin(records),tokenizer=hashlib.sha256(tok.read_bytes()).hexdigest()))
    def run(s):g.assess(dir,dir/'mock-index',dir/'mock-calls',lang,tok,dir/s)
    run('graded')
    audit=g.read(dir/'graded')
    g.need(set(audit)==set(data) and sum(map(len,audit.values()))==1488,'coverage')
    g.need(all(r['ended'] and not r['correct'] for block in audit.values() for r in block.values()),'answer accepted')
    record=dir/'P-fixed.private'
    initial=record.read_bytes()
    record.write_bytes(initial+b' ')
    try:run('bad')
    except ValueError:pass
    else:raise AssertionError('noncanonical data accepted')
    bad=g.read(record)
    bad.pop(next(iter(bad)))
    record.write_bytes(g.pack(bad))
    try:run('bad')
    except ValueError:pass
    else:raise AssertionError('omission accepted')


if __name__=='__main__':
    fixed=g.read(g.HERE/'requests.json')
    with TemporaryDirectory() as t:exercise(Path(t),Path(sys.argv[1]).resolve(),fixed)
    print('Synthetic audit refused 1488 empty completions, excess bytes and one missing sequence.')
