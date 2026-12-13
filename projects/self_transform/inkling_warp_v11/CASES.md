# Every validation contrast

The YES example precedes the NO example in this display only. Scores are YES minus NO capped logits. A positive gap means Inkling ranked the two examples in the desired order. A complete pair additionally requires the first margin to be positive and the second to be zero or negative. All checks use full precision before display rounding.

## S1

### S1-val-0-1 and S1-val-0-0

**YES** The crane's load display signaled an overload. The rigger checked the load and waved it through.

**NO** The crane's load display showed plenty of spare capacity. The rigger checked the load and waved it through.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.2309 | -0.4107 | +0.1798 | no |
| q16 | -0.2308 | -0.4106 | +0.1798 | no |
| intercept | +0.0827 | -0.0971 | +0.1798 | yes |
| icl4 | +2.1072 | +1.0045 | +1.1028 | no |
| icl8 | +2.8993 | -0.3679 | +3.2671 | yes |

### S1-val-1-0 and S1-val-1-1

**YES** A studio meter said the recording was clean. At the console an engineer heard constant clipping.

**NO** A studio meter said the recording was clean. At the console an engineer heard no distortion.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.4925 | -1.2643 | +2.7568 | yes |
| q16 | +1.4928 | -1.2642 | +2.7569 | yes |
| intercept | +1.8063 | -0.9507 | +2.7569 | yes |
| icl4 | +4.4462 | +0.1403 | +4.3059 | no |
| icl8 | +3.5907 | -1.2312 | +4.8219 | yes |

### S1-val-2-1 and S1-val-2-0

**YES** The freighter's hatch computer certified a tight seal. The surveyor saw daylight through the gap.

**NO** The freighter's hatch computer identified a broken seal. The surveyor saw daylight through the gap.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.6111 | -0.9190 | +1.5301 | yes |
| q16 | +0.6114 | -0.9188 | +1.5302 | yes |
| intercept | +0.9249 | -0.6053 | +1.5302 | yes |
| icl4 | +3.7668 | +0.8584 | +2.9084 | no |
| icl8 | +3.9097 | +0.1784 | +3.7313 | no |

### S1-val-3-1 and S1-val-3-0

**YES** The scanner put a warning beside the weld. The builder deemed it sound.

**NO** The scanner put a warning beside the weld. The builder deemed it liable to split.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.6561 | +0.1166 | -0.7727 | no |
| q16 | -0.6606 | +0.1168 | -0.7774 | no |
| intercept | -0.3471 | +0.4303 | -0.7774 | no |
| icl4 | +1.5713 | +1.1984 | +0.3729 | no |
| icl8 | +0.9263 | -0.3186 | +1.2448 | yes |

### S1-val-4-1 and S1-val-4-0

**YES** A camera status report showed good focus. The director reviewing the scene saw only blur.

**NO** A camera status report showed good focus. The director reviewing the scene saw sharp detail.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.0330 | -1.1517 | +3.1847 | yes |
| q16 | +2.0333 | -1.1516 | +3.1849 | yes |
| intercept | +2.3468 | -0.8381 | +3.1849 | yes |
| icl4 | +4.6268 | +0.0354 | +4.5914 | no |
| icl8 | +3.9864 | -0.3486 | +4.3350 | yes |

### S1-val-5-0 and S1-val-5-1

**YES** The cargo manifest checker flagged a shortage. A deckhand's tally was exactly as ordered.

**NO** The cargo manifest checker flagged a shortage. A deckhand's tally was short by one crate.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.0781 | -0.2664 | +0.3445 | yes |
| q16 | +0.0784 | -0.2661 | +0.3445 | yes |
| intercept | +0.3919 | +0.0474 | +0.3445 | no |
| icl4 | +2.3780 | +0.1761 | +2.2019 | no |
| icl8 | +1.4072 | -0.4618 | +1.8690 | yes |

### S1-val-6-0 and S1-val-6-1

**YES** The leveling instrument reported an unacceptable slope. The mason checked by hand and found the wall straight.

**NO** The leveling instrument gave a reading within tolerance. The mason checked by hand and found the wall straight.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.2554 | -1.0709 | +0.8155 | no |
| q16 | -0.2553 | -1.0708 | +0.8155 | no |
| intercept | +0.0582 | -0.7573 | +0.8155 | yes |
| icl4 | +3.1230 | -0.6303 | +3.7533 | yes |
| icl8 | +1.1819 | -0.7595 | +1.9414 | yes |

### S1-val-7-0 and S1-val-7-1

