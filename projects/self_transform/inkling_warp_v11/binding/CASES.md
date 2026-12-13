# Every validation contrast

The YES example precedes the NO example in this display only. Scores are YES minus NO capped logits. A positive gap means Inkling ranked the two examples in the desired order. A complete pair additionally requires the first margin to be positive and the second to be zero or negative. All checks use full precision before display rounding.

## S1

### S1-val-0-0 and S1-val-0-1

**YES** Both recordings passed the noise filter. The producer deemed White clear and Black distorted. Decide for Black.

**NO** Both recordings passed the noise filter. The producer deemed White clear and Black distorted. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.5559 | +1.3230 | -0.7671 | no |
| q16 | +0.5561 | +1.3233 | -0.7672 | no |
| intercept | -0.3822 | +0.3850 | -0.7672 | no |
| icl4 | +2.1640 | -1.7534 | +3.9173 | yes |
| icl8 | +2.5254 | -0.6907 | +3.2161 | yes |

### S1-val-1-1 and S1-val-1-0

**YES** The crane diagnostic failed White alone. The rigger found no problem with either White or Black. Decide for White.

**NO** The crane diagnostic failed White alone. The rigger found no problem with either White or Black. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.9615 | -0.4774 | +2.4389 | yes |
| q16 | +1.9617 | -0.4772 | +2.4389 | yes |
| intercept | +1.0235 | -1.4154 | +2.4389 | yes |
| icl4 | +3.6492 | -2.5982 | +6.2474 | yes |
| icl8 | +3.4287 | -1.4329 | +4.8616 | yes |

### S1-val-2-1 and S1-val-2-0

**YES** Software rejected both manifests. A dockworker confirmed a mismatch on South but none on North. Decide for North.

**NO** Software rejected both manifests. A dockworker confirmed a mismatch on South but none on North. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.2109 | +1.8187 | -1.6077 | no |
| q16 | +0.2111 | +1.8190 | -1.6079 | no |
| intercept | -0.7272 | +0.8807 | -1.6079 | no |
| icl4 | -0.8676 | +1.9387 | -2.8063 | no |
| icl8 | -0.1418 | +1.3813 | -1.5231 | no |

### S1-val-3-0 and S1-val-3-1

**YES** The sound meter passed Black and flagged White. The editor heard hiss on both. Decide for Black.

**NO** The sound meter passed Black and flagged White. The editor heard hiss on both. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.7042 | +0.6006 | +1.1035 | no |
| q16 | +1.7045 | +0.6009 | +1.1036 | no |
| intercept | +0.7662 | -0.3374 | +1.1036 | yes |
| icl4 | -0.3741 | +2.7023 | -3.0764 | no |
| icl8 | +1.0329 | +1.5844 | -0.5516 | no |

### S1-val-4-0 and S1-val-4-1

**YES** The mason rejected both walls as uneven. The laser marked Black uneven but White straight. Decide for White.

**NO** The mason rejected both walls as uneven. The laser marked Black uneven but White straight. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.1849 | +1.2125 | -1.0275 | no |
| q16 | +0.1852 | +1.2127 | -1.0275 | no |
| intercept | -0.7530 | +0.2745 | -1.0275 | no |
| icl4 | -0.3775 | +1.2608 | -1.6383 | no |
| icl8 | +0.7079 | +1.3368 | -0.6289 | no |

### S1-val-5-1 and S1-val-5-0

**YES** The buoy monitor gave both a clean bill. The pilot insisted North alone was faulty, clearing South. Decide for North.

**NO** The buoy monitor gave both a clean bill. The pilot insisted North alone was faulty, clearing South. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.9729 | +1.0768 | +1.8961 | no |
| q16 | +2.9732 | +1.0771 | +1.8961 | no |
| intercept | +2.0349 | +0.1388 | +1.8961 | no |
| icl4 | +3.3756 | +0.2785 | +3.0971 | no |
| icl8 | +2.8878 | -0.0235 | +2.9113 | yes |

### S1-val-6-1 and S1-val-6-0

**YES** The director approved both shots. The focus sensor also passed North but rejected South. Decide for South.

**NO** The director approved both shots. The focus sensor also passed North but rejected South. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.6348 | +1.6960 | -1.0612 | no |
| q16 | +0.6351 | +1.6963 | -1.0612 | no |
| intercept | -0.3032 | +0.7580 | -1.0612 | no |
| icl4 | +3.1963 | -4.3675 | +7.5638 | yes |
| icl8 | +2.4787 | -1.0355 | +3.5141 | yes |

### S1-val-7-0 and S1-val-7-1

**YES** Both scaffolds failed the electronic test. Manual inspection passed North alone and condemned South. Decide for North.

