# Reversible storage in real merged projections

A, B and C denote numeric releases 1, 2 and 6 in the pinned adapter list. All costs below use the same library of 49,893,544 bytes in 1,245,708,288 resident binary16 bytes.

## Prespecified checks

* **Yes** — Every arm covers all seven sets, direct BC and two base returns
* **Yes** — At least one binary one-axis code carries every set
* **Yes** — Phase six reduces changes by at least 3% against every one-axis parity control on every nonempty set
* **Yes** — Phase six never increases squared displacement against those controls
* **No** — Phase three changes fewer words than sheared parity three throughout

## Phase six against each alternative

Range over all seven different nonempty sets. Positive savings favor phase six. Ratios below one favor phase six. Both distortion columns are ratios of sums of squares. The first measures distance from ordinary rounded weights, the second from the unrounded merge.

| Alternative | Changes saved | Displacement ratio | Total error ratio |
| --- | --- | --- | --- |
| xor3 | 16.017% to 16.115% | 0.746696 to 0.821977 | 0.844323 to 0.878174 |
| shear3 | 12.787% to 12.968% | 0.787047 to 0.855410 | 0.876482 to 0.910991 |
| phase3 | 12.404% to 15.306% | 0.841408 to 0.851750 | 0.851798 to 0.898221 |
| linear6 | 4.663% to 4.896% | 0.841741 to 0.932033 | 0.943378 to 0.955408 |
| direct4 | 29.122% to 29.292% | 1.646192 to 2.194337 | 1.369441 to 2.027595 |
| free6 | -2.476% to -2.299% | 0.895166 to 1.000141 | 0.982244 to 1.013508 |

## Complete movement and error results

Each set counted once. Framed bytes include inverse indices and headers. Used fraction is over both scalars of all coding pairs, all fraction is over 622,854,144 words. Double counts pairs where both changed. Relative error is the Euclidean norm of installed minus unrounded divided by the norm of the intended update. Rounding multiple divides that error by ordinary binary16 rounding error. Spare is the minimum free bytes per strip.

