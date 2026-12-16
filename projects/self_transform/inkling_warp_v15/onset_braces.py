"""Post hoc formatting control. No model or grader changes. Only the known open panel."""
from pathlib import Path
import json
import re
import sys
from recount import RAW, ST14, digest, read, require

RULE = re.compile(r'(?m)^([ \t]*if[ \t]*\([^()\n]*\))[ \t]+(return[ \t]+[^;{}\n]+;)[ \t]*$')


def evaluate(prediction_file, data):
    from hashlib import sha256
    sys.path.insert(0, str(ST14))
    from score import evaluate as score_program, language, score, validate
    inputs=[data/'dev-prompts.json',data/'dev-keys.json',prediction_file]
    before=read(RAW/'onset01_header.score.json')
    require(digest(prediction_file)==before['sha256']['predictions'],'header source')
    require(score(inputs)==before,'source score')
    prompts,keys,outputs=map(read,inputs)
    validate(prompts,keys,outputs)
    sem,_=language()
    results={}
    for p in prompts:
        k=p['id']
        q=outputs[k]
        fixed,n=RULE.subn(r'\1 { \2 }',q['text'])
        valid,count=score_program(sem,p['name'],fixed,keys[k]) if q['ended'] else (False,0)
        if not n:
            require(count==before['items'][k]['native_grid'],'unchanged')
        results[k]=dict(braces=n,syntax=valid,correct=count,
                        digest=sha256(fixed.encode()).hexdigest())
    print(json.dumps(dict(source=before['sha256']['predictions'],items=results),sort_keys=True))


def report():
    src=read(RAW/'onset01_header.score.json')
    fixed=read(RAW/'onset01_braces.json')
    require(src['sha256']['predictions']==fixed['source'] and src['items'].keys()==fixed['items'].keys(),'cases')
    wins=losses=total=0
    print('# Post hoc brace insertion on the header control')
    print('\n| Function changed or missed | Branches wrapped | Original grid | After wrapping |')
    print('|---|---:|---:|---:|')
    for name,x in sorted(fixed['items'].items()):
        q=src['items'][name]
        require(0<=x['correct']<=324 and (x['syntax'] or not x['correct']),'score')
        if not x['braces']:
            require((q['sha_text'],q['native_grid'])==(x['digest'],x['correct']),'unchanged')
        if x['braces'] or x['correct']<324:
            print(f"| {name} | {x['braces']} | {q['native_grid']}/324 | {x['correct']}/324 |")
        passed=x['correct']==324
        total+=passed
        wins+=passed and not q['pass_native']
        losses+=q['pass_native'] and not passed
    print(f"\nAfter formatting {total}/16. Gains {wins}, losses {losses}. No new generation.")


if __name__=='__main__':
    if len(sys.argv)==1:report()
    else:evaluate(*map(Path,sys.argv[1:]))