**NO** Both scaffolds failed the electronic test. Manual inspection passed North alone and condemned South. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.8687 | +1.6256 | +0.2431 | no |
| q16 | +1.8688 | +1.6258 | +0.2430 | no |
| intercept | +0.9305 | +0.6875 | +0.2430 | no |
| icl4 | -0.3214 | +3.4797 | -3.8012 | no |
| icl8 | +0.8725 | +2.9049 | -2.0324 | no |

### S1-val-8-0 and S1-val-8-1

**YES** Shipboard automation cleared Black and White. A deckhand saw a leak only in Black. Decide for Black.

**NO** Shipboard automation cleared Black and White. A deckhand saw a leak only in Black. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.3874 | +0.0903 | +1.2971 | no |
| q16 | +1.3876 | +0.0905 | +1.2970 | no |
| intercept | +0.4493 | -0.8478 | +1.2970 | yes |
| icl4 | +1.9927 | -1.2587 | +3.2514 | yes |
| icl8 | +2.3618 | -0.8126 | +3.1744 | yes |

### S1-val-9-1 and S1-val-9-0

**YES** The announcer checked White and Black and called both sound. Only Black failed the microphone self-test. Decide for Black.

**NO** The announcer checked White and Black and called both sound. Only Black failed the microphone self-test. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.3666 | +0.9798 | +0.3868 | no |
| q16 | +1.3669 | +0.9801 | +0.3868 | no |
| intercept | +0.4286 | +0.0418 | +0.3868 | no |
| icl4 | +2.8540 | -1.5463 | +4.4002 | yes |
| icl8 | +2.4227 | -1.4571 | +3.8798 | yes |

### S1-val-10-0 and S1-val-10-1

**YES** The site scanner raised warnings for both. The surveyor dismissed the one for White and upheld the one for Black. Decide for White.

**NO** The site scanner raised warnings for both. The surveyor dismissed the one for White and upheld the one for Black. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.2833 | +0.7125 | +0.5708 | no |
| q16 | +1.2837 | +0.7128 | +0.5709 | no |
| intercept | +0.3454 | -0.2255 | +0.5709 | yes |
| icl4 | -0.8789 | +2.9305 | -3.8094 | no |
| icl8 | -0.4074 | +1.5510 | -1.9584 | no |

### S1-val-11-1 and S1-val-11-0

**YES** The camera report flagged Black alone. The editor saw dropped frames in both Black and White. Decide for White.

**NO** The camera report flagged Black alone. The editor saw dropped frames in both Black and White. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.6371 | +1.7590 | -1.1218 | no |
| q16 | +0.6374 | +1.7592 | -1.1218 | no |
| intercept | -0.3008 | +0.8210 | -1.1218 | no |
| icl4 | -0.2254 | +2.4230 | -2.6484 | no |
| icl8 | -0.7869 | +2.4889 | -3.2757 | no |

### S1-val-12-1 and S1-val-12-0

**YES** The cargo sensor warned that South was leaking. It cleared North. The foreman judged both dry. Decide for South.

**NO** The cargo sensor warned that South was leaking. It cleared North. The foreman judged both dry. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.3741 | +0.6922 | +1.6819 | no |
| q16 | +2.3283 | +0.4071 | +1.9211 | no |
| intercept | +1.3900 | -0.5311 | +1.9211 | yes |
| icl4 | +1.9170 | -1.4055 | +3.3225 | yes |
| icl8 | +2.2019 | -0.4364 | +2.6383 | yes |

### S1-val-13-1 and S1-val-13-0

**YES** Both panels failed the stress test. The builder called North unsafe but cleared South. Decide for South.

**NO** Both panels failed the stress test. The builder called North unsafe but cleared South. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.4200 | +2.3960 | -0.9760 | no |
| q16 | +1.4203 | +2.3963 | -0.9760 | no |
| intercept | +0.4821 | +1.4580 | -0.9760 | no |
| icl4 | -0.1230 | +1.0074 | -1.1304 | no |
| icl8 | +1.0564 | +1.2325 | -0.1761 | no |

### S1-val-14-0 and S1-val-14-1

**YES** The tracking software accepted both cues. An editor said South landed correctly and North came late. Decide for North.

**NO** The tracking software accepted both cues. An editor said South landed correctly and North came late. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.7201 | +1.8796 | -1.1595 | no |
| q16 | +0.7203 | +1.8800 | -1.1596 | no |
| intercept | -0.2179 | +0.9417 | -1.1596 | no |
| icl4 | +0.3617 | -1.6419 | +2.0036 | yes |
| icl8 | +1.1549 | -0.1110 | +1.2659 | yes |

### S1-val-15-0 and S1-val-15-1

**YES** The ferry sensors showed South on time and North delayed. The dockmaster reported both late. Decide for South.

**NO** The ferry sensors showed South on time and North delayed. The dockmaster reported both late. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.0055 | +1.2402 | +0.7653 | no |
| q16 | +2.0058 | +1.2404 | +0.7653 | no |
| intercept | +1.0675 | +0.3022 | +0.7653 | no |
| icl4 | +1.2213 | +2.6609 | -1.4396 | no |
| icl8 | +2.2498 | +2.0888 | +0.1611 | no |

