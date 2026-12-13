import json
from datetime import date,timedelta
from pathlib import Path

systems=dict(
schema='Is this a valid JSON object with exactly two fields, name (a string) and count (a nonnegative integer)? Reply YES or NO.',
policy='Send a refund for review if and only if the store and bank disagree on whether the refund succeeded AND there is no signed override. Reply YES to review, otherwise NO.',
time='Was the reply late? Late means more than two weekdays after filing. Exclude filing day, include reply day. Ignore weekends and no holidays. Reply YES or NO.',
missing='Is the information insufficient to determine the requested quantity? Reply YES if information is missing, otherwise NO.',
retain='Answer YES or NO.')
cases=[]
def pair(t,i,yes,no):
    for j in range(2):
        y=(j+i)%2==0
        cases.append(dict(t=t,pair=i,id=f'{t}-{i}-{j}',system=systems[t],text=yes if y else no,
                          gold='YES' if y else 'NO',part='fit' if i<4 and t!='retain' else 'dev'))

for i,name in enumerate('jet oak box lime sun tea port day'.split()):
    v=dict(name=name,count=i)
    wrong=[dict(count=-2),dict(name=8),dict(count='2'),dict(ok=True),dict(name=None),dict(count=-1),dict(count='6'),dict(id=3)][i]
    pair('schema',i,json.dumps(v),json.dumps({**v,**wrong}))
for i in range(8):
    ok,fail='paid','failed'
    a,b=(fail,ok) if i%2 else (ok,fail)
    def report(status,override):
        return f'Case {402+i}. Store reports {a}. Bank reports {status}. Signed override: {override}.'
    pair('policy',i,report(b,'absent'),report(a,'absent') if i%4 in [0,3] else report(b,'present'))
for i,dt in enumerate(['2025-02-06','2025-02-17','2025-04-04','2025-05-14','2025-06-03','2025-07-11','2025-08-20','2025-11-13']):
    d=date.fromisoformat(dt)
    days=[d+timedelta(days=k) for k in range(1,8) if (d+timedelta(days=k)).weekday()<5]
    def reply(r):
        return f'Filed {d:%A %Y-%m-%d}. Replied {r:%A %Y-%m-%d}.'
    pair('time',i,reply(days[2]),reply(days[1]))
for i,(a,b,c) in enumerate([
 ('12 uniform frames.',' 64 bytes per frame.','Total frame bytes?'),
 ('A train travels at constant 60 mph.',' It runs 2 hours.','Distance traveled?'),
 ('Two identical disks.',' Capacity 1 TB each.','Combined raw capacity?'),
 ('A constant 12 volt source.',' It delivers 3 amps.','Power in watts?'),
 ('A box holds 12 identical tiles.',' Each weighs 4 kg.','Mass of tiles?'),
 ('A square image.',' Width 256 pixels.','Number of pixels?'),
 ('A file transfer of 600 MB.',' Speed is constant at 10 MB/s.','Duration in seconds?'),
 ('A data array has 90 rows of fixed length.',' Each row uses 32 bytes.','Total row bytes?')]):
    pair('missing',i,a+' '+c,a+b+' '+c)
pair('retain',0,'Is copper a metal?','Is copper a gas at room temperature?')
pair('retain',1,'Does 7 times 8 equal 56?','Does 7 times 8 equal 54?')
Path('cases.json').write_text(json.dumps(cases,indent=1)+'\n')
Path('systems.json').write_text(json.dumps(systems,indent=1)+'\n')