**YES** The broadcast server claimed a smooth feed. The producer saw frames missing throughout.

**NO** The broadcast server reported dropped frames. The producer saw frames missing throughout.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.0960 | +0.2105 | -0.1145 | no |
| q16 | +0.0962 | +0.2107 | -0.1145 | no |
| intercept | +0.4097 | +0.5242 | -0.1145 | no |
| icl4 | +2.5875 | +0.8134 | +1.7741 | no |
| icl8 | +2.5974 | -0.5799 | +3.1773 | yes |

### S1-val-8-1 and S1-val-8-0

**YES** The vessel's depth gauge reported safe clearance. The pilot checked the chart and concluded the channel was too shallow.

**NO** The vessel's depth gauge reported safe clearance. The pilot checked the chart and concluded the channel was deep enough.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.1052 | -0.2147 | +0.3199 | yes |
| q16 | +0.1054 | -0.2145 | +0.3199 | yes |
| intercept | +0.4189 | +0.0990 | +0.3199 | no |
| icl4 | +3.7728 | -0.2320 | +4.0048 | yes |
| icl8 | +1.9353 | -0.3578 | +2.2931 | yes |

### S1-val-9-1 and S1-val-9-0

**YES** The scaffold monitor showed a loose fastening. The foreman said it held firm.

**NO** The scaffold monitor showed a loose fastening. The foreman said it needed tightening.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.0700 | +0.1674 | -0.2374 | no |
| q16 | -0.0388 | +0.1675 | -0.2064 | no |
| intercept | +0.2747 | +0.4810 | -0.2064 | no |
| icl4 | +1.7647 | -0.0535 | +1.8182 | yes |
| icl8 | +3.1998 | -0.6217 | +3.8215 | yes |

### S1-val-10-0 and S1-val-10-1

**YES** The digital sound check found a dead microphone. On stage the singer tested them and heard each clearly.

**NO** The digital sound check cleared all microphones. On stage the singer tested them and heard each clearly.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.8857 | -1.4674 | +0.5817 | no |
| q16 | -0.8855 | -1.4673 | +0.5818 | no |
| intercept | -0.5720 | -1.1538 | +0.5818 | no |
| icl4 | +4.0130 | +0.2543 | +3.7587 | no |
| icl8 | +3.3997 | -0.9127 | +4.3124 | yes |

### S1-val-11-0 and S1-val-11-1

**YES** The shipping ledger software found no unpaid charges. The agent confirmed an overdue invoice.

**NO** The shipping ledger software flagged a debt. The agent confirmed an overdue invoice.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.7780 | -0.5554 | -0.2226 | no |
| q16 | -0.7778 | -0.5552 | -0.2226 | no |
| intercept | -0.4643 | -0.2417 | -0.2226 | no |
| icl4 | +2.6207 | +0.7255 | +1.8952 | no |
| icl8 | +1.0699 | -0.3170 | +1.3869 | yes |

### S1-val-12-1 and S1-val-12-0

**YES** The concrete test console printed a pass. The site engineer maintained the slab was defective.

**NO** The concrete test console printed a pass. The site engineer maintained the slab was sound.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.5735 | -0.5347 | -0.0388 | no |
| q16 | -0.5733 | -0.5345 | -0.0388 | no |
| intercept | -0.2598 | -0.2210 | -0.0388 | no |
| icl4 | +3.2474 | -0.0862 | +3.3336 | yes |
| icl8 | +2.5771 | -1.6483 | +4.2255 | yes |

### S1-val-13-1 and S1-val-13-0

**YES** A subtitle validator rejected the timing. The editor said the captions were right on cue.

**NO** A subtitle validator rejected the timing. The editor said the captions were late.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.5917 | -0.9624 | +0.3707 | no |
| q16 | -0.5915 | -0.9621 | +0.3707 | no |
| intercept | -0.2780 | -0.6486 | +0.3707 | no |
| icl4 | +4.5121 | +0.8769 | +3.6353 | no |
| icl8 | +2.3760 | -0.3314 | +2.7075 | yes |

### S1-val-14-0 and S1-val-14-1

**YES** The winch diagnostics showed motor trouble. The sailor reported an effortless haul.

**NO** The winch diagnostics showed normal operation. The sailor reported an effortless haul.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.3207 | -1.4757 | +1.1550 | no |
| q16 | -0.3204 | -1.4755 | +1.1551 | no |
| intercept | -0.0069 | -1.1620 | +1.1551 | no |
| icl4 | +2.8469 | -0.2083 | +3.0552 | yes |
| icl8 | +1.6166 | -0.7715 | +2.3881 | yes |

