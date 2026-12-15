# Serving eight development functions with one checkpoint

M stores recovery bits in the third attention heads. I uses a separate 131,396-byte index. F and L apply the same unmerged two-bit LoRA through a fused product and a library product. These are eight rounds of the same batch. There are eight distinct requests. Each arm generates all eight programs before switching back.

## Output and retention

| Arm | Perfect rounds /8 | Worst /8 | Unique outputs | Tokens per batch | Binary /16 | Lost | Full /16 | Lost | Quality |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M | 8 | 8 | 1 | 281–281 | 15 | 0 | 15 | 0 | pass |
| I | 8 | 8 | 1 | 281–281 | 15 | 0 | 15 | 0 | pass |
| F | 8 | 8 | 1 | 281–281 | 15 | 0 | 15 | 0 | pass |
| L | 8 | 8 | 1 | 281–281 | 15 | 0 | 15 | 0 | pass |

An output is the full batch of token sequences. Lost counts previously correct decisions. Binary compares the two answer tokens and full permits the entire vocabulary. The [auditor](audit_bursts.py) requires matching M and I outputs, first logits and fact probes, and exact return of all checkpoint tensors and base factual logits.

## Timed work per batch

Ready includes selection, complete generation and undo. BF16 adds entry and return. Cold also includes preparation and release, with final weight checks. All three exclude loading Inkling once. Projection time is part of inference. The LoRA controls attach and detach without converting the weights.

| Arm | Working interval | Median ms | Maximum ms | Total s |
|---|---:|---:|---:|---:|
| M | ready | 43390.943 | 48196.457 | 355.722039 |
| M | bf16 | 43410.508 | 48215.681 | 355.868804 |
| M | cold | 43587.717 | 48397.398 | 357.276526 |
| M | registration | 122.861 | 129.356 | 0.986209 |
| M | enter | 8.155 | 8.827 | 0.066023 |
| M | install | 6.524 | 8.442 | 0.054385 |
| M | inference | 43377.707 | 48183.015 | 355.614278 |
| M | undo | 6.202 | 8.316 | 0.053376 |
| M | exit | 10.337 | 11.774 | 0.080743 |
| M | release | 52.462 | 54.436 | 0.421513 |
| M | projections | 278.746 | 282.887 | 2.225238 |
| I | ready | 43197.848 | 48728.879 | 352.169155 |
| I | bf16 | 43213.908 | 48743.889 | 352.300576 |
| I | cold | 43389.176 | 48920.722 | 353.712174 |
| I | registration | 121.425 | 132.092 | 0.982217 |
| I | enter | 8.207 | 9.872 | 0.067516 |
| I | install | 6.650 | 7.524 | 0.050854 |
| I | inference | 43184.271 | 48715.706 | 352.063041 |
| I | undo | 6.789 | 7.830 | 0.055260 |
| I | exit | 7.845 | 9.331 | 0.063906 |
| I | release | 53.002 | 57.516 | 0.429381 |
| I | projections | 277.859 | 280.722 | 2.219828 |
| F | ready | 43261.290 | 49415.834 | 352.159886 |
| F | bf16 | 43261.290 | 49415.834 | 352.159890 |
| F | cold | 43279.200 | 49433.489 | 352.323829 |
| F | registration | 0.191 | 0.224 | 0.001585 |
| F | enter | 0.000 | 0.000 | 0.000002 |
| F | install | 0.014 | 0.016 | 0.000117 |
| F | inference | 43261.250 | 49415.801 | 352.159588 |
| F | undo | 0.022 | 0.031 | 0.000181 |
| F | exit | 0.000 | 0.000 | 0.000002 |
| F | release | 17.521 | 39.720 | 0.162354 |
| F | projections | 273.730 | 279.433 | 2.188178 |
| L | ready | 43314.936 | 43885.999 | 346.641701 |
| L | bf16 | 43314.936 | 43886.000 | 346.641705 |
| L | cold | 43332.727 | 43903.886 | 346.833600 |
| L | registration | 0.197 | 0.258 | 0.001654 |
| L | enter | 0.000 | 0.001 | 0.000003 |
| L | install | 0.015 | 0.019 | 0.000124 |
| L | inference | 43314.897 | 43885.958 | 346.641406 |
| L | undo | 0.022 | 0.024 | 0.000172 |
| L | exit | 0.000 | 0.000 | 0.000002 |
| L | release | 17.648 | 45.669 | 0.190241 |
| L | projections | 278.788 | 286.150 | 2.232965 |

## All rounds in run order

