# Compact approximation of public attention updates

The layer-17 rule chose **cayley** among the three paired lifts. The layer-23 gate passed in **0 of 7** source groups. Lower errors are better. All entries below are percentages of the target update norm, averaged with one vote per adapter. The final row allows a different baseline for each projection.

| Method | Layer 17 | Layer 23 |
|---|---:|---:|
| half2 | 56.1775 | 39.9254 |
| byte4 | 47.1669 | 33.0512 |
| four8 | 40.4509 | 31.2522 |
| two16 | 51.7724 | 49.4326 |
| fit4 | 47.1834 | 33.0778 |
| linear | 42.9913 | 34.6813 |
| fit16 | 58.8852 | 57.2036 |
| field | 42.9928 | 34.6617 |
| cayley | 42.9885 | 34.6813 |
| harmonic | 43.0057 | 34.6756 |
| radial | 42.9983 | 34.6676 |
| Exact rank 8 in real arithmetic | 36.7067 | 25.3390 |
| Nearest lattice with full update | 2.9619 | 2.5433 |
| Best budget control by site | 40.4509 | 29.6874 |

The real rank-eight and nearest-lattice rows are separate references. The latter has all of the original factors. Neither has the common packet limit.

## Layer 17

| Public adapter | Best control | Error | Trained translation | Cayley | Harmonic | Radial |
|---|---|---:|---:|---:|---:|---:|
| [sergiogmn](measured/17/01.json) | four8 | 21.3286 | 25.8390 | 25.8782 | 25.8379 | 25.9792 |
| [Hermes](measured/17/02.json) | four8 | 23.4594 | 26.7377 | 26.6750 | 26.7207 | 26.8094 |
| [pi](measured/17/03.json) | four8 | 47.0017 | 48.9818 | 48.9996 | 49.0049 | 48.9588 |
| [Codex](measured/17/04.json) | four8 | 50.2323 | 51.9680 | 51.9687 | 51.9762 | 51.9291 |
| [OpenCode](measured/17/05.json) | four8 | 55.6035 | 57.0153 | 57.0177 | 57.0283 | 56.9834 |
| [AntiLoop](measured/17/06.json) | four8 | 31.4706 | 34.0065 | 34.0164 | 34.0282 | 34.0057 |
| [Blender](measured/17/07.json) | four8 | 55.2200 | 56.8679 | 56.8772 | 56.9052 | 56.8978 |
| [URL](measured/17/08.json) | four8 | 57.3307 | 58.6815 | 58.6882 | 58.6883 | 58.6789 |
| [Kernel](measured/17/09.json) | four8 | 22.4108 | 26.8243 | 26.7758 | 26.8611 | 26.7420 |

## Layer 23

| Public adapter | Best control | Error | Trained translation | Cayley | Harmonic | Radial |
|---|---|---:|---:|---:|---:|---:|
| [sergiogmn](measured/23/01.json) | byte4 | 7.3843 | 21.3720 | 21.4469 | 21.4260 | 21.3846 |
| [Hermes](measured/23/02.json) | byte4 | 16.1229 | 21.5326 | 21.5760 | 21.5442 | 21.5242 |
| [pi](measured/23/03.json) | four8 | 37.7757 | 40.2468 | 40.1884 | 40.2131 | 40.2084 |
| [Codex](measured/23/04.json) | four8 | 42.7137 | 45.0727 | 45.0803 | 45.0889 | 45.0261 |
| [OpenCode](measured/23/05.json) | four8 | 38.2781 | 40.9513 | 40.9258 | 40.8846 | 40.9180 |
| [AntiLoop](measured/23/06.json) | four8 | 26.4792 | 29.5262 | 29.4736 | 29.4776 | 29.5610 |
| [Blender](measured/23/07.json) | byte4 | 23.1718 | 32.1069 | 32.0627 | 32.0434 | 32.0155 |
| [URL](measured/23/08.json) | four8 | 56.9122 | 58.3056 | 58.3249 | 58.3196 | 58.3042 |
| [Kernel](measured/23/09.json) | four8 | 18.3489 | 23.0180 | 23.0526 | 23.0829 | 23.0663 |

## Cost per application on the Mac

One math thread. Time in milliseconds. The write pass includes the displacement calculation on apply. Both transitions include a digest before and after and an independent overflow pass. These timings measure a Python and PyTorch CPU reference, with no token inference. Each row summarizes eighteen applications.

| Method | Median fit | Median apply | Median undo | Worst undo | Exact returns |
|---|---:|---:|---:|---:|---:|
| half2 | 0.19 | 109.84 | 88.75 | 98.63 | 18/18 |
| byte4 | 1.77 | 109.67 | 89.07 | 106.73 | 18/18 |
| four8 | 2.75 | 109.91 | 89.55 | 115.57 | 18/18 |
| two16 | 6.36 | 111.03 | 90.67 | 148.78 | 18/18 |
| fit4 | 85.22 | 109.75 | 89.07 | 128.56 | 18/18 |
| linear | 94.67 | 110.07 | 89.34 | 101.74 | 18/18 |
| fit16 | 119.52 | 110.97 | 90.55 | 116.44 | 18/18 |
| field | 127.30 | 161.89 | 141.05 | 152.38 | 18/18 |
| cayley | 130.27 | 205.06 | 184.29 | 200.63 | 18/18 |
| harmonic | 176.05 | 325.50 | 305.23 | 373.15 | 18/18 |
| radial | 208.06 | 375.92 | 356.69 | 452.66 | 18/18 |

The run took 476.68 seconds after obtaining the base matrices, including fetching and checking the published factors again. Peak process RSS was 877,903,872 bytes. The median shared target construction and SVD took 50.84 ms per matrix. Each Q16 array has 14,155,776 bytes and 9,216 bytes of row scales. The offline target is 56,623,104 bytes per matrix. Neither the target nor the singular vectors are inputs to the inverse. The active decoder expands the factors into 64-bit working arrays and computes 64 rows at a time.

## Transfer by source

Selected error divided by the minimum control error, combined as a geometric mean within each publisher. The target is at most 0.99 for every group.

* sergiogmn measured 2.9044.
* AtomicChat measured 1.3382.
* harness-hub measured 1.0628.
* Chris0105 measured 1.1131.
* Asilarkness measured 1.3837.
* nielsr measured 1.0248.
* Episte measured 1.2563.
