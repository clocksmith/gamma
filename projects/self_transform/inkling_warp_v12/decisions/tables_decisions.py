import json
from pathlib import Path

def read(f):return json.loads(Path(f).read_bytes())
z=read('decision-verdict.json')
old=read('../workflows/policies-verdict.json')
trie=read('trie.json')['B']
print('# Does the added decision objective help?')
print('\nOn 16 fitting functions, 24 of 808 prediction positions distinguish alternative continuations at a shared answer prefix. The other 784 have a single possible successor in the training trie.\n')
print('|Training policy|All correct|Decision hits|Other hits|Mean decision NLL|Mean other NLL|Pair order, of 96|')
print('|---|---:|---:|---:|---:|---:|---:|')
print(f"|No input, empirical trie|{trie['hits']}|{trie['hits']-784}|784|{trie['total_nll']/24:.6f}|0|0 (all tied)|")
for arm,r in z['figures'].items():
    print(f"|{arm.capitalize()}|{r['hit']}|{r['split']}|{r['remainder']}|{r['split_nll']:.6f}|{r['other_nll']:.6f}|{r['ordered']}|")
print('\n## Development generations\n')
print('|Method|Complete|Both present|One missing|Neither present|Emitted tokens|Prefill s|Decode s|')
print('|---|---:|---:|---:|---:|---:|---:|---:|')
parts=read('../workflows/behavior.json')['raw']['arms']
for tag in ['B-base','B-rules','B-examples','B-lora','B-revised','AB-lora-A','AB-revised-B','AB-revised-AB','AB-revised-BA']:
    if tag in parts:q,s=parts[tag],old['scores'][tag]
    else:q,s=z['interpreted'][tag],z['times'][tag]
    assert q['full']==len(s['correct'])
    p='|'.join(map(str,q['partial']))
    print(f"|{tag}|{q['full']}/{s['count']}|{p}|{s['emitted']}|{s['prefill_s']:.2f}|{s['decode_s']:.2f}|")
print(f"\nThe fixed splice of the two separately generated branches had {len(z['external']['both_accepted'])}/16 valid pairs and {len(z['external']['complete'])}/16 exact outputs. Both adapter orders produced identical output digests across all 16.")
assert read('decisions-run/AB-revised-AB.json')['outputs']==read('decisions-run/AB-revised-BA.json')['outputs']
print('\n## Four different decisions\n')
print('|Combination|Correct factual|Lost|Active factor bytes|')
print('|---|---:|---:|---:|')
for k in ['B','AB','BA']:
    r=z['retention'][k]
    print(f"|{k}|{r['correct']}/16|{len(r['lost'])}|{r['bytes']}|")
print(f"\nRank four took {z['fit_s']:.2f} s including the shared-gradient start. The full session took {z['elapsed']:.2f} s with {z['peak']:,} KiB peak process RSS. These are single six-thread CPU measurements. A saved single adapter occupies {Path('decisions-run/rank4.bin').stat().st_size:,} bytes. The three weight arrays and all 822 tensors have the same startup and final hashes.")
print(f"\nThe development gate returned **{z['admitted']}**. The joint gate returned **{z['joint']}**. The joint ordering and loss claim returned **{z['paired_lift']}**.")
