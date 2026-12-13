"""Independent fits on the training split, locked readouts and live BF16 edits on one CPU model."""
import gc
import json
from pathlib import Path
import time

import torch as t

import controls
import extract
from bitcode import IDS,digest_tensor,expanded,reference,selected_sha,toggle
from choose import fit
from learn import capped
from panel import digest,load,sentences
from switches import exercise


def write(obj,path):
    with path.open('x') as f:
        json.dump(obj,f,sort_keys=True,allow_nan=False,indent=1)
        f.write('\n')


def loaded(path):
    return json.loads(Path(path).read_text())


def score_head(h,head):
    # This copy is per-call FP32 compute workspace and expires before the next switch.
    return capped(h@head[IDS].float().T)


def unrestricted(h,head):
    # Do not stand in a YES/NO mask for an unrelated full-vocabulary retention check.
    chunks=[]
    for chunk in head.split(4096):
        chunks.append(capped(h@chunk.float().T))
    return t.cat(chunks,1)


def other(logits):
    yes,no=146946,145914
    gold=loaded('retain.json')
    binary=[yes if q['gold']=='YES' else no for q in gold]
    choice=logits.argmax(1).tolist()
    return dict(tokens=choice,correct=sum(a==b for a,b in zip(choice,binary,strict=True)),
                required=binary,sha=digest_tensor(logits))


def time_single(fn,h):
    # Time the single-request scoring part separately. This excludes the shared forward.
    start=time.perf_counter_ns()
    predicted=[]
    for j in range(len(h)):
        scores=fn(h[j:j+1])
        predicted.append(int(scores.argmax(1)))
    return time.perf_counter_ns()-start,predicted


def evaluate(head,h,text,ret,root,arms,locked,out,emit):
    original=selected_sha(head)
    base_ret=unrestricted(ret,head)
    initial=other(base_ret)
    emit('unrestricted',**initial)
    timings={}
    predictions={}
    for name in arms:
        if selected_sha(head)!=original:
            raise RuntimeError('wrong initial state')
        mark=time.perf_counter_ns()
        if name!='base':
            payload=(out/(name+'.bin')).read_bytes()
            choice=locked['records'][name][locked['chosen'][name]]
            if digest(payload)!=choice['sha256'] or len(payload)!=choice['bytes']:
                raise ValueError('changed selection')
        else:
            payload=b''
        get_ns=time.perf_counter_ns()-mark
        start=time.perf_counter_ns()
        active=payload[:4]==b'BF01'
        inc=inv=None
        storage=0
        record=dict(arm=name,payload_bytes=len(payload),load_ns=get_ns)
        if active:
            end_sha=reference(head,root,payload)
            record['reference_ns']=time.perf_counter_ns()-start
            start=time.perf_counter_ns()
            inc=toggle(head,root,payload,original,end_sha)
            record['apply']=inc
        if name=='base' or active:
            fn=lambda z:score_head(z,head)
        elif name=='tfidf':
            fn=controls.load_text(payload)
            storage=None
        else:
            # All controls run on the original live readout. No retained clean rows
            # across changes. Full-head tensor is shared across these arms.
            fn,storage=controls.load_model(root,payload,head[IDS].float())
        record['prepare_ns']=time.perf_counter_ns()-start
        query=text if name=='tfidf' else h
        start=time.perf_counter_ns()
        values=fn(query)
        record['batch_ns']=time.perf_counter_ns()-start
        if values.shape!=(len(h),64) or not t.isfinite(values).all():
            raise ArithmeticError('readout')
        predictions[name]=values.argmax(1).tolist()
        single,alt=time_single(fn,query)
        record.update(score_sha=digest_tensor(values),decoded_task_bytes=storage,
                      single_total_ns=single,single_changes=sum(a!=b for a,b in zip(alt,predictions[name],strict=True)))
        if active:
            retention=other(unrestricted(ret,head))
        elif payload[:4]==b'LR01':
            # Broadcast exactly this resident adapter to the same 64 rows.
            all_logits=base_ret.clone()
            all_logits[:,IDS]=fn(ret)
            retention=other(all_logits)
            del all_logits
        elif name=='base':
            retention=initial
        else:
            retention=None
        if retention is not None:
            retention['changed']=sum(a!=b for a,b in zip(initial['tokens'],retention['tokens'],strict=True))
            record['retention']=retention
        del fn
        if active:
            inv=toggle(head,root,payload,end_sha,original)
            record['undo']=inv
            # Ensure the destructive route and an activation-only implementation agree.
            # This is an equivalence check, not a second independent specialist.
            w=head[IDS].float()
            out_of_place=capped(h@t.where(expanded(root,payload),-w,w).T)
            assert t.equal(values,out_of_place)
            del w,out_of_place
        emit('readout',arm=name,prediction_sha=digest(bytes(predictions[name])),
             bytes=len(payload),changed=retention['changed'] if retention is not None else None)
        timings[name]=record
    if selected_sha(head)!=original or digest_tensor(head)!=root:
        raise RuntimeError('post-competition head')
    return predictions,timings,initial


