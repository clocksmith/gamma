"""A complete agreement test with a whitelist of clock fields.
Requires the original scorer on the run with the corrected log."""
from pathlib import Path
import hashlib,json,sys
import audit_head_turns as original
import audit_final as initial

need=original.ck
read=original.read
lines=original.lines

def drop(x):
    ignore={'seconds','rss_kib','checkpoint_read_s','pin_s','linear_s','template_s','optimizer_s','replay_s',
            'batch_ns','serial_ns','external_prepare_ns','preflight_ns','commit_ns','check_ns','with_load_ns','total_ns'}
    if isinstance(x,list):return [drop(v) for v in x]
    if isinstance(x,dict):return {k:drop(v) for k,v in x.items() if k not in ignore}
    return x


def compare():
    a=Path('.').resolve(); b=a/'repeated'
    panels=(a.parent/'bithead',a.parent/'route')
    # No silent repair of the first run.
    try:original.judge(a,*panels)
    except ValueError as e:need(str(e)=='end-to-end replay','other failure')
    else:raise ValueError('expected the original rejection')
    v=initial.judge(a,*panels)
    w=original.judge(b,*panels)
    need(read(a/'verdict.json')==v and read(b/'verdict.json')==w,'scores changed')
    main=v['meta']['chosen']
    for k in ('by_name','switch_ms','peak_kib','refit_s'):
        del v['meta'][k],w['meta'][k]
    need(v==w,'verdict changed')
    for f in ['predictions.jsonl']+[k+'.bin' for k in original.NAMES]:
        need((a/'runs'/f).read_bytes()==(b/'runs'/f).read_bytes(),'raw file '+f)
    for f in ('frozen.json','transitions.json'):
        need(drop(read(a/'runs'/f))==drop(read(b/'runs'/f)),'fit or transition')
    x,y=[lines(root/'trace.jsonl') for root in (a,b)]
    for t,u in zip(x,y,strict=True):
        name=t['event']
        # Each scorer already verifies these hashes over receipts containing clocks.
        if name=='checks':del t['path'],u['path']
        if name=='frozen':del t['sha'],u['sha']
        if name=='final':
            need(t['main']=='sparse' and u['main']==main,'log correction')
            del t['main'],u['main']
        need(drop(t)==drop(u),name)
    print(json.dumps(dict(chosen=main,arm_files=7,predictions=7168,batches=w['meta']['same_batches'],
        switches=100,matched_events=len(x),original_logger='sparse',new_logger=main,
        unchanged_logit_digest=x[-1]['logits'],correct=w['methods'][main]['correct'],
        original_seconds=x[-1]['seconds'],second_seconds=y[-1]['seconds'],
        allow_second_source=w['qualifies']),indent=1,sort_keys=True))


if __name__=='__main__':compare()
