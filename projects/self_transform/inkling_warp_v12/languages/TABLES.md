# Development outcomes on the full public teachers

Exact denotes a terminated function accepted on all 324 pairs, or a terminated JSON object whose full typed structure matches. Adjusted strips a single code fence and also allows a singleton edit without its top-level wrapper. Translated is a separate restriction to two alternative source languages followed by rendering to Hemlock and testing again.

| Workload | Arm | Tasks | Ended | Parsed | Exact | Adjusted | Translated | Facts correct | New losses |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| Function | Base | 16 | 16 | 0 | 0 | 0 | 15 | 15 | 0 |
| Function | Hemlock | 16 | 16 | 16 | 16 | 16 | 16 | 15 | 0 |
| Typed edit | Base | 15 | 14 | 14 | 0 | 0 | – | 15 | 0 |
| Typed edit | NetConfig | 15 | 15 | 15 | 15 | 15 | – | 13 | 2 |

## Admission

| Teacher | Base under 30% | Half correct | Net gain ≥4 | At most one loss | Admitted |
|:--|--:|--:|--:|--:|--:|
| Hemlock | yes | yes | yes | yes | yes |
| NetConfig | yes | yes | yes | no | no |

An admission requires every entry to pass for that release. The sixteen factual probes are common across the two tasks. Accuracy here uses the higher of the two binary scores. The saved records include the full vocabulary winner as well.

## Functional interpretation

Base produced 0 accepted native starts, 9 Python-style functions, 6 Scheme-style functions and 1 other forms under the restricted translator. Of these, 15 passed every input pair.

Hemlock produced 16 accepted native starts, 0 Python-style functions, 0 Scheme-style functions and 0 other forms under the restricted translator. Of these, 16 passed every input pair.

| Exact field, if required | Base | NetConfig | Available |
|:--|--:|--:|--:|
| new | 0 | 13 | 13 |
| old | 0 | 10 | 10 |
| op | 3 | 15 | 15 |
| path | 0 | 15 | 15 |
| target | 0 | 15 | 15 |

This is field equality in the requested native object or in the edit body if its wrapper is absent. A wrong or missing end token scores no field. A correct field on its own says nothing about a complete object. Only one required edit occurred per request. No generated string was sent to equipment.

## Work in one CPU session

| Workload | Arm | Prefix tokens | Output IDs | Calls | Processed tokens | Prefill s | Decode s | Peak cache bytes |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|
| Function | Base | 1,214 | 546 | 94 | 1,744 | 56.41 | 49.89 | 581,174,776 |
| Function | Hemlock | 1,214 | 588 | 96 | 1,786 | 60.85 | 57.98 | 581,174,776 |
| Typed edit | Base | 6,670 | 1,890 | 391 | 8,545 | 293.26 | 272.15 | 2,239,863,184 |
| Typed edit | NetConfig | 6,670 | 1,856 | 291 | 8,511 | 301.17 | 231.19 | 2,239,863,184 |

Each prefill generates one ID. Subsequent calls consume the previous ID and produce the next one. No hidden thinking is stripped. These single-order times include differences in output length and decode width. They do not establish a throughput advantage. Cache bytes count KV, history, length and index arrays as defined in the engine.

| Arm | Active factor bytes | Load and validate s | Max product relative error | Max incremental logit error |
|:--|--:|--:|--:|--:|
| Base | 0 | 0.00 | 0 | 3.67e-05 |
| Hemlock | 4,181,139,456 | 3.90 | 7.45e-07 | 4.91e-05 |
| NetConfig | 1,484,464,128 | 1.02 | 4.77e-07 | 1.48e-05 |

The process took 1550.50 seconds with 6 CPU threads and peaked at 27.256 GiB RSS. On the 16 cache checks per arm no next-token choice changed. The hash over the ordered names and tensor digests for all 822 tensors was `db5164e8ccda3779561ba5ad76cc63f262c00b8a346c5c282b3c816ffe896a3b` before attachment and after every removal. The final complete vocabulary hash on the factual probes matched `ee4fa8c6dad76834a9d4001af4fe762c0ab68f3e7ee752dcd68cb661c5d10cc7`. These are ordinary unmerged adapters.
