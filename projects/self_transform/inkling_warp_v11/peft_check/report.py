"""Render the pinned root-PEFT metadata report."""
import json
from pathlib import Path
from compare import BASE,check

def report(archive,pins):
    rows=archive['rows']
    check(archive['manifest']==BASE and len(rows)==len(pins)==11,'identity')
    check([r['attention_only'] for r in rows]==[True]*9+[False]*2,'classification')
    check(all(r['targets']==r['mapped'] for r in rows[:9]),'new shape')
    check(rows[0]['groups']['self_attn.o_proj.linear']['layers']==list(range(4,24)),'first')
    print('# Published Inkling adapters, header inspection\n')
    print('These records measure structure. No external adapter weights were loaded, scored, merged or timed. Each link pins the root PEFT revision. The accompanying JSON lists every projection, layer index, factor shape, dtype and byte count.\n')
    print('| Adapter | Rank | Payload (B) | Mapped / all matrices | Uses per token | Target bytes at 16 bits | Row scales (B) |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for r,p in zip(rows,pins,strict=True):
        check(p['name']==r['repo'] and p['commit']==r['commit'],'pin')
        check(p['files']['adapter_model.safetensors']['size']==r['payload_bytes']+r['header_bytes']+8,'file size')
        uses=scales=weights=n=0
        for name,t in r['groups'].items():
            n+=len(t['layers'])
            if not t['bf16_shape']:continue
            for i in t['layers']:
                uses+=1+2*int(i in range(6,18))
                scales+=4*t['B'][0]
                weights+=2*t['A'][1]*t['B'][0]
        check((uses,scales,weights,n)==(r['mapped_uses'],r['mapped_scale_bytes'],r['mapped_fp16_bytes'],r['targets']),'sizes')
        link=f"[{r['repo']}](https://huggingface.co/{r['repo']}/tree/{r['commit']})"
        partial=r['mapped']!=n
        costs='— | — | —' if partial else f"{uses} | {weights:,} | {scales:,}"
        print(f"| {link} | {r['rank']} | {r['payload_bytes']:,} | {r['mapped']} / {n} | {costs} |")
    print("""
The first nine contain only attention factors. The first covers the output projection on layers 4–23. Hermes and the three harness adapters also cover queries, keys and values. AntiLoop and URL add output gates. Blender also includes sink, relative bias and convolution projections. Kernel nullspace includes relative bias. Funding has an output head and packed expert factors. Prime has expert factors with a batch axis and a different attention naming scheme. We did not silently drop expert modules or guess aliases.

Matching requires a pair of two-dimensional factors of the declared rank, a resident BF16 matrix with those dimensions, and the exact name after standard wrapper removal. Mapped counts are structural. A loader, correct scaling, equivalent base weights, model-level scores, exact inverse and switching costs still require experiments. In particular Hermes names a 4-bit base, Blender names a local directory, and URL names a merged intermediate base.

Uses count the three passes through layers 6–17. Cost columns describe one dense 16-bit copy of the affected matrices and one float scale per output row. Omitted costs indicate incomplete mapping. These figures are neither measured memory overhead nor latency. They exclude unchanged tensors, factor storage, scratch and runtime. A single-site switch measurement cannot establish these whole-adapter times.

## Replay

Pass an empty metadata directory and the resident Inkling manifest to the following commands. The fetcher requests public JSON, eight length bytes and only the declared header range. It rejects a server returning the whole file. The Hub file SHA in pins.json is publisher metadata. Only configuration and header digests were computed locally.

```sh
python3 -B inspect_hub.py "$METADATA"
python3 -B compare.py "$METADATA" "$MANIFEST" | cmp - results.json
bash verify.sh
```""")
if __name__=='__main__':
    report(json.loads(Path('results.json').read_text()),json.loads(Path('pins.json').read_text()))
