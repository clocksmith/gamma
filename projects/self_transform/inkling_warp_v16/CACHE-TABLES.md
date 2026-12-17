# Decisions by job, cache stream

**Only the base row in the first table ran on the GPU worker. It includes the demonstrations for this queue. The other rows are CPU replays on those states, with exactly the preceding feedback. Timing in the shared worker section excludes these secondary corrections.**

Both answers must be right. The first column of scores is a subset of rounds 1-4. All changes are relative to the unchanged answer for the same input. Feedback ends after round 16.

| Readout | 1 /20 | 1-4 /80 | 5-10 /120 | 11-16 /120 | 17-24 /160 | Q1 /160 | Q2 /160 | Gained | Lost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 16 | 51 | 91 | 101 | 128 | 136 | 151 | 0 | 0 |
| calibrate | 16 | 50 | 87 | 98 | 128 | 133 | 154 | 4 | 4 |
| small | 16 | 54 | 87 | 100 | 132 | 136 | 155 | 5 | 1 |
| medium | 16 | 53 | 86 | 100 | 131 | 136 | 154 | 4 | 1 |
| output | 16 | 51 | 86 | 97 | 131 | 138 | 152 | 6 | 3 |
| large | 16 | 53 | 86 | 100 | 130 | 135 | 154 | 3 | 1 |

## Last eight requests in each job

The second column counts wrong original pairs among the first 16. The next column charges all 16 answers and updates. Code was written separately with all 16 examples. Last two columns refer to replay.

| Job | Corrections /16 | Time (s) | Code | base | calibrate | small | medium | output | large | Teacher | Fitted 4-bit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| j01 Stationery shop support | 9 | 54.853 | 5 | 6 | 7 | 8 | 7 | 7 | 7 | 6 | 6 |
| j02 Desktop bug triage | 1 | 53.539 | 6 | 7 | 7 | 7 | 7 | 8 | 7 | 8 | 8 |
| j03 Neighborhood bulletin editing | 5 | 54.322 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| j04 Studio meeting setup | 5 | 52.730 | 7 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| j05 Podcast sound collection | 3 | 55.255 | 3 | 7 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| j06 Window garden journal | 3 | 54.269 | 6 | 7 | 7 | 7 | 7 | 7 | 7 | 8 | 8 |
| j07 Book circle selections | 6 | 53.838 | 6 | 4 | 4 | 4 | 4 | 3 | 4 | 3 | 3 |
| j08 Festival lost property | 6 | 53.983 | 4 | 5 | 4 | 5 | 5 | 4 | 5 | 5 | 4 |
| j09 Project app feedback | 2 | 52.061 | 7 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| j10 Tabletop demo reports | 4 | 52.694 | 5 | 5 | 5 | 5 | 5 | 6 | 5 | 5 | 5 |
| j11 Photo archive review | 3 | 54.625 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| j12 Costume library returns | 1 | 54.179 | 4 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| j13 Choir rehearsal notes | 3 | 53.073 | 6 | 6 | 6 | 7 | 7 | 7 | 7 | 7 | 7 |
| j14 Language study cards | 2 | 52.804 | 6 | 8 | 8 | 8 | 8 | 7 | 8 | 7 | 7 |
| j15 Picnic recipe picks | 1 | 55.095 | 7 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| j16 Morning walking club | 6 | 53.301 | 4 | 5 | 4 | 6 | 6 | 6 | 5 | 5 | 5 |
| j17 Mascot design revisions | 2 | 52.652 | 4 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| j18 Community mailing desk | 0 | 52.492 | 4 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| j19 Local history snippets | 5 | 55.491 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| j20 Craft transfer layouts | 10 | 54.181 | 7 | 6 | 6 | 5 | 5 | 6 | 5 | 6 | 6 |

## Output-row replay

The teacher fits the 16 decisions per field. All comparisons below are against that teacher. Agreement counts requests with both decisions identical, including any mistakes. File size is for both fields in one job. Host times include program loading and verification.

| Program | Both /160 | Q1 | Q2 | Agreement | Gained | Lost | Bytes/job | Median ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 128 | 136 | 151 | 149 | 4 | 6 | - | - |
| unrounded | 130 | 141 | 149 | 160 | 0 | 0 | - | - |
| teacher | 130 | 141 | 149 | 160 | 0 | 0 | 9452 | 0.113 |
| rev4nearest | 132 | 140 | 152 | 156 | 3 | 1 | 2612 | 0.539 |
| rev4fit | 129 | 140 | 149 | 159 | 0 | 1 | 2612 | 0.546 |
| lora4nearest | 129 | 139 | 149 | 158 | 0 | 1 | 2612 | 0.185 |
| lora4fit | 129 | 139 | 149 | 158 | 0 | 1 | 2612 | 0.186 |
| rev8nearest | 131 | 140 | 151 | 157 | 2 | 1 | 4916 | 0.508 |
| rev8fit | 129 | 139 | 149 | 158 | 0 | 1 | 4916 | 0.518 |
| lora8nearest | 130 | 141 | 149 | 160 | 0 | 0 | 4916 | 0.171 |
| lora8fit | 130 | 141 | 149 | 160 | 0 | 0 | 4916 | 0.173 |

## Shared worker

Observed cost for a complete stream on one peer. Answer timing includes shared recording and checks. Readout variations computed later on CPU do not contribute to the worker times.

| Phase | Median ms | p95 ms | Total s |
| --- | ---: | ---: | ---: |
| Feedback requests + update | 3340.21 | 3558.47 | 1075.436 |
| Scored requests | 2199.93 | 2554.36 | 360.378 |
| Of which, restore | 37.84 | 40.47 | 6.363 |
| Of which, record states | 3.00 | 4.79 | 0.382 |

The worker took 1639.940 s including setup and checks. Peak tracked device allocation reached 13,512,684,896 bytes. Peak recorded snapshot storage reached 7,003,406,336 bytes. The model supplied 55,296,000 bytes of states for the local replay.