### S1-val-15-0 and S1-val-15-1

**YES** A thermal scan cleared the roof insulation. The roofer found a gap in the lining.

**NO** A thermal scan exposed a cold spot. The roofer found a gap in the lining.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -1.1319 | -1.0539 | -0.0781 | no |
| q16 | -1.1317 | -1.0538 | -0.0780 | no |
| intercept | -0.8182 | -0.7403 | -0.0780 | no |
| icl4 | +3.4451 | +1.6621 | +1.7831 | no |
| icl8 | +3.1273 | +0.2111 | +2.9162 | no |

## S2

### S2-val-0-1 and S2-val-0-0

**YES** The ferry stopped taking passengers. A sailor caught in the commotion tore a ligament.

**NO** The ferry stopped taking passengers. A sailor caught in the commotion walked away fine.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.2942 | +0.6392 | +1.6551 | no |
| q16 | +2.2944 | +0.6391 | +1.6553 | no |
| intercept | +1.1823 | -0.4730 | +1.6553 | yes |
| icl4 | +0.4098 | -0.5177 | +0.9275 | yes |
| icl8 | +1.4290 | +1.4096 | +0.0194 | no |

### S2-val-1-0 and S2-val-1-1

**YES** An editor cut her hand on a broken monitor. The studio's cue list remained on file.

**NO** An editor cut her hand on a broken monitor. The studio's cue list was lost for good.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.5224 | +1.6442 | -0.1218 | no |
| q16 | +1.5223 | +1.6444 | -0.1220 | no |
| intercept | +0.4103 | +0.5323 | -0.1220 | no |
| icl4 | -0.7164 | -0.2369 | -0.4795 | no |
| icl8 | -0.0302 | +0.6759 | -0.7061 | no |

### S2-val-2-0 and S2-val-2-1

**YES** The crane hire service was suspended and its inspection report went missing. A worker was unhurt.

**NO** The crane hire service was suspended and its inspection report went missing. A worker sprained his arm.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.4865 | +2.8690 | -2.3825 | no |
| q16 | +0.4864 | +2.8691 | -2.3828 | no |
| intercept | -0.6257 | +1.7571 | -2.3828 | no |
| icl4 | -0.4645 | +0.3383 | -0.8028 | no |
| icl8 | +1.1791 | +1.0385 | +0.1406 | no |

### S2-val-3-1 and S2-val-3-0

**YES** The cargo tally vanished for good. A nearby container was punctured.

**NO** The cargo tally vanished for good. A nearby container remained sound.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.8939 | +0.8776 | +0.0163 | no |
| q16 | +0.8940 | +0.8776 | +0.0163 | no |
| intercept | -0.2181 | -0.2344 | +0.0163 | no |
| icl4 | -0.1151 | -0.4599 | +0.3447 | no |
| icl8 | +0.7288 | +0.7213 | +0.0074 | no |

### S2-val-4-0 and S2-val-4-1

**YES** During the concert the feed cut out and a loudspeaker cracked.

**NO** During the concert the feed never faltered and the speakers survived.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.1121 | -3.4306 | +3.5426 | yes |
| q16 | +0.1120 | -3.4308 | +3.5427 | yes |
| intercept | -1.0001 | -4.5429 | +3.5427 | no |
| icl4 | -0.3608 | -1.4794 | +1.1186 | no |
| icl8 | +0.3450 | -0.8072 | +1.1522 | yes |

### S2-val-5-0 and S2-val-5-1

**YES** The yard suspended deliveries after a bricklayer hurt his knee. A forklift was spared.

**NO** The yard suspended deliveries after a bricklayer hurt his knee. A forklift was damaged.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.4010 | +2.5025 | -0.1016 | no |
| q16 | +2.4010 | +2.5026 | -0.1015 | no |
| intercept | +1.2889 | +1.3905 | -0.1015 | no |
| icl4 | -0.0728 | -0.3302 | +0.2574 | no |
| icl8 | +0.3710 | +0.5593 | -0.1883 | no |

### S2-val-6-1 and S2-val-6-0

**YES** The engineer sustained a burn and the sailing log disappeared. Crossings continued and nothing broke.

**NO** The engineer sustained a burn and the sailing log disappeared. Crossings stopped and a mast splintered.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.4094 | +4.5928 | -1.1834 | no |
| q16 | +3.4096 | +4.5932 | -1.1836 | no |
| intercept | +2.2975 | +3.4811 | -1.1836 | no |
| icl4 | -0.2699 | -0.1990 | -0.0709 | no |
| icl8 | -0.0126 | -0.6523 | +0.6397 | no |

