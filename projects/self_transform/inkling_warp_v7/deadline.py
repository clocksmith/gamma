"""An SLA counts only business days, beginning on the day after receipt."""
import json
import datetime as dt
r='Flag a late reply. It is late if MORE THAN two weekdays elapsed after filing, including the reply day. Ignore weekends. No holidays. Reply YES or NO.'
data=[]
# Fresh filing dates and response gaps. Include weekend filing and replies.
for i,(start,extra) in enumerate([(0,0),(3,0),(4,0),(5,0),(1,0),(2,0),(6,0),(3,0),(4,0),(5,0),(2,1),(4,1)]):
    d=dt.date(2025,1,6)+dt.timedelta(days=14*i+start)
    work=lambda n:sum((d+dt.timedelta(days=t)).weekday()<5 for t in range(1,n+1))
    due=next(n for n in range(1,9) if work(n)==3)
    for gap in [due-1-extra,due+extra][::(-1 if i%3 else 1)]:
        reply=d+dt.timedelta(days=gap)
        data.append(dict(id=len(data),pair=i+1,part='fit' if i<4 else 'dev',system=r,text=f"Filed {d:%A %Y-%m-%d}. Replied {reply:%A %Y-%m-%d}. Late?",gold='YES' if work(gap)>2 else 'NO'))
data+=json.load(open('cases.json'))[-4:]
print(json.dumps(data,indent=1))
