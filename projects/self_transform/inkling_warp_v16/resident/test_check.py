"""Exercise rejection against mutations of the small practice transcript in memory only."""
from copy import deepcopy
from pathlib import Path
import json
from zipfile import ZipFile
from verify_run import checker,check_traffic,WORKER,LIMIT,HERE


def reject(candidate):
    try:check_traffic(candidate,True)
    except (AssertionError,ValueError):return
    raise AssertionError('accepted altered record')


if __name__=='__main__':
    assert __debug__ and checker()['WORKER']==WORKER
    with ZipFile(HERE.parent/'branch/amd-practice.zip') as f:
        suite=[json.loads(x) for x in f.read('events.jsonl').splitlines()]
    reject(suite)
    suite[0].update(source=WORKER,maxBinding=2**30,limit=LIMIT)
    for evt in suite:
        row=evt.get('stored',evt)
        if row and 'visits' in row:row.update(upload=0,dispatchGroups=48)
    assert check_traffic(suite,True)['upload']==0
    for key,value in [('upload',32),('dispatchGroups',0),('n',2),('routes','f'*64),('fields',[])]:
        trial=deepcopy(suite)
        next(x for x in trial if x['event']=='predicted')[key]=value
        reject(trial)
    print('checker rejects wrong placement, transfer, count, routes and responses')
