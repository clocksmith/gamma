"""All three arms use the same loaded checkpoint, IDs, passage and one-step scalar readout."""
import gc,json,time,os
from pathlib import Path
from schedule import schedule,GROUPS,SITES
from batches import WEIGHT,message,PIN
from serving import Serving,forward_class,now
from lattice import need,sha

def read(key):return json.loads(Path(key).read_text())

def main():
    from run import initialize,emit,root,tokenizer,Paths,model,t
    t.set_grad_enabled(False)
    begin=time.monotonic()
    schedule0=schedule()
    need(json.loads(json.dumps(schedule0))==read('schedule.json'),'schedule')
    need(sha((root/'tokenizer.json').read_bytes())==PIN and t.get_num_threads()==6,'runtime')
    pins=read('receipts/pins.json')
    where=Path('receipts')
    inputs=Path('reference')
    keep=read('retain.json')
    panels=read('panels.json')
    def sample(e):
        key=e['query']
        if key=='keep':return keep[e['record']],'Answer the factual question.'
        panel=panels[GROUPS[key]]
        return panel['val'][e['record']],panel['rule']
    def path(e):
        start=now()
        record,rule=sample(e)
        ids=tokenizer.encode(message(rule,record['text'])).ids
        need(len(ids)<=512,'context')
        p=Paths([ids])
        return p,dict(uid=record['id'],tokens=len(ids),prepare_ns=now()-start)
    m=initialize()
    m.__class__=forward_class(model)
    s=Serving(m,pins,'tile.so')
    warm=now()
    sentinel=Paths([tokenizer.encode(message('Answer the factual question.',keep[-1]['text'])).ids])
    orig=s.margin(sentinel)
    emit('ready',base=s.audit(''),first=orig,seconds=time.monotonic()-begin,warm_ns=now()-warm,
         codes=sum(x.nbytes for x in s.q.values()),scales=sum(x.nbytes for x in s.scale.values()),tile=s.scratch.nbytes)
    for b in schedule0:
        for mode in b['arms']:
            load=s.open(mode,where,inputs)
            emit('mode',block=b['block'],arm=mode,load_ns=load)
            for rec in b['events']:
                e=rec.copy()
                ch=s.switch(e['origin'],e['dest'])
                seq,meta=path(e)
                result=s.margin(seq)
                emit('call',block=b['block'],arm=mode,**e,**meta,**result,**ch)
                need(s.scratch.count_nonzero()==0,'scratch')
            s.close()
    end=s.margin(sentinel)
    need(orig['margin']==end['margin'],'sentinel changed')
    emit('end',base=s.audit(''),last=end,seconds=time.monotonic()-begin)
if __name__=='__main__':main()
