# Predicting from a normalized suffix

One additional prediction saved **119 counted bytes** on Hybrid's first
10 MB of enwik9 in raw mode. It cost bytes in all three other comparisons.
Keep this as a development experiment. No sealed range was read.

| Exposed prefix | Mode | Hybrid archive | With vote | Net bytes saved |
| --- | --- | ---: | ---: | ---: |
| 1 MB | Raw | 210,070 | 210,006 | -176 |
| 1 MB | Word replacement | 221,752 | 221,717 | -205 |
| 10 MB | Raw | 1,914,333 | 1,913,974 | 119 |
| 10 MB | Word replacement | 1,946,191 | 1,945,996 | -45 |

The [receipt](results.json) counts each dual-purpose program once as a
zipped C file and Makefile (14,711 or 14,951 bytes), its archive including
all headers, and the five bytes of the selected mode flag. Totals in the
10 MB raw comparison were 1,929,049 and 1,928,930 bytes. The compressed
executable sizes are diagnostics. The package calculations use source.
None of these is a full enwik9 score.

## Test

[Revision 41](../hybrid/README.md) already predicts from exact matches.
The [extra vote](build.py) uses the previous eight stream bytes, folding
ASCII case, mapping digits to zero and treating underscores as spaces.
The hash table stores a previous position. Collisions are allowed. Only
when the ordinary match is absent and the predicted prefix still agrees
does the mixer get a vote for the next bit of the original historical byte.
The decoder derives the same table from bytes it has already reconstructed.
This costs 16 MiB plus one extra mixer weight per row. No table is shipped.
The candidate uses format revision 73. Its inherited comment still names
the revision 41 parent.

All eight cases passed byte comparison and repeated encoding on a Ryzen
AI Max+ 395. The 1 MB cases ran serially. The serial driver was interrupted
as the 10 MB phase began. All four 10 MB cases restarted in separate processes,
each pinned to one core, sharing the host. Time comparisons are descriptive.
The 12 additional fixture cases passed under UBSan, including rejection of
truncated and mismatched-version streams. No second operator, independent
decoder, novelty search or contest qualification is claimed.

## Reproduction

From the WWX collection, use an empty build directory and provide a data
directory containing the two named prefix files. The screen checks their
SHA-256 digests before encoding.

```sh
python3 assemble.py
python3 -B folded-match/fixtures.py
python3 -B folded-match/screen.py "$DATA" > "$TMPDIR/screen.jsonl"
python3 -B folded-match/score.py "$TMPDIR/screen.jsonl"
```

To run jobs separately, select a size, arm and mode with the screen's
`--size`, `--arm` and `--mode` options. Pass all completed logs to the
scorer once. For the larger test this run used CPUs 1 and 2 for raw,
3 and 4 for word replacement, with Hybrid first in each pair.
