"""The older word-log reader rejects additional elapsed and RSS measurements."""
import json
import sys
from pathlib import Path
import carrier_report as report
from words_report import R, read_log, require


def with_cost(file, count):
    if count!=22:
        return read_log(file,count)
    require(Path(file).name==file, 'run name')
    rows=list(map(json.loads,(R/file).read_text().splitlines()))
    end=rows[-1]
    require(set(end)=={'event','count','seconds','rss_kib'} and end['event']=='complete'
            and end['count']==count and 0<end['seconds']<300 and 0<end['rss_kib']<4*1024**2,'completion')
    return rows


if __name__=='__main__':
    report.read_log=with_cost
    report.report(sys.argv[1],sys.argv[2:]==['select'])
