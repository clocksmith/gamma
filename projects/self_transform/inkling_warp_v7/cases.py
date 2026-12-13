import json
rule="Approve a store return if unopened within 30 days OR faulty within 90 days. Both limits are inclusive. Answer YES or NO."
pairs=[
('mug',18,34,False,False),('bag',68,103,True,True),
('lamp',14,14,None,False),('fan',49,49,True,None),
('kettle',24,31,False,False),('book',64,64,False,None),
('mirror',10,10,None,False),('pan',87,94,True,True),
('rug',30,36,False,False),('coat',42,42,True,None),
('clock',90,91,False,True),('box',27,27,None,False)]
data=[]
for i,(noun,d1,d2,opened,broken) in enumerate(pairs):
    group=[]
    for j,age in enumerate([d1,d2]):
        used=bool(j) if opened is None else opened
        fault=bool(j) if broken is None else broken
        text=f"My {noun} arrived {age} days ago. "+("I opened it." if used else "It is still sealed.")+(" It is faulty." if fault else " There is no defect.")+" Am I eligible?"
        label=((not used and age<=30) or (fault and age<=90))
        group.append(dict(pair=i+1,part='fit' if i<4 else 'dev',system=rule,text=text,gold='YES' if label else 'NO'))
    assert len(set(x['gold'] for x in group))==2
    data.extend(group[::(-1 if i%3==0 else 1)])
for text,gold in [('Is a week seven days?','YES'),('Is 13 times 3 equal to 36?','NO'),('Is the Pacific an ocean?','YES'),('Is a bicycle a fruit?','NO')]:
    data.append(dict(pair=0,part='retain',system='Answer YES or NO.',text=text,gold=gold))
for i,r in enumerate(data):r['id']=i
print(json.dumps(data,indent=1))
