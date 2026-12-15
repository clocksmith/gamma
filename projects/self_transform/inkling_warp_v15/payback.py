"""How many identical batches would repay a given incremental cost?"""
from argparse import ArgumentParser
from math import ceil, isfinite
import json
from recount import RAW,ST14,require


def rows(path,arm,kind):
    return [x for x in map(json.loads,path.read_text().splitlines()) if
            x.get('arm')==arm and x['event']==kind]


def batches(upfront,seconds,save,target=0):
    if save<target or (save==target and upfront>0):
        return None
    return max(1,ceil(upfront/((save-target)*seconds))) if upfront else 1


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('--upfront',type=float,help='incremental seconds, both sides already netted')
    p.add_argument('--batch',type=float,help='reference seconds for a 16-request set')
    args=p.parse_args()
    original=rows(ST14/'receipts/direct.jsonl','rank1','update')
    ref,=rows(RAW/'masks01.jsonl','qkv','decode')
    require([x['step'] for x in original]==list(range(1,17)) and ref['count']==16,'inputs')
    extra=sum(x['seconds'] for x in original) if args.upfront is None else args.upfront
    baseline=ref['seconds'] if args.batch is None else args.batch
    require(0<=extra and 0<baseline and isfinite(extra+baseline),'cost')
    print('# How long would an extra fit take to repay?\n')
    print(f'Illustration with {extra:.3f} extra seconds up front and {baseline:.3f} reference seconds per set of 16. '
          'All speed differences below are hypothetical.\n')
    print('| Assumed time saved | Seconds saved per set | Requests to cover setup | Requests for 10% net saving |')
    print('|---|---:|---:|---:|')
    def needed(saving,target):
        n=batches(extra,baseline,saving,target)
        return 16*n if n else 'never'
    for pct in [10,15,20,25,50]:
        rate=pct/100
        print(f'| {pct}% | {rate*baseline:.3f} | {needed(rate,0)} | {needed(rate,.10)} |')


if __name__=='__main__':
    main()
