# Changing three trained projections

These are CPU times in milliseconds on the model arrays. Each transition checks its complete destination. The second stream also checks the complete source. Percentiles above the median use the nearest rank. The 20 ms threshold applies to every primary transition.

| Recheck source | Transition | N | <20 ms | Median | p90 | p99 | Maximum |
|:--|:--|--:|--:|--:|--:|--:|--:|
| No | All | 100 | 100 | 7.622 | 11.922 | 12.995 | 13.502 |
| No | One instruction | 66 | 66 | 7.483 | 7.843 | 8.803 | 8.803 |
| No | Standalone installation | 18 | 18 | 7.469 | 7.988 | 8.803 | 8.803 |
| No | Return to base | 18 | 18 | 7.514 | 7.930 | 7.979 | 7.979 |
| No | Remove first of three | 14 | 14 | 12.083 | 12.995 | 13.502 | 13.502 |
| No | Remove first of two | 20 | 20 | 9.714 | 10.939 | 11.285 | 11.285 |
| Yes | All | 100 | 99 | 13.446 | 17.773 | 18.988 | 20.078 |
| Yes | One instruction | 66 | 66 | 13.344 | 13.743 | 16.150 | 16.150 |
| Yes | Standalone installation | 18 | 18 | 13.322 | 14.671 | 15.392 | 15.392 |
| Yes | Return to base | 18 | 18 | 13.377 | 13.571 | 16.150 | 16.150 |
| Yes | Remove first of three | 14 | 13 | 17.890 | 18.988 | 20.078 | 20.078 |
| Yes | Remove first of two | 20 | 20 | 15.581 | 17.053 | 17.493 | 17.493 |

## What each move costs

| Recheck source | Bound suffices /100 | Decode and setup | Source tree | Extra preflight | Write and leaf hashes | Root and remaining costs |
|:--|--:|--:|--:|--:|--:|--:|
| No | 100 | 0.2184 | 0.0001 | 0.0002 | 7.3763 | 0.0245 |
| Yes | 100 | 0.2773 | 5.7808 | 0.0002 | 7.3968 | 0.0334 |

These are medians of the separate intervals. Their sum can differ from the median wall time. Registering 15 direct references took 4.808 s. Checking the initial matrices when creating the first engine took 78.46 ms. The two final flat checks took 68.78 and 68.58 ms. Process high water including matrix import was 128.8 MiB.

Primary gate passed.
