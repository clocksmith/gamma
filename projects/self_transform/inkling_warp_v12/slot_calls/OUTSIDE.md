# Can a classifier generate the whole command?

Each of 128 development requests needs its action and all its arguments. Action and fields below are scored separately. Execution order and the text of all values must match. A missing end marker fails.

|Action|Fields|Rule|Valid|Action right|Fields right|Complete|Learned and static bytes|Generate ms|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
|words|words|free|40|84|8|6|7,832,410|19.2|
|words|features|free|77|84|33|20|11,721,562|29.8|
|features|words|free|41|101|10|7|6,567,019|15.9|
|features|features|free|77|101|35|26|10,456,171|26.6|
|words|words|one|128|84|29|21|7,832,410|24.2|
|words|features|one|128|84|46|29|11,721,562|35.1|
|features|words|one|128|101|31|26|6,567,019|21.5|
|features|features|one|128|101|49|38|10,456,171|31.8|
|words|words|typed|128|84|28|20|7,834,408|24.4|
|words|features|typed|128|84|39|27|11,723,560|35.3|
|features|words|typed|128|101|30|25|6,569,017|21.7|
|features|features|typed|128|101|46|36|10,458,169|32.3|

The best outside result was 38/128. The cutoff is 64. Permission to test ranks is **True**.

Any use of features costs another 272.010 s for the original Inkling load, checks and extraction on the training and development records. The cached matrices total 30,265,344 bytes. The generation column measures one Mac run of scoring and producing the full set of strings after fitting. It excludes tokenizer checks, reading the feature file, and that additional Jupiter extraction. Payload is the sum of coefficient and intercept arrays, preprocessing tables, feature names, label lists, transition table, and the allowed fields for the typed rule. No machine-learning library or interpreter is charged as unique specialist data. No fit kept the model as a fall-back generator.
