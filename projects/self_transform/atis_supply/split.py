"""python3 split.py atis.json TRAIN.json DEV.json: question-split train and dev only; test is dropped unread."""
import json,sys
rows=json.load(open(sys.argv[1]))
def part(name):
    out=[]
    for i,q in enumerate(rows):
        s=[x for x in q['sentences'] if x['question-split']==name]
        if s: out.append({'group':i,'sentences':s,'sql':q['sql'],'variables':q['variables']})
    return out
for name,path in(('train',sys.argv[2]),('dev',sys.argv[3])): json.dump(part(name),open(path,'w'))
