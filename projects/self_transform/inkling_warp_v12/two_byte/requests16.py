"""Lock all batching including the order of active arms and prompt-only controls."""
import json,sys,hashlib
from pathlib import Path
from time import perf_counter
from product import require
from functions_data import supports
from registry import LETTERS,path
from call_schedule import prompts
from schedule_jobs import groups
from build_jobs import TK

ARMS=('base','fused','library','embedded','index')
SUPPLEMENT={'H':('shots',),'M':('examples',),'P':('fixed','retrieved'),'T':('fixed','retrieved')}
COUNT={'H':8,'M':128,'P':48,'T':48}
CAP={k:(96 if k=='H' else 48) for k in LETTERS}
NAMES={'P':'phones','T':'tags'}


def read(x):return json.loads(Path(x).read_bytes())


def pack(z):return json.dumps(z,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()


def pin(z):return hashlib.sha256(pack(z)).hexdigest()


def layout(ids,blocks,horizon):
    checked=[]
    for group in blocks:
        keys=sorted(group,key=lambda k:(len(ids[k]),k))
        seq=[ids[k] for k in keys]
        require(0<len(keys)<=16 and 0<max(map(len,seq))+horizon<=1024,'batch')
        count=len({tuple(v[:j+1]) for v in seq for j in range(len(v))})
        require(0<count<=900,'attention')
        checked.append(dict(keys=keys,stored=pin(seq),prefix=sum(map(len,seq)),nodes=count))
    require(sorted(ids)==sorted(k for row in checked for k in row['keys']),'cover')
    return checked


def collect(tok):
    start=perf_counter()
    _,hem,meta=supports(tok)
    require(read('functions.json')==meta,'functions')
    queries={'H':{k:hem[k] for k in ('base','shots')}}
    schedule={'H':{k:layout(v,[list(v)],CAP['H']) for k,v in queries['H'].items()}}
    times={'H':perf_counter()-start}
    start=perf_counter()
    calls=read('slot_calls/slot-inputs.json')
    plan=read('slot_calls/schedule.json')
    queries['M'],demos=prompts(tok,calls)
    require(plan['demo_ids']==demos and pin(calls)==plan['inputs'],'call plan')
    schedule['M']=plan['requests']
    times['M']=perf_counter()-start
    for task,name in NAMES.items():
        start=perf_counter()
        voice=read('speech_tasks/'+name+'-inputs.json')
        queries[task],plan=groups(name,voice,tok)
        require(read('speech_tasks/'+name+'-schedule.json')==plan,'language input')
        schedule[task]=plan['requests']
        times[task]=perf_counter()-start
    for task in LETTERS:
        sets=schedule[task]
        require(set(sets)==set(queries[task])=={'base',*SUPPLEMENT[task]},'families')
        for arm,shards in sets.items():
            source=queries[task][arm]
            require(len(source)==COUNT[task] and set(source)==set(queries[task]['base']),'key')
            require(shards==layout(source,[r['keys'] for r in shards],CAP[task]),'group digest')
    return queries,sequence(schedule),times


def sequence(schedule):
    jobs=[]
    idx=0
    for j in range(max(len(schedule[k]['base']) for k in LETTERS)):
        for task in LETTERS:
            base=schedule[task]['base']
            if j>=len(base):continue
            a=idx%len(ARMS)
            for arm in ARMS[a:]+ARMS[:a]:
                jobs.append(dict(task=task,arm=arm,group=j,prompt='base',limit=CAP[task]))
            idx+=1
    for task in LETTERS:
        for arm in SUPPLEMENT[task]:
            for j in range(len(schedule[task][arm])):
                jobs.append(dict(task=task,arm=arm,group=j,prompt=arm,limit=CAP[task]))
    return dict(schedule=schedule,jobs=jobs,switches=path(),n=sum(COUNT.values()),
             requests=sum(len(schedule[j['task']][j['prompt']][j['group']]['keys']) for j in jobs))


if __name__=='__main__':
    from tokenizers import Tokenizer
    file=Path(sys.argv[1])
    require(hashlib.sha256(file.read_bytes()).hexdigest()==TK,'tokenizer')
    _,out,_=collect(Tokenizer.from_file(str(file)))
    print(json.dumps(out,sort_keys=True,separators=(',',':')))