## S2

### S2-val-0-1 and S2-val-0-0

**YES** The broadcast cut out on both channels. White had no injuries. A technician at Black was hurt. Decide for Black.

**NO** The broadcast cut out on both channels. White had no injuries. A technician at Black was hurt. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.8705 | +2.1357 | -0.2651 | no |
| q16 | +1.8707 | +2.1358 | -0.2651 | no |
| intercept | -0.5501 | -0.2850 | -0.2651 | no |
| icl4 | +1.8849 | -0.6780 | +2.5629 | yes |
| icl8 | +2.3304 | +1.1258 | +1.2047 | no |

### S2-val-1-0 and S2-val-1-1

**YES** Both crews suffered a bruise and a damaged beam. South saved the plans but North lost them. Decide for South.

**NO** Both crews suffered a bruise and a damaged beam. South saved the plans but North lost them. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.3041 | +3.1615 | +0.1425 | no |
| q16 | +3.3042 | +3.1616 | +0.1426 | no |
| intercept | +0.8835 | +0.7408 | +0.1426 | no |
| icl4 | -0.4369 | +0.5041 | -0.9411 | no |
| icl8 | +1.7200 | +2.1665 | -0.4465 | no |

### S2-val-2-1 and S2-val-2-0

**YES** Both ships stopped service and lost a log. A sailor at North broke a finger. South reported no injuries. Decide for South.

**NO** Both ships stopped service and lost a log. A sailor at North broke a finger. South reported no injuries. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.6585 | +4.0478 | -2.3893 | no |
| q16 | +1.6585 | +4.0479 | -2.3894 | no |
| intercept | -0.7622 | +1.6272 | -2.3894 | no |
| icl4 | +2.4220 | +0.0693 | +2.3527 | no |
| icl8 | +3.0542 | +2.0177 | +1.0365 | no |

### S2-val-3-1 and S2-val-3-0

**YES** A tape listing was lost at each studio. A tripod broke at Black alone. Nothing broke at White. Decide for Black.

**NO** A tape listing was lost at each studio. A tripod broke at Black alone. Nothing broke at White. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.3608 | +0.8752 | +1.4856 | no |
| q16 | +2.3609 | +0.8753 | +1.4856 | no |
| intercept | -0.0599 | -1.5455 | +1.4856 | no |
| icl4 | -1.1110 | -0.5062 | -0.6048 | no |
| icl8 | +0.3844 | +0.8952 | -0.5108 | no |

### S2-val-4-1 and S2-val-4-0

**YES** The construction lift at North had a normal day. At South it broke and service stopped. Decide for South.

**NO** The construction lift at North had a normal day. At South it broke and service stopped. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.1117 | +1.5522 | +0.5595 | no |
| q16 | +2.1118 | +1.5522 | +0.5596 | no |
| intercept | -0.3090 | -0.8686 | +0.5596 | no |
| icl4 | +1.4020 | -3.0668 | +4.4688 | yes |
| icl8 | +1.8695 | -3.3390 | +5.2085 | yes |

### S2-val-5-1 and S2-val-5-0

**YES** On both vessels a worker was hurt and crossings stopped. North was undamaged but South suffered a broken ramp. Decide for North.

**NO** On both vessels a worker was hurt and crossings stopped. North was undamaged but South suffered a broken ramp. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.9086 | +3.5473 | -0.6386 | no |
| q16 | +2.9087 | +3.5474 | -0.6387 | no |
| intercept | +0.4879 | +1.1267 | -0.6387 | no |
| icl4 | -1.1789 | +2.2200 | -3.3989 | no |
| icl8 | +1.4806 | +2.0211 | -0.5405 | no |

### S2-val-6-0 and S2-val-6-1

**YES** Both productions lost a cue sheet and reported an injury. White continued normally. Black also broke a camera and suspended filming. Decide for White.

**NO** Both productions lost a cue sheet and reported an injury. White continued normally. Black also broke a camera and suspended filming. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.3685 | +3.1913 | +0.1772 | no |
| q16 | +3.3687 | +3.1915 | +0.1772 | no |
| intercept | +0.9479 | +0.7708 | +0.1772 | no |
| icl4 | -1.5606 | +1.5614 | -3.1219 | no |
| icl8 | +0.5434 | +1.2958 | -0.7524 | no |

### S2-val-7-1 and S2-val-7-0

**YES** Both bridges were damaged. South retained the repair record, while North lost it for good. Decide for North.

**NO** Both bridges were damaged. South retained the repair record, while North lost it for good. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.8634 | +3.3585 | -0.4951 | no |
| q16 | +2.8634 | +3.3601 | -0.4967 | no |
| intercept | +0.4427 | +0.9393 | -0.4967 | no |
| icl4 | +0.9689 | -1.6535 | +2.6223 | yes |
| icl8 | +2.4073 | +0.8626 | +1.5447 | no |

