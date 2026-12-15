# Two complete stage histories per submission

Quiet reciprocal units include 6/6 controls and 12/12 comparisons. Peak tracked buffers reached 12,435,730,144 bytes. The extra KV and convolution history occupied 440,041,472 bytes.

Times sum three stage measurements in GPU milliseconds per trace, averaged over both orders. Order-specific rows select the positions where B was first or second, once each across reciprocal traces. Host recording and GPU execution can overlap.

| GPU blocks | A ms | B ms | Max null % | B/A delta % | Third to tenth % |
|---|---:|---:|---:|---:|---:|
| all | 2173.518 | 2187.051 | 0.293 | +0.635 | +0.491 to +0.734 |
| prefill | 334.250 | 334.348 | 1.263 | -0.083 | -0.619 to +0.952 |
| decode | 1838.006 | 1851.884 | 0.173 | +0.750 | +0.667 to +0.873 |
| B first | 2144.862 | 2216.854 | 3.029 | +3.368 | +3.235 to +3.586 |
| B second | 2203.976 | 2160.361 | 2.881 | -2.037 | -2.149 to -1.927 |

Median incremental host recording time for 1,536 dispatches was 28.302 ms.

Frozen decision — retire the 5% opportunity for this timed block implementation.

All noise contrasts in percentage points of baseline time were -0.258, -0.003, -0.175, +0.067, +0.293, -0.092.
All pair contrasts in percentage points of baseline time were +0.434, +0.734, +0.987, +0.453, +0.491, +0.681, +0.564, +0.981, +0.717, +0.636, +0.634, +0.586.
