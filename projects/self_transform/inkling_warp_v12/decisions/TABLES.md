# Does the added decision objective help?

On 16 fitting functions, 24 of 808 prediction positions distinguish alternative continuations at a shared answer prefix. The other 784 have a single possible successor in the training trie.

|Training policy|All correct|Decision hits|Other hits|Mean decision NLL|Mean other NLL|Pair order, of 96|
|---|---:|---:|---:|---:|---:|---:|
|No input, empirical trie|796|12|784|0.924196|0|0 (all tied)|
|Previous|799|15|784|0.833047|0.004971|80|
|Revised|731|15|716|1.002420|0.167272|85|

## Development generations

|Method|Complete|Both present|One missing|Neither present|Emitted tokens|Prefill s|Decode s|
|---|---:|---:|---:|---:|---:|---:|---:|
|B-base|0/8|0|0|0|768|9.72|63.52|
|B-rules|0/8|0|0|0|730|11.88|66.47|
|B-examples|8/8|8|8|8|404|23.94|36.24|
|B-lora|3/8|8|3|8|406|9.48|33.20|
|B-revised|0/8|0|3|0|407|9.63|34.82|
|AB-lora-A|0/16|13|2|0|502|28.11|54.75|
|AB-revised-B|0/16|7|3|0|843|27.97|78.04|
|AB-revised-AB|0/16|13|3|0|657|27.51|62.86|
|AB-revised-BA|0/16|13|3|0|657|27.99|63.83|

The fixed splice of the two separately generated branches had 13/16 valid pairs and 0/16 exact outputs. Both adapter orders produced identical output digests across all 16.

## Four different decisions

|Combination|Correct factual|Lost|Active factor bytes|
|---|---:|---:|---:|
|B|15/16|0|258048|
|AB|15/16|0|516096|
|BA|15/16|0|516096|

Rank four took 577.42 s including the shared-gradient start. The full session took 1239.53 s with 28,541,756 KiB peak process RSS. These are single six-thread CPU measurements. A saved single adapter occupies 258,096 bytes. The three weight arrays and all 822 tensors have the same startup and final hashes.

The development gate returned **False**. The joint gate returned **False**. The joint ordering and loss claim returned **False**.