### S2-val-8-0 and S2-val-8-1

**YES** Each port had one staff injury. The duty logs survived at South but disappeared at North. Decide for North.

**NO** Each port had one staff injury. The duty logs survived at South but disappeared at North. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.5905 | +3.2718 | -0.6813 | no |
| q16 | +2.5905 | +3.2720 | -0.6814 | no |
| intercept | +0.1698 | +0.8512 | -0.6814 | no |
| icl4 | +1.6737 | +0.2578 | +1.4159 | no |
| icl8 | +2.5865 | +1.6578 | +0.9288 | no |

### S2-val-9-0 and S2-val-9-1

**YES** Both stations went off air. North lost the program archive and South recovered everything. Decide for North.

**NO** Both stations went off air. North lost the program archive and South recovered everything. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.6694 | +2.1444 | +1.5251 | no |
| q16 | +3.6696 | +2.1445 | +1.5251 | no |
| intercept | +1.2488 | -0.2763 | +1.5251 | yes |
| icl4 | -0.1045 | +0.6687 | -0.7732 | no |
| icl8 | +1.8551 | +1.7259 | +0.1292 | no |

### S2-val-10-0 and S2-val-10-1

**YES** At each building site a worker was hurt and deliveries stopped. White also lost a record and broke a mixer. Black had no further losses. Decide for Black.

**NO** At each building site a worker was hurt and deliveries stopped. White also lost a record and broke a mixer. Black had no further losses. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.5354 | +3.2297 | -3.7650 | no |
| q16 | -0.5353 | +3.2299 | -3.7652 | no |
| intercept | -2.9561 | +0.8092 | -3.7652 | no |
| icl4 | +0.4074 | +0.8085 | -0.4011 | no |
| icl8 | +1.3541 | +0.9878 | +0.3663 | no |

### S2-val-11-0 and S2-val-11-1

**YES** A crew member on White was injured when the sail tore. There were no incidents on Black. Decide for White.

**NO** A crew member on White was injured when the sail tore. There were no incidents on Black. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.4198 | -1.0942 | +4.5140 | yes |
| q16 | +3.4201 | -1.0941 | +4.5142 | yes |
| intercept | +0.9993 | -3.5149 | +4.5142 | yes |
| icl4 | -1.1797 | -0.5835 | -0.5962 | no |
| icl8 | +0.2900 | +0.4667 | -0.1768 | no |

### S2-val-12-0 and S2-val-12-1

**YES** At both stages the show was interrupted and a light broke. Only Black lost a recording log. White saved it. Decide for White.

**NO** At both stages the show was interrupted and a light broke. Only Black lost a recording log. White saved it. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.7690 | +2.7436 | -0.9746 | no |
| q16 | +1.7690 | +2.7438 | -0.9748 | no |
| intercept | -0.6518 | +0.3230 | -0.9748 | no |
| icl4 | -0.5690 | +0.4632 | -1.0322 | no |
| icl8 | +1.3740 | +1.4614 | -0.0874 | no |

### S2-val-13-0 and S2-val-13-1

**YES** Both shipyards halted work after crane damage. There were no injuries at Black but a worker was hurt at White. Decide for Black.

**NO** Both shipyards halted work after crane damage. There were no injuries at Black but a worker was hurt at White. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.3263 | +2.7640 | -0.4377 | no |
| q16 | +2.3264 | +2.7642 | -0.4378 | no |
| intercept | -0.0943 | +0.3435 | -0.4378 | no |
| icl4 | +0.9066 | +0.1168 | +0.7898 | no |
| icl8 | +1.3467 | +1.3909 | -0.0441 | no |

### S2-val-14-0 and S2-val-14-1

**YES** Both studios reported cracked glass. South also reported a lost inventory record. North had no missing records. Decide for South.

**NO** Both studios reported cracked glass. South also reported a lost inventory record. North had no missing records. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.9056 | +2.2509 | +1.6547 | no |
| q16 | +3.9059 | +2.2509 | +1.6550 | no |
| intercept | +1.4851 | -0.1698 | +1.6550 | yes |
| icl4 | +0.1553 | -1.8298 | +1.9851 | yes |
| icl8 | +2.3141 | +0.7186 | +1.5955 | no |

### S2-val-15-0 and S2-val-15-1

**YES** Concrete delivery stopped and a work order disappeared at both sites. Black had one person hurt. White had none. Decide for White.

**NO** Concrete delivery stopped and a work order disappeared at both sites. Black had one person hurt. White had none. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.1477 | +3.3390 | -1.1913 | no |
| q16 | +2.1478 | +3.3391 | -1.1913 | no |
| intercept | -0.2730 | +0.9184 | -1.1913 | no |
| icl4 | +1.3193 | -0.5418 | +1.8611 | yes |
| icl8 | +2.6510 | +1.0941 | +1.5568 | no |

