"""Replay the grammar on an unmodified policy stream, also under external edits."""
from contextlib import nullcontext
from pathlib import Path
from time import perf_counter as now
import json
import sys

from mask import emit,runtime,attach,Resident,check,sha
from programs import bind,unpack as attention
from desks import DESKS,METHODS
from desk_serve import INPUTS,load,predict
from call_head import decoder,MODES,unpack
from call_language import Language
from smallfit import ceiling

STUDIES={'usual':[*METHODS,'shared'],'terminal':list(MODES)}


def prepared(style,source,folder,out,manifest):
    runtime('st15_grammar_'+style,'desks.json:fit-catalog-schema,dev-inputs,retain')
    begin=now()
    tasks=load(source)
    s=Resident(attach())
    language=Language(s.tok,tasks)
    policies=STUDIES[style]
    book=json.loads(manifest.read_bytes())
    emit(event='input',style=style,manifest=sha(manifest.read_bytes()),schema=sha(language.schema),
         input=INPUTS,policies=policies)
    for i,d in enumerate(DESKS):
        for j in range(len(policies)):
            rule=policies[(i+j)%len(policies)]
            arm=d+'_'+rule
            start=now()
            state=None
            context=nullcontext()
            profile=None
            active=0
            if rule not in METHODS:
                b=(folder/(rule+'.bin')).read_bytes()
                profile=sha(b)
                check(profile==book[rule],'selection')
                if rule in MODES:
                    state=unpack(language.schema,rule,b)
                    active=sum(x.nbytes for x in state)
                else:
                    q=attention(b,'attention',3)
                    active=sum({x.data_ptr():x.nbytes for row in q.values() for x in row}.values())
                    context=bind(s,'attention',q)
            with context,decoder(s,language,d,state):
                emit(event='attached',arm=arm,packet=profile,bytes=active,seconds=now()-start)
                emit(event='active',arm=arm,**s.facts())
                mode=rule if rule in METHODS else 'catalog'
                predict(s,tasks[d]['dev'][mode],arm,out)
                done=now()
            if rule=='shared':del q
            del state,context
            clear=now()
            s.verify(arm,full=(j==len(policies)-1))
            emit(event='closed',arm=arm,undo_s=clear-done,verify_s=now()-clear,peak_kib=ceiling())
            check(now()-begin<150*60,'time')
    emit(event='complete',seconds=now()-begin,peak_kib=ceiling())


if __name__=='__main__':
    prepared(sys.argv[1],*[Path(f).resolve() for f in sys.argv[2:]])
