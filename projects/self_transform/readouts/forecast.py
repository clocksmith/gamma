"""Calibration of the frozen, signed pre-call utility estimates. No policy tuning."""
import json
import math
from pathlib import Path
import sys

from common import check, order, write
from policy import READS


def evaluate(plans, key):
    check([r['id'] for r in plans] == order()['test'] and set(key) == set(order()['test']), 'coverage')
    check(set(key.values()) == {'Yes', 'No'}, 'key')
    # The estimator targets the gain if the peer is accepted, before seeing the reply.
    gains = [int(r['peer'] == (key[r['id']] == 'Yes')) - int(r['local'] == (key[r['id']] == 'Yes'))
             for r in plans]
    output = {}
    for k in READS:
        m = 'F'+k
        forecasts = [d['scores'][m] for d in plans]
        check(all(math.isfinite(v) for v in forecasts), 'nonfinite forecast')
        chosen = [bool(d['selected'][m]) for d in plans]
        check(sum(chosen) == 60, 'budget')

        def summarize(ids):
            errors = [(forecasts[i]-gains[i])**2 for i in ids]
            return dict(n=len(ids), predicted_net=math.fsum(forecasts[i] for i in ids),
                        actual_net=sum(gains[i] for i in ids), squared_error=math.fsum(errors),
                        zero_squared_error=sum(abs(gains[i]) for i in ids),
                        outside=sum(abs(forecasts[i]) > 1 for i in ids))

        output[m] = {
            'all': summarize(range(len(key))),
            'chosen': summarize([i for i, use in enumerate(chosen) if use]),
            'skipped': summarize([i for i, use in enumerate(chosen) if not use]),
            'positive_chosen': summarize([i for i, use in enumerate(chosen) if use and forecasts[i] > 0]),
        }
    return output


if __name__ == '__main__':
    root = Path(sys.argv[1])
    panel, labels = [json.loads((root/name).read_bytes()) for name in ('decisions.json', 'test.json')]
    write(sys.argv[2], evaluate(panel, labels))
