"""One resident model and a closed comparison on eight new development functions."""
import sys,os,time,json,gc,hashlib
from pathlib import Path
import torch as t
import peft_session as ps
import measure
from corpus import TK,digest
import group_ops as op
import stream12
import learn_seq as session
from learn_seq import event,NOW
from functions_data import supports
from read_cases import need,pin

ROOT=Path('functions-run')


def controls():
    base=Path('languages-run')
    def load(k):return json.loads((base/k).read_bytes())
    outcome=json.loads(Path('language-qualification.json').read_bytes())
    need(outcome['hemlang']['admit'],'public admission')
    return load('exit.json'),load('hemlang-retain.json')['info']['sha']


def run():
    from run import model,root,initialize,tokenizer
    need(sys.argv[1:]==['--functions'] and t.get_num_threads()==6,'explicit')
    need(digest((root/'tokenizer.json').read_bytes())==TK and
         digest((root/'manifest.json').read_bytes())==op.PIN.hex(),'base')
    rows,requests,meta=supports(tokenizer)
    need(meta==json.loads(Path('functions.json').read_bytes()),'supports')
    ref,wide=controls()
    touched=measure.keep(tokenizer)
    t.set_grad_enabled(False)
    start=NOW()
    m=initialize()
    rt=session.setup(m,model,os.environ['LIFT'])
    serve=stream12.Run(m,model,rt)
    ready=NOW()
    full=session.stamp(m)
    need(full==ref['anchor']['whole'] and rt.root=='bc571fffd7e9061347c136e88631b428aff60dd37b9eb4cb25852aac5f4724cc','reference')
    original=serve.facts(touched)
    need(original['sha']==ref['original'],'ordinary replay')
    baseline=serve.parity(touched)
    ps.record(ROOT/'opening.json',dict(load=ready-start,setup=NOW()-start,full=full,root=rt.root,
                torch=t.__version__,threads=t.get_num_threads(),facts=original,parity=baseline))
    event('open',sha=full,seconds=NOW()-start)
    # Freeze every packet before **any** target-development call.
    session.fit_all(m,rt,rows,ROOT)
    gc.collect()
    event('training-complete',elapsed=NOW()-start)
    for label in ('base','syntax','shots','teacher',*session.ARMS,*session.DROP):
        session.stable(m,rt)
        if label in session.ARMS and (ROOT/(label+'-failed.json')).exists():continue
        if label in session.DROP and (ROOT/'sibling-failed.json').exists():continue
        start_arm=NOW()
        action={}
        hooks=()
        cold={}
        if label=='teacher':
            cold=serve.attach_public('hemlang')
        elif label not in requests:
            packet=(ROOT/(label+'.bin')).read_bytes()
            hooks,action=session.serve_packet(rt,label,packet)
        try:
            facts=serve.facts(touched,hooks) if label not in requests else original
            if label=='teacher':need(facts['sha']==wide,'whole teacher')
            parity=serve.parity(touched,hooks) if label not in requests else baseline
            ids,work=serve.generate(requests.get(label,requests['base']),hooks)
            # Store inert token IDs on this machine only.
            ps.record(ROOT/(label+'.private'),ids)
        finally:
            serve.release()
            hooks=()
            action.update(session.remove(rt))
        session.stable(m,rt)
        result=dict(arm=label,facts=facts,parity=parity,action=action,cold=cold,work=work,
                    elapsed_s=NOW()-start_arm,root=rt.sha)
        ps.record(ROOT/(label+'.json'),result)
        event('generated',arm=label,s=result['elapsed_s'],n=work['emitted'],tokens=work['prefix'],return_sha=rt.sha)
    leave=serve.facts(touched)
    whole=session.stamp(m)
    need(whole==full and original['sha']==leave['sha'] and op.anchors(rt.matrices)==rt.root,'return')
    final=dict(root=rt.root,whole=whole,elapsed_s=NOW()-start,facts=leave,peak=ps.peak())
    ps.record(ROOT/'closing.json',final)
    event('close',s=final['elapsed_s'],whole=whole)


if __name__=='__main__':run()
