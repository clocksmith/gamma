"""Derive shared lookup constants from the pre-registered geometry test."""
import json
from pathlib import Path
import sys


def table(path):
    r=json.loads(Path(path).read_bytes())
    x,=[q for q in r['summary'] if q['bits']==22]
    assert x['states']==4194304 and x['tests']==16777216
    return dict(rad2=x['rad2'],table=x['table'])


if __name__=='__main__':
    print(json.dumps(table(sys.argv[1]),sort_keys=True,indent=1))