| Arm | Set | Framed | Changes | Per byte | Used fraction | All fraction | Double | Relative error | Rounding multiple | Spare |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| xor3 | A | 50,464,735 | 170,092,637 | 3.370525 | 28.088% | 27.309% | 0 | 9.5871% | 3.99032 | 236 |
| xor3 | B | 50,523,633 | 170,421,712 | 3.373109 | 28.109% | 27.361% | 0 | 7.3834% | 2.14059 | 249 |
| xor3 | AB | 50,548,133 | 170,507,033 | 3.373162 | 28.110% | 27.375% | 0 | 5.9538% | 2.14238 | 249 |
| xor3 | C | 50,479,291 | 170,348,712 | 3.374626 | 28.122% | 27.350% | 0 | 22.1410% | 1.83927 | 308 |
| xor3 | AC | 50,511,619 | 170,448,201 | 3.374436 | 28.120% | 27.366% | 0 | 9.3830% | 1.84173 | 308 |
| xor3 | BC | 50,544,394 | 170,567,490 | 3.374607 | 28.122% | 27.385% | 0 | 7.1839% | 1.84685 | 252 |
| xor3 | ABC | 50,568,074 | 170,657,315 | 3.374804 | 28.123% | 27.399% | 0 | 5.9036% | 1.84832 | 252 |
| shear3 | A | 50,464,735 | 163,943,615 | 3.248677 | 27.072% | 26.321% | 0 | 9.4095% | 3.91644 | 236 |
| shear3 | B | 50,523,633 | 164,181,484 | 3.249598 | 27.080% | 26.360% | 0 | 7.2493% | 2.10171 | 249 |
| shear3 | AB | 50,548,133 | 164,258,620 | 3.249549 | 27.080% | 26.372% | 0 | 5.8461% | 2.10364 | 249 |
| shear3 | C | 50,479,291 | 164,034,363 | 3.249538 | 27.079% | 26.336% | 0 | 21.7239% | 1.80463 | 308 |
| shear3 | AC | 50,511,619 | 164,141,283 | 3.249575 | 27.080% | 26.353% | 0 | 9.2075% | 1.80729 | 308 |
| shear3 | BC | 50,544,394 | 164,256,553 | 3.249748 | 27.081% | 26.372% | 0 | 7.0531% | 1.81320 | 252 |
| shear3 | ABC | 50,568,074 | 164,338,854 | 3.249854 | 27.082% | 26.385% | 0 | 5.7963% | 1.81472 | 252 |
| phase3 | A | 50,464,735 | 168,468,297 | 3.338337 | 27.819% | 27.048% | 0 | 9.5449% | 3.97278 | 236 |
| phase3 | B | 50,523,633 | 165,314,681 | 3.272027 | 27.267% | 26.541% | 0 | 7.3223% | 2.12285 | 249 |
| phase3 | AB | 50,548,133 | 165,392,218 | 3.271975 | 27.266% | 26.554% | 0 | 5.9060% | 2.12520 | 249 |
| phase3 | C | 50,479,291 | 163,340,155 | 3.235785 | 26.965% | 26.224% | 0 | 21.8065% | 1.81149 | 308 |
| phase3 | AC | 50,511,619 | 163,448,991 | 3.235869 | 26.966% | 26.242% | 0 | 9.2522% | 1.81606 | 308 |
| phase3 | BC | 50,544,394 | 163,540,644 | 3.235584 | 26.963% | 26.257% | 0 | 7.1020% | 1.82577 | 252 |
| phase3 | ABC | 50,568,074 | 163,611,087 | 3.235462 | 26.962% | 26.268% | 0 | 5.8374% | 1.82758 | 252 |
| linear6 | A | 50,464,735 | 150,028,294 | 2.972933 | 24.774% | 24.087% | 0 | 9.0410% | 3.76305 | 236 |
| linear6 | B | 50,523,633 | 150,189,263 | 2.972654 | 24.772% | 24.113% | 0 | 7.0437% | 2.04209 | 249 |
| linear6 | AB | 50,548,133 | 150,263,788 | 2.972687 | 24.772% | 24.125% | 0 | 5.6796% | 2.04374 | 249 |
| linear6 | C | 50,479,291 | 150,057,992 | 2.972664 | 24.772% | 24.092% | 0 | 21.2494% | 1.76521 | 308 |
| linear6 | AC | 50,511,619 | 150,155,582 | 2.972694 | 24.772% | 24.108% | 0 | 9.0044% | 1.76742 | 308 |
| linear6 | BC | 50,544,394 | 150,256,497 | 2.972763 | 24.773% | 24.124% | 0 | 6.8919% | 1.77176 | 252 |
| linear6 | ABC | 50,568,074 | 150,325,948 | 2.972744 | 24.773% | 24.135% | 0 | 5.6633% | 1.77307 | 252 |
| phase6 | A | 50,464,735 | 142,682,940 | 2.827379 | 23.561% | 22.908% | 0 | 8.8093% | 3.66659 | 236 |
| phase6 | B | 50,523,633 | 143,077,631 | 2.831895 | 23.599% | 22.971% | 0 | 6.8827% | 1.99542 | 249 |
| phase6 | AB | 50,548,133 | 143,141,338 | 2.831783 | 23.598% | 22.982% | 0 | 5.5516% | 1.99766 | 249 |
| phase6 | C | 50,479,291 | 143,058,787 | 2.834009 | 23.617% | 22.968% | 0 | 20.6390% | 1.71451 | 308 |
| phase6 | AC | 50,511,619 | 143,145,651 | 2.833915 | 23.616% | 22.982% | 0 | 8.7593% | 1.71930 | 308 |
| phase6 | BC | 50,544,394 | 143,247,595 | 2.834095 | 23.617% | 22.999% | 0 | 6.7305% | 1.73027 | 252 |
| phase6 | ABC | 50,568,074 | 143,316,466 | 2.834129 | 23.618% | 23.010% | 0 | 5.5324% | 1.73208 | 252 |
| direct4 | A | 50,464,735 | 201,793,085 | 3.998695 | 49.984% | 32.398% | 50,374,912 | 6.1866% | 2.57497 | 6327 |
| direct4 | B | 50,523,633 | 202,032,307 | 3.998768 | 49.985% | 32.437% | 50,466,393 | 5.4797% | 1.58866 | 6346 |
| direct4 | AB | 50,548,133 | 202,141,820 | 3.998997 | 49.987% | 32.454% | 50,493,405 | 4.4152% | 1.58873 | 6346 |
| direct4 | C | 50,479,291 | 201,838,223 | 3.998436 | 49.980% | 32.405% | 50,437,364 | 17.6367% | 1.46510 | 6445 |
| direct4 | AC | 50,511,619 | 201,978,069 | 3.998646 | 49.983% | 32.428% | 50,480,175 | 7.4509% | 1.46249 | 6445 |
| direct4 | BC | 50,544,394 | 202,107,397 | 3.998612 | 49.983% | 32.449% | 50,517,792 | 5.6535% | 1.45339 | 6391 |
| direct4 | ABC | 50,568,074 | 202,204,898 | 3.998667 | 49.983% | 32.464% | 50,540,672 | 4.6427% | 1.45355 | 6391 |
| free6 | A | 50,464,735 | 139,476,883 | 2.763849 | 23.032% | 22.393% | 11,331,851 | 8.7504% | 3.64208 | 236 |
| free6 | B | 50,523,633 | 139,686,978 | 2.764785 | 23.040% | 22.427% | 11,549,174 | 6.8713% | 1.99211 | 249 |
| free6 | AB | 50,548,133 | 139,759,476 | 2.764879 | 23.041% | 22.439% | 11,558,560 | 5.5403% | 1.99361 | 249 |
| free6 | C | 50,479,291 | 139,606,750 | 2.765624 | 23.047% | 22.414% | 11,685,676 | 20.8247% | 1.72993 | 308 |
| free6 | AC | 50,511,619 | 139,693,870 | 2.765579 | 23.046% | 22.428% | 11,687,258 | 8.8227% | 1.73175 | 308 |
| free6 | BC | 50,544,394 | 139,789,489 | 2.765677 | 23.047% | 22.443% | 11,677,264 | 6.7492% | 1.73509 | 252 |
| free6 | ABC | 50,568,074 | 139,853,275 | 2.765644 | 23.047% | 22.454% | 11,682,570 | 5.5459% | 1.73632 | 252 |

