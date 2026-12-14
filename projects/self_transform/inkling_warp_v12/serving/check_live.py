"""Fixture scores and clocks exercise both possible admission branches and negative controls."""
from __future__ import annotations
import unittest,sys,json,tempfile
from pathlib import Path
from copy import deepcopy
from judge_live import assess,sha,read,ms,PATH,schedule
from order12 import stream,COMMANDS,mapping,requests

SRC=Path('manifest12.json')


def emit(path,record):
    Path(path).write_text(json.dumps(record))


def fake(root,assets,skills):
    d=read(SRC)
    emit(assets/'manifest12.json',d)
    rows=d['parts']['dev']
    base=assets/'trained'
    trial=assets/'lift-split'/'split'
    base.mkdir()
    trial.mkdir(parents=True)
    tree={k:dict(sha='root'+k,digest=sha(k.encode()),ids=[]) for k in COMMANDS}
    menu={}
    for arm,size in zip(('paired','float','byte'),(30012,258096,32352)):
        entries=[]
        files=[]
        tags=['-'.join(z) for z in mapping(skills)] if arm=='paired' else [arm+'-'+role for role in skills]
        for tag in tags:
            payload=tag.encode().ljust(size-32,b'.')
            payload+=bytes.fromhex(sha(payload))
            where=trial if arm=='paired' else base
            (where/(tag+'.bin')).write_bytes(payload)
            entries.append(dict(sha=sha(payload),size=len(payload),name=tag+'.bin'))
        live={'paired':30012,'float':258048,'byte':129024}[arm]
        menu[arm]=dict(prep_ns=50000,files=entries,live_bytes=len(tags)*live)
        if arm=='paired':menu[arm]['labels']=dict(zip('AB',tags))
    label=menu['paired']['labels']
    ids=[q['index'] for q in rows]
    dev=dict(ids=ids,sha='start',scores=[[1.,-2.,0.,0.] for _ in ids])
    emit(base/'base.json',dict(dev=dev))
    for cmd,z in tree.items():
        z['ids']=[menu['paired']['files']['AB'.index(c)]['sha'] for c in cmd]
        if len(cmd)==1:
            emit(trial/(label[cmd]+'.json'),dict(dev=dev,sha=z['sha']))
        if len(cmd)==2 and len(skills)==2:
            emit(trial/('both-'+('joint' if cmd=='AB' else 'reverse')+'.json'),dict(dev=dev,sha=z['sha']))
    for arm in ('float','byte'):
        for part in [*skills,'joint']:emit(base/(arm+'-'+part+'.json'),dict(dev=dev))
    emit(root/'prepared.json',dict(base='trained',trial='lift-split/split',roster=menu,root='root',admitted=skills,
        model_bytes=84934656,tree_bytes=13824,match_bytes=160,id_bytes=192,targets=dict(mapping=tree)))
    emit(root/'start.json',dict(root='root',probe=dict(sha='check'),verified_prefix='check',replay='start'))
    emit(root/'final.json',dict(sha='root',logit_sha='check'))
    length={q['index']:q['length'] for q in rows}
    steps=[]
    for i,arm,cmds in stream(rows):
        prev=''
        task=[]
        for k,j in cmds:
            m=dict(digest=tree[k]['digest'],stack=len(prev),next=len(k),total_ns=1000000,prepare_ns=10,
                input_ns=1,preflight_ns=1,write_and_leaf_ns=999800,static=True,encoded=len(k)*30012,
                params=30024*(3 if len(prev)>1 else 1)) if arm=='paired' else None
            cost=dict(model_s=.1,head_s=.05,paths_s=.001,num=1,context=length[j],nodes=length[j],sha=sha(b'model'))
            task.append(dict(index=j,prev=prev,command=k,movement=m,dispatch_ns=1100000,
                total_ns=200000000 if arm!='paired' else 160000000,
                logits=[1.,-2.,0.,0.],winner=32,cost=cost,uses=PATH))
            prev=k
        steps.append(dict(walk=i,arm=arm,steps=task,anchor='root',after_ns=100000))
    answer=dict(cost=dict(sha='r'))
    emit(root/'post.json',dict(index=ids[0],end='root',repeat=[
        dict(state=s,move={'digest':tree[s]['digest']},answer=answer if s=='B' else None)
        for s in ('B','','A','AB','B','','B','')]))
    return steps


class Test(unittest.TestCase):
    def test_plans(self):
        dev=read(SRC)['parts']['dev']
        self.assertEqual(list(zip(*requests(dev))),schedule(dev))
        with self.assertRaises(ValueError):mapping([])
        self.assertEqual(ms([x*1000000 for x in range(1,101)])['p99'],99.)
        self.assertEqual(ms([20000000,19999999])['under20'],1)

    def test_replay(self):
        for roles in (['channel'],['state'],['channel','state']):
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)
                folder=p/'resident12'
                folder.mkdir()
                walks=fake(folder,p,roles)
                def score(v):
                    (folder/'walks.jsonl').write_text(''.join(json.dumps(z)+'\n' for z in v))
                    return assess(folder,p)
                r=score(walks)
                self.assertTrue(r['switch_pass'] and r['faster'])
                for k,v in [('digest','other'),('stack',2),('params',0)]:
                    x=deepcopy(walks)
                    x[0]['steps'][0]['movement'][k]=v
                    with self.assertRaises(ValueError):score(x)
                x=deepcopy(walks)
                x[0]['steps'][0]['dispatch_ns']=20000000
                self.assertFalse(score(x)['switch_pass'])
                with self.assertRaises(ValueError):score(walks[:-1])
                walks[4]['steps'][0]['uses']=PATH[1:]
                with self.assertRaises(ValueError):score(walks)


if __name__=='__main__':unittest.main()