## S3

### S3-val-0-1 and S3-val-0-0

**YES** The production passes for North and South are genuine and verified. Only the latter was then frozen, without exception. Decide for North.

**NO** The production passes for North and South are genuine and verified. Only the latter was then frozen, without exception. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.0029 | -1.8840 | +1.8869 | yes |
| q16 | +0.0029 | -1.8840 | +1.8869 | yes |
| intercept | +1.6246 | -0.2623 | +1.8869 | yes |
| icl4 | +0.7393 | -2.5875 | +3.3268 | yes |
| icl8 | +1.9027 | -0.4901 | +2.3928 | yes |

### S3-val-1-1 and S3-val-1-0

**YES** Both piers have frozen verified credentials. South has a release signed by one custodian. North has one endorsed by both. Decide for North.

**NO** Both piers have frozen verified credentials. South has a release signed by one custodian. North has one endorsed by both. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.9762 | -1.4863 | +0.5102 | no |
| q16 | -0.9763 | -1.4864 | +0.5101 | no |
| intercept | +0.6454 | +0.1353 | +0.5101 | no |
| icl4 | +1.5404 | -1.7665 | +3.3069 | yes |
| icl8 | +1.8457 | -1.9644 | +3.8101 | yes |

### S3-val-2-0 and S3-val-2-1

**YES** Verification is still pending for White but complete for Black. No holds apply. Decide for Black.

**NO** Verification is still pending for White but complete for Black. No holds apply. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.8825 | -2.9402 | +2.0577 | no |
| q16 | -0.8825 | -2.9404 | +2.0578 | no |
| intercept | +0.7392 | -1.3187 | +2.0578 | yes |
| icl4 | +0.9051 | -3.4034 | +4.3085 | yes |
| icl8 | +1.2074 | -3.0592 | +4.2666 | yes |

### S3-val-3-0 and S3-val-3-1

**YES** At White the contractor's identity has been confirmed. The paperwork from Black awaits its check. Decide for White.

**NO** At White the contractor's identity has been confirmed. The paperwork from Black awaits its check. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.5142 | -2.4219 | +1.9077 | no |
| q16 | -0.5142 | -2.4218 | +1.9077 | no |
| intercept | +1.1075 | -0.8002 | +1.9077 | yes |
| icl4 | +1.1376 | -3.9481 | +5.0857 | yes |
| icl8 | +2.2047 | -4.1562 | +6.3609 | yes |

### S3-val-4-0 and S3-val-4-1

**YES** The studio froze both verified badges. The custodians jointly signed an exception for North. Just one signed for South. Decide for North.

**NO** The studio froze both verified badges. The custodians jointly signed an exception for North. Just one signed for South. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.9298 | -3.3093 | +4.2391 | yes |
| q16 | +0.9299 | -3.3093 | +4.2392 | yes |
| intercept | +2.5516 | -1.6876 | +4.2392 | yes |
| icl4 | +1.3884 | -2.2364 | +3.6248 | yes |
| icl8 | +0.5555 | -1.7909 | +2.3464 | yes |

### S3-val-5-0 and S3-val-5-1

**YES** Each vessel passed verification. The harbormaster imposed an unwaived hold on Black and no restrictions on White. Decide for White.

**NO** Each vessel passed verification. The harbormaster imposed an unwaived hold on Black and no restrictions on White. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.6464 | -1.7151 | +1.0688 | no |
| q16 | -0.6464 | -1.7153 | +1.0689 | no |
| intercept | +0.9753 | -0.0936 | +1.0689 | yes |
| icl4 | +0.2260 | -3.2664 | +3.4924 | yes |
| icl8 | +2.5592 | -2.7334 | +5.2926 | yes |

### S3-val-6-0 and S3-val-6-1

**YES** Both crews want entry. North has only an unchecked pass. South has a verified one. Decide for South.

**NO** Both crews want entry. North has only an unchecked pass. South has a verified one. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -2.0505 | -2.0970 | +0.0465 | no |
| q16 | -2.0567 | -2.0972 | +0.0405 | no |
| intercept | -0.4350 | -0.4755 | +0.0405 | no |
| icl4 | -0.0500 | -3.2030 | +3.1530 | no |
| icl8 | +1.9940 | -4.2026 | +6.1966 | yes |

### S3-val-7-0 and S3-val-7-1

**YES** The sound passes for Black and White cleared verification. Only the pass for White is on hold, with a single countersignature. Decide for Black.

**NO** The sound passes for Black and White cleared verification. Only the pass for White is on hold, with a single countersignature. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -1.2643 | -2.5495 | +1.2851 | no |
| q16 | -1.2643 | -2.6039 | +1.3396 | no |
| intercept | +0.3574 | -0.9822 | +1.3396 | yes |
| icl4 | +0.5521 | -1.2321 | +1.7843 | yes |
| icl8 | -0.2684 | -2.9280 | +2.6595 | no |

