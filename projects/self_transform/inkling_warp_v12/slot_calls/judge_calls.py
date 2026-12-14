"""Offline scoring of a full, completed sweep. The files with emitted tokens stay local."""
import json,sys
from pathlib import Path
from tokenizers import Tokenizer
import audit_rank as audit
from slot_data import pin,need,digest,TK,rep
from slot_score import grade


def judge(source,inputs,reference,tokfile,destination):
    ix,plan,cases,_ = audit.development()
    need(digest(tokfile.read_bytes())==TK,'tokenizer')
    tok = Tokenizer.from_file(str(tokfile))
    require = audit.require
    public = audit.read(inputs)
    targets = audit.read(reference)
    require(pin(public)==ix['inputs'] and pin(targets)==ix['metadata'],'private files')
    require(audit.read(source/'closing.json')['full']==audit.ROOT,'incomplete session')
    from call_schedule import layout
    require(layout(tok,public)==plan,'retrieval or model prompts changed')
    for r in audit.RANKS:
        name = 'r'+str(r)
        audit.packet((source/(name+'.bin')).read_bytes(),r,audit.read(source/(name+'-fit.json'))['packet'])
    pending = {}
    for tag in audit.ARMS:
        meta = audit.read(source/(tag+'.json'))
        path = source/(tag+'.private')
        raw = path.read_bytes()
        outputs = audit.loads(raw)
        require(raw==rep(outputs).encode() and digest(raw)==meta['sha'],'token stream')
        require(set(outputs)==set(cases['dev']) and meta['name']==tag,'token partition')
        blocks = plan['requests']['examples' if tag=='examples' else 'base']
        for b,q in zip(blocks,meta['batches'],strict=True):
            block = {k:outputs[k] for k in b['keys']}
            require(pin(block)==q['output_ids'] and sum(map(len,block.values()))==q['emitted'],'wrong batch')
        g = grade(source,ix,targets,tok,tag)
        # That indicator belongs only to the outside generators.
        del g['outside_veto']
        require(audit.observations(g['results'],cases['dev'])==g['metrics'],'offline pass')
        for k,v in g['results'].items():
            require(pin(outputs[k])==v['id_hash'],'emission digest')
        pending[tag] = g
    destination.mkdir(exist_ok=False)
    for tag,g in pending.items():
        (destination/(tag+'-score.json')).write_text(json.dumps(g,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    if len(sys.argv)!=6:
        sys.exit('judge_calls.py SLOT_RANKS SLOT_INPUTS SLOT_JUDGE TOKENIZER NEW_DIRECTORY')
    judge(*map(Path,sys.argv[1:]))
