"""Score local integer IDs into small receipts, never loading a teacher or executing text."""
import sys,json
from pathlib import Path
from read_cases import pin,need
from lang_inputs import panel,records,LIMIT,STOP
from semantics import grade,parsed


def inspect(dest,run,tokenizer,public,partial=False):
    from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(tokenizer))
    prompts,meta=panel(tok,public)
    need(meta==json.loads(Path('cases_lang.json').read_bytes()),'prompt')
    ref={r['id']:parsed(r['completion']) for r in records(public)}
    for name,rows in prompts.items():
        order=sorted(rows,key=lambda k:(len(rows[k]),k))
        for arm in ('base',name):
            all_results={}
            for i in (0,8):
                prefix=arm+'-'+name+'-'+str(i)
                local=run/(prefix+'.private')
                saved=run/(prefix+'.json')
                if partial and not saved.exists():continue
                raw=json.loads(local.read_bytes())
                info=json.loads(saved.read_bytes())
                need(set(raw)==set(order[i:i+8])==set(info['items']),'membership')
                issues={}
                for k,seq in raw.items():
                    need(1<=len(seq)<=LIMIT[name] and all(type(x)==int and 0<=x<200058 for x in seq)
                         and STOP not in seq[:-1],'valid positions')
                    end=seq[-1]==STOP
                    need(end or len(seq)==LIMIT[name],'truncated')
                    shape=dict(prefix=meta[k]['length'],pin=meta[k]['sha'],count=len(seq),ended=end,sha=pin(seq))
                    need(shape==info['items'][k],'input or output drift')
                    content=tok.decode(seq[:-1] if end else seq,skip_special_tokens=False)
                    issues[k]=grade(k,content,end,ref.get(k))
                all_results.update(issues)
                if dest is not None:
                    out=dest/(prefix+'-outcome.json')
                    blob=json.dumps(issues,sort_keys=True,indent=1,allow_nan=False)+'\n'
                    if out.exists():need(out.read_text()==blob,'outcome changed')
                    else:out.write_text(blob)
            if all_results:
                print(name,arm,len(all_results),'parsed',sum(r['raw']['grammar'] for r in all_results.values()),
                      'raw',sum(r['pass_raw'] for r in all_results.values()),
                      'normalized',sum(r['pass_normalized'] for r in all_results.values()),
                      'ended',sum(r['ended'] for r in all_results.values()))


if __name__=='__main__':
    mode,run,tok,public=sys.argv[1:]
    need(mode in ('--progress','--score'),'mode')
    inspect(None if mode=='--progress' else Path(run),Path(run),tok,public,mode=='--progress')