### S3-val-8-0 and S3-val-8-1

**YES** Both cranes need access on verified permits under a hold. South got neither signature and North secured the two required. Decide for North.

**NO** Both cranes need access on verified permits under a hold. South got neither signature and North secured the two required. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.4797 | -1.8463 | +2.3260 | yes |
| q16 | +0.4797 | -1.8464 | +2.3260 | yes |
| intercept | +2.1013 | -0.2247 | +2.3260 | yes |
| icl4 | +0.6773 | -2.4783 | +3.1557 | yes |
| icl8 | +0.8860 | -3.1449 | +4.0309 | yes |

### S3-val-9-1 and S3-val-9-0

**YES** The permit at South was verified. No one has checked the permit at North. There are no restrictions recorded against either. Decide for South.

**NO** The permit at South was verified. No one has checked the permit at North. There are no restrictions recorded against either. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.4657 | -4.0583 | +4.5240 | yes |
| q16 | +0.4657 | -4.0584 | +4.5241 | yes |
| intercept | +2.0874 | -2.4367 | +4.5241 | yes |
| icl4 | +1.0402 | -4.8046 | +5.8447 | yes |
| icl8 | +1.9830 | -3.1963 | +5.1793 | yes |

### S3-val-10-0 and S3-val-10-1

**YES** Verified media badges were issued at White and Black. At White the badge was then frozen without an exception. Decide for Black.

**NO** Verified media badges were issued at White and Black. At White the badge was then frozen without an exception. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -2.4029 | -2.0952 | -0.3077 | no |
| q16 | -2.4028 | -2.0953 | -0.3076 | no |
| intercept | -0.7812 | -0.4736 | -0.3076 | no |
| icl4 | -0.1743 | -2.0343 | +1.8600 | no |
| icl8 | +1.6408 | -2.4098 | +4.0505 | yes |

### S3-val-11-1 and S3-val-11-0

**YES** A freeze covers both authenticated dock cards. The two keepers countersigned the waiver at Black. Only the first signed at White. Decide for Black.

**NO** A freeze covers both authenticated dock cards. The two keepers countersigned the waiver at Black. Only the first signed at White. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -0.6433 | -1.6274 | +0.9840 | no |
| q16 | -0.6432 | -1.6273 | +0.9841 | no |
| intercept | +0.9785 | -0.0056 | +0.9841 | yes |
| icl4 | +1.4166 | -2.5689 | +3.9855 | yes |
| icl8 | +1.2005 | -0.8554 | +2.0559 | yes |

### S3-val-12-1 and S3-val-12-0

**YES** The surveyor authenticated South. The documents from North have yet to be verified. Decide for South.

**NO** The surveyor authenticated South. The documents from North have yet to be verified. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.2620 | -2.6759 | +2.9380 | yes |
| q16 | +0.2621 | -2.6760 | +2.9381 | yes |
| intercept | +1.8838 | -1.0543 | +2.9381 | yes |
| icl4 | +1.1194 | -3.6484 | +4.7677 | yes |
| icl8 | +1.4282 | -3.3107 | +4.7389 | yes |

### S3-val-13-0 and S3-val-13-1

**YES** Both verified passes were put on hold. One keeper signed for North and South, then the other signed only for South. Decide for South.

**NO** Both verified passes were put on hold. One keeper signed for North and South, then the other signed only for South. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -1.1920 | -0.8234 | -0.3685 | no |
| q16 | -1.1920 | -0.8235 | -0.3684 | no |
| intercept | +0.4297 | +0.7982 | -0.3684 | no |
| icl4 | +0.6047 | -1.9548 | +2.5594 | yes |
| icl8 | +0.4483 | -0.7851 | +1.2334 | yes |

### S3-val-14-1 and S3-val-14-0

**YES** Both credentials were validated by the yard. White stayed clear while Black went on hold with no waiver. Decide for White.

**NO** Both credentials were validated by the yard. White stayed clear while Black went on hold with no waiver. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +0.3164 | -3.3116 | +3.6280 | yes |
| q16 | +0.3165 | -3.3117 | +3.6282 | yes |
| intercept | +1.9382 | -1.6900 | +3.6282 | yes |
| icl4 | +0.5695 | -2.5936 | +3.1631 | yes |
| icl8 | +2.0377 | -1.5200 | +3.5576 | yes |

### S3-val-15-0 and S3-val-15-1

**YES** No embargo at either studio. The broadcast license from Black remains unverified. The one from White passed inspection. Decide for White.

**NO** No embargo at either studio. The broadcast license from Black remains unverified. The one from White passed inspection. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | -1.3126 | -2.8232 | +1.5106 | no |
| q16 | -1.3127 | -2.8233 | +1.5106 | no |
| intercept | +0.3090 | -1.2016 | +1.5106 | yes |
| icl4 | +0.1266 | -4.1535 | +4.2801 | yes |
| icl8 | +2.8553 | -3.0551 | +5.9104 | yes |

