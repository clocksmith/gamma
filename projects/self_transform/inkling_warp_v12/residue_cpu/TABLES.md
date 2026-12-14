# Moving every eligible pair

On x86_64, six threads, 512-bit vector path. Wall time from the registered API caller through verification, in milliseconds. Nearest-rank tails. Every request counts, including the first. No language generation in this measurement.

| Check | Count | Median | p90 | p99 | Maximum | Below 20 ms |
|---|---:|---:|---:|---:|---:|---:|
| Destination | 100 | 7.985 | 12.815 | 16.638 | 17.719 | 100/100 |
| Destination, remove first of three | 14 | 13.066 | 16.638 | 17.719 | 17.719 | 14/14 |
| Source and destination | 100 | 13.602 | 17.551 | 19.281 | 20.968 | 99/100 |
| Source and destination, remove first of three | 14 | 17.630 | 19.164 | 19.281 | 19.281 | 14/14 |
| Sibling, install | 10 | 7.779 | 8.800 | 11.264 | 11.264 | 10/10 |
| Sibling, undo | 10 | 8.009 | 8.201 | 10.608 | 10.608 | 10/10 |
| Two-bit low rank, install | 10 | 6.991 | 7.944 | 9.444 | 9.444 | 10/10 |
| Two-bit low rank, undo | 10 | 6.927 | 7.095 | 7.658 | 7.658 | 10/10 |
| Translation, install | 10 | 8.435 | 8.669 | 8.765 | 8.765 | 10/10 |
| Translation, undo | 10 | 8.417 | 8.578 | 9.070 | 9.070 | 10/10 |

## Components

Medians in ms. Write includes the leaf hashes. Other includes upper hash levels, comparison, state bookkeeping and the caller boundary. Medians need not sum.

| Check | Lookup | Expansion | Source | Write and hash | Other |
|---|---:|---:|---:|---:|---:|
| Destination | 0.0186 | 0.1133 | 0.0001 | 7.8416 | 0.0245 |
| Source and destination | 0.0245 | 0.1449 | 5.7128 | 7.6302 | 0.0303 |

## Setup and costs

* Load three projections from pipe took 0.0599 seconds.

* Prepare packets took 0.0365 seconds.

* Enumerate, write, hash and undo registered states took 17.3379 seconds.

* Open fast owner took 0.0820 seconds.

* Whole process from receipt took 20.6133 seconds.

The original matrices occupy 84,934,656 bytes. The bench contains 17 states including the root. Each destination and flat reference uses 32 digest bytes apiece before Python and hexadecimal overhead. Tree leaves take 13,824 bytes. Peak process RSS was 132,972 KiB. The maximum expanded parameters recorded in the three streams were 111,720, 111,720, 793,344 bytes, respectively. These sizes exclude the Python owner, native stack storage, program bytes, code and allocator overhead.

The extra final flat hash checks took 67.889, 68.498, 68.591 ms in stream order. They are outside the per-destination tree checks.

The primary 100-move clock passed the frozen worst-case requirement. Every path returned to the initial flat hash.