def main():
    t.set_grad_enabled(False)
    t.manual_seed(485)
    start=time.monotonic()
    tables,panel=load('corpus')
    if loaded('panel.json')!=panel:
        raise RuntimeError('panel changed')
    arms=loaded('roster.json')['arms']
    model,tok,Paths,emit,root=extract.ready()
    head=model.d['lm_head.weight']
    out=Path('runs')
    out.mkdir()
    def features(part,repeat=False):
        return extract.extract(model,tok,Paths,tables,panel,part,emit,repeat)
    def train_inputs(part):
        return (features(part),t.tensor([x[1] for x in panel[part]]),sentences(tables,panel,part))

    train=train_inputs('fit')
    extract.parity(model,tok,Paths,tables,panel,train[0],emit)
    tune=train_inputs('select')
    lock=fit(out,root,head[IDS].float(),train,tune,arms,emit)
    del train,tune
    gc.collect()
    if digest_tensor(head)!=root or lock!=loaded(out/'locked.json'):
        raise RuntimeError('changing base or model choices')
    ret=features('retain')
    h=features('assess')
    # No assessment score feedback until after the final in-memory restore.
    predictions,times,initial=evaluate(head,h,sentences(tables,panel,'assess'),ret,root,arms,lock,out,emit)
    write(times,out/'timings.json')
    packet=(out/'BF01.bin').read_bytes()
    transitions=exercise(head,root,packet,emit)
    write(transitions,out/'transitions.json')
    # Repeat the entire retention forward from new prefix states. Compare full logits.
    reset=features('retain',True)
    final=other(unrestricted(reset,head))
    if not (t.equal(ret,reset) and final['sha']==initial['sha'] and digest_tensor(head)==root):
        raise AssertionError('final full-head parity')
    # Exercise ONE warm installed state on a freshly run set of assessment inputs.
    # Match both complete logits and winning indices with cached features.
    base=selected_sha(head)
    target=reference(head,root,packet)
    add=toggle(head,root,packet,base,target)
    t0=time.monotonic()
    repeat=features('assess',True)
    response=score_head(repeat,head)
    full_s=time.monotonic()-t0
    inv=toggle(head,root,packet,target,base)
    if (not t.equal(repeat,h) or digest_tensor(response)!=times['BF01']['score_sha']
            or response.argmax(1).tolist()!=predictions['BF01'] or digest_tensor(head)!=root):
        raise AssertionError('live forward or final restore')
    emit('live_replay',installed_s=full_s,add=add,undo=inv,sha=digest_tensor(response),all_rows=root)
    with (out/'predictions.jsonl').open('x') as f:
        for name in arms:
            print(json.dumps(dict(arm=name,indices=[x[0] for x in panel['assess']],
                                  predicted=predictions[name]),separators=(',',':')),file=f)
    emit('finished',seconds=time.monotonic()-start,root=root,retention_sha=final['sha'])


if __name__=='__main__':
    main()
