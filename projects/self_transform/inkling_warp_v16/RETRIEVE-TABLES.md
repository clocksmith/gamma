# Decisions by job, retrieve stream

**Only the base row in the first table ran on the GPU worker. It includes the demonstrations for this queue. The other rows are CPU replays on those states, with exactly the preceding feedback. Timing in the shared worker section excludes these secondary corrections.**

Both answers must be right. The first column of scores is a subset of rounds 1-4. All changes are relative to the unchanged answer for the same input. Feedback ends after round 16.

| Readout | 1 /20 | 1-4 /80 | 5-10 /120 | 11-16 /120 | 17-24 /160 | Q1 /160 | Q2 /160 | Gained | Lost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 16 | 50 | 89 | 100 | 120 | 133 | 144 | 0 | 0 |
| calibrate | 16 | 50 | 83 | 100 | 119 | 133 | 143 | 3 | 4 |
| small | 16 | 50 | 86 | 96 | 122 | 137 | 142 | 6 | 4 |
| medium | 16 | 51 | 87 | 97 | 123 | 137 | 142 | 7 | 4 |
| output | 16 | 49 | 83 | 96 | 120 | 136 | 142 | 8 | 8 |
| large | 16 | 51 | 87 | 97 | 123 | 137 | 142 | 7 | 4 |

## Last eight requests in each job

The second column counts wrong original pairs among the first 16. The next column charges all 16 answers and updates. Code was written separately with all 16 examples. Last two columns refer to replay.

| Job | Corrections /16 | Time (s) | Code | base | calibrate | small | medium | output | large | Teacher | Fitted 4-bit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| j01 Stationery shop support | 6 | 122.722 | 5 | 6 | 6 | 7 | 7 | 7 | 7 | 7 | 7 |
| j02 Desktop bug triage | 2 | 118.059 | 6 | 6 | 6 | 6 | 6 | 5 | 6 | 5 | 5 |
| j03 Neighborhood bulletin editing | 7 | 118.769 | 5 | 5 | 5 | 5 | 6 | 4 | 6 | 5 | 5 |
| j04 Studio meeting setup | 5 | 114.612 | 7 | 2 | 1 | 3 | 3 | 3 | 3 | 2 | 2 |
| j05 Podcast sound collection | 5 | 125.442 | 3 | 8 | 8 | 8 | 8 | 7 | 8 | 7 | 7 |
| j06 Window garden journal | 3 | 117.210 | 6 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| j07 Book circle selections | 8 | 121.604 | 6 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| j08 Festival lost property | 4 | 120.035 | 4 | 4 | 4 | 5 | 5 | 5 | 5 | 4 | 4 |
| j09 Project app feedback | 3 | 111.576 | 7 | 7 | 7 | 7 | 7 | 8 | 7 | 7 | 7 |
| j10 Tabletop demo reports | 4 | 116.305 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| j11 Photo archive review | 2 | 122.809 | 7 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| j12 Costume library returns | 4 | 119.947 | 4 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| j13 Choir rehearsal notes | 2 | 115.986 | 6 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| j14 Language study cards | 2 | 119.975 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| j15 Picnic recipe picks | 1 | 123.875 | 7 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| j16 Morning walking club | 6 | 119.812 | 4 | 5 | 5 | 5 | 5 | 5 | 5 | 7 | 6 |
| j17 Mascot design revisions | 3 | 113.455 | 4 | 8 | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| j18 Community mailing desk | 1 | 110.841 | 4 | 7 | 7 | 7 | 7 | 7 | 7 | 8 | 8 |
| j19 Local history snippets | 4 | 123.819 | 7 | 7 | 7 | 6 | 6 | 6 | 6 | 6 | 6 |
| j20 Craft transfer layouts | 9 | 122.493 | 7 | 4 | 5 | 5 | 5 | 5 | 5 | 3 | 3 |

## Output-row replay

The teacher fits the 16 decisions per field. All comparisons below are against that teacher. Agreement counts requests with both decisions identical, including any mistakes. File size is for both fields in one job. Host times include program loading and verification.

| Program | Both /160 | Q1 | Q2 | Agreement | Gained | Lost | Bytes/job | Median ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 120 | 133 | 144 | 145 | 7 | 6 | - | - |
| unrounded | 119 | 136 | 140 | 160 | 0 | 0 | - | - |
| teacher | 119 | 136 | 140 | 160 | 0 | 0 | 9452 | 0.115 |
| rev4nearest | 119 | 136 | 140 | 156 | 2 | 2 | 2612 | 0.541 |
| rev4fit | 118 | 135 | 140 | 159 | 0 | 1 | 2612 | 0.548 |
| lora4nearest | 117 | 135 | 138 | 157 | 0 | 2 | 2612 | 0.187 |
| lora4fit | 119 | 136 | 140 | 160 | 0 | 0 | 2612 | 0.189 |
| rev8nearest | 120 | 136 | 141 | 157 | 2 | 1 | 4916 | 0.509 |
| rev8fit | 119 | 136 | 140 | 160 | 0 | 0 | 4916 | 0.520 |
| lora8nearest | 119 | 136 | 140 | 160 | 0 | 0 | 4916 | 0.174 |
| lora8fit | 119 | 136 | 140 | 160 | 0 | 0 | 4916 | 0.173 |

## Shared worker

Observed cost for a complete stream on one peer. Answer timing includes shared recording and checks. Readout variations computed later on CPU do not contribute to the worker times.

| Phase | Median ms | p95 ms | Total s |
| --- | ---: | ---: | ---: |
| Feedback requests + update | 8164.46 | 8774.40 | 2379.346 |
| Scored requests | 8346.56 | 8783.48 | 1332.914 |
| Of which, restore | 35.46 | 37.15 | 6.230 |
| Of which, record states | 2.84 | 4.53 | 0.615 |

The worker took 4036.893 s including setup and checks. Peak tracked device allocation reached 13,512,684,896 bytes. Peak recorded snapshot storage reached 541,851,648 bytes. The model supplied 55,296,000 bytes of states for the local replay.