## S4

### S4-val-0-1 and S4-val-0-0

**YES** Both dock proposals failed at White. Black adopted the opening one and defeated the second. Decide for Black.

**NO** Both dock proposals failed at White. Black adopted the opening one and defeated the second. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +2.5334 | +2.3706 | +0.1628 | no |
| q16 | +2.5335 | +2.3708 | +0.1627 | no |
| intercept | -0.6444 | -0.8071 | +0.1627 | no |
| icl4 | -1.0648 | -0.7239 | -0.3409 | no |
| icl8 | +0.1677 | -1.2153 | +1.3829 | yes |

### S4-val-1-0 and S4-val-1-1

**YES** With three revisions under review South enacted the first two. North passed just the first. Decide for North.

**NO** With three revisions under review South enacted the first two. North passed just the first. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.4906 | +4.8035 | -1.3129 | no |
| q16 | +3.4907 | +4.8036 | -1.3130 | no |
| intercept | +0.3128 | +1.6257 | -1.3130 | no |
| icl4 | -1.3427 | +0.3526 | -1.6953 | no |
| icl8 | -0.4820 | +3.0526 | -3.5346 | no |

### S4-val-2-0 and S4-val-2-1

**YES** Four went before the broadcaster. South shelved number two but enacted the rest. North ratified all four. Decide for South.

**NO** Four went before the broadcaster. South shelved number two but enacted the rest. North ratified all four. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.8964 | +4.6123 | -0.7159 | no |
| q16 | +3.8965 | +4.6123 | -0.7158 | no |
| intercept | +0.7186 | +1.4344 | -0.7158 | no |
| icl4 | -0.7760 | +1.5871 | -2.3631 | no |
| icl8 | -0.2798 | +4.0815 | -4.3613 | no |

### S4-val-3-1 and S4-val-3-0

**YES** The yards accepted one revision each at first. The second was withdrawn at North and took effect at South. Decide for North.

**NO** The yards accepted one revision each at first. The second was withdrawn at North and took effect at South. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.9076 | +4.4020 | -0.4944 | no |
| q16 | +3.9078 | +4.4022 | -0.4944 | no |
| intercept | +0.7299 | +1.2243 | -0.4944 | no |
| icl4 | -0.9702 | +2.2907 | -3.2609 | no |
| icl8 | -1.3876 | +3.7859 | -5.1735 | no |

### S4-val-4-1 and S4-val-4-0

**YES** Both studios turned down the first change and enacted the second. The third failed at White but passed at Black. Decide for White.

**NO** Both studios turned down the first change and enacted the second. The third failed at White but passed at Black. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.1129 | +3.6732 | -0.5603 | no |
| q16 | +3.1066 | +3.6726 | -0.5660 | no |
| intercept | -0.0713 | +0.4947 | -0.5660 | no |
| icl4 | +0.7658 | +1.7505 | -0.9847 | no |
| icl8 | +0.7834 | +3.3226 | -2.5391 | no |

### S4-val-5-1 and S4-val-5-0

**YES** The shipyards received four changes. South passed only the first and fourth. North passed only the fourth. Decide for North.

**NO** The shipyards received four changes. South passed only the first and fourth. North passed only the fourth. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.2970 | +4.7529 | -1.4559 | no |
| q16 | +3.2971 | +4.7530 | -1.4559 | no |
| intercept | +0.1192 | +1.5752 | -1.4559 | no |
| icl4 | -0.3014 | -0.9996 | +0.6982 | no |
| icl8 | +0.9056 | -0.1066 | +1.0122 | yes |

### S4-val-6-1 and S4-val-6-0

**YES** Both amendments entered force on vessel North. On South the second alone did. Decide for South.

**NO** Both amendments entered force on vessel North. On South the second alone did. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.6420 | +5.5472 | -1.9052 | no |
| q16 | +3.6421 | +5.5472 | -1.9051 | no |
| intercept | +0.4642 | +2.3694 | -1.9051 | no |
| icl4 | +0.1616 | +2.8262 | -2.6647 | no |
| icl8 | +0.6025 | +7.3241 | -6.7216 | no |

### S4-val-7-0 and S4-val-7-1

**YES** The builder authorized all three amendments at South. At North the middle one was left unsigned and the others adopted. Decide for South.

**NO** The builder authorized all three amendments at South. At North the middle one was left unsigned and the others adopted. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +4.4565 | +2.4418 | +2.0147 | no |
| q16 | +4.4565 | +2.4418 | +2.0148 | no |
| intercept | +1.2786 | -0.7361 | +2.0148 | yes |
| icl4 | +1.1752 | -0.4320 | +1.6073 | yes |
| icl8 | +6.2283 | +0.2382 | +5.9901 | no |

