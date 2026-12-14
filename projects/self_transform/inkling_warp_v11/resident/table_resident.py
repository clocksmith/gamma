"""Human-readable receipts from a reverified fixed stream. Never fit or select."""
import math,json,statistics
from pathlib import Path
import score_stream as check
from schedule import MODES

folder=Path('receipts')
raw=check.assemble(folder,Path('../duel'),Path('../signed/retain.json'))
assert raw==check.read(folder/'verdict.json')
track=check.lines(folder/'trace.jsonl')
times=raw['statistics']
refs=check.read(folder/'pins.json')
half=check.read(folder/'half.json')
methods=dict(float='FP32 branch',packed='I801 branch',merged='I801 in place')

def section(name,header):
    print()
    print('##',name)
    print()
    print('| '+header+' |')
    print('|'+('---|'*(header.count('|')+1)))
def row(*xs):
    print('| '+' | '.join(map(str,xs))+' |')
def ms(x):
    return f'{x/1e6:.4f}'
def stat(x):
    return tuple(ms(x[k]) for k in ('median','p90','p99','maximum'))
def seconds(ns):
    return f'{ns/1e9:.3f}'
def passed(ok):
    return 'pass' if ok else 'fail'
def ids(seq):
    return ', '.join(map(str,seq)) or 'none'
def total_ns(method):
    return times[method]['total']['end_to_end']['total']
def toggles(k):
    return [x for x in track if x.get('event')=='call' and x['arm']==k]

print('# One resident CPU stream, three implementations')
print()
print('Each method answered the same 80 development decisions and ten unrelated questions. Each unrelated question appears once with all three specialists active and once at base. All numbers refer to the signed Q16 starting arrays. YES requires a strictly positive margin.')
section('Outcomes','Implementation | Tasks /80 | Retention at base /10 | Retention active /10 | Lost from base | Tokens')
for name in MODES:
    s=times[name]
    row(methods[name],s['task']['correct'],s['clean']['correct'],s['active']['correct'],len(s['broken']),s['tokens'])
section('Decision changes when merging','Comparator | Newly correct indices | Newly wrong indices | Same answers | Faster blocks /10 | Time ratio | At least 5% faster')
for k in ('float','packed'):
    r=raw['merged_against'][k]
    row(methods[k],ids(r['corrected']),ids(r['newly_wrong']),passed(r['pass_quality']),
        r['faster_blocks'],f"{r['ratio']:.5f}",passed(r['pass_time']))
print()
print('Indices use the committed 0–99 schedule. Ratios compare total charged time with the named branch. The combined parity and speed test is a **'+passed(raw['stream_pass'])+'**.')
section('Timings over 100 decisions each','Method | Load three once, median ms | Switching, s | Prepare inputs, s | Forward, s | Charged total, s | Projection work within forward, s | Extra branch within projection, s')
for k in MODES:
    s=times[k]
    t=s['timer']
    g=s['total']
    row(methods[k],ms(s['load']['median']),seconds(t['charged_ns']['total']),seconds(t['prepare_ns']['total']),
        seconds(g['call']['total']),seconds(total_ns(k)),seconds(g['projections']['total']),
        seconds(g['branch']['total']) if k!='merged' else 'absent')
print()
print('Each call uses the entire 48-step model and reads the two answer logits. No token generation loop was timed. The branches pay their load and dispatch costs separately. Only the merged implementation pays a full SHA-256 audit in the charged switch time. Branch hashes are also checked for the experiment. The aggregate stream excludes three-program menu loading, which is timed once per block, and the separate reference construction.')
section('Switch latency in ms','Method or part | p50 | p90 | p99 | Max')
for k in MODES:
    t=times[k]['timer']
    row(methods[k]+' charged',*stat(t['charged_ns']))
    for j,n in [('pre_ns','prepare or preflight'),('write_ns','join or commit'),('audit_ns','verification'),('switch_ns','with verification')]:
        row(methods[k]+' '+n,*stat(t[j]))
