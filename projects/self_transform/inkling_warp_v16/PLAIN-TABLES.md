# Decisions by job, plain stream

Both answers must be right. The first column of scores is a subset of rounds 1-4. All changes are relative to the unchanged answer for the same input. Feedback ends after round 16.

| Readout | 1 /20 | 1-4 /80 | 5-10 /120 | 11-16 /120 | 17-24 /160 | Q1 /160 | Q2 /160 | Gained | Lost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 16 | 53 | 83 | 87 | 101 | 124 | 130 | 0 | 0 |
| calibrate | 16 | 55 | 77 | 85 | 102 | 122 | 133 | 7 | 6 |
| small | 16 | 55 | 74 | 93 | 105 | 124 | 134 | 13 | 9 |
| medium | 16 | 55 | 74 | 91 | 104 | 123 | 134 | 12 | 9 |
| output | 16 | 55 | 75 | 89 | 104 | 123 | 135 | 11 | 8 |
| large | 16 | 55 | 74 | 91 | 104 | 123 | 134 | 12 | 9 |

## Last eight requests in each job

The second column counts wrong original pairs among the first 16. The next column charges all 16 answers and updates. Code was written separately with all 16 examples. Last two columns refer to replay.

| Job | Corrections /16 | Time (s) | Code | base | calibrate | small | medium | output | large | Teacher | Fitted 4-bit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| j01 Stationery shop support | 8 | 43.270 | 5 | 6 | 7 | 6 | 5 | 5 | 5 | 6 | 6 |
| j02 Desktop bug triage | 1 | 43.622 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| j03 Neighborhood bulletin editing | 8 | 42.629 | 5 | 2 | 1 | 3 | 3 | 3 | 3 | 2 | 2 |
| j04 Studio meeting setup | 4 | 40.826 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| j05 Podcast sound collection | 7 | 51.221 | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 5 | 5 |
| j06 Window garden journal | 4 | 43.615 | 6 | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 4 |
| j07 Book circle selections | 8 | 45.943 | 6 | 4 | 4 | 2 | 2 | 2 | 2 | 2 | 2 |
| j08 Festival lost property | 5 | 45.148 | 4 | 3 | 2 | 3 | 3 | 3 | 3 | 3 | 3 |
| j09 Project app feedback | 3 | 39.958 | 7 | 7 | 6 | 7 | 7 | 7 | 7 | 6 | 6 |
| j10 Tabletop demo reports | 2 | 43.000 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| j11 Photo archive review | 3 | 44.665 | 7 | 4 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| j12 Costume library returns | 4 | 41.861 | 4 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| j13 Choir rehearsal notes | 4 | 42.540 | 6 | 7 | 6 | 7 | 7 | 7 | 7 | 7 | 7 |
| j14 Language study cards | 7 | 40.389 | 6 | 4 | 3 | 5 | 5 | 4 | 5 | 5 | 4 |
| j15 Picnic recipe picks | 3 | 45.529 | 7 | 7 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| j16 Morning walking club | 6 | 45.479 | 4 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| j17 Mascot design revisions | 7 | 42.425 | 4 | 7 | 7 | 6 | 6 | 6 | 6 | 6 | 6 |
| j18 Community mailing desk | 4 | 39.404 | 4 | 4 | 4 | 3 | 3 | 4 | 3 | 3 | 3 |
| j19 Local history snippets | 3 | 48.033 | 7 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| j20 Craft transfer layouts | 6 | 48.747 | 7 | 3 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |

## Output-row replay

The teacher fits the 16 decisions per field. All comparisons below are against that teacher. Agreement counts requests with both decisions identical, including any mistakes. File size is for both fields in one job. Host times include program loading and verification.

| Program | Both /160 | Q1 | Q2 | Agreement | Gained | Lost | Bytes/job | Median ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 101 | 124 | 130 | 130 | 11 | 14 | - | - |
| unrounded | 104 | 125 | 134 | 160 | 0 | 0 | - | - |
| teacher | 104 | 125 | 134 | 160 | 0 | 0 | 9452 | 0.115 |
| rev4nearest | 104 | 126 | 134 | 152 | 3 | 3 | 2612 | 0.544 |
| rev4fit | 103 | 124 | 134 | 159 | 0 | 1 | 2612 | 0.555 |
| lora4nearest | 104 | 125 | 134 | 160 | 0 | 0 | 2612 | 0.189 |
| lora4fit | 103 | 124 | 134 | 159 | 0 | 1 | 2612 | 0.192 |
| rev8nearest | 105 | 126 | 135 | 153 | 3 | 2 | 4916 | 0.517 |
| rev8fit | 103 | 124 | 134 | 159 | 0 | 1 | 4916 | 0.524 |
| lora8nearest | 104 | 125 | 134 | 160 | 0 | 0 | 4916 | 0.174 |
| lora8fit | 104 | 125 | 134 | 160 | 0 | 0 | 4916 | 0.175 |

## Shared worker

Observed cost for a complete stream on one peer. Answer timing includes shared recording and checks. Readout variations computed later on CPU do not contribute to the worker times.

| Phase | Median ms | p95 ms | Total s |
| --- | ---: | ---: | ---: |
| Feedback requests + update | 2712.87 | 3288.71 | 878.304 |
| Scored requests | 2753.40 | 3289.67 | 445.249 |
| Of which, restore | 35.72 | 37.81 | 7.531 |
| Of which, record states | 2.85 | 4.73 | 0.645 |

The worker took 1535.483 s including setup and checks. Peak tracked device allocation reached 13,512,684,896 bytes. Peak recorded snapshot storage reached 541,851,648 bytes. The model supplied 55,296,000 bytes of states for the local replay.
