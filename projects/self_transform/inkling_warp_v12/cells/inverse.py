"""Second pass. No targets, fitting arrays or base copy during installation and removal."""
from __future__ import annotations
import sys,time,json
from pathlib import Path
from cell_codec import read,Stack,SITES,SIZE,sha,anchors
from handoff import receive,need
from grouping import AXES
import os


def replay(path,source,rows):
    ref=json.loads(Path(source).read_bytes())
    pins={}
    images={}
    for v in rows:
        if v['kind']=='baseline':continue
        if v['kind']=='packets':
            pins.update(v['sha'])
        else:
            for label,r in v['answers'].items():
                images.setdefault('-'.join((v['family'],v['axis'],label)),{})[v['site']]=r
    need(len(pins)==50 and len(images)==48,'membership')
    payloads={}
    for k,v in pins.items():
        b=(path/(k+'.bin')).read_bytes()
        need(len(b)==SIZE and sha(b).hex()==v,'file digest')
        if k in images:
            need(all(s.site in SITES and sha(s.wire()).hex()==images[k][s.site]['sha'] for s in read(b)),'part')
            payloads[k]=b
    weights=receive(sys.stdin.buffer,ref)
    root=ref['sha']
    service=Stack(weights,os.environ['CWORK'],root)
    direct={():root}
    events=[]
    def transition(labels,register=False):
        audit=service.move([payloads[k] for k in labels])
        digests={k:sha(memoryview(v).cast('B')).hex() for k,v in weights.items()}
        events.append(dict(keys=list(labels),hashes=digests,**audit))
        if len(labels)==1:
            for k,v in digests.items():
                target=images[labels[0]][k]
                need(v==target['image'],'independent reference')
        if register:
            need(labels not in direct and audit['sha']!=root,'direct registration')
            direct[labels]=audit['sha']
        else:need(audit['sha']==direct[labels],'does not match direct application')
    for axis in AXES:
        for k in sorted(payloads):
            if k.split('-')[1]!=axis:continue
            transition((k,),True)
            transition(())
        a,b,c='teacher-'+axis+'-both','rank4-'+axis+'-both','teacher-'+axis+'-real'
        transition((b,c),True)
        transition(())
        transition((a,b),True)
        transition((a,b,c),True)
        transition((b,c))
        need(events[-1]['ops']==5,'conjugation')
        transition((c,))
        need(events[-1]['ops']==3,'peel')
        transition(())
    need(anchors(weights)==root and len(events)==124,'loop')
    return dict(root=root,events=events,count=len(events),resident=3*2304*3072*4)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    rows=[json.loads(q) for q in (folder/'fit.jsonl').read_text().splitlines()]
    print(json.dumps(replay(folder/'results',sys.argv[2],rows),sort_keys=True,separators=(',',':')))
