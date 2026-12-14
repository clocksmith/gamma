# Dense rotation and ordinary addition

Each error is the distance from the directly merged public LoRA divided by the size of its update. Sum squared physical errors on all thirteen sites for each release before taking the square root. Smaller is closer. The pair limit uses a lower bound on five releases and the exact finite optimum with free quarter turns on the four marked with an asterisk. It applies to the earlier adjacent-pair turn. The last column is a separate real normalization followed by one rounding, with no inverse.

| Release | Pair limit | Four-bit rank eight | Addition | Wider addition | Dense turn | Fixed pivots | Full direction | Normalize once |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [1](https://huggingface.co/sergiogmn/Inkling-2-Mini-Cyber-LoRA) | 65.7471% | 24.7139% | 17.9369% | 15.1315% | 19.8554% | 100.7421% | 8.7245% | 18.0302% |
| [2](https://huggingface.co/AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA) | 64.9606% | 24.2521% | 18.0578% | 15.1512% | 20.0143% | 100.6644% | 8.7924% | 18.1503% |
| [3](https://huggingface.co/harness-hub/Inkling-2-Mini-pi-adapted)&#42; | 65.8352% | 56.3154% | 49.6255% | 45.8429% | 50.2120% | 100.6452% | 8.7715% | 49.6348% |
| [4](https://huggingface.co/harness-hub/Inkling-2-Mini-codex-adapted)&#42; | 66.9488% | 58.2363% | 51.0782% | 47.1363% | 51.6259% | 100.5875% | 8.7554% | 51.0920% |
| [5](https://huggingface.co/harness-hub/Inkling-2-Mini-opencode-adapted)&#42; | 66.6149% | 58.7512% | 51.5718% | 47.6037% | 52.1150% | 100.5858% | 8.7662% | 51.5836% |
| [6](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA) | 51.5777% | 37.9823% | 33.1478% | 30.5048% | 34.0797% | 100.7400% | 8.4187% | 33.1724% |
| [7](https://huggingface.co/Asilarkness/blender-agent-inkling2-mini-lora-v2) | 61.8528% | 59.7135% | 52.3405% | 48.2972% | 52.8807% | 100.5912% | 8.8512% | 52.3647% |
| [8](https://huggingface.co/nielsr/inkling-2-mini-url-agent-grpo-lora)&#42; | 66.3589% | 64.2425% | 59.2097% | 56.4331% | 59.6369% | 100.5518% | 8.8159% | 59.2176% |
| [9](https://huggingface.co/Episte/inkling2-mini-kernel-nullspace) | 66.6048% | 22.8255% | 17.0045% | 14.3397% | 19.1380% | 100.6936% | 8.9111% | 17.1057% |

## Movement and row length

The first six columns measure movement from the original grid, again relative to the direct target update. The last two columns compare the lower bound on the norm of all row-length changes for addition and the upper bound for the dense turn. The scorer tests twice the latter against the former before rounding.

| Release | Addition | Wider addition | Dense turn | Fixed pivots | Full direction | Normalize once | Addition length ≥ | Turn length ≤ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 98.3889% | 98.8754% | 98.6739% | 11.6849% | 100.2921% | 98.3722% | 1.7639% | 0.0235% |
| 2 | 98.3679% | 98.8531% | 98.6706% | 11.6498% | 100.3091% | 98.3518% | 1.7734% | 0.0271% |
| 3 | 87.1241% | 89.1615% | 87.4314% | 10.8632% | 100.3517% | 87.1224% | 1.5678% | 0.1328% |
| 4 | 86.1121% | 88.3361% | 86.4108% | 10.6156% | 100.3504% | 86.1089% | 1.5363% | 0.0859% |
| 5 | 85.8622% | 88.1211% | 86.1618% | 10.6803% | 100.3512% | 85.8598% | 1.5365% | 0.0944% |
| 6 | 94.5258% | 95.4068% | 94.8279% | 11.4091% | 100.3230% | 94.5226% | 1.6271% | 0.1007% |
| 7 | 85.2098% | 87.5673% | 85.5153% | 10.4640% | 100.3577% | 85.2011% | 1.5500% | 0.0367% |
| 8 | 80.8225% | 82.7701% | 81.1089% | 10.1139% | 100.3554% | 80.8208% | 1.4580% | 0.1087% |
| 9 | 98.5509% | 98.9595% | 98.8033% | 11.5424% | 100.2548% | 98.5303% | 1.8119% | 0.0194% |

The compact dense turn beats the adjacent-pair limit on 9/9 releases, four-bit rank eight on 9/9, fixed pivots on 9/9 and its own direct addition on 0/9. It beats wider addition on 0/9. On 6/9 it stays within the specified 10% relative margin of addition. On 9/9 it more than halves the row-length error. See [the decision record](verdict.json) for all unrounded comparisons.

## Deployment and resource charges

585/585 reversible standalone checks succeeded. The scorer logged 0 rejected proposals including diagnostics. Both directions of the stack test required 156 transitions. 26/26 six-transition paths succeeded. On 13/13 sites installation order changed the resulting bytes. Each removal used three separate transitions, each with a preflight, write and both state hashes.

| Deployment | Factor or packet B | Shared axis B | Decoded factors B | Install ms | Undo ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Addition | 21,760 | 0 | 387,072–817,152 | 46.93 | 46.97 |
| Wider addition | 25,792 | 0 | 430,080–946,176 | 47.23 | 47.11 |
| Dense turn | 21,760 | 39232 | 387,072–817,152 | 68.93 | 68.82 |
| Fixed pivots | 21,760 | 39232 | 387,072–817,152 | 68.91 | 68.85 |
| Full direction | 344,064–1,376,256 | 39232 | 688,128–2,752,512 | 69.13 | 69.06 |

Median times per site on one Mac CPU thread for the reference code. Every move reconstructs the factors from its packet or uses the full reference factors. Output hashing includes both codes and scales. No assertion of GPU or resident inference latency. The 18,356-byte alphabet is common to all compact arms. At one site, nine packets plus pivots occupy 235,072 bytes, compared with 232,128 for nine wider additions before that alphabet. Each live site has 14,155,776 bytes of codes and 9,216 bytes of scales. Full direction uses the original factors and source configuration. Shared decoder code and run workspace are extra. The C kernel has two 3,072-element signed 64-bit work arrays plus 16 indices and remainders. A 64-row field tile has 786,432 int32 bytes. Its floating products and the independent verifier use additional working memory.

The run took 723.58 seconds with 264.37 for retrieval. Preparing directions and initial choices took 59.31 seconds. Fitting the two sizes took 31.62 and 37.40 seconds. Peak process RSS was 647,626,752 in native units on darwin (bytes on macOS), including the Python runtime, public input arrays, fitter and verifier.

## Per-site error and installation order

| Release / layer | Addition | Wider addition | Dense turn | Fixed pivots | Full direction | Normalize once | Stack |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [1 / 4](measured/4/01.json) | 24.5708% | 20.4740% | 26.0685% | 100.8749% | 8.9877% | 24.6418% | [States](measured/4/stack.json) |
| [2 / 4](measured/4/02.json) | 35.0444% | 28.9814% | 35.9963% | 100.4020% | 8.7929% | 35.0839% | [States](measured/4/stack.json) |
| [3 / 4](measured/4/03.json) | 62.9747% | 58.3934% | 63.3507% | 100.3666% | 8.6474% | 62.9771% | [States](measured/4/stack.json) |
| [4 / 4](measured/4/04.json) | 63.2241% | 58.6059% | 63.5706% | 100.3734% | 8.5805% | 63.2296% | [States](measured/4/stack.json) |
| [5 / 4](measured/4/05.json) | 62.5018% | 58.1276% | 62.8782% | 100.4484% | 8.9322% | 62.5071% | [States](measured/4/stack.json) |
| [6 / 4](measured/4/06.json) | 45.0078% | 41.5886% | 45.7190% | 100.6322% | 8.8671% | 45.0199% | [States](measured/4/stack.json) |
| [7 / 4](measured/4/07.json) | 58.6894% | 54.3797% | 59.1330% | 100.4685% | 8.8557% | 58.7089% | [States](measured/4/stack.json) |
| [8 / 4](measured/4/08.json) | 70.6493% | 67.7541% | 70.9423% | 100.2771% | 8.6828% | 70.6526% | [States](measured/4/stack.json) |
| [9 / 4](measured/4/09.json) | 25.7449% | 21.8180% | 27.1470% | 100.5110% | 8.9317% | 25.8117% | [States](measured/4/stack.json) |
| [1 / 6](measured/6/01.json) | 21.1762% | 17.8005% | 22.8822% | 100.5719% | 8.9022% | 21.2544% | [States](measured/6/stack.json) |
| [2 / 6](measured/6/02.json) | 23.8946% | 19.9343% | 25.3759% | 100.8911% | 8.8467% | 23.9591% | [States](measured/6/stack.json) |
| [3 / 6](measured/6/03.json) | 55.0438% | 50.8184% | 55.5473% | 100.6511% | 8.8547% | 55.0497% | [States](measured/6/stack.json) |
| [4 / 6](measured/6/04.json) | 56.6605% | 52.2412% | 57.1759% | 100.5389% | 9.3023% | 56.6734% | [States](measured/6/stack.json) |
| [5 / 6](measured/6/05.json) | 57.1616% | 52.8343% | 57.6346% | 100.4313% | 8.8889% | 57.1696% | [States](measured/6/stack.json) |
| [6 / 6](measured/6/06.json) | 42.9051% | 39.4515% | 43.6122% | 100.6201% | 8.6085% | 42.9151% | [States](measured/6/stack.json) |
| [7 / 6](measured/6/07.json) | 53.4588% | 49.1738% | 54.0124% | 100.4683% | 9.2889% | 53.4846% | [States](measured/6/stack.json) |
| [8 / 6](measured/6/08.json) | 59.5263% | 56.8545% | 59.9499% | 100.5540% | 9.0005% | 59.5342% | [States](measured/6/stack.json) |
| [9 / 6](measured/6/09.json) | 16.1738% | 13.8170% | 18.4602% | 100.6227% | 9.0647% | 16.2841% | [States](measured/6/stack.json) |
| [1 / 7](measured/7/01.json) | 28.2263% | 23.5764% | 29.4513% | 100.9351% | 8.8638% | 28.2828% | [States](measured/7/stack.json) |
| [2 / 7](measured/7/02.json) | 27.3551% | 22.9231% | 28.6428% | 100.7027% | 8.7768% | 27.4097% | [States](measured/7/stack.json) |
| [3 / 7](measured/7/03.json) | 57.7675% | 53.4306% | 58.2134% | 100.4840% | 8.7005% | 57.7707% | [States](measured/7/stack.json) |
| [4 / 7](measured/7/04.json) | 58.7631% | 54.1880% | 59.2003% | 100.4150% | 8.8502% | 58.7701% | [States](measured/7/stack.json) |
| [5 / 7](measured/7/05.json) | 56.6545% | 52.3094% | 57.0950% | 100.5217% | 8.6179% | 56.6605% | [States](measured/7/stack.json) |
| [6 / 7](measured/7/06.json) | 51.2150% | 47.4062% | 51.7445% | 100.6371% | 8.7623% | 51.2185% | [States](measured/7/stack.json) |
| [7 / 7](measured/7/07.json) | 57.7817% | 53.5181% | 58.2347% | 100.4742% | 8.7875% | 57.8009% | [States](measured/7/stack.json) |
| [8 / 7](measured/7/08.json) | 63.4284% | 60.6581% | 63.8007% | 100.4747% | 9.0738% | 63.4341% | [States](measured/7/stack.json) |
| [9 / 7](measured/7/09.json) | 21.3956% | 17.8445% | 23.2109% | 100.6361% | 9.2391% | 21.4803% | [States](measured/7/stack.json) |
| [1 / 8](measured/8/01.json) | 21.9910% | 18.2433% | 23.4852% | 100.9819% | 8.4641% | 22.0589% | [States](measured/8/stack.json) |
| [2 / 8](measured/8/02.json) | 26.2522% | 22.0337% | 27.6728% | 100.6716% | 9.0100% | 26.3148% | [States](measured/8/stack.json) |
| [3 / 8](measured/8/03.json) | 57.2477% | 53.1305% | 57.7019% | 100.5842% | 8.6775% | 57.2518% | [States](measured/8/stack.json) |
| [4 / 8](measured/8/04.json) | 59.8661% | 55.4680% | 60.2867% | 100.5354% | 8.7734% | 59.8735% | [States](measured/8/stack.json) |
| [5 / 8](measured/8/05.json) | 57.6085% | 53.4286% | 58.0394% | 100.5158% | 8.7741% | 57.6147% | [States](measured/8/stack.json) |
| [6 / 8](measured/8/06.json) | 49.2693% | 45.5751% | 49.8401% | 100.6251% | 8.5919% | 49.2750% | [States](measured/8/stack.json) |
| [7 / 8](measured/8/07.json) | 56.1626% | 51.9450% | 56.6480% | 100.4602% | 8.7825% | 56.1826% | [States](measured/8/stack.json) |
| [8 / 8](measured/8/08.json) | 67.2439% | 64.3147% | 67.5786% | 100.4479% | 8.9353% | 67.2481% | [States](measured/8/stack.json) |
| [9 / 8](measured/8/09.json) | 20.0095% | 16.9146% | 21.8438% | 100.5724% | 8.9099% | 20.0936% | [States](measured/8/stack.json) |
| [1 / 9](measured/9/01.json) | 18.7897% | 15.7965% | 20.4471% | 100.6220% | 8.2425% | 18.8664% | [States](measured/9/stack.json) |
| [2 / 9](measured/9/02.json) | 26.3785% | 22.0264% | 27.7590% | 100.7243% | 9.0741% | 26.4420% | [States](measured/9/stack.json) |
| [3 / 9](measured/9/03.json) | 57.3411% | 52.9923% | 57.8013% | 100.5958% | 8.8101% | 57.3460% | [States](measured/9/stack.json) |
| [4 / 9](measured/9/04.json) | 59.2527% | 54.8355% | 59.6716% | 100.6196% | 8.5835% | 59.2611% | [States](measured/9/stack.json) |
| [5 / 9](measured/9/05.json) | 57.1367% | 52.8890% | 57.5773% | 100.5701% | 8.6790% | 57.1439% | [States](measured/9/stack.json) |
| [6 / 9](measured/9/06.json) | 42.7868% | 39.5258% | 43.4865% | 100.4263% | 8.6156% | 42.7978% | [States](measured/9/stack.json) |
| [7 / 9](measured/9/07.json) | 55.7764% | 51.3937% | 56.2859% | 100.5503% | 8.9495% | 55.7991% | [States](measured/9/stack.json) |
| [8 / 9](measured/9/08.json) | 65.8981% | 62.9718% | 66.2617% | 100.5020% | 9.1502% | 65.9037% | [States](measured/9/stack.json) |
| [9 / 9](measured/9/09.json) | 22.6361% | 18.9380% | 24.2811% | 100.8733% | 8.9567% | 22.7114% | [States](measured/9/stack.json) |
| [1 / 10](measured/10/01.json) | 13.8295% | 11.8252% | 16.2967% | 100.3757% | 8.8423% | 13.9504% | [States](measured/10/stack.json) |
| [2 / 10](measured/10/02.json) | 16.5809% | 14.0286% | 18.5522% | 100.6284% | 8.4755% | 16.6752% | [States](measured/10/stack.json) |
| [3 / 10](measured/10/03.json) | 50.7826% | 46.9393% | 51.3557% | 100.6417% | 8.8232% | 50.7892% | [States](measured/10/stack.json) |
| [4 / 10](measured/10/04.json) | 56.3756% | 52.1001% | 56.8268% | 100.5100% | 8.7109% | 56.3843% | [States](measured/10/stack.json) |
| [5 / 10](measured/10/05.json) | 54.3415% | 50.1743% | 54.8568% | 100.4576% | 8.7699% | 54.3502% | [States](measured/10/stack.json) |
| [6 / 10](measured/10/06.json) | 31.3333% | 28.7234% | 32.2552% | 100.4865% | 8.1154% | 31.3547% | [States](measured/10/stack.json) |
| [7 / 10](measured/10/07.json) | 57.0162% | 52.6912% | 57.4503% | 100.5642% | 8.7418% | 57.0356% | [States](measured/10/stack.json) |
| [8 / 10](measured/10/08.json) | 62.3976% | 59.3592% | 62.7624% | 100.5230% | 8.6140% | 62.4020% | [States](measured/10/stack.json) |
| [9 / 10](measured/10/09.json) | 14.2468% | 12.0863% | 16.4900% | 100.4573% | 8.3975% | 14.3535% | [States](measured/10/stack.json) |
| [1 / 13](measured/13/01.json) | 19.2889% | 16.2513% | 21.1008% | 100.6276% | 8.8042% | 19.3748% | [States](measured/13/stack.json) |
| [2 / 13](measured/13/02.json) | 18.9933% | 15.9774% | 20.9430% | 100.5971% | 9.0111% | 19.0835% | [States](measured/13/stack.json) |
| [3 / 13](measured/13/03.json) | 53.4042% | 49.4025% | 53.9429% | 100.6916% | 9.0417% | 53.4103% | [States](measured/13/stack.json) |
| [4 / 13](measured/13/04.json) | 58.8103% | 54.3564% | 59.2627% | 100.6100% | 9.0752% | 58.8193% | [States](measured/13/stack.json) |
| [5 / 13](measured/13/05.json) | 58.6385% | 54.1939% | 59.0766% | 100.5960% | 8.9241% | 58.6462% | [States](measured/13/stack.json) |
| [6 / 13](measured/13/06.json) | 33.4451% | 30.9508% | 34.3729% | 100.9883% | 8.4866% | 33.4709% | [States](measured/13/stack.json) |
| [7 / 13](measured/13/07.json) | 57.0682% | 52.7326% | 57.5409% | 100.5193% | 8.9975% | 57.0895% | [States](measured/13/stack.json) |
| [8 / 13](measured/13/08.json) | 66.0292% | 62.9693% | 66.3509% | 100.5740% | 8.8924% | 66.0330% | [States](measured/13/stack.json) |
| [9 / 13](measured/13/09.json) | 20.3602% | 17.0480% | 22.0540% | 100.7544% | 8.6034% | 20.4368% | [States](measured/13/stack.json) |
| [1 / 14](measured/14/01.json) | 18.0809% | 15.3819% | 19.8697% | 100.7596% | 8.5663% | 18.1685% | [States](measured/14/stack.json) |
| [2 / 14](measured/14/02.json) | 18.7935% | 15.6906% | 20.7510% | 100.6519% | 8.9981% | 18.8830% | [States](measured/14/stack.json) |
| [3 / 14](measured/14/03.json) | 48.3818% | 44.8381% | 48.9938% | 100.5859% | 8.9369% | 48.3908% | [States](measured/14/stack.json) |
| [4 / 14](measured/14/04.json) | 54.1120% | 50.0223% | 54.6214% | 100.6659% | 9.0115% | 54.1238% | [States](measured/14/stack.json) |
| [5 / 14](measured/14/05.json) | 55.8906% | 51.5461% | 56.3801% | 100.5793% | 8.9825% | 55.8998% | [States](measured/14/stack.json) |
| [6 / 14](measured/14/06.json) | 27.6075% | 25.2580% | 28.7379% | 100.9849% | 8.3433% | 27.6430% | [States](measured/14/stack.json) |
| [7 / 14](measured/14/07.json) | 56.1448% | 51.9143% | 56.6342% | 100.7034% | 8.9897% | 56.1666% | [States](measured/14/stack.json) |
| [8 / 14](measured/14/08.json) | 58.6770% | 55.9916% | 59.1267% | 100.6998% | 8.7839% | 58.6843% | [States](measured/14/stack.json) |
| [9 / 14](measured/14/09.json) | 20.3278% | 17.0120% | 22.1571% | 100.7691% | 8.9640% | 20.4109% | [States](measured/14/stack.json) |
| [1 / 16](measured/16/01.json) | 13.2568% | 11.3515% | 15.8436% | 100.8842% | 8.8224% | 13.3947% | [States](measured/16/stack.json) |
| [2 / 16](measured/16/02.json) | 17.3637% | 14.6999% | 19.3543% | 100.5570% | 8.6874% | 17.4629% | [States](measured/16/stack.json) |
| [3 / 16](measured/16/03.json) | 44.1066% | 40.5629% | 44.8207% | 100.6499% | 8.8552% | 44.1215% | [States](measured/16/stack.json) |
| [4 / 16](measured/16/04.json) | 44.0753% | 40.4749% | 44.7366% | 100.5061% | 8.4347% | 44.0937% | [States](measured/16/stack.json) |
| [5 / 16](measured/16/05.json) | 50.4219% | 46.3837% | 50.9645% | 100.4811% | 8.5325% | 50.4342% | [States](measured/16/stack.json) |
| [6 / 16](measured/16/06.json) | 25.0346% | 22.9747% | 26.2324% | 100.6552% | 8.0641% | 25.0772% | [States](measured/16/stack.json) |
| [7 / 16](measured/16/07.json) | 48.4039% | 44.4632% | 48.9679% | 100.5675% | 8.6011% | 48.4302% | [States](measured/16/stack.json) |
| [8 / 16](measured/16/08.json) | 58.0308% | 55.2078% | 58.4281% | 100.3934% | 8.4397% | 58.0371% | [States](measured/16/stack.json) |
| [9 / 16](measured/16/09.json) | 16.1172% | 13.6829% | 18.3110% | 100.5370% | 8.8328% | 16.2260% | [States](measured/16/stack.json) |
| [1 / 18](measured/18/01.json) | 15.1375% | 12.9068% | 17.3063% | 100.9868% | 8.5463% | 15.2441% | [States](measured/18/stack.json) |
| [2 / 18](measured/18/02.json) | 11.7324% | 10.0286% | 14.7370% | 101.0715% | 8.9639% | 11.8814% | [States](measured/18/stack.json) |
| [3 / 18](measured/18/03.json) | 38.6650% | 35.5142% | 39.5190% | 100.9158% | 8.7924% | 38.6841% | [States](measured/18/stack.json) |
| [4 / 18](measured/18/04.json) | 33.0803% | 30.2499% | 34.0451% | 100.9184% | 8.5992% | 33.1149% | [States](measured/18/stack.json) |
| [5 / 18](measured/18/05.json) | 37.8603% | 34.7140% | 38.7446% | 101.0771% | 8.9526% | 37.8884% | [States](measured/18/stack.json) |
| [6 / 18](measured/18/06.json) | 25.9787% | 23.5991% | 27.2275% | 100.9807% | 8.4494% | 26.0161% | [States](measured/18/stack.json) |
| [7 / 18](measured/18/07.json) | 49.5557% | 45.4501% | 50.1539% | 100.8729% | 8.9369% | 49.5832% | [States](measured/18/stack.json) |
| [8 / 18](measured/18/08.json) | 47.0749% | 44.4867% | 47.7604% | 100.7905% | 9.0842% | 47.0944% | [States](measured/18/stack.json) |
| [9 / 18](measured/18/09.json) | 15.0624% | 12.6982% | 17.4982% | 100.9711% | 9.0213% | 15.1777% | [States](measured/18/stack.json) |
| [1 / 19](measured/19/01.json) | 20.2087% | 17.1793% | 21.9779% | 101.0445% | 8.9399% | 20.2956% | [States](measured/19/stack.json) |
| [2 / 19](measured/19/02.json) | 19.2246% | 15.9848% | 21.0126% | 101.0860% | 8.6661% | 19.3077% | [States](measured/19/stack.json) |
| [3 / 19](measured/19/03.json) | 46.0799% | 42.4136% | 46.7543% | 101.0973% | 8.9070% | 46.0925% | [States](measured/19/stack.json) |
| [4 / 19](measured/19/04.json) | 43.5066% | 40.0825% | 44.2404% | 100.7904% | 8.9135% | 43.5274% | [States](measured/19/stack.json) |
| [5 / 19](measured/19/05.json) | 46.1525% | 42.4011% | 46.7896% | 100.7899% | 8.6079% | 46.1669% | [States](measured/19/stack.json) |
| [6 / 19](measured/19/06.json) | 34.6217% | 31.9172% | 35.5517% | 100.8554% | 8.7971% | 34.6435% | [States](measured/19/stack.json) |
| [7 / 19](measured/19/07.json) | 53.2835% | 49.3417% | 53.8425% | 100.5671% | 9.0059% | 53.3073% | [States](measured/19/stack.json) |
| [8 / 19](measured/19/08.json) | 53.6074% | 50.8972% | 54.1360% | 100.8403% | 8.9754% | 53.6184% | [States](measured/19/stack.json) |
| [9 / 19](measured/19/09.json) | 17.2735% | 14.4688% | 19.3662% | 100.8656% | 8.8664% | 17.3687% | [States](measured/19/stack.json) |
| [1 / 20](measured/20/01.json) | 17.7759% | 14.9148% | 19.7482% | 100.5289% | 8.7176% | 17.8720% | [States](measured/20/stack.json) |
| [2 / 20](measured/20/02.json) | 14.5924% | 12.3147% | 16.9487% | 100.3724% | 8.7485% | 14.7087% | [States](measured/20/stack.json) |
| [3 / 20](measured/20/03.json) | 45.5208% | 42.1173% | 46.1879% | 100.6691% | 8.7399% | 45.5346% | [States](measured/20/stack.json) |
| [4 / 20](measured/20/04.json) | 45.6604% | 41.9897% | 46.3105% | 100.4990% | 8.7095% | 45.6793% | [States](measured/20/stack.json) |
| [5 / 20](measured/20/05.json) | 45.4462% | 41.8459% | 46.1077% | 100.6000% | 8.6011% | 45.4634% | [States](measured/20/stack.json) |
| [6 / 20](measured/20/06.json) | 29.3542% | 26.8955% | 30.4216% | 100.5778% | 8.3120% | 29.3844% | [States](measured/20/stack.json) |
| [7 / 20](measured/20/07.json) | 45.4056% | 41.5508% | 46.0930% | 100.7237% | 8.7700% | 45.4369% | [States](measured/20/stack.json) |
| [8 / 20](measured/20/08.json) | 50.9200% | 48.3529% | 51.4840% | 100.6265% | 8.7387% | 50.9346% | [States](measured/20/stack.json) |
| [9 / 20](measured/20/09.json) | 14.5679% | 12.2360% | 17.0215% | 100.6402% | 8.8927% | 14.6874% | [States](measured/20/stack.json) |
| [1 / 22](measured/22/01.json) | 8.8757% | 7.7430% | 12.4955% | 100.6667% | 8.8416% | 9.0840% | [States](measured/22/stack.json) |
| [2 / 22](measured/22/02.json) | 13.6224% | 11.4743% | 16.0572% | 100.2285% | 8.5901% | 13.7481% | [States](measured/22/stack.json) |
| [3 / 22](measured/22/03.json) | 36.3827% | 33.3261% | 37.2159% | 100.3689% | 8.3566% | 36.4024% | [States](measured/22/stack.json) |
| [4 / 22](measured/22/04.json) | 37.5127% | 34.4171% | 38.2918% | 100.4452% | 8.4406% | 37.5367% | [States](measured/22/stack.json) |
| [5 / 22](measured/22/05.json) | 35.8862% | 32.8059% | 36.7772% | 100.3752% | 8.7124% | 35.9153% | [States](measured/22/stack.json) |
| [6 / 22](measured/22/06.json) | 26.0821% | 23.9134% | 27.3013% | 100.7037% | 8.3668% | 26.1204% | [States](measured/22/stack.json) |
| [7 / 22](measured/22/07.json) | 28.1116% | 25.8715% | 29.2303% | 100.7127% | 8.3984% | 28.1651% | [States](measured/22/stack.json) |
| [8 / 22](measured/22/08.json) | 49.6906% | 47.0044% | 50.2154% | 100.3684% | 8.2468% | 49.7020% | [States](measured/22/stack.json) |
| [9 / 22](measured/22/09.json) | 13.5980% | 11.5929% | 16.2316% | 100.5163% | 8.9548% | 13.7316% | [States](measured/22/stack.json) |

Every linked stack file includes individual state hashes, preflight and committed timings in execution order.
