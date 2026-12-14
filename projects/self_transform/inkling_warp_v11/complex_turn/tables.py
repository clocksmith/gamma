"""All endpoints, costs, case IDs and logit comparisons from the separate scorer."""
from turn_score import read,verdict,ORDER
from pathlib import Path
p=Path('observed')
s=read(p/'start.json')
v=verdict(p,Path.cwd())
choice=read(Path('choices.json'))
yn=lambda z:('yes' if z else 'no')
print('# Parcel decisions after replacing two real projection updates\n')
print('The denominator is 16 messages. Content checks the first two tokens. Exact also requires the end of the message at the third token. The four cases requiring a clarification are positive refusals. The last two columns count answers matching the first token and all three tokens of the unmerged model.\n')
print('| Arm | Content | Exact | Required refusals /4 | Unwanted refusals /12 | First same | All same |')
print('|---|---:|---:|---:|---:|---:|---:|')
for k in ORDER:
    r=v['endpoint'][k]
    print(f"| [{k}](observed/{k}.json) | {r['content']} | {r['exact']} | {r['tp']} | {r['fp']} | {r['first_equal']} | {r['matches']} |")
print('\n## Cases and logits relative to the unmerged adapter\n')
print('A corrected answer is a previously wrong three-token sequence that is now exact. Changed continuations include substitutions from one error to another. KL divergence averages over comparable prefixes, measured before the next greedy choice. A missing comparison means the reference logits were not yet available.\n')
print('| Arm | Corrected | Broken | Changed | Matched prefixes /48 | Mean KL | Max logit difference |')
print('|---|---|---|---|---:|---:|---:|')
def ids(row,k):return ', '.join(x.split('-')[-1] for x in row[k]) or '–'
def num(n):return '–' if n is None else f'{n:.7g}'
for k in ORDER:
    r=v['endpoint'][k]
    raw=read(p/(k+'.json'))
    mx=max((z for j in raw['rounds'] for z in j.get('max_abs',[])),default=None)
    print(f"| {k} | {ids(r,'fixed')} | {ids(r,'broke')} | {ids(r,'changed')} | {r['matched_prefixes'] or '–'} | {num(r['mean_kl'])} | {num(mx)} |")
print('\n## CPU costs\n')
print('| Arm | Apply and check (s) | Three passes of 16 inputs (s) | Undo and check (s) |')
print('|---|---:|---:|---:|')
for k in ORDER:
    r=v['endpoint'][k]
    print(f"| {k} | {num(r.get('apply_s'))} | {num(r['seconds'])} | {num(r.get('undo_s'))} |")
prior=s['targets']['decoded_bytes']
two=32*2*(2304+3072)*4
print(f"\nThe 120 decoded FP32 factor pairs occupy {prior:,} bytes. The two replaced pairs use {two:,} bytes. Each hybrid needs {prior-two:,} bytes of remaining factors plus 43,520 bytes for its two programs. The actual experiment retains the full reference and multiple alternatives for comparison. It keeps no weight backup for the inverse. Process peak RSS was {v['peak_kib']:,} KiB. The full recorded session took {v['full_wall_s']:.2f} seconds. One fixed order, no general latency inference.\n")
print('| Site | Function | Program bytes | Same program digest as Mac | Fit and measure (s) |')
print('|---|---|---:|---|---:|')
for n,pairs in v['same_packets'].items():
    for name,z in pairs.items():
        a=s['prepared'][n]['arms'][name]
        print(f"| {n} | {name} | {a['length']} | {yn(z)} | {a['fit_and_measure_s']:.4f} |")
print(f"\nTeacher and site prerequisites met **{yn(v['eligible'])}**. Required gain **{yn(v['behavioral_signal'])}**. The complex arm gained {v['control_gain']:+d} exact answers against the better control and {v['functional_gain']:+d} against its function knockout. Full replay after undo **{yn(v['restored'])}**. Identity with the external computation **{yn(v['external_replay'])}**.")