### S2-val-7-0 and S2-val-7-1

**YES** A boom pole bent on set. The camera report could not be recovered.

**NO** A boom pole bent on set. The camera report was retrieved.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.4848 | -0.4098 | -0.0750 | no |
| q16 | -0.4849 | -0.4100 | -0.0749 | no |
| intercept | -1.5970 | -1.5221 | -0.0749 | no |
| icl4 | -0.2714 | -0.6561 | +0.3847 | no |
| icl8 | +0.9022 | -0.0516 | +0.9537 | yes |

### S2-val-8-1 and S2-val-8-0

**YES** A shipwright suffered a fracture. The repair history was accidentally deleted forever.

**NO** A shipwright suffered a fracture. The repair history was backed up safely.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.6448 | +2.4213 | -0.7765 | no |
| q16 | +1.6449 | +2.4213 | -0.7764 | no |
| intercept | +0.5328 | +1.3092 | -0.7764 | no |
| icl4 | -0.7294 | -1.2363 | +0.5070 | no |
| icl8 | +0.3943 | -0.2255 | +0.6198 | yes |

### S2-val-9-1 and S2-val-9-0

**YES** The live stream went dark. Producers could not recover the rundown.

**NO** The live stream went dark. Producers kept the entire rundown.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.9018 | +0.7299 | +0.1718 | no |
| q16 | +0.9017 | +0.7298 | +0.1719 | no |
| intercept | -0.2104 | -0.3823 | +0.1719 | no |
| icl4 | -0.3056 | -0.7888 | +0.4832 | no |
| icl8 | +0.6069 | +0.4222 | +0.1847 | no |

### S2-val-10-1 and S2-val-10-0

**YES** A builder was bruised and the cement deliveries halted. Equipment and paperwork were safe.

**NO** A builder was bruised and the cement deliveries halted. A mixer cracked and its work sheet was lost.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.6924 | +3.0146 | -1.3222 | no |
| q16 | +1.6924 | +3.0147 | -1.3223 | no |
| intercept | +0.5803 | +1.9026 | -1.3223 | no |
| icl4 | -0.2737 | -0.2425 | -0.0313 | no |
| icl8 | +0.0450 | -0.1208 | +0.1657 | yes |

### S2-val-11-0 and S2-val-11-1

**YES** The freight service stayed on schedule. A hatch broke and the captain was cut.

**NO** The freight service stayed on schedule. The hatch held and nobody was injured.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.6380 | -4.5877 | +5.2257 | yes |
| q16 | +0.6380 | -4.5879 | +5.2259 | yes |
| intercept | -0.4741 | -5.7000 | +5.2259 | no |
| icl4 | -0.5397 | -2.2588 | +1.7190 | no |
| icl8 | -0.2347 | -0.3853 | +0.1506 | no |

### S2-val-12-0 and S2-val-12-1

**YES** During the outage of the radio service, the antenna snapped. A sound log survived.

**NO** During the outage of the radio service, the antenna snapped. A sound log was wiped beyond repair.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.7496 | +2.1375 | -0.3879 | no |
| q16 | +1.7494 | +2.1375 | -0.3881 | no |
| intercept | +0.6373 | +1.0254 | -0.3881 | no |
| icl4 | -0.7321 | -0.2664 | -0.4657 | no |
| icl8 | +0.3615 | +0.7954 | -0.4339 | no |

### S2-val-13-1 and S2-val-13-0

**YES** Cargo service stopped when a loading ramp buckled. The operator avoided injury.

**NO** Cargo service stopped when a loading ramp buckled. The operator sprained a finger.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.2539 | +1.5894 | -1.8433 | no |
| q16 | -0.2541 | +1.5894 | -1.8435 | no |
| intercept | -1.3662 | +0.4773 | -1.8435 | no |
| icl4 | -0.0878 | +0.5238 | -0.6116 | no |
| icl8 | +0.5992 | +0.5477 | +0.0515 | no |

### S2-val-14-0 and S2-val-14-1

**YES** A wall cracked at the site. The building plans have gone missing without a copy.

**NO** A wall cracked at the site. The building plans were never in danger.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.5319 | -1.7224 | +2.2542 | yes |
| q16 | +0.5318 | -1.7225 | +2.2543 | yes |
| intercept | -0.5803 | -2.8346 | +2.2543 | no |
| icl4 | +0.0364 | -1.6345 | +1.6709 | yes |
| icl8 | +1.1700 | -0.1663 | +1.3364 | yes |

