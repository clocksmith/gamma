"""Use the same grammar and closed decoder as the previously graded teacher."""
from pathlib import Path
import json,sys
from policy_data import TK,inputs,digest
from grade_policy import score
from read_cases import need


def grade(folder,file):
    from tokenizers import Tokenizer
    need(digest(Path(file).read_bytes())==TK,'tokenizer')
    tok=Tokenizer.from_file(str(file))
    data,_,requests,cols=inputs(tok)
    need(json.loads(Path('policies.json').read_bytes())==cols,'requests')
    need((folder/'closing.json').exists(),'wait for all adapters')
    rows=[]
    for line in folder.parent.joinpath('enacted-log.jsonl').read_text().splitlines():
        e=json.loads(line)
        if e['event']=='generated':rows.append(e['arm'])
    need(rows and len(rows)==len(set(rows)) and e['event']=='closed','outputs')
    for arm in rows:
        values=score(folder,arm,tok,data,requests)
        target=folder/(arm+'-judged.json')
        payload=json.dumps(values,indent=1,sort_keys=True)+'\n'
        if target.exists():need(target.read_text()==payload,'grade')
        else:target.write_text(payload)
        print(arm,sum(v['correct'] for v in values.values()),len(values))


if __name__=='__main__':grade(Path(sys.argv[1]),Path(sys.argv[2]))
