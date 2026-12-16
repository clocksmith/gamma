"""Verify the unplanned independent run against the registered Arm V follow-up."""
import json
from recount import RAW,digest,require

def stable(q):
    skipped={'loaded':['rss_kib'],'complete':['peak_kib'],'batch':['elapsed','decode_s','prefill_s'],
             'decode':['seconds','decode','prefill']}.get(q['event'],[])
    return {k:v for k,v in q.items() if k not in skipped}


def verify():
    first=RAW/'early-exit.txt'
    require(digest(first)=='56249d6a07afc669d97d0c2a4c6f727566c218f3d1fd84c952803e0d3ec39c21','handoff')
    contract,*records=first.read_text().splitlines()
    require(contract.startswith('[run-contract] run_name=st15_shortcut '),'study')
    a=list(map(json.loads,records))
    b=list(map(json.loads,(RAW/'exit01.jsonl').read_text().splitlines()))
    require(len(a)==17 and list(map(stable,a))==list(map(stable,b)),'repeat')
    require([q['top'] for q in a if q['event']=='active']==[[146946]*16]*2,'constant choice')
    ref,=[q for q in map(json.loads,(RAW/'visits01.jsonl').read_text().splitlines())
          if q['event']=='active' and q['arm']=='v111']
    require(ref['kept']==15 and next(q['full'] for q in b if q['event']=='equivalence')==
            {k:v for k,v in ref.items() if k not in ('event','arm')},'reference')
    for q in a:
        if q['event']=='decode':
            require(q['sha']==json.loads((RAW/f"exit01_{q['arm']}.score.json").read_text())['sha256']['predictions'],'grade')


if __name__=='__main__':
    verify()