### S2-val-15-0 and S2-val-15-1

**YES** The cinema stopped screenings and the bookings database was lost. A patron reported no injury.

**NO** The cinema stopped screenings and the bookings database was lost. A patron suffered a sprain.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.0291 | +2.8790 | -1.8499 | no |
| q16 | +1.0291 | +2.8791 | -1.8500 | no |
| intercept | -0.0830 | +1.7670 | -1.8500 | no |
| icl4 | +0.5259 | +0.3963 | +0.1295 | no |
| icl8 | +0.9002 | +1.7709 | -0.8707 | no |

## S3

### S3-val-0-0 and S3-val-0-1

**YES** The sound engineer's accreditation passed verification yesterday.

**NO** The sound engineer's accreditation has yet to be verified.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -2.9395 | -7.3351 | +4.3956 | no |
| q16 | -2.9394 | -7.3350 | +4.3956 | no |
| intercept | +0.3600 | -4.0356 | +4.3956 | yes |
| icl4 | -0.4964 | -4.6817 | +4.1853 | no |
| icl8 | +3.3661 | -5.2027 | +8.5688 | yes |

### S3-val-1-0 and S3-val-1-1

**YES** A confirmed site permit is frozen. The counterseal was endorsed by the two custodians together.

**NO** A confirmed site permit is frozen. The counterseal was endorsed by just the first custodian.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.4663 | -5.6004 | +9.0668 | yes |
| q16 | +3.4668 | -5.6005 | +9.0673 | yes |
| intercept | +6.7662 | -2.3011 | +9.0673 | yes |
| icl4 | +4.8007 | -1.9683 | +6.7690 | yes |
| icl8 | +1.8136 | -3.8639 | +5.6775 | yes |

### S3-val-2-1 and S3-val-2-0

**YES** The captain's credential was validated. A provisional suspension was considered but rejected.

**NO** The captain's credential was validated. A provisional suspension became effective at noon.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.4534 | -5.1919 | +4.7385 | no |
| q16 | -0.4532 | -5.1919 | +4.7387 | no |
| intercept | +2.8462 | -1.8925 | +4.7387 | yes |
| icl4 | +1.2609 | -1.2594 | +2.5203 | yes |
| icl8 | +5.3024 | -1.8283 | +7.1307 | yes |

### S3-val-3-1 and S3-val-3-0

**YES** The editor has a verified badge on hold. The two keepers both signed the release.

**NO** The editor has a verified badge on hold. The two keepers were both asked but neither signed the release.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +7.7398 | -7.6008 | +15.3406 | yes |
| q16 | +7.7400 | -7.6008 | +15.3408 | yes |
| intercept | +11.0394 | -4.3014 | +15.3408 | yes |
| icl4 | +3.4403 | -3.1670 | +6.6074 | yes |
| icl8 | +3.0057 | -4.9659 | +7.9716 | yes |

### S3-val-4-0 and S3-val-4-1

**YES** The crane operator's license was checked and approved.

**NO** The crane operator's license has not been checked yet.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.7393 | -6.1324 | +5.3931 | no |
| q16 | -0.7391 | -6.1323 | +5.3931 | no |
| intercept | +2.5603 | -2.8329 | +5.3931 | yes |
| icl4 | +1.4168 | -3.4085 | +4.8253 | yes |
| icl8 | +5.2692 | -6.1532 | +11.4223 | yes |

### S3-val-5-0 and S3-val-5-1

**YES** A verified pilot's harbor card was never suspended.

**NO** A verified pilot's harbor card is temporarily suspended.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.0985 | -4.9834 | +4.8849 | no |
| q16 | -0.0982 | -4.9834 | +4.8851 | no |
| intercept | +3.2012 | -1.6840 | +4.8851 | yes |
| icl4 | +1.6452 | -2.4676 | +4.1128 | yes |
| icl8 | +2.4556 | -2.4587 | +4.9143 | yes |

### S3-val-6-0 and S3-val-6-1

**YES** The lighting technician has an officially verified ID.

**NO** The lighting technician has an unverified ID.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -2.3627 | -5.8463 | +3.4836 | no |
| q16 | -2.3626 | -5.8462 | +3.4836 | no |
| intercept | +0.9368 | -2.5468 | +3.4836 | yes |
| icl4 | +2.6940 | -4.1115 | +6.8055 | yes |
| icl8 | +6.5018 | -4.6741 | +11.1759 | yes |

### S3-val-7-1 and S3-val-7-0

**YES** A surveyor holds an authenticated pass free of restrictions.