| Round | Arm | Ready s | BF16 s | Cold s | Install ms | Undo ms | Projections s |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | M | 43.027298 | 43.045077 | 43.216777 | 6.391 | 5.612 | 0.278423 |
| 1 | I | 43.239859 | 43.254406 | 43.428642 | 7.524 | 6.134 | 0.274786 |
| 1 | L | 43.351334 | 43.351334 | 43.369127 | 0.019 | 0.022 | 0.270061 |
| 1 | F | 42.476463 | 42.476464 | 42.516384 | 0.016 | 0.021 | 0.277151 |
| 2 | I | 43.454502 | 43.473459 | 43.646567 | 4.922 | 7.521 | 0.278784 |
| 2 | F | 43.144292 | 43.144292 | 43.162006 | 0.014 | 0.022 | 0.274744 |
| 2 | M | 48.196457 | 48.215681 | 48.397398 | 7.694 | 5.748 | 0.276032 |
| 2 | L | 42.953440 | 42.953440 | 42.991494 | 0.013 | 0.022 | 0.282491 |
| 3 | F | 42.853919 | 42.853920 | 42.871510 | 0.016 | 0.021 | 0.278887 |
| 3 | L | 43.544055 | 43.544056 | 43.561689 | 0.016 | 0.017 | 0.286150 |
| 3 | I | 43.143672 | 43.159948 | 43.347551 | 6.742 | 5.902 | 0.274658 |
| 3 | M | 43.410016 | 43.430617 | 43.607110 | 6.657 | 6.519 | 0.272139 |
| 4 | L | 43.278538 | 43.278538 | 43.296326 | 0.014 | 0.022 | 0.277780 |
| 4 | M | 43.261948 | 43.280894 | 43.455719 | 7.334 | 8.021 | 0.282605 |
| 4 | F | 43.252674 | 43.252674 | 43.270544 | 0.014 | 0.031 | 0.264591 |
| 4 | I | 43.155836 | 43.173409 | 43.349711 | 6.946 | 6.550 | 0.273653 |
| 5 | L | 43.633394 | 43.633395 | 43.651194 | 0.016 | 0.022 | 0.278980 |
| 5 | M | 43.578645 | 43.594436 | 43.764558 | 6.115 | 5.778 | 0.282887 |
| 5 | F | 43.474181 | 43.474181 | 43.491710 | 0.014 | 0.022 | 0.268486 |
| 5 | I | 42.790946 | 42.807221 | 42.975021 | 6.579 | 6.901 | 0.280618 |
| 6 | F | 49.415834 | 49.415834 | 49.433489 | 0.014 | 0.019 | 0.272715 |
| 6 | L | 42.774157 | 42.774158 | 42.820030 | 0.014 | 0.021 | 0.278596 |
| 6 | I | 42.908293 | 42.925694 | 43.109821 | 4.925 | 7.830 | 0.279674 |
| 6 | M | 43.371871 | 43.390399 | 43.568323 | 5.799 | 7.498 | 0.279069 |
| 7 | I | 48.728879 | 48.743889 | 48.920722 | 6.496 | 6.677 | 0.276933 |
| 7 | F | 44.272618 | 44.272618 | 44.290329 | 0.013 | 0.025 | 0.272171 |
| 7 | M | 43.062671 | 43.079766 | 43.260702 | 8.442 | 5.885 | 0.280792 |
| 7 | L | 43.220785 | 43.220785 | 43.239853 | 0.015 | 0.023 | 0.276943 |
| 8 | M | 47.813134 | 47.831933 | 48.005939 | 5.953 | 8.316 | 0.273291 |
| 8 | I | 44.747169 | 44.762551 | 44.934139 | 6.721 | 7.745 | 0.280722 |
| 8 | L | 43.885999 | 43.886000 | 43.903886 | 0.017 | 0.024 | 0.281963 |
| 8 | F | 43.269905 | 43.269906 | 43.287857 | 0.014 | 0.022 | 0.279433 |

## Matched comparisons

The [decision rule](PLAN.md) requires M to take at most 95% of each competing time on every ready and BF16 round. A single miss rules out the timing claim. Cold is descriptive. Ratios below one favor M. The pooled ratio divides the two totals.

| Ratio | Window | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | Median | Pooled | At target /8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M/I | ready | 0.9951 | 1.1091 | 1.0062 | 1.0025 | 1.0184 | 1.0108 | 0.8837 | 1.0685 | 1.0085 | 1.0101 | 1 |
| M/I | bf16 | 0.9952 | 1.1091 | 1.0063 | 1.0025 | 1.0184 | 1.0108 | 0.8838 | 1.0686 | 1.0085 | 1.0101 | 1 |
| M/I | cold | 0.9951 | 1.1088 | 1.0060 | 1.0024 | 1.0184 | 1.0106 | 0.8843 | 1.0684 | 1.0083 | 1.0101 | 1 |
| M/F | ready | 1.0130 | 1.1171 | 1.0130 | 1.0002 | 1.0024 | 0.8777 | 0.9727 | 1.1050 | 1.0077 | 1.0101 | 1 |
| M/F | bf16 | 1.0134 | 1.1175 | 1.0135 | 1.0007 | 1.0028 | 0.8781 | 0.9731 | 1.1054 | 1.0081 | 1.0105 | 1 |
| M/F | cold | 1.0165 | 1.1213 | 1.0172 | 1.0043 | 1.0063 | 0.8814 | 0.9768 | 1.1090 | 1.0114 | 1.0141 | 1 |
| M/L | ready | 0.9925 | 1.1221 | 0.9969 | 0.9996 | 0.9987 | 1.0140 | 0.9963 | 1.0895 | 0.9992 | 1.0262 | 0 |
| M/L | bf16 | 0.9929 | 1.1225 | 0.9974 | 1.0001 | 0.9991 | 1.0144 | 0.9967 | 1.0899 | 0.9996 | 1.0266 | 0 |
| M/L | cold | 0.9965 | 1.1257 | 1.0010 | 1.0037 | 1.0026 | 1.0175 | 1.0005 | 1.0934 | 1.0031 | 1.0301 | 0 |

Timing checks for M against I failed, F failed, L failed.

## Matching verification bytes

| Window | Matched frames | Verification with frames | Including generation |
|---|---:|---:|---:|
| ready | 262,984 | 85,225,288 | 91,632,175 |
| bf16 | 657,460 | 170,588,980 | 176,995,867 |
| cold | 1,051,936 | 510,807,100 | 517,213,987 |

Byte counts are per turn for each of M and I. Generation includes hashing first logits, input IDs and output IDs. The [amendment](AMENDMENT.md) charges the real index to I and an equal length of live weight views to M. Python and native hashing can take different times for equal input sizes. The [recount](recount.json) uses the [disclosed baseline correction](CORRECTION.md). It reports payloads, workspace, tokens and all costs. The [offline score](head-session/grades.json) uses a restricted interpreter on 324 argument pairs per program.
