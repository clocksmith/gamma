#!/usr/bin/env python3
"""Explain where the time went using all returned rows, without choosing a new winner."""
import sys
import json
import statistics
from collections import Counter
from pathlib import Path
from role_count import corrected
from recount import METHODS

SOURCE='2881d14c7e5ed06de27f09f5a13e4947f4889183d3d0f2610ecbba9d00c9a105'


def describe(folder):
    scored=corrected()(folder,SOURCE)
    assert not scored['test'] and scored['count']==64 and not scored['failed']
    # Attempt counts have integer keys in memory and strings in the receipt.
    assert json.loads(json.dumps(scored))==json.loads((folder/'score.json').read_bytes())
    costs=scored['cost']
    records=scored['rows']
    rows=list(zip(*(records[k] for k in METHODS),strict=True))
    assert all(len({x['index'] for x in row})==1 for row in rows)
    joined=records['joined']
    baseline=min(('linear','serial'),key=lambda k:costs[k]['charged'])
    rival=costs[baseline]
    total=sum(scored['shared'].values())
    # A full run contains all 3 schedules. Give each one all residual
    # common time as well, including both bank audits, probes and cleanup.
    diagnostic=scored['elapsed']-total-sum(v['ms']['total'] for v in costs.values())
    assert diagnostic>=0
    j=costs['joined']
    def gain(key,account=0.):
        return 1-(j['ms']['total']+account)/(costs[key]['ms']['total']+account)
    residual=1-(j['charged']-j['cpu']['total'])/min(
       costs[k]['charged']-costs[k]['cpu']['total'] for k in ('linear','serial'))
    def describe_group(a):
        work={k:[records[k][i] for i in a] for k in METHODS}
        return dict(n=len(a),total_s={k:round(sum(x['ms'] for x in v)/1000,6) for k,v in work.items()},
            joined_faster=sum(x['ms']<y['ms'] for x,y in zip(work['joined'],work[baseline],strict=True)),
            joined_attempts=dict(Counter(v['attempts'] for v in work['joined'])),
            joined_median_ms=statistics.median(x['ms'] for x in work['joined']))
    def subgroup(predicate):
        group=[i for i,x in enumerate(joined) if predicate(x)]
        return describe_group(group) if group else dict(n=0)
    return dict(shared_ms=total,diagnostic_ms=diagnostic,baseline=baseline,
        full_over_serial=gain('serial',total),warm_over_serial=gain('serial'),
        over_best=scored['gain'],with_diagnostics=gain(baseline,total+diagnostic),
        extra_s_needed=max(0,j['charged']-.95*rival['charged'])/1000,
        free_proposal_estimate=residual,
        every=subgroup(lambda v:True),combined=subgroup(lambda v:v['fuse']),
        first_try=subgroup(lambda v:v['fuse'] and v['attempts']==1),
        retry=subgroup(lambda v:v['fuse'] and v['attempts']>1),
        fallback=subgroup(lambda v:not v['fuse']))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Checks required')
    print(json.dumps(describe(Path(sys.argv[1])),sort_keys=True,indent=2))
