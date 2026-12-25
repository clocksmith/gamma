"""What each smaller format could save: python3 room.py PATH/manifest.json (sizes only, reads no weights)."""
import json,re,sys
t=json.load(open(sys.argv[1]))["tensors"]
app=lambda l: 3 if 6<=l<18 else 1
S={};R={}
for n,x in t.items():
    m=re.search(r"layers\.(\d+)\.",n); l=int(m[1]) if m else None
    e=".experts." in n
    if e: k="experts 20-23" if l>=20 else "experts 0-19"
    elif "embed_tokens" in n: k="embedding"
    elif n.startswith("lm_head"): k="output head"
    elif ".self_attn." in n and re.search(r"[qkvo]_proj\.(linear|gate_proj)\.weight$",n): k="attention matrices"
    else: k="rest"
    S[k]=S.get(k,0)+x["size"]
    r=x["size"]*(app(l) if l is not None else 1)
    if e: r=r*8/128
    if k=="embedding": r=x["size"]/201024
    R[k]=R.get(k,0)+r
tot=sum(S.values()); rt=sum(R.values())
print("stored",round(tot/1e9,3),"read per token",round(rt/1e9,3))
for k in S: print(f"{k:20s} stored {S[k]/1e9:7.3f} {S[k]/tot:6.1%} | read {R[k]/1e9:6.3f} {R[k]/rt:6.1%}")
d=S["experts 20-23"]-S["experts 0-19"]/5
print(f"experts 20-23 to NVFP4: stored -{d/1e9:.3f} GB {d/tot:.1%}, read -{d/16/rt:.1%}")
f=1-4.5/16
for ks in (["attention matrices"],["attention matrices","output head"],["attention matrices","output head","embedding"]):
    s=sum(S[k] for k in ks)*f; r=sum(R[k] for k in ks)*f
    print("+".join(ks),f"to 4.5 bits: stored -{s/1e9:.3f} GB {s/tot:.1%}, read -{r/rt:.1%}")
s=d+sum(S[k] for k in ("attention matrices","output head","embedding"))*f
print(f"everything above together: stored -{s/1e9:.3f} GB {s/tot:.1%}, leaves {(tot-s)/1e9:.2f} GB")
