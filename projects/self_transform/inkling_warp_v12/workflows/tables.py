"""Rebuild the development tables from independently scored arithmetic trees."""
from pathlib import Path
import json

def read(f):return json.loads(Path(f).read_bytes())
v=read('policies-verdict.json')
p=read('behavior.json')
raw=p['raw']
print('# Decisions and combinations on the development requests\n')
print('Every answer must terminate inside the cap, parse as a restricted function, and return the required integer on every applicable input. Syntax counts include valid bodies even at the length cap. A means both arguments are present. B means missing inputs are possible and the answer is the sum on complete inputs. AB asks for both policies.\n')
print('| Request | Intervention | N | Ended | Parse | Present | One missing | Both missing | All | After translation |')
print('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
for part in ('A','B','AB'):
    for tag,r in v['scores'].items():
        key,method=tag.split('-',1)
        if key!=part:continue
        axes=raw['arms'][tag]['partial']
        assert axes==[len(s) for s in r['domains'][:len(axes)]]
        assert len(r['correct'])==raw['arms'][tag]['full']
        print('|',part,'|',method,'|',r['count'],'|',r['ended'],'|',r['legal'],'|',
              ' | '.join([str(k) for k in axes]+['—']*(3-len(axes))),'|',len(r['correct']),'|',len(r['recovered']),'|')
print('\nThe examples arm gets rules plus four demonstrations per active policy. Joint requests get eight demonstrations. All nine non-adapter arms share the same syntax example with the adapters. Each single-skill fit gets sixteen training requests. The explicit rules, demonstrations and solo fits include no solved AB example.\n')
print('| Standalone solver | A / 8 | B / 8 | AB / 16 |')
print('|---|---:|---:|---:|')
for k in ('retrieve','terms'):
    print('|',k,'|',' | '.join(str(v['controls'][skill+'-'+k]) for skill in ('A','B','AB')),'|')
print('\nThe first solver uses the fitting requests. The second dictionary was written with development scenes visible. Charge a domain-specific function template in both cases.\n')
print('## Can two independent outputs be combined outside the network?\n')
print('Both solo adapters already answered all sixteen joint requests separately. When both answers were complete and parseable, a fixed branch used A for present inputs and B for missing inputs. Swapped reverses the routing. Neither output is repaired using its test label.\n')
print('| Version | Two valid | Combined / 16 | Swapped / 16 | Seconds, both generations |')
print('|---|---:|---:|---:|---:|')
for version in ('raw','normalized'):
    r=p[version]['external']['lora']
    print(f"| {version} | {len(r['forward']['both_accepted'])} | {len(r['forward']['complete'])} | {len(r['swapped']['complete'])} | {r['seconds']:.2f} |")
print('\n## Fitting and qualification\n')
print('| Policy | Initial NLL | Final NLL | Fitting tokens | Fit seconds | Payload bytes | Qualified |')
print('|---|---:|---:|---:|---:|---:|---|')
for k,f in v['fits'].items():
    q=v['enroll'][k]
    first=read('policies-run/'+k+'/initial.json')['initial']
    print(f"| {k} | {first:.5f} | {f['loss']:.5f} | {f['hits']}/{f['tokens']} | {f['fit_s']:.2f} | {f['bytes']:,} | {'yes' if q['qualified'] else 'no'} |")
print()
for k,g in v['enroll'].items():
    misses=[s.replace('_',' ') for s,good in g.items() if not good and s!='qualified']
    print('Policy '+k+(' missed '+', '.join(misses)+'.' if misses else ' met every teacher requirement.')+'\n')
print(f"Unedited factual score was {v['ordinary']}/16. The two adapter orders emitted different token sequences on {len(v['different_outputs'])} of 16 questions.\n")
print('| Active adapters | Factual / 16 | Lost from base | Decoded factor bytes | Load ms |')
print('|---|---:|---|---:|---:|')
for k,r in v['retention'].items():
    print(f"| {k} | {r['facts']} | {', '.join(str(a) for a in r['lost']) or 'none'} | {r['active']:,} | {1000*r['load_s']:.3f} |")
print('\n## Generation costs on the same six-thread CPU process\n')
print('| Arm | Prompt tokens | Shared nodes | Produced | Prefill s | Decode s | Peak cache MiB |')
print('|---|---:|---:|---:|---:|---:|---:|')
for tag,r in v['scores'].items():
    print(f"| {tag} | {r['prefix']} | {r['nodes']} | {r['emitted']} | {r['prefill_s']:.2f} | {r['decode_s']:.2f} | {r['peak']/2**20:.2f} |")
print(f"\nThe entire model session took {v['elapsed']:.2f} seconds and reached {v['peak']/2**20:.3f} GiB process RSS. Nodes count distinct prefixes within each batch of eight. The timings are individual observations with different output lengths. No code executed beyond the restricted arithmetic evaluator.")