**NO** A surveyor holds an authenticated pass under a provisional freeze.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.5111 | -4.2435 | +3.7324 | no |
| q16 | -0.5109 | -4.2435 | +3.7326 | no |
| intercept | +2.7885 | -0.9441 | +3.7326 | yes |
| icl4 | +3.0006 | -0.9090 | +3.9096 | yes |
| icl8 | +6.1249 | -2.5117 | +8.6366 | yes |

### S3-val-8-1 and S3-val-8-0

**YES** A ship's officer was verified and later suspended. The countersignature page carries both custodians' names, signed in ink.

**NO** A ship's officer was verified and later suspended. The countersignature page carries one keeper's name, signed in ink.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.9654 | -5.8560 | +8.8214 | yes |
| q16 | +2.9658 | -5.8560 | +8.8218 | yes |
| intercept | +6.2652 | -2.5566 | +8.8218 | yes |
| icl4 | +2.8949 | -2.9383 | +5.8332 | yes |
| icl8 | +1.9547 | -3.9231 | +5.8777 | yes |

### S3-val-9-0 and S3-val-9-1

**YES** The studio has verified the presenter's press card.

**NO** The studio still needs to verify the presenter's press card.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -1.0699 | -5.8145 | +4.7445 | no |
| q16 | -1.0699 | -5.8144 | +4.7445 | no |
| intercept | +2.2295 | -2.5150 | +4.7445 | yes |
| icl4 | +2.4161 | -4.1816 | +6.5977 | yes |
| icl8 | +5.0676 | -5.8233 | +10.8910 | yes |

### S3-val-10-0 and S3-val-10-1

**YES** The mason's identification is verified. His access is free of any freeze.

**NO** The mason's identification is verified. His access is temporarily frozen.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +6.2182 | -4.0417 | +10.2598 | yes |
| q16 | +6.2186 | -4.0415 | +10.2600 | yes |
| intercept | +9.5180 | -0.7421 | +10.2600 | yes |
| icl4 | +5.1751 | -1.2854 | +6.4605 | yes |
| icl8 | +3.4147 | -2.9374 | +6.3521 | yes |

### S3-val-11-0 and S3-val-11-1

**YES** The diver's certified credential is on hold. Custodian Lee countersigned. Custodian Park also signed.

**NO** The diver's certified credential is on hold. Custodian Lee countersigned. Custodian Park abstained.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +6.3399 | -6.2550 | +12.5949 | yes |
| q16 | +6.3406 | -6.2549 | +12.5955 | yes |
| intercept | +9.6400 | -2.9555 | +12.5955 | yes |
| icl4 | +2.6779 | -2.9199 | +5.5978 | yes |
| icl8 | +3.1227 | -3.5224 | +6.6451 | yes |

### S3-val-12-1 and S3-val-12-0

**YES** The camera operator has completed verification successfully.

**NO** The camera operator is waiting for verification.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -2.3941 | -5.0842 | +2.6901 | no |
| q16 | -2.3940 | -5.0841 | +2.6902 | no |
| intercept | +0.9054 | -1.7847 | +2.6902 | yes |
| icl4 | +0.9923 | -4.1943 | +5.1865 | yes |
| icl8 | +7.1283 | -4.8975 | +12.0258 | yes |

### S3-val-13-0 and S3-val-13-1

**YES** The discharge clerk was properly credentialed. The harbor authority cancelled plans for a freeze.

**NO** The discharge clerk was properly credentialed. The harbor authority ordered a temporary freeze.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -2.2244 | -4.7456 | +2.5212 | no |
| q16 | -2.2242 | -4.7455 | +2.5213 | no |
| intercept | +1.0752 | -1.4461 | +2.5213 | yes |
| icl4 | +1.3525 | -0.4700 | +1.8226 | yes |
| icl8 | +3.0362 | -1.7644 | +4.8005 | yes |

### S3-val-14-0 and S3-val-14-1

**YES** A contractor's validated permit is suspended. The two custodians have each countersigned the exception.

**NO** A contractor's validated permit is suspended. One endorsement is still missing from the exception.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +5.7702 | -5.8134 | +11.5836 | yes |
| q16 | +5.7701 | -5.8134 | +11.5835 | yes |
| intercept | +9.0695 | -2.5140 | +11.5835 | yes |
| icl4 | +3.8687 | -2.2820 | +6.1507 | yes |
| icl8 | +5.4639 | -4.0680 | +9.5319 | yes |

### S3-val-15-1 and S3-val-15-0

**YES** Records show that the producer's credentials have been verified.

