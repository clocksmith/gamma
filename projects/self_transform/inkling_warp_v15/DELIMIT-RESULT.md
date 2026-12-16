# Separating field boundaries from names solved 62 calls and added one possible combination

**The strongest fixed pair still solves 67 of 128.** Across 77 ordinary sources, a perfect chooser with the answers in hand could take an operation from one and an intact field list from another on 107 requests. A correct action exists for 127, a correct field list for 108. Even this unrealistic selection would need eight new field lists and the missing action to reach 116.

[Recomputed table](DELIMIT-TABLE.md) · [Method and fitting decisions](DELIMIT.md) · [Open grades](receipts/delimit.json)

## Three ways to put the name back

The early reader picked 107 actions, 83 lists of values and 69 complete field lists correctly. Requiring both the operation and all its fields gives **62** calls. Against the earlier [joint program](READ-RESULT.md) at that depth, it fixes seven and breaks six. The late reader has the strongest value count at 88. Nineteen of those value lists have incorrect field names. It solves 61 calls. Using the early reader for boundaries, late for actions and both for names also gives 62.

The comparison on other fitting subsets gave an eight-call gain for the early reader over its same-depth rival. That did not carry to the open requests at the same magnitude. All three miss the [80-call screen](DELIMIT.md). Stop this route before spending time on compression. No held-out claim or new model state was involved.

## Cost and replay

These are conventional logistic classifiers. The numeric arrays require 2,996,164 bytes at one depth and 5,992,328 for both. This excludes label dictionaries, input states and program code. The [earlier capture](READ-RESULT.md) took 301.21 seconds for training and development together. Each fresh fit and application for all three readers took 7.12 or 6.89 seconds on one thread on Mars. Grading took another 1.26 or 1.25 seconds. Maximum application RSS was 890,470,400 bytes. The selection run and four-fold replay took 5.91 and 14.53 seconds on repetition. Selection tables, all three private outputs and the grade records were byte-identical between repetitions.

Recount with python3 -B delimit_report.py. Only the original supplied domains and input-only token assignments entered application. The separate grading process used the published allocation's open keys. No reserved data.
