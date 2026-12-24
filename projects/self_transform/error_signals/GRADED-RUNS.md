# Graded runs that could serve as development data

Paths are under `projects/self_transform/`. "One more reading" means that the saved text has to be read by the model once to get token scores and states. No run saved token scores for a written answer.

## Answers of one word or one choice
| Run | Answers | Wrong | Signals saved |
| --- | ---: | ---: | --- |
| `readouts/`, test | 240 | 78 | Yes/No gap after every pass |
| `coda_skip/` | 480 | 112 | Yes/No gap |
| `helper_screen/`, forced at once | 480 | 250 | All option scores after passes 1, 2 and 3. **Used in `saved_choices.py`** |
| `helper_screen/`, three thinking arms | 480 each | 3, 6, 6 | Final option scores, thought length. Too few errors |
| `consultation/`, the v16 recording | 960 | 117 | Scores in the repo, states on Jupiter. **Used in `saved_states.py`** |
| `lesson_choice/`, plain arm | 120 | 38 | Yes/No gap |

## Written answers
| Run | Answers | Wrong | Signals saved |
| --- | ---: | ---: | --- |
| `lora_function/char/`, draw 1, at once | 240 | 197 | Text only. One more reading |
| `lora_function/char/`, draw 1, after a thought | 240 | 41 | Text and thought length. **Used in `saved_written.py`** |
| `lora_function/char/trained/`, stock at once | 240 | 158 | Text only. One more reading |
| `lora_function/ceam/`, at once / long / near | 40 / 12 / 60 | 24 / 9 / 32 | Text only. One more reading |
| `lora_function/state/`, at once | 120 | 109 | Text only. Nearly all wrong |
| `lora_function/state/`, thinking 0.1 and 0.2 | 120 each | 1, 3 | Too few errors |
| `lora_function/swift/`, stock | 240 | 2 | Too few errors |
| `lora_function/calls/`, six arms | 48 each | 47, 40, 41, 10, 6, 2 | Text only. Few questions |
| `wgsl/`, thinking / at once | 24 an arm | 6, 9, 9 / 18, 14 | Text only. Few questions. The sealed 48 are closed |
| `lora_function/quick/sql/`, round 1, `stock` and `few` | 128 each | 36, 31 | Text only. Answers and marks were closed to the author of this plan |
| The same, round 2, up to six stock arms | 128 each | not graded yet | Text only |

**Answers after a thought cannot be read again,** because their thoughts are in closed files. Without the thought, the scores would not be the ones Inkling had.

**None of these is enough for the SQL test.** It needs new development data: queries written at once, and many of them on each database.
