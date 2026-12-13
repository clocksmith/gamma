"""Recompute development coverage before scoring. No model or evaluation answers."""
import json
from pathlib import Path
import judge

def rows(name):
    return json.loads(Path(name+'.json').read_text())

if __name__=='__main__':
    tables=judge.parse_prompts(rows('prompts'))
    ids,flags=set(),set()
    coverage={}
    for split,tasks,size in [('train',judge.SINGLES,8),('validation',judge.TASKS,16)]:
        data=rows(split)
        judge.validate_split(data,tables,split,tasks,size,ids,flags)
        for name,cases in data.items():
            fired=set()
            for r in cases:
                f=set(r['flags'].split())
                for k,clauses in tables[name].items():
                    i=next(i for i,(yes,no,_) in enumerate(clauses) if yes<=f and not no&f)
                    assert [k,i] in r['matches']
                    fired.add((k,i))
            coverage[split+'/'+name]=dict(cases=len(cases),clauses=len(fired))
    assert len(ids)==len(flags)==88
    print(json.dumps(coverage,indent=2))