print()
active=times['merged']
print(f"Both hashes matched on {raw['projection_stress']}/100 merged transitions, including ten removals of A while B and C remained active. The base sentinel margin repeated exactly ({raw['sentinel']:.9g}). Verified transitions under 5 ms numbered {active['below_5']}/100. Under 20 ms numbered {active['below_20']}/100. The strict latency test is a **{passed(raw['latency_pass'])}**.")
section('Which transitions cost time','Source | Destination | n | p50 ms | p90 ms | p99 ms | Max ms')
rows=toggles('merged')
for o,d in dict.fromkeys((r['origin'],r['dest']) for r in rows):
    x=check.timing(r['switch_ns'] for r in rows if (r['origin'],r['dest'])==(o,d))
    row(o or 'base',d or 'base',x['n'],*stat(x))
section('Timing by menu size','k | Method | n | Forward p50 ms | Forward p90 ms | Four projection reads p50 ms | Charged total p50 ms')
for n in range(4):
    for k in MODES:
        g=times[k]['by_count'][str(n)]
        row(n,methods[k],g['n'],ms(g['call']['median']),ms(g['call']['p90']),
            ms(g['projections']['median']),ms(g['end_to_end']['median']))
print()
print('Compare methods within the same row count. Different menu sizes see different requests. No extrapolation from the stress stream to running many queries for one switch.')
section('Deployment bytes','Quantity | Bytes')
for item,count in [
        ('Two quantized weight buffers',2*2*2304*3072),('FP32 row scales',2*2304*4),('Full clean weight backup during serving',0),
        ('Shared 96-row conversion tile',96*3072*4),('FP32 rank-four factors per specialist',2*(3072+2304)*4*4),
        ('I801 packet including header and digest per specialist',43104),('Three I801 packets',3*43104),
        ('I801 decoded mutable factor copy per merge',43104-64),('Digest data for the seven distinct states including base',len(refs['states'])*2*32)]:
    row(item,count)
print()
print('The FP32 menu holds three adapters. When stacking, the joined branch holds an additional 172,032 bytes per active specialist. The packed branch expands those factors on dispatch, temporarily overlapping old and new active factors and the join. Python objects, temporary products, model activations and verification state are outside the specialist payloads. All three share the same implementation, tile and loaded model. The source checkpoint remains on disk.')
section('Preparation and peak memory','Process | Wall seconds | Peak RSS GiB')
for l,t,r in [('Reference construction',refs['seconds'],refs['rss_kib']),('Separate FP16 comparison',half['total_s'],half['peak_kib']),('One resident model',raw['elapsed_s'],raw['peak_kib'])]:
    row(l,f'{t:.3f}',f'{r/2**20:.3f}')
print()
print(f"Measured preparation inside the serving process used {raw['setup_s']:.3f} s including the first warm forward ({ms(track[1]['warm_ns'])} ms for the warm interval). The three reference packets took {1000*sum(x['compile_s'] for x in refs['packets'].values()):.3f} ms to compile. Parameter fitting is separate in [the two-site comparison](../duel/TABLES.md).")
section('Separate FP16 matrix arithmetic','Action | Canonical matches /100 | Different words after ten cycles | Maximum absolute drift at end | Median math ms | Median verification ms')
for k,n in [('naive','Add and subtract'),('backup','Restore and re-merge')]:
    g=raw['half'][k]
    row(n,g['matches'],g['different'][-1],f"{g['max_abs']:.9g}",ms(g['arithmetic']['median']),ms(g['hash']['median']))
print()
print('Changes on the ten returns to base with incremental FP16 subtraction were '+ids(raw['half']['naive']['different'])+'. The FP16 reference uses one rounding per update, with the backup arm reapplying active edits in canonical order. Its clean copy costs 28,311,552 bytes. Neither the FP16 timings nor the memory cost are lower bounds. No FP16 language accuracy is inferred here.')