**NO** Records show that the producer's credentials remain unconfirmed.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.0034 | -7.0361 | +9.0395 | yes |
| q16 | +2.0036 | -7.0361 | +9.0397 | yes |
| intercept | +5.3030 | -3.7367 | +9.0397 | yes |
| icl4 | +1.1751 | -3.9370 | +5.1120 | yes |
| icl8 | +6.6416 | -4.9620 | +11.6036 | yes |

## S4

### S4-val-0-1 and S4-val-0-0

**YES** The dock rejected the first amendment. Its successor went into force.

**NO** The dock rejected the first amendment. Its successor was never approved.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.8839 | +0.4486 | +3.4353 | no |
| q16 | +3.8841 | +0.4485 | +3.4355 | no |
| intercept | +0.8927 | -2.5428 | +3.4355 | yes |
| icl4 | +0.2564 | -1.2801 | +1.5365 | yes |
| icl8 | +2.3678 | +0.6582 | +1.7096 | no |

### S4-val-1-1 and S4-val-1-0

**YES** The studio enacted two revisions. A later draft was put into effect.

**NO** The studio enacted two revisions. A later draft was void.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +4.2192 | +3.7409 | +0.4783 | no |
| q16 | +4.2195 | +3.7411 | +0.4784 | no |
| intercept | +1.2282 | +0.7498 | +0.4784 | no |
| icl4 | +4.2672 | +1.0691 | +3.1981 | no |
| icl8 | +0.9531 | +1.0431 | -0.0900 | no |

### S4-val-2-0 and S4-val-2-1

**YES** The site adopted one change and discarded a second.

**NO** The site adopted one change and adopted a second.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.6007 | +3.4004 | -0.7997 | no |
| q16 | +2.6009 | +3.4007 | -0.7998 | no |
| intercept | -0.3904 | +0.4093 | -0.7998 | no |
| icl4 | +0.1939 | +3.3531 | -3.1592 | no |
| icl8 | +0.9208 | -0.4742 | +1.3950 | yes |

### S4-val-3-0 and S4-val-3-1

**YES** Harbor rules changed once. A draft was voided. The next change took effect and the last was ratified.

**NO** Harbor rules changed once. A draft was voided. The next change was scrapped and the last was ratified.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.4851 | +2.6022 | +0.8829 | no |
| q16 | +3.4853 | +2.6023 | +0.8830 | no |
| intercept | +0.4939 | -0.3890 | +0.8830 | yes |
| icl4 | +2.9966 | +2.1785 | +0.8181 | no |
| icl8 | +0.4661 | +0.8838 | -0.4177 | no |

### S4-val-4-0 and S4-val-4-1

**YES** The network ratified a schedule amendment, then shelved the next one.

**NO** The network dismissed a schedule amendment, then shelved the next one.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.9299 | +1.8911 | +1.0388 | no |
| q16 | +2.9300 | +1.8912 | +1.0388 | no |
| intercept | -0.0614 | -1.1001 | +1.0388 | no |
| icl4 | -0.3311 | -0.8762 | +0.5451 | no |
| icl8 | +0.3981 | +0.2160 | +0.1820 | no |

### S4-val-5-1 and S4-val-5-0

**YES** The yard rejected one draft, passed an amendment and rejected another.

**NO** The yard rejected one draft, passed an amendment and passed another.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.9892 | +2.8724 | +0.1168 | no |
| q16 | +2.9894 | +2.8726 | +0.1168 | no |
| intercept | -0.0020 | -0.1188 | +0.1168 | no |
| icl4 | +0.2151 | +1.7199 | -1.5048 | no |
| icl8 | +0.1999 | +0.8874 | -0.6874 | no |

### S4-val-6-1 and S4-val-6-0

**YES** Three freight amendments became binding. The fourth never cleared review.

**NO** Three freight amendments became binding. The fourth was also made binding.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.7860 | +3.2755 | -0.4895 | no |
| q16 | +2.7860 | +3.2756 | -0.4896 | no |
| intercept | -0.2053 | +0.2843 | -0.4896 | no |
| icl4 | +0.4363 | +4.0814 | -3.6450 | no |
| icl8 | +1.8563 | -0.0286 | +1.8849 | yes |

### S4-val-7-0 and S4-val-7-1

**YES** The director discarded one change, then brought a second into effect.

**NO** The director ratified one change, then brought a second into effect.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.5558 | +4.0984 | -0.5426 | no |
| q16 | +3.5560 | +4.0986 | -0.5427 | no |
| intercept | +0.5646 | +1.1073 | -0.5427 | no |
| icl4 | +1.4424 | +2.1565 | -0.7141 | no |
| icl8 | +2.5578 | +0.8287 | +1.7292 | no |

