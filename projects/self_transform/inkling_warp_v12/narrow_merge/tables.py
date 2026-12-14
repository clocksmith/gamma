"""Tabulate both admitted and rejected cases. Never report partial errors as full ones."""
import json,sys
from audit import read

q=read('summary.json')
d=read('direct.json')
print("""# Two-byte numerical replay

One combination covers three matrices, 6,912 rows, 21,233,664 BF16 input words. Letters are [existing programs](../float_merge/PLAN.md). Native misses first convert the source and shift separately to the delivery type. Subtract misses use the FP32 displacement when adding and subtracting, rounding the merged value to the delivery type and the inverse result back to BF16. The index stream achieves exact restoration with the conventional outputs. The embedded alternative refuses any state with a negative minimum row margin.

Errors are percentages of the Euclidean movement intended by the FP32 reference. The last column reports the change in this error in percentage points. A dash means the entire combination failed the row condition. No partial error is scored.""")
def row_stats(r):
    result=f"| {r['native_fail']:,} | {r['source_fail']:,} | {r['side_B']:,} | {r['idx_bits']:,} | {r['min_margin']:,} | {r['failed_rows']:,} | {r['render_error']:.4f} |"
    if r['failed_rows']:return result+' – | – |'
    return result+f" {r['stored_error']:.4f} | {r['cost_pp']:+.4f} |"
for mode in ('bf16','fp16'):
    print(f"""
## {mode.upper()} active

| Set | Native misses | Subtract misses | Index bytes | Bits needed | Worst spare bits | Failed rows | Conventional % | Embedded % | Difference |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|""")
    table=q[mode]['states']
    for key in sorted(table,key=lambda k:(len(k),k)):
        print('|',key,row_stats(table[key]))
print("""
## Effect on the active FP16 weights

Only a low bit can change. Error here is measured **from the conventional FP16 merge**, normalized by intended FP32 movement. The conventional and embedded error columns above can therefore differ by less than this value.

| Set | Changed low bits | Largest absolute error | Relative error % | Most bits in one row |
|---|---:|---:|---:|---:|""")
for key,z in sorted(q['fp16']['states'].items(),key=lambda k:(len(k[0]),k[0])):
    print(f"| {key} | {z['flips']:,} | {z['max_flipped_error']:.5g} | {z['embedded_error']:.5f} | {z['peak_width']} |")
m=q['motion']
print(f"""
## Single-thread reference on {d['platform']} {d['arch']}

All {m['count']} transitions reached three direct reference hashes at a fixed address. The initial change took {m['first_ms']:.3f} ms. P99 uses nearest rank. Clock includes full SHA-256 of all three matrices before and after the change. The C call includes preflight, commit, clearing scratch and crossing the language boundary. Times of individual components do not add across quantiles.

| Milliseconds | Median | P99 | Maximum | Under 20 ms |
|---|---:|---:|---:|---:|""")
for k,title in zip(('read_ns','pre_s','write_s','op_ns','verify_ns','wall_ns'),
                  ('Source check','Preflight','Commit','Whole C call','Destination check','Verified total'),strict=True):
    t=m['ms'][k]
    print(f"| {title} | {t['median']:.3f} | {t['p99']:.3f} | {t['largest']:.3f} | {t['under20']} |")
print(f"""
The reference needed {m['work']:,} bytes of reusable C workspace and {m['rss']:,} bytes peak process RSS, including Python. The live weights and the four factor payloads occupy 42,467,328 and 1,032,192 bytes respectively. The four framed files together contain 192 more bytes than their active factors. There are 48 expected hashes of 32 bytes before language object overhead. The test records timings and state IDs separately.
""".rstrip())
