"""Check the word coverage given the three independently identified projections."""
from pathlib import Path
import json,math

def require(p,what):
    if not p:raise ValueError(what)


def table(data):
    n=2304*3072
    keys=data["matrices"]
    require(set(keys)=={"11","17","23"},"sites")
    print("# Numeric coverage on the original Inkling attention outputs\n")
    print("Each site has 7,077,888 entries. An excluded pair contributes both words to the excluded count and energy. The energy denominator covers the full matrix. A percentage of available entries says nothing about observed accuracy.\n")
    print("| Layer | Pairing | Off grid | Untouched partners | Available pairs | Excluded % | Excluded energy % |")
    print("|---|---|---:|---:|---:|---:|---:|")
    for i in (11,17,23):
        rec=keys[str(i)]
        require(rec["words"]==n and 0<=rec["subgrid"]<=rec["off"] and
                0<=rec["negative_zero"]+rec["extreme"]<=rec["off"],"words")
        require(0<rec["energy"]<=rec["words"]*rec["max_abs"]**2 and len(rec["axes"])==3,"dimensions")
        for j,axis in enumerate(rec["axes"]):
            name=["Adjacent","Split half","Across heads"][j]
            counts=axis["excluded_heads"]
            lost=axis["excluded_words"]
            require((axis["axis"],axis["toggle"])==(j,[1,64,128][j]),"geometry")
            require(len(counts)==24 and 0<=min(counts)<=max(counts)<=2304*128,"columns")
            if j<2:require(not any(x%2 for x in counts),"same head")
            else:require(counts[::2]==counts[1::2],"head pair")
            require(lost==sum(counts)==n-2*axis["eligible_pairs"],"eligible")
            require(rec["off"]<=lost<=2*rec["off"] and lost/n==axis["excluded_fraction"],"partner")
            require(0<=axis["excluded_energy"]<=1 and math.isfinite(axis["excluded_energy"]),"energy")
            print(f"| {i} | {name} | {rec['off']:,} | {lost-rec['off']:,} | {axis['eligible_pairs']:,} | {100*lost/n:.5f} | {100*axis['excluded_energy']:.5f} |")
    print("\nThe largest excluded share of squared weight magnitude across all sites and geometries was %.6f%%. The predeclared review threshold was 10%%."%(100*max(x["excluded_energy"] for q in keys.values() for x in q["axes"])))

if __name__=="__main__":table(json.loads(Path("domain.json").read_bytes()))