## Lifecycle

One process, fixed order. Table bytes sum the three numeric arrays for each code. They exclude the shared software and common interval tables. Seconds include verification. The component medians are over the ten changes including both base returns and both paths to BC. They need not sum to the median of the totals.

| Arm | Table bytes | Pin | Extract | Preflight | Write | Check | Median | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| xor3 | 200 | 0.43 | 12.48 | 42.38 | 30.07 | 0.46 | 85.72 | 95.65 |
| shear3 | 198 | 0.43 | 12.49 | 42.61 | 30.16 | 0.46 | 86.18 | 95.40 |
| phase3 | 216 | 0.43 | 12.51 | 43.69 | 30.19 | 0.46 | 87.72 | 98.01 |
| linear6 | 9,318 | 0.43 | 12.47 | 41.58 | 29.23 | 0.46 | 84.11 | 93.75 |
| phase6 | 10,164 | 0.43 | 12.45 | 43.02 | 29.86 | 0.46 | 86.16 | 95.77 |
| direct4 | 1,538 | 0.43 | 12.35 | 40.80 | 29.84 | 0.46 | 83.82 | 93.69 |
| free6 | 9,408 | 0.43 | 12.48 | 41.26 | 29.35 | 0.46 | 84.13 | 93.36 |

Checkpoint streaming and conversion took 1118.09 s. Acquisition and preparation of factors and tables took 53.04 s. Total wall time was 6352.96 s. Peak process RSS was 2,167,160,832 bytes, including the current projections, libraries and working arrays. Platform darwin, NumPy 2.2.3, PyTorch 2.9.1.

The reference implementation counts full preparation, reconstruction and verification. It does not time a forward pass or test decisions.
