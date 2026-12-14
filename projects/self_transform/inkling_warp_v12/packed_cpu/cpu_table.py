"""Cross-host checks and exact per-observation clock report."""
import json,statistics,math
from pathlib import Path
from analyze12 import analyze,need

def read(file):
    return json.loads(Path(file+'.json').read_bytes())


def main():
    print("# Verification with generated, full-size matrices\n")
    print("A switch changes a single set of three 2,304 by 3,072 projections. The table uses milliseconds. Each line covers 25 repeats of four operations, alternating the two installation orders across repeats. The clock starts before packet parsing and ends after checking the digest. P90 and p99 are order statistics 90 and 99 in increasing order.\n")
    print("| CPU | Check | Median | P90 | P99 | Max | Under 20 ms /100 | Install | Add | Peel | Return |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    costs=[]
    arm=read('arm-check')
    for src in ('arm','amd'):
        w=read(src)
        test=read(src+'-check')
        need({**test,'bits':0}==arm and arm['compared']==360 and w['api']==test['bits'],'word comparison')
        need(w['lengths']==[30012,30012] and w['source']=='generated','fixture')
        info=analyze(w)
        cpu=w['arch']+' / '+str(w['threads'])
        for check in ['single','double']:
            a=info[check]
            need(a['n']==100,'panel')
            p90=sorted(r['total_call_ns'] for r in w['events'] if r['full']==(check=='double'))[89]/1e6
            steps=' | '.join('%.2f'%n for n in a['by_step'])
            print(f"| {cpu} | {check} | {a['median']:.2f} | {p90:.2f} | {a['p99']:.2f} | {a['max']:.2f} | {a['passes']} | {steps} |")
            costs.append(f"| {cpu} | {check} | {a['static']} | {a['median_input']:.2f} | {a['median_write']:.2f} | {w['oracle_s']:.3f} | {w['init_s']:.3f} | {a['params']:,} |")
    print("\nThe last four columns are separate medians for first install, stacking the second, removing the first with the second kept, and removing the second. A single check requires exclusive ownership. The double path additionally verifies the incoming image. No duration is dropped.\n")
    print("| CPU | Check | Range proved /100 | Input ms | Write and leaf hashes ms | Oracle s | Setup s | Parameter bytes |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    print(*costs,sep="\n")
    print("\nEach host paid the oracle and setup cost once. Parameter bytes are peak expanded numerical command storage reported by the executor. The hash leaves occupy 13,824 bytes. The inputs contain negative zeros, off-grid and out-of-range values. Every requested state was registered via the separate scalar path. No Inkling prediction was measured.")

if __name__=='__main__':main()
