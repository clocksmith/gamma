"""Negative checks on copies of the two earlier public receipts, with no model."""
from copy import deepcopy
import json
from zipfile import ZipFile
from audit import HERE, SOURCE, OLD, verify_run, check, records


def rejects(call, *args):
    try:
        call(*args)
    except (AssertionError, ValueError):
        return
    raise AssertionError('expected rejection of altered data')


if __name__ == '__main__':
    assert __debug__ and verify_run.WORKER == OLD
    with ZipFile(HERE.parent/'resident/direct-practice.zip') as f:
        trial=list(map(json.loads,f.read('events.jsonl').splitlines()))
    verify_run.WORKER=SOURCE
    try:
        assert verify_run.checker()['WORKER']==SOURCE
        rejects(verify_run.check_traffic,trial,True)
        trial[0]['source']=SOURCE
        assert verify_run.check_traffic(trial,True)['upload']==0
        for name,value in [('fields',[]),('routes','e'*64),('tag','0'*64),('upload',40),('dispatchGroups',0)]:
            wrong=deepcopy(trial)
            next(x for x in wrong if x['event']=='predicted')[name]=value
            rejects(verify_run.check_traffic,wrong,True)
    finally:
        verify_run.WORKER=OLD
    a,_=records(HERE.parent/'resident/direct-history.zip')
    b,_=records(HERE.parent/'resident/direct-history.zip')
    assert check(a,b)['predicted']==500
    for name,fields in [('feedback',['stored','signature']), ('feedback',['lesson','digest']),
                        ('predicted',['proposed','small','prediction']), ('recall',['report'])]:
        item=next(x for x in b if x['event']==name)
        for key in fields[:-1]:
            item=item[key]
        k=fields[-1]
        original=item[k]
        item[k]='bad'
        rejects(check,a,b)
        item[k]=original
    print('rejected different source, activity, state, logit, skill, routing and recovery records')