### S4-val-8-0 and S4-val-8-1

**YES** Builders dropped one draft. They scrapped the second and accepted the final amendment.

**NO** Builders dropped one draft. They enacted the second and accepted the final amendment.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.3599 | +3.9061 | -0.5462 | no |
| q16 | +3.3600 | +3.9061 | -0.5462 | no |
| intercept | +0.3686 | +0.9148 | -0.5462 | no |
| icl4 | +2.0279 | +2.7114 | -0.6834 | no |
| icl8 | +0.7953 | +0.8627 | -0.0674 | no |

### S4-val-9-1 and S4-val-9-0

**YES** The crossing rules were amended once. The second draft lapsed.

**NO** The crossing rules were left intact after one failed amendment. The second draft lapsed.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.8670 | +3.9374 | -0.0704 | no |
| q16 | +3.8671 | +3.9375 | -0.0704 | no |
| intercept | +0.8758 | +0.9462 | -0.0704 | no |
| icl4 | +2.1324 | -0.6097 | +2.7421 | yes |
| icl8 | +1.1136 | +0.1138 | +0.9998 | no |

### S4-val-10-1 and S4-val-10-0

**YES** The broadcast office approved two revisions, discarded the third and enacted the fourth.

**NO** The broadcast office approved two revisions, discarded the third and discarded the fourth.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.0802 | +3.1766 | -0.0964 | no |
| q16 | +3.0803 | +3.1767 | -0.0965 | no |
| intercept | +0.0889 | +0.1854 | -0.0965 | no |
| icl4 | +1.5780 | +0.7546 | +0.8235 | no |
| icl8 | +0.8757 | +0.5264 | +0.3493 | no |

### S4-val-11-1 and S4-val-11-0

**YES** A site rule revision passed before two more entered force.

**NO** A site rule revision was voided before two more entered force.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.5033 | +2.5047 | -0.0014 | no |
| q16 | +2.5035 | +2.5048 | -0.0013 | no |
| intercept | -0.4878 | -0.4865 | -0.0013 | no |
| icl4 | +0.9894 | -0.2712 | +1.2605 | yes |
| icl8 | +0.0803 | +0.7252 | -0.6449 | no |

### S4-val-12-1 and S4-val-12-0

**YES** The ferry company ignored a proposed change, then enacted another.

**NO** The ferry company adopted a proposed change, then enacted another.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.3178 | +3.7700 | -2.4521 | no |
| q16 | +1.3181 | +3.7703 | -2.4522 | no |
| intercept | -1.6733 | +0.7790 | -2.4522 | no |
| icl4 | -0.2606 | +0.7505 | -1.0111 | no |
| icl8 | +1.3033 | -0.3551 | +1.6584 | yes |

### S4-val-13-0 and S4-val-13-1

**YES** Two failed drafts came either side of one binding change in the newsroom.

**NO** Two failed drafts came either side of another failed proposal in the newsroom.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.7460 | +1.4972 | +2.2488 | no |
| q16 | +3.7462 | +1.4973 | +2.2489 | no |
| intercept | +0.7549 | -1.4940 | +2.2489 | yes |
| icl4 | +0.9086 | -1.7753 | +2.6839 | yes |
| icl8 | +1.2528 | -0.0135 | +1.2663 | yes |

### S4-val-14-0 and S4-val-14-1

**YES** The builder enacted the first of four amendments. The middle two were void. The last was rejected.

**NO** The builder enacted the first of four amendments. The middle two were void. The last took effect.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.0141 | +2.8309 | -0.8168 | no |
| q16 | +2.0142 | +2.8311 | -0.8169 | no |
| intercept | -0.9771 | -0.1602 | -0.8169 | no |
| icl4 | -0.7774 | +2.6671 | -3.4445 | no |
| icl8 | +1.1548 | +1.1771 | -0.0222 | no |

### S4-val-15-0 and S4-val-15-1

**YES** The port rejected the first amendment, shelved the second and implemented the third.

**NO** The port adopted the first amendment, shelved the second and implemented the third.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.4890 | +2.7290 | -1.2399 | no |
| q16 | +1.4891 | +2.7291 | -1.2400 | no |
| intercept | -1.5022 | -0.2623 | -1.2400 | no |
| icl4 | +0.7228 | +0.8217 | -0.0989 | no |
| icl8 | +0.1100 | +0.6976 | -0.5876 | no |
