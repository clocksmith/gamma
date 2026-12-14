"""No language execution. Apply the policy parser to four new developmental outputs."""
from pathlib import Path
import json,sys
from tokenizers import Tokenizer
from grade_policy import score
from policy_data import TK,digest,inputs
from read_cases import need

def grade(folder,file):
    need((folder/'closing.json').is_file() and digest(Path(file).read_bytes())==TK,'session')
    tok=Tokenizer.from_file(str(file))
    data,_,requests,stamp=inputs(tok)
    need(json.loads(Path('policies.json').read_bytes())==stamp,'prompts')
    for tag in ('B-revised','AB-revised-B','AB-revised-AB','AB-revised-BA'):
        result=score(folder,tag,tok,data,requests)
        path=folder/(tag+'-judged.json')
        raw=json.dumps(result,indent=1,sort_keys=True)+'\n'
        if path.is_file():need(path.read_text()==raw,'rescore')
        else:path.write_text(raw)
        print(tag,sum(r['correct'] for r in result.values()),len(result))


if __name__=='__main__':grade(Path(sys.argv[1]),Path(sys.argv[2]))
