"""One table per comparison so that decisions, distances and delay cannot be interchanged."""
from pathlib import Path
import json
from peft_score import recount,read
R=Path('receipts')
v=recount(R,Path('../peft_check'),Path('../signed/retain.json'))
entries=v['items']
base=read(R/'start.json')
pins=read(Path('../peft_check/pins.json'))
labels=('sergiogmn','Hermes','pi','Codex','OpenCode','AntiLoop','Blender','URL','Kernel','Funding','Prime')
def link(e,raw=False):
    i=e['index']-1
    href='receipts/item-%02d.json'%(i+1) if raw else f"https://huggingface.co/{pins[i]['name']}/tree/{pins[i]['commit']}"
    return '['+labels[i]+']('+href+')'
def show(e,a):
    if a not in e:return '—'
    if a in ('direct','compact'):
        if 'evaluation' not in e[a]:return 'rejected'
        w=e[a]['evaluation']['published']
    else:w=e[a]['published']
    return f"{w['top_same']} / {w['binary_same']}"
def val(e,arm):
    if 'evaluation' not in e[arm]:return 'rejected'
    w=e[arm]['evaluation']['published']
    return f"{w['rmse']:.6f} / {w['max_abs']:.5f}"
def timing(e,a):
    if 'undo' not in e[a]:return 'rejected'
    w=e[a]
    return f"{w['apply']['total_s']:.3f} / {w['undo']['total_s']:.3f}"
def rate(z):
    return f'{z*100:.4f}%' if z is not None else '–'
print('# Public LoRAs in the CPU reference\n')
print(f"The run tested **{v['tested']}** complete adapters on one checkpoint, verified **{v['payload_files_bytes']:,}** file bytes and checked **{v['successful_inverses']}** inverse transitions. The adapter overlays cover {v['sites']:,} matrices counting the same location again for a different specialist. The union has {len(base['projection'])} separate projection matrices.\n")
print('## Output agreement with the unmerged adapter\n')
print('Each cell gives **unrestricted next-token winners / forced YES-or-NO choices** that agreed, each out of 16. Use the same sixteen neutral questions throughout. The compressed column performs two unmerged matrix products. Both merge columns change live weight codes in place. A disagreement can improve or harm accuracy.\n')
print('| Source | Matrices | Uses per forward | Direct merge | Int8 unmerged | Int8 merge |')
print('|---|---:|---:|---:|---:|---:|')
for e in entries:
    if e['status']=='tested':
        print(f"| {link(e)} | {e['matrices']} | {e['uses']} | {show(e,'direct')} | {show(e,'compressed')} | {show(e,'compact')} |")
    else:
        print(f"| {link(e)} | {e['status']} | — | — | — | — |")
tested=[e for e in entries if e['status']=='tested']
native=v['common']['base']['native']
print(f"\nBefore adaptation the quantized base maintained {native['top_same']}/16 unrestricted and {native['binary_same']}/16 binary choices compared with the original reference. Its maximum logit difference was {native['max_abs']:.6f}. The final unedited logit digest is {v['common']['restored']['logit_sha']}.\n")
print('## Projection and logit error\n')
print('Error is measured against the full unmerged factors. Each of the three matrix errors is the norm of the difference in the updates divided by the norm of the published update. The logit columns give RMSE / worst absolute difference over all sixteen 200,058-class outputs. The links below open the raw measurements including each site, full vocabulary hashes, YES/NO scores and winner IDs.\n')
print('| Result | Direct | Factor compression | Int8 merge | Direct logits | Int8 logits |')
print('|---|---:|---:|---:|---:|---:|')
for e in tested:
    print(f"| {link(e,True)} | {rate(e['rel']['direct'])} | {rate(e['rel']['compressed'])} | {rate(e['rel']['compact'])} | {val(e,'direct')} | {val(e,'compact')} |")
print('\n## General questions, forced binary accuracy\n')
print(f"Native base {v['common']['native']['correct']}/16. Common Q16 base {v['common']['base']['correct']}/16. All scores below are descriptive. They cannot establish any adapter's domain utility.\n")
print('| Adapter | Published | Direct | Compressed | Int8 merge |')
print('|---|---:|---:|---:|---:|')
for e in tested:
    print(f"| {link(e,True)} | {e['published']['correct']} | {e['direct'].get('evaluation',{}).get('correct','–')} | {e['compressed']['correct']} | {e['compact'].get('evaluation',{}).get('correct','–')} |")
print('\n## End-to-end transition cost\n')
print('Seconds per apply / undo on one CPU worker using six threads. Includes preflight, writing and hashing the full union, with decoding on both integer-factor transitions. The initial file read, parse and one-time encoding are separate. One fixed order and one timing per arm give no comparative latency guarantee.\n')
print('| Adapter | File B | Packet B | Transfer s | Encode s | Direct | Int8 |')
print('|---|---:|---:|---:|---:|---:|---:|')
for e in tested:
    r=read(R/('item-%02d.json'%e['index']))
    transfer=sum(f['s'] for f in [r['files']['config'],r['files']['model']])
    print(f"| {link(e,True)} | {e['file_bytes']:,} | {e['packet_bytes']:,} | {transfer:.2f} | {r['encode_s']:.3f} | {timing(e,'direct')} | {timing(e,'compact')} |")
print(f"\nCode bytes {base['code_bytes']:,}. Static scale bytes {base['scale_bytes']:,}. The largest temporary expanded projection is {base['base']['view_bytes']:,} bytes. A {base['tile_rows']}-row write tile has at most {base['max_tile_entries']:,} entries per array. Multiple temporary arrays can be live. Peak process RSS including Inkling and measurement work was {v['peak_rss_kib']:,} KiB. Total wall time including model load, repeated downloads, full digests and all measurements was {v['wall_s']:.2f} seconds.")

print('\n## What would distinguish unchanged answers from faithful logits?\n')
print('For each original unmerged adapter the first two counts compare to the common Q16 base. The remaining columns compare each deployed alternative against that unmerged adapter over all 200,058 classes on each question. The largest absolute difference is over every token and every question.\n')
print('| Adapter | Same top /16 | Same binary /16 | Max gap, direct | Max gap, int8 unmerged | Max gap, int8 merged |')
print('|---|---:|---:|---:|---:|---:|')
for e in tested:
    a=e['published']['q16']
    cells=[]
    for arm in ('direct','compressed','compact'):
        m=e[arm] if arm=='compressed' else e[arm].get('evaluation',{})
        cells.append(f"{m['published']['max_abs']:.6f}" if m else '–')
    print(f"| {labels[e['index']-1]} | {a['top_same']} | {a['binary_same']} | "+' | '.join(cells)+' |')
print(f"\nAmong {len(tested)*16} adapter–question combinations, the base and the unmerged adapters made {sum(16-z['published']['q16']['top_same'] for z in tested)} different unrestricted first choices. These are repeated measurements of sixteen questions. Keeping every encoded adapter at once would take {sum(z['packet_bytes'] for z in tested):,} bytes. The CPU runner loaded them in sequence.")