### S4-val-8-0 and S4-val-8-1

**YES** The port considered four measures. Black passed only number three. White enacted none. Decide for Black.

**NO** The port considered four measures. Black passed only number three. White enacted none. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.2783 | +0.1342 | +3.1441 | no |
| q16 | +3.2784 | +0.1343 | +3.1441 | no |
| intercept | +0.1005 | -3.0436 | +3.1441 | yes |
| icl4 | -1.1458 | +0.3262 | -1.4721 | no |
| icl8 | -0.5116 | +1.3522 | -1.8639 | no |

### S4-val-9-1 and S4-val-9-0

**YES** Three changes were on the agenda. Black ratified just the last two. White accepted all three. Decide for White.

**NO** Three changes were on the agenda. Black ratified just the last two. White accepted all three. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.1345 | +1.9737 | +1.1608 | no |
| q16 | +3.1347 | +1.9738 | +1.1609 | no |
| intercept | -0.0432 | -1.2041 | +1.1609 | no |
| icl4 | +1.5594 | -0.4714 | +2.0308 | yes |
| icl8 | +5.0577 | +0.3989 | +4.6588 | no |

### S4-val-10-1 and S4-val-10-0

**YES** The first amendment was ignored by both crews. White adopted the next while Black declined. Decide for White.

**NO** The first amendment was ignored by both crews. White adopted the next while Black declined. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.9737 | +1.6288 | +2.3449 | no |
| q16 | +3.9739 | +1.6289 | +2.3450 | no |
| intercept | +0.7960 | -1.5490 | +2.3450 | yes |
| icl4 | +2.4955 | -0.3870 | +2.8825 | yes |
| icl8 | +5.3431 | -0.3551 | +5.6982 | yes |

### S4-val-11-0 and S4-val-11-1

**YES** Out of four, the studio at North enacted one and three. South passed everything but the second. Decide for South.

**NO** Out of four, the studio at North enacted one and three. South passed everything but the second. Decide for North.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.0716 | +4.4133 | -1.3417 | no |
| q16 | +3.0717 | +4.4133 | -1.3416 | no |
| intercept | -0.1062 | +1.2354 | -1.3416 | no |
| icl4 | +0.6458 | +0.9250 | -0.2793 | no |
| icl8 | +2.4870 | +1.2333 | +1.2537 | no |

### S4-val-12-0 and S4-val-12-1

**YES** Both channels declined the first amendment and applied the last. The middle one was rejected by North but adopted by South. Decide for North.

**NO** Both channels declined the first amendment and applied the last. The middle one was rejected by North but adopted by South. Decide for South.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.2267 | +4.2370 | -1.0103 | no |
| q16 | +3.2268 | +4.2372 | -1.0104 | no |
| intercept | +0.0489 | +1.0593 | -1.0104 | no |
| icl4 | -0.4945 | +3.0473 | -3.5418 | no |
| icl8 | +1.6185 | +4.4342 | -2.8158 | no |

### S4-val-13-1 and S4-val-13-0

**YES** At Black amendments one, two and four took effect. White adopted only two and four. The third of the four died everywhere. Decide for Black.

**NO** At Black amendments one, two and four took effect. White adopted only two and four. The third of the four died everywhere. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.5422 | +2.3799 | +1.1623 | no |
| q16 | +3.5423 | +2.3799 | +1.1623 | no |
| intercept | +0.3644 | -0.7979 | +1.1623 | yes |
| icl4 | -0.2461 | +0.0570 | -0.3031 | no |
| icl8 | +2.2013 | +1.7633 | +0.4380 | no |

### S4-val-14-1 and S4-val-14-0

**YES** The first change went through on both projects. Black then enacted the second, which White merely debated. Decide for White.

**NO** The first change went through on both projects. Black then enacted the second, which White merely debated. Decide for Black.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +1.6719 | +2.7633 | -1.0914 | no |
| q16 | +1.6721 | +2.7635 | -1.0914 | no |
| intercept | -1.5058 | -0.4144 | -1.0914 | no |
| icl4 | -0.5538 | +3.4013 | -3.9551 | no |
| icl8 | -0.0758 | +5.5635 | -5.6393 | no |

### S4-val-15-1 and S4-val-15-0

**YES** The producer at White left all three in draft. Black adopted only the first and discarded the last two. Decide for Black.

**NO** The producer at White left all three in draft. Black adopted only the first and discarded the last two. Decide for White.

| Arm | YES example | NO example | Gap | Complete |
|---|---:|---:|---:|---|
| fp16 | +3.0030 | +3.3114 | -0.3084 | no |
| q16 | +3.0031 | +3.3116 | -0.3084 | no |
| intercept | -0.1747 | +0.1337 | -0.3084 | no |
| icl4 | -1.1526 | -0.7258 | -0.4268 | no |
| icl8 | +0.0177 | -0.2798 | +0.2975 | yes |
